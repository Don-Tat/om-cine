#!/usr/bin/env python3
"""Emulator regression tests: each test boots a build in om-emu one or more times and checks the debug log.

    python3 tools/test/emu_test.py BUILD_DIR [--only NAME ...] [--jobs N] [--out DIR] [--repeat N] [--without BUILD_DIR]
                                   [--stock OLY_E_147_1100_0000_0000.BIN]

BUILD_DIR is a firmware/build.py --out folder (main.bin, GUIDES.BIN, LABELS.BIN). om-emu comes from $OM3_EMU
(research/setup.sh writes it to env.sh). The static:* tests are tools/test/static_check.py's checks and need the
stock firmware (--stock, else $OM3_STOCK, else $OM3_WORK/stock). --repeat N runs each test N times and fails if any run fails.
--without BUILD_DIR (needs --only) runs those tests on a build without the fix and exits 1 if any passes.
Exit 0 when every test passes, 1 otherwise.
"""
import argparse, base64, concurrent.futures, datetime, functools, importlib.util, json, os, pathlib, re, shutil, struct, subprocess, sys, tempfile, zlib
from dataclasses import dataclass, field
from fractions import Fraction

REPO = pathlib.Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO / 'firmware'))
import static_check  # noqa: E402
from provenance import source_digest  # noqa: E402
sys.path.insert(0, str(REPO / 'card'))
import mkcurves  # noqa: E402
import mkfilmiso  # noqa: E402
import mkfilms  # noqa: E402   FILMS.BIN, the films' card files in one
import build as fwbuild  # noqa: E402
_spec = importlib.util.spec_from_file_location('curves_model', REPO / 'research/rgbcurves/model.py')
curves_model = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(curves_model)

DRIVER = REPO / 'tools/emulator/session_ed1.mjs'
DEBUG_TXT = REPO / 'debug-log/DEBUG.TXT'
MODEL = 'E147'
AUDIT = 'patch-audit'
STACKING = 'focus-stacking-allows-unlisted-lenses-keeps-exclusions'
# h7 (faster halation, 2026-11-16): the halation pass called directly on test frames must give every byte of
# research/halation/model.py (research/halation/emu_check.py). Small frames, about 10 s.
HALATION = 'halation-matches-the-model'
HALATION_CASES = ['fade3', 'odd2', 'small5', 'min5', 'w68', 'odd131', 'clamp5', 'random3', 'day5', 'dark5']
HALATION_CHECK = REPO / 'research/halation/emu_check.py'
# borders (2026-11-16): the border pass (editor.s bd_run) called directly on test frames must give every byte of
# research/border/model.py (research/border/emu_check.py). Small frames, a few seconds.
BORDER = 'border-matches-the-model'
BORDER_CHECK = REPO / 'research/border/emu_check.py'
# gentler Shading s1 (#22, 2026-11-18): the vignette pass (shading.s vg_run) called directly on test frames must give
# every byte of firmware/shading.py's model (research/shading/emu_check.py: darker and lighter, every level, the crops).
SHADING = 'shading-matches-the-model'
SHADING_CHECK = REPO / 'research/shading/emu_check.py'
# ... and the code block's xb_sh (from xb_cap at a still): with COLOR 1's Shading at -3 (the camera's own row, set in
# Picture Mode) it reads -3 through the getter key 0xf7c9, clears the capture's copy (+37722) and notes the level for
# xb_gs; with Shading 0 it leaves everything as it is. On a fake capture (om-emu takes no photos).
SHTAKE = 'shading-taken-over-at-a-still'
ENGINE = 'look-tables-match-the-model'
DIAL = 'rgb-page-counts-every-click'
# #68: our looks are for photos only. A video pass after a photo pass, the same look (split toning and curves), must
# leave the camera's tables as they are (st_run: mx_photo 0). v0.30.3 kept split toning and the photo's curves.
VIDEO = 'video-keeps-the-stock-tables'
VIDEO_CASE = 'split-toning-and-curves'
VIDEO_MODE = 0x0a                                # the mode code of video and S&Q (rc_in + 24, ss_photo)
PHOTO_MODE = 0x01                                # P's mode code, so the photo pass does not rest on the snapshot's mode
# better grain g2c: combiner 1's set-up end (s_c1e -> the code block's xb_c1e) on a fake register image. The grain's
# Y mean (48 x 4) comes off on the texture's own input (+136, its Y clamp minimum +160 opened to -512), not as an
# output offset (+180): g1 / g2 put it there, after the clamp, and capped the highlights (camera, 2026-11-16).
GRAINMIX = 'grain-mix-keeps-the-highlights'
PHOTOCODE = 'photo-code-om32-carries-every-picture-mode-row'
PHOTOSWAP = 'photo-code-om32-carries-channel-swap'
# crop round 5: cr_trim (the live histogram's main area at Set_Histogram_CalcMode's entry, crop.s cr_dhm) called
# directly with a crop set: the area is trimmed to the crop's shape, centred. om-emu does not run the live view.
CROPHIST = 'crop-histogram-area-trimmed'
CROPHIST_CASES = {   # name: (Image Aspect, area x, y, w, h asked, area kept)
    'xpan': (6, (0, 0, 640, 360), (0, 62, 640, 236)),
    '21-9': (7, (0, 0, 640, 360), (0, 43, 640, 274)),
    '5-4': (5, (0, 0, 640, 480), (20, 0, 600, 480)),
    '16-9-as-it-is': (3, (0, 0, 640, 360), (0, 0, 640, 360)),
}
# crop round 9c: the playback ratio label, by direct calls (om-emu's playback gives its photos no crop size). The
# camera's own shape sort (0x61101381), record-mode lookup (0x60c7c18a), label updates and label elements stay stock
# (rounds 9 / 9b changed them and the camera rebooted in image review); SimplePlayCommon's hook (cr_pbk1) notes the
# crop shape, and the picture getter (0x610f5611 -> ar_ic -> cr_ic) answers the label's 10930 / 10931 with ours in
# playback (GUI class 5..7) while that shape is noted.
CROPPL = 'crop-playback-label-and-quality'
CROPPL_STOCK = {(5184, 1920): 4, (5184, 2224): 4, (4864, 3888): 1, (5184, 2920): 4, (5184, 3888): 1}
CROPPL_QUALITY = {(1, 1, 5184, 2920): 1, (1, 1, 5184, 1920): 57, (0, 1, 4864, 3888): 57, (0, 1, 5184, 3888): 1}
CROPPL_KIND = {(5184, 1920): 7, (3200, 1184): 7, (5184, 2224): 8, (4864, 3888): 6, (3008, 2400): 6, (5184, 2920): 0,
               (5184, 3888): 0, (5184, 3456): 0, (3888, 3888): 0, (2912, 3888): 0, (5184, 0): 0}
CROPPL_PICTURE = {   # (GUI class, cr_pbk, picture id): our picture k (CR_IC0 + k), or None: the stock picture
    (5, 7, 10930): 4, (5, 8, 10930): 5, (5, 6, 10931): 3, (5, 6, 10930): None, (5, 7, 10931): None, (5, 0, 10930): None,
    (5, 8, 10933): None, (1, 7, 10930): None}
CROPPL_STOCK_BYTES = {0x611509bc: 'f0439828ff14', 0x611525b9: 'f0439828ff14', 0x61101393: '8003faca2e22'}
CROPPL_ELEMENTS = {0x613f8d08: 0x613f5afc, 0x613fe9cc: 0x613fb194, 0x6147d568: 0x6147bff8}
# crop round 10: the playback quality label, by direct calls (om-emu's playback does not run the play component's
# lookup). 0x60c7c18a's results stay stock (57 for a crop size) while cr_pqo notes the base size's code; SimplePlayCommon's
# quality lookup (cr_pqg at 0x611133cd) then asks 0x6110130d with that code instead of 57 for the noted pictureSize.
CROPQ = 'crop-playback-quality-label'
CROPQ_NOTE = {   # (class, compression, w, h): (the stock result, the note)
    (1, 1, 5184, 1920): (57, 1), (1, 1, 5184, 2224): (57, 1), (1, 5, 5184, 1920): (57, 2), (1, 1, 3200, 1184): (57, 5),
    (0, 1, 4864, 3888): (57, 1), (1, 1, 5184, 2920): (1, 0), (0, 1, 5184, 3888): (1, 0), (3, 1, 1000, 999): (57, 0)}
CROPQ_GUI = {   # (the record mode asked, w, h, the note's code, w, h): the record mode 0x6110130d gets
    (57, 5184, 1920, 1, 5184, 1920): 1, (57, 5184, 1920, 2, 5184, 1920): 2, (57, 5184, 2224, 1, 5184, 1920): 57,
    (57, 5184, 1920, 0, 5184, 1920): 57, (1, 5184, 2920, 5, 5184, 2920): 1}
CROPQ_PICTURE = {(5, 1): 16, (1, 1): 1, (5, 57): 0}   # 0x6110130d (file type, record mode): the quality picture code
GRAIN_GAINS = {1: (400, 175), 3: (1024, 448), 5: (1536, 672)}   # strength -> texture Y gain, Cb / Cr gain (xblock.s)
# fix/section-gates (2026-11-17): live view's picture set-up runs three section-2 sites that lead into section 6, also at
# power-on, while the camera may still be marking section 6 ready (research/NOTES.md "Section order audit"). Each site,
# called directly with the camera's ready word (SEC_READY) at 0x1f (sections 1..5) must reach the stock code; at 0x3f
# (section 6 too) our code. om-emu runs neither live view's set-up nor the load order, so the test calls the sites.
GATES = 'live-view-gates-wait-for-section-6'
CLARITY = 'clarity-and-glow-show-in-live-view'
COST = 'live-view-cost-within-budget'
SEC_READY = 0xa32de58c
SEC_NOT6, SEC_WITH6, SEC_OMEMU = 0x1f, 0x3f, 0x7f     # SEC_OMEMU: the word as om-emu leaves it (S-BOOTSTAGE)
MX_SITE, MX_ROW = 0x6051485a, 0x605144ef               # hook_mx; the camera's row scaling it calls
GS_SITE, GS_COPY = 0x60516c89, 0x605169a4                # hook_gs; the camera's curve copier it stands before
TONE_SITE = 0x605197d7                                 # hook_tone; the stock goes on at TONE_NEXT
LV_SITE, LV_SKIP, LV_X = 0x6046b8bb, 0x6046b94f, 0x6046b8ee   # hook_lv (a COLOR request); the stock: no flags
# grain colour g6 (g4's round clumps with full-height colour grain and weaker red-green, 2026-11-19; g4 and g3 before):
# tg_fill called directly (FLUSH stubbed) must give every byte of research/grain/tile_model.py: g6_tile (band + blocks)
# when the whole tile is in one 128 MB window segment (Fine, Medium, Coarse), g6_full (all 768 rows the band's way)
# when it is across an edge.
GRAINTILE = 'grain-tile-matches-the-model'
GRAINTILE_CASES = [('fine-fast', 1, 0xb0100000), ('medium-fast', 2, 0xb0100000), ('coarse-fast', 3, 0xb0100000),
                   ('medium-across-an-edge', 2, 0xaff00000)]
REAR_DIAL = 0x9032                               # the rear dial's event (cv_ev); a1 its signed clicks
# (name, a1): first no clicks (the value as it is), then a fast turn of 3, then one past the range.
DIAL_CASES = [('as-is', 0), ('up-3', -3), ('down-20', 20)]
CV_ESZ = 26                                      # a cv_ram slot (rgbcurves.inc CV_ESZ)
DEV_FN, RGB_STAGE_RET = 0x605196b4, 0x60519702   # the camera's development function; its RGB gamma stage's return
TONE_NEXT = 0x60518fa4                           # where our tone hook returns to
TABLE_ENTRIES, TABLE_BYTES = 320, 640            # one channel's table at O+1252: 256 + 64 u16
CV_LIVE, CV_SLOTS = 16, 4 * CV_ESZ               # cv_ram's live[0..3] (rgbcurves.inc CV_LV, CV_ESZ)
CRC_BYTES = 3336                                 # the curves record's CRC span (CV_MLEN - 12)
# COLOR 1's slot +55..+58 (Shadows colour, strength code, Highlights colour, strength code), Tone Balance, R / G / B
# curve values (value 1 unused). Each case runs st_all on a different path.
ENGINE_CASES = {
    'curves': (bytes([12, 0, 12, 0]), 0, [[0, 0, 2, 4, 2, 0], [-1, 0, -2, 0, 3, 1], [2, 0, 1, -3, 0, -2]]),
    'split-toning': (bytes([8, 5, 1, 5]), -3, [[0] * 6] * 3),
    'split-toning-and-curves': (bytes([3, 0xfd, 6, 2]), 2, [[0, 0, 7, -7, 7, -7], [0] * 6, [-7, 0, 0, 0, 0, 7]]),
}
STATIC_PREFIX = 'static:'
STATIC = [STATIC_PREFIX + n for n in static_check.CHECKS]
BOOT_TIMEOUT_S = 300
GRAINTILE_TIMEOUT_S = 600   # the grain tile's four fills: about 255 s alone on om-emu 88e6502, past 300 under a full run
AUDIT_TOKENS = 'wait:100'
LOG_PATH = 'OM3MOD/CADLOG.TXT'
# A branch that changes these needs a suite pass on its HEAD before a pull request (tools/test/pr_gate.py).
TESTED_PATHS = ('firmware/', 'card/', 'tools/emulator/', 'tools/test/')
PASS_FILE = 'emu-test-pass.json'
EMU_PIN = REPO / 'tools/emulator/om-emu.pin'   # the om-emu commit the tests expect (research/TESTING.md)
EMU_PIN_LINE = re.compile(r'([0-9a-f]{40}) (\d{4}-\d{2}-\d{2})')
EMU_MAX_AGE_DAYS = 7                           # as tools/emulator/om_emu.sh
# Each session peaks at about 1.3 GB (1.8 GB seen once). Runs killed with exit 137 had screenshots in them
# (research/TESTING.md), so each job gets JOB_RAM of the machine's memory. SPARE_RAM stays free, and a quarter of the
# cores (SPARE_CORE_SHARE, rounded up), at least SPARE_CORES.
JOB_RAM = 3 << 30
SPARE_RAM = 4 << 30
SPARE_CORES = 2
SPARE_CORE_SHARE = 4
FALLBACK_JOBS = 4


def default_jobs():
    try:
        ram = os.sysconf('SC_PAGE_SIZE') * os.sysconf('SC_PHYS_PAGES')
    except (AttributeError, ValueError, OSError):
        return FALLBACK_JOBS
    cores = (os.process_cpu_count() if hasattr(os, 'process_cpu_count') else os.cpu_count()) or FALLBACK_JOBS + SPARE_CORES
    spare = max(SPARE_CORES, -(-cores // SPARE_CORE_SHARE))
    return max(1, min(cores - spare, (ram - SPARE_RAM) // JOB_RAM))


DEFAULT_JOBS = default_jobs()
# Switch positions the driver sets before each boot (session_ed1.mjs PSET0, MODE0).
PHOTO_SWITCH_PHOTO = 2
MODE_DIAL_P = 2
MODE_DIAL_C1 = 7
MODE_DIAL_M = 9
MODE_DIAL_B = 8
MODE_DIAL_C5 = 3
MODE_DIAL_C4 = 4
MODE_DIAL_A = 1
UI_MODE_DIAL = 0xa32d9d0c    # the mode dial's position (cm_gnow)
# The movie position, set explicitly: om-emu 0819080 (2026-11-14) reads an unset switch as photo, so a test that left it
# unset ran in photo (v0.30 test 8, emulator).
PHOTO_SWITCH_VIDEO = 1

# From COLOR 1 on the shooting screen, picks FILM 2: the list runs COLOR 1-4, then the films.
# Keep in sync with FILM_2_LINE.
PICK_FILM_2 = 'ok wait ok wait right wait right wait right wait right wait right wait ok wait menu wait wait'
FN_DRIVE_NEXT = 'ok wait down wait down wait main+1 wait'   # #31: the quick panel's Drive one step on (s1 closes it)
FN_SUBJECT_NEXT = 'ok wait down wait right wait main+1 wait'   # #31: the quick panel's Subject Detection one step on
FN_ONE_DRIVE = (f'poke:a32de58c=ff030000 s1 wait wait lever:1 wait {FN_DRIVE_NEXT} s1 wait wait lever:0 wait s1 '  # #31:
                'wait wait lever:1 wait s1 wait wait poweroff')   # a Drive on position 1, to 2 and back to 1
FN_P_SET = (f'poke:a32de58c=ff030000 s1 wait wait lever:1 wait {FN_DRIVE_NEXT} s1 wait wait lever:0 wait s1 wait wait '
            'lever:1 wait s1 wait wait')   # #144: P with a Drive on position 1, the lever back on position 1
FN_DRIVE_AGAIN = 'ok wait main+1 wait'   # #144: Drive one step on again (the panel opens on the Drive cell it was left on)
FN_TO_C1 = 'mode:7 wait wait wait s1 wait wait'   # #144: a turn to C1 (MODE_DIAL_C1), a half-press
FN_C1_HOLD = ('menu wait ok wait ok wait down wait down wait ok wait left wait ok wait menu wait menu wait menu wait '
              'wait')   # #144: C1's Save Settings to Hold, the menu opening on Custom Mode (as BOOT1_C5_HOLD for C5)
FILM_2_LINE = r'^Picture mode: COLOR \d+, FILM 2\b'   # debug log dl9 (v0.30 test 10): NOW's picture mode line

# In P: picks a film, assigns it to C1 (menu), then picks another film in P.
BOOT1_ASSIGN_C1 = ('s1 wait wait ok wait ok wait right wait right wait right wait right wait ok wait menu wait wait s1 wait wait menu wait right wait right wait right wait right wait right wait right wait right wait ok wait ok wait down wait ok wait ok wait menu wait menu wait menu wait wait ok wait ok wait right wait right wait right wait right wait right wait ok wait menu wait wait s1 wait wait poweroff')
C1_TURN_WHILE_OFF = 'wait wait wait s1 wait wait poweroff'
C1_TURN_BEFORE_HALF_PRESS = 'wait wait wait mode:7 wait wait wait s1 wait wait poweroff'
VIDEO_BOOT = 'wait wait wait s1 wait wait poweroff'
# Picture mode 54 = COLOR 1 is C1's film (FILM 1), 55 = COLOR 2 is the film picked last in P (FILM 6).
C1_FILM_LINE = r'^Picture mode: COLOR 1, FILM 1\b.*\(setting 111 = 54\)'
P_FILM_LINE = r'^Picture mode: COLOR 2, FILM 6\b.*\(setting 111 = 55\)'
C1_RECORD_LINE = r'^CUSTOM MODES \(records valid at the first look: custom modes yes'
GROUP_C1_LINE = r'^Now: group C1 \(last look: mode code 53\)'
# A live dial turn from M to C1, as the camera makes it (#54): first the dial moves while the camera's mode code is not
# yet a mode (the pokes: code 0, dial on C1, rc_go due at the next GUI event), then the real turn. Tokens name build
# symbols in braces (run_test fills in their addresses). A switch run before the real code writes a record with the
# dial's code 0xC0 | position on a later look (second byte below 0x80).
def live_turn(dial, check_hold=False):
    """One live dial turn to position dial, then a half-press. check_hold: lv_hold set during the wait, clear after."""
    hold = lambda v: f' expect:mem:{{lv_hold}}={v}' if check_hold else ''
    return (f'poke:{{rc_in}}+18*=00 poke:{UI_MODE_DIAL:x}={dial:02x} poke:{{rc_pend}}=01 wait wait wait{hold("01")} '
            f'mode:{dial} wait wait wait{hold("00")} s1 wait wait')


LIVE_TURN_START = 'wait wait wait s1 wait wait'
# B has no mode code of its own (0 on the camera, 62 in om-emu), so a switch that waits for one never comes (#54).
LIVE_TURN_C1_TO_B = f'{LIVE_TURN_START} {live_turn(MODE_DIAL_B)} poweroff'
LIVE_TURN_M_TO_C1 = f'{LIVE_TURN_START} {live_turn(MODE_DIAL_C1)} poweroff'
# The same turn and back to M. The camera sets C1's picture mode during the turn, before rc_go looks at C1, and M
# must not keep it as its own choice.
LIVE_TURN_M_TO_C1_AND_BACK = f'{LIVE_TURN_START} {live_turn(MODE_DIAL_C1)} {live_turn(MODE_DIAL_M)} poweroff'
# The same turn and back, with the label's hold checked at each step: set while the switch waits for the mode code,
# clear once the mode is real (#54). om-emu's camera draws no label at a turn, so the byte stands for the picture.
LIVE_TURN_HOLDS_THE_LABEL = (f'{LIVE_TURN_START} {live_turn(MODE_DIAL_C1, True)} {live_turn(MODE_DIAL_M, True)} '
                             'poweroff')
# #116: in P, FILM 5 picked and assigned to C5, FILM 4 picked and assigned to C4 (Assign > Set), then FILM 6 picked in
# P. The menu opens on Custom Mode after the first Assign, its list on C1.
_R = lambda n: 'right wait ' * n
_D = lambda n: 'down wait ' * n
_PICK = lambda keys: f'ok wait ok wait {keys}ok wait menu wait wait '
_SET = 'down wait ok wait ok wait menu wait menu wait menu wait wait '
BOOT1_ASSIGN_C5_C4 = (f's1 wait wait {_PICK(_R(8))}s1 wait wait menu wait {_R(7)}ok wait {_D(4)}ok wait {_SET}'
                      f's1 wait wait {_PICK("left wait ")}s1 wait wait menu wait ok wait {_D(3)}ok wait {_SET}'
                      f's1 wait wait {_PICK(_R(2))}s1 wait wait poweroff')
# Live turns C5 -> C4 -> C5 (the reporter's steps) and C5 -> C4, each with a half-press. C5's mode code is 63 (C1..C4
# 53..56): read as no mode, the turn back to C5 waited for a code that never came and C5 kept C4's film.
C5_TO_C4_TO_C5 = ('wait wait wait s1 wait wait mode:4 wait wait wait s1 wait wait mode:3 wait wait wait s1 wait wait '
                  'poweroff')
C5_TO_C4 = 'wait wait wait s1 wait wait mode:4 wait wait wait s1 wait wait poweroff'
# #116: C5 and C4 assigned FILM 1, C5's Save Settings set to Hold (the camera's setting 2176, not 1884); then on C5
# FILM 5 picked, C4 (FILM 4 picked there) and back: C5 keeps FILM 5 (before: read as Reset, C5's Assign film FILM 1).
BOOT1_C5_HOLD = (f's1 wait wait {_PICK(_R(4))}s1 wait wait menu wait {_R(7)}ok wait {_D(4)}ok wait {_SET}'
                 f's1 wait wait menu wait ok wait {_D(3)}ok wait {_SET}'
                 f's1 wait wait menu wait ok wait {_D(4)}ok wait down wait down wait ok wait left wait ok wait '
                 'menu wait menu wait menu wait wait s1 wait wait poweroff')
C5_HOLD_PICKS = (f'wait wait wait s1 wait wait {_PICK(_R(4))}s1 wait wait mode:4 wait wait wait s1 wait wait '
                 f'{_PICK(_R(3))}s1 wait wait mode:3 wait wait wait s1 wait wait poweroff')
C5_FILM_LINE = r'^Picture mode: COLOR 1, FILM 5\b.*\(setting 111 = 54\)'
C4_FILM_LINE = r'^Picture mode: COLOR 1, FILM 4\b.*\(setting 111 = 54\)'
GROUP_C5_LINE = r'^Now: group C5 \(last look: mode code 63\)'
# #86: a new film set (LOOKS.BIN the camera never had) replaces the films in every mode. Each COLOR on a film the set
# changed is made from the new film (its rows and the camera's 18 settings), so no film shows a '*' (before: the new
# film's name over the old film's rows and settings, with a '*'). A custom mode on Reset is made again at each entry.
# The films that did not change keep their changes.
NO_FILM_CHANGES = r'^Films with changes \(a \* in the camera\): none$'
NEW_SET_LINE = lambda changed: (rf'^New film sets taken this power-on: 1, films changed in the last {changed} of 20, '
                                r'COLORs made from the new films [1-9]')
CUSTOM_MODE_MADE_AGAIN = r'^New film sets taken this power-on: 0, .*COLORs made from the new films 1, '
NEW_SET_IN_C1 = f'{LIVE_TURN_START} {live_turn(MODE_DIAL_C1)} poweroff'
# Debug log dl9 (v0.30): a switch at the dial's code prints "(dial position N)", a first look adds its note.
SWITCH_AT_DIAL_CODE = r'after event \d+: [^(]*\(dial position \d+\) -> (?!.*, first look after the films loaded)'
# Without the fix the switch writes C1's films into M's set, and C1 then differs from its own values ("*").
RESET_MODE_UNCHANGED_LINE = r"^Camera COLOR values that differed from a Reset custom mode's own: 0\b"
# The photo boot before it leaves the video boot with nothing put back and the photo switch read as video.
# rc_go does no film work in video (#53): no film switched, no record write. A build without the fix writes the record.
VIDEO_BOOT_LINES = [r'^Films put back after a shooting-mode change: 0 \(camera settings written: 0\)',
                    r'photo check: (switch position 1|mode code 10)\)$',    # the movie switch, or the video mode's code 10
                    r'^This power-on: Assigns \d+, films switched 0,',
                    r'^Custom-mode record \(OM3C\): writes 0,']   # PR #56's early load reads
                    # the dial position (el_ok -> cm_gnow) in video too, so group and code show it; no work follows

# Debug log (v0.30.3, #65's comment): the report is written at a half-press's release only, never at the half-press
# itself (it held the shutter up). Three clicks = six shutter events; the first half-press loads the films (not logged),
# so five are logged: three releases, three writes (before: five).
DEBUG_LOG_RELEASES_ONLY = (r'^Written at shutter button event 5 \(a half-press and its release count one each\); '
                           r'log writes this power-on: 3, written in the background$')
# Noise Filter's row '*' (v0.30 test 13, owner 2026-11-16): a COLOR profile without a film, its Noise Filter on Camera
# (slot +51 = 0), shows the camera's own Noise Filter, and its row has no '*', whatever that setting is. Before the fix
# the row compared with Standard, so with the camera on Off the row was starred while the profile was not. The
# camera's own is key 0x9719 (-2 Off, -1 Low, 0 Standard, +1 High), read by the stock getter 0x60063380 from one byte,
# 0x6295942d in om-emu (traced 2026-11-16): the poke sets it to Off as the camera's menu would (a write through the
# settings manager from the driver does not return). Rows are asked through ed_isdef (the stock "is at default"
# calls); NRB + 1 = COLOR 2's row. Then Standard chosen on it (slot +51 = 1, P + 32 + 64 + 51) differs from the
# camera's Off: the row is starred, as the profile is.
NF_BYTE, NR_ROW_COLOR2, NR_SLOT_COLOR2 = 0x6295942d, 0x7e11, 32 + 64 + 51
NR_ROW_STAR = lambda star: f'expect:isdef:{{ed_isdef}}:{NR_ROW_COLOR2:x}={0 if star else 1}'
# Picture Mode's rows on COLOR 1-4 with their item ids, as pm_list (firmware/src/editor.s) lists them: the tests reach a
# row by its place here. Five rows a page.
PM_ROWS = {'Picture Mode': 111, 'Highlight & Shadow': 5398,
           'Color wheel': 5397, 'Split toning': 5375, 'Color Mix': 5377, 'Channel Swap': 5374, 'WB Compensation': 5384,
           'Contrast': 8, 'Sharpness': 7,
           'Corrections': 5389, 'Shading': 5399, 'Glow': 5382, 'Halation': 5380,
           'Film Grain': 5388, 'Border': 5381}
# The Tone Curve (menu-order): the H&S row opens on the Tone page; INFO steps Tone -> Red -> Green -> Blue -> Tone.
HS_TO_RGB = 'info wait'
PM_PAGE, PM_ROW_TOP, PM_ROW_PITCH = 5, 84, 74   # rows a page; a row's '*' box: its top on the page and the step between rows
_PM_AT = {name: i for i, name in enumerate(PM_ROWS)}
def PM_MOVE(frm, to):
    """The up or down presses, each with a wait, from Picture Mode row `frm` to row `to`."""
    n = _PM_AT[to] - _PM_AT[frm]
    return ' '.join(['down wait' if n > 0 else 'up wait'] * abs(n))
PM_DOWN = lambda row: PM_MOVE('Picture Mode', row)
def STAR_BOX(row):
    """The box of the row's '*' (x 90..104) on its page."""
    y = PM_ROW_TOP + PM_ROW_PITCH * (_PM_AT[row] % PM_PAGE)
    return f'90,{y},104,{y + 16}'
# The WB Compensation row (until the five-point curve the Blacks / Whites grid row, the
# ninth, was checked here) shows the camera's WB grid scene (element 24813) in the bottom bar's holder, and Highlight
# & Shadow, the next row, gets the bar's own scene (element 24771) back. gr_end does that at the end
# of the screen update: a flash before it is camera-only (research/TESTING.md, "Past regressions").
HOLDER_SCENE = lambda element: f'expect:mem:{{gr_cont}}+0*+308*+4={element & 255:02x}{element >> 8:02x}'
GRID_ROW_AND_BACK = (f's1 wait wait ok wait ok wait {PM_DOWN("WB Compensation")} ' + HOLDER_SCENE(24813) +
                     f' {PM_MOVE("WB Compensation", "Contrast")} ' + HOLDER_SCENE(24771) +
                     f' {PM_MOVE("Contrast", "WB Compensation")} ' + HOLDER_SCENE(24813) + ' poweroff')
# WB Compensation <-> the row under it (Contrast since menu-order; Highlight & Shadow before): the holder's scene changes in the row refresh,
# not in the screen update. A scene set during the update makes the camera draw a pass without grid or curve before
# the refresh (research/NOTES.md, "the one-frame flash"). Hits: gr_upd / gr_end to the update's end (pe_back /
# pe_ret) holds no sc_set; each switch still sets the scene, which HOLDER_SCENE checks after each key.
WB_HS_SWITCH = (f's1 wait wait ok wait ok wait {PM_DOWN("WB Compensation")} ' + HOLDER_SCENE(24813) +
                ' down wait ' + HOLDER_SCENE(24771) + ' up wait ' + HOLDER_SCENE(24813) +
                ' down up down wait ' + HOLDER_SCENE(24771) + ' up down up wait ' + HOLDER_SCENE(24813) + ' poweroff')
SCENE_IN_UPDATE = ('gr_upd', 'gr_end', 'sc_set', 'pe_back', 'pe_ret')
# The Tone page (menu-order): on COLOR 1..4 the Highlight & Shadow row opens on our Tone curve, five points as the RGB
# pages' dials: the front dial picks the point (sub -1 = the next one), the rear dial moves it (main +1 = up). Points:
# Blacks (P + 79), Sh (978), Mid (977), Hi (976), Whites (P + 80); a point leaves the other four alone. INFO steps
# Tone -> Red -> Green -> Blue -> Tone. The row above it is Contrast (its bar's scene in the holder, not the grid's).
HS_ROW = f's1 wait wait ok wait ok wait {PM_DOWN("Highlight & Shadow")} '
TONE_ON = 'expect:mem:{cv_on}=03000000 expect:mem:{b5_pg}=03'
NEXT_PT = 'sub-1 wait '
FIVE_POINT_PAGE = (HS_ROW + TONE_ON + ' main+1 wait expect:p:79=01 expect:val:978=0 '
                   + NEXT_PT + 'main+1 wait expect:val:978=1 expect:val:977=0 '
                   + NEXT_PT + 'main+1 wait main+1 wait expect:val:977=2 expect:val:976=0 '
                   + NEXT_PT + 'main-1 wait expect:val:976=-1 '
                   + NEXT_PT + 'main+1 wait expect:p:80=01 expect:p:79=01 expect:val:978=1 expect:val:977=2 '
                   + NEXT_PT + 'main+1 wait expect:p:80=02 '
                   f'{HS_TO_RGB} main+1 wait expect:p:79=01 expect:p:80=02 expect:val:978=1 expect:val:977=2 expect:val:976=-1 '
                   f'{PM_MOVE("Highlight & Shadow", "Contrast")} ' + HOLDER_SCENE(24771) + ' poweroff')
# Leaving the row from an RGB page: back on the row it opens on the Tone page again.
FIVE_POINT_LEAVES = (HS_ROW + f'{HS_TO_RGB} down wait up wait {TONE_ON} main+1 wait expect:p:79=01 '
                     'expect:val:978=0 poweroff')
# The Tone page's header is the RGB pages' (Level / Pt in the camera's places, x 544..847): nothing left or right of it.
FIVE_POINT_HEADER = (HS_ROW + 'expect:noink:494,84,540,140 expect:noink:848,84,896,140 expect:ink:546,112,610,138 '
                     f'{HS_TO_RGB} expect:noink:494,84,540,140 expect:noink:848,84,896,140 poweroff')
# Whites -7 lowers the curve's right end about 20 px under the graph's corner (10 x 7 / 1023 = 6.8 %, as the camera's
# tone step applies it). The box is the graph's right edge there, empty under a straight curve.
FIVE_POINT_WHITES_DRAWN = (HS_ROW + NEXT_PT * 4 + 'main-1 wait ' * 7 + 'expect:p:80=f9 expect:ink:836,162,842,178 poweroff')
# Test 6 (camera c5: "star only when its changed from the film"): FILM 4 of the release's LOOKS.BIN has Blacks,
# Whites and Sh as built (record +39, +40, +44). Its H&S row has no '*' until one of the five values leaves the
# film's: Blacks by a dial and back, then Whites.
HS_STAR_BOX = STAR_BOX('Highlight & Shadow')
FILM4_HS = 's1 wait wait ok wait ok wait' + ' right wait' * 7 + ' ' + PM_DOWN('Highlight & Shadow') + ' '
def FIVE_POINT_STAR(looks):
    assert looks[32 + 64 * 3 + 39] and looks[32 + 64 * 3 + 44], 'FILM 4 needs Blacks and Sh as built for this test'
    return (FILM4_HS + f'expect:noink:{HS_STAR_BOX} main+1 wait expect:ink:{HS_STAR_BOX} main-1 wait '
            f'expect:noink:{HS_STAR_BOX} ' + NEXT_PT * 4 + f'main-1 wait expect:ink:{HS_STAR_BOX} poweroff')
# What test 6 leaves alone: a COLOR with no film has the '*' as soon as a point is not 0, and loses it at 0.
FIVE_POINT_STAR_NO_FILM = (HS_ROW + f'expect:noink:{HS_STAR_BOX} main+1 wait expect:p:79=01 expect:ink:{HS_STAR_BOX} '
                           f'main-1 wait expect:p:79=00 expect:noink:{HS_STAR_BOX} poweroff')
# Test 7 ("reset should go back to the film's values"): on FILM 4 (COLOR 1 here, so Sh is setting 978) the page's
# "Reset [OK Hold]" guide is off as picked, on after a step, and OK held puts the film's values back: guide and '*'
# off. The same for Whites.
HS_RESET_BOX = '710,535,870,570'
_SB = lambda v: v - 256 if v > 127 else v
def FIVE_POINT_RESET(looks):
    sh = _SB(looks[32 + 64 * 3 + 44])
    assert sh and looks[32 + 64 * 3 + 40], 'FILM 4 needs Sh and Whites as built for this test'
    return (FILM4_HS + NEXT_PT + f'expect:val:978={sh} expect:noink:{HS_RESET_BOX} main+1 wait '
            f'expect:val:978={sh + 1} expect:ink:{HS_RESET_BOX} hold:ok wait wait expect:val:978={sh} '
            f'expect:noink:{HS_RESET_BOX} expect:noink:{HS_STAR_BOX} poweroff')
def FIVE_POINT_RESET_BW(looks):
    return (FILM4_HS + NEXT_PT * 4 + f'expect:noink:{HS_RESET_BOX} main-1 wait expect:ink:{HS_RESET_BOX} '
            f'expect:ink:{HS_STAR_BOX} hold:ok wait wait expect:noink:{HS_RESET_BOX} expect:noink:{HS_STAR_BOX} poweroff')
# What test 7 leaves alone: on a COLOR with no film OK held gives 0, and the guide follows "not 0".
FIVE_POINT_RESET_NO_FILM = (HS_ROW + NEXT_PT + f'expect:noink:{HS_RESET_BOX} main+1 wait expect:val:978=1 '
                            f'expect:ink:{HS_RESET_BOX} hold:ok wait wait expect:val:978=0 expect:noink:{HS_RESET_BOX} poweroff')
# Test 8 (camera c7: "the text on all the Info icons looks different"): the row's own guide is drawn to the camera's
# "Mid [INFO]" (rgbpics.py guide5): on "Tone [INFO]" the white key is 60 px wide as the camera's, x 454..513, so its
# right edge falls between x 513 and 514 (c7: 62 px, white on both).
FIVE_POINT_GUIDE_KEY = HS_ROW + 'expect:noink:314,545,316,560 expect:ink:316,545,317,560 poweroff'   # #159 camera-titles-6: the guide 197 px left
# Test 9 (the guide names the page that is on): "Tone" on the Tone page, LookLab's name for it, its edge at x TONE_X.
# Back on the Tone page after the RGB pages, "Tone" again.
TONE_X = 185   # #159 camera-titles-6: the guide 197 px left (was 382)
FIVE_POINT_GUIDE_NAMES = (HS_ROW + f'expect:noink:{TONE_X - 4},540,{TONE_X - 1},566 expect:ink:{TONE_X},540,{TONE_X + 3},566 '
                          f'{HS_TO_RGB} info wait info wait info wait expect:noink:{TONE_X - 4},540,{TONE_X - 1},566 '
                          f'expect:ink:{TONE_X},540,{TONE_X + 3},566 poweroff')
# INFO steps Tone -> Red -> Green -> Blue -> Tone. The H&S row's '*' counts the curves: up after a rear-dial click on
# Red, down after one back.
RGB_ON = lambda c: f'expect:mem:{{cv_on}}=01000000 expect:mem:{{cv_c}}={c:02x}'
TONE_CURVE_STEPS = (HS_ROW + f'{TONE_ON} {HS_TO_RGB} {RGB_ON(0)} info wait {RGB_ON(1)} info wait {RGB_ON(2)} info wait '
                    f'{TONE_ON} poweroff')
TONE_CURVE_STAR = (HS_ROW + f'expect:noink:{HS_STAR_BOX} {HS_TO_RGB} main+1 wait expect:ink:{HS_STAR_BOX} '
                   f'main-1 wait expect:noink:{HS_STAR_BOX} poweroff')
# #201: the settings kept in the curves record (cv_ram) count for the COLOR's own '*' and Reset guide, and its reset clears
# them. COLOR 1's slot is cv_ram + 0x10: the RGB curves (+0, the black and white filter at +1), the mix at +0x12, the flags
# (Channel Swap in bits 3..5) at +0x18, G (grain strength and size, Halation Radius) at +0x19.
PM_STAR_BOX, PM_RESET_BOX = '93,84,104,94', '710,400,870,430'
PM_CHANGED = f'expect:ink:{PM_STAR_BOX} expect:ink:{PM_RESET_BOX}'
PM_AS_MADE = f'expect:noink:{PM_STAR_BOX} expect:noink:{PM_RESET_BOX}'
PM_OPEN = 's1 wait wait ok wait ok wait'
CV_SLOT1 = lambda off, hexes: f'expect:mem:{{cv_ram}}+{0x10 + off:x}={hexes}'
def PROFILE_STAR(row, change, back):
    """COLOR 1's '*' and Reset guide with only `change` made on `row`, and both gone after `back`."""
    there, home = PM_DOWN(row), PM_MOVE(row, 'Picture Mode')
    return f'{PM_OPEN} {PM_AS_MADE} {there} {change} {home} {PM_CHANGED} {there} {back} {home} {PM_AS_MADE} poweroff'
COLOR4_STAR = (PM_OPEN + ' right wait' * 3 + f' {PM_AS_MADE} {PM_DOWN("Color Mix")} main+1 wait '
               f'{PM_MOVE("Color Mix", "Picture Mode")} {PM_CHANGED}' + ' left wait' * 3 + f' {PM_AS_MADE} poweroff')
COLOR1_LIST_STAR = '143,520,157,530'                # COLOR 1's '*' in the list while FILM 1 is picked
OWN_STAR_WITH_A_FILM_ON = (f'{PM_OPEN} {PM_DOWN("Color Mix")} main+1 wait {PM_MOVE("Color Mix", "Picture Mode")}'
                           + ' right wait' * 4 + f' expect:ink:{COLOR1_LIST_STAR} poweroff')
NO_OWN_STAR_WITH_A_FILM_ON = PM_OPEN + ' right wait' * 4 + f' expect:noink:{COLOR1_LIST_STAR} poweroff'
PROFILE_RESET = (f'{HS_ROW}{HS_TO_RGB} main+1 wait {PM_MOVE("Highlight & Shadow", "Color Mix")} main+1 wait '
                 f'down wait{" right wait" * 7} {PM_MOVE("Channel Swap", "Halation")} sub-1 wait down wait sub+1 wait '
                 f'{PM_MOVE("Film Grain", "Picture Mode")} {PM_CHANGED} hold:ok wait wait {PM_AS_MADE} '
                 f'{CV_SLOT1(0, "00" * 24)} {CV_SLOT1(0x19, "00")} {PM_DOWN("Channel Swap")} '
                 f'expect:noink:{STAR_BOX("Channel Swap")} poweroff')
# One reset for Tone, Red, Green and Blue: every point of every page set, then OK held on the page `infos` INFOs on.
TONE_ALL = 'main+1 wait ' + (NEXT_PT + 'main+1 wait ') * 4
TONE_IS = lambda b, sh, mid, hi, w: (f'expect:p:79={b & 255:02x} expect:val:978={sh} expect:val:977={mid} expect:val:976={hi} '
                                     f'expect:p:80={w & 255:02x}')
def CURVES_RESET(infos):
    return (HS_ROW + TONE_ALL + TONE_IS(1, 1, 1, 1, 1) + ' info wait main+1 wait' * 3 + ' info wait' * (infos + 1)
            + f' expect:ink:{HS_RESET_BOX} hold:ok wait wait {TONE_IS(0, 0, 0, 0, 0)} {CV_SLOT1(0, "00" * 18)} '
            f'expect:noink:{HS_RESET_BOX} expect:noink:{HS_STAR_BOX} poweroff')
CURVES_RESET_ONLY_TONE = (HS_ROW + (NEXT_PT + 'main+1 wait ') * 3 + TONE_IS(0, 1, 1, 1, 0) + ' info wait hold:ok wait wait '
                          f'{TONE_IS(0, 0, 0, 0, 0)} expect:noink:{HS_RESET_BOX} poweroff')
# A dial turned on Red with OK still held after the reset moves Red's point only, not Tone's.
CURVES_RESET_THEN_DIAL = (HS_ROW + 'info wait main+1 wait ok:down wait wait wait main+1 wait main+1 wait ok:up wait '
                          f'{TONE_IS(0, 0, 0, 0, 0)} {CV_SLOT1(0, "02" + "00" * 17)} poweroff')
# The guide is up on each of the four pages when only another one has a change.
CURVES_GUIDE_SHARED = (HS_ROW + f'main+1 wait info wait expect:ink:{HS_RESET_BOX} info wait expect:ink:{HS_RESET_BOX} '
                       f'info wait expect:ink:{HS_RESET_BOX} info wait main-1 wait expect:noink:{HS_RESET_BOX} '
                       f'info wait main+1 wait info wait info wait info wait expect:ink:{HS_RESET_BOX} poweroff')
CURVES_RESET_KEEPS = (f'{PM_OPEN} {PM_DOWN("Color Mix")} main+1 wait down wait{" right wait" * 7} '
                      f'{PM_MOVE("Channel Swap", "Highlight & Shadow")} expect:noink:{HS_STAR_BOX} expect:noink:{HS_RESET_BOX} '
                      f'main+1 wait expect:ink:{HS_STAR_BOX} hold:ok wait wait {TONE_IS(0, 0, 0, 0, 0)} '
                      f'expect:noink:{HS_STAR_BOX} {CV_SLOT1(1, "01")} {CV_SLOT1(0x12, "0001")} '
                      f'{PM_MOVE("Highlight & Shadow", "Channel Swap")} '
                      f'expect:ink:{STAR_BOX("Channel Swap")} poweroff')
# FILM 1 with CURVES_F1's built-in curves: no guide as built; a reset on Red after changes on Tone and Red gives the film's.
def CURVES_RESET_FILM(looks):
    rec = looks[32:96]
    built = TONE_IS(_SB(rec[39]), _SB(rec[44]), _SB(rec[45]), _SB(rec[46]), _SB(rec[40]))
    red = CV_SLOT1(0, '0000010300ff')
    return (f's1 wait wait {PICK_FILM_1} s1 wait wait ok wait ok wait {PM_DOWN("Highlight & Shadow")} {built} {red} '
            f'expect:noink:{HS_RESET_BOX} info wait expect:noink:{HS_RESET_BOX} info wait info wait info wait '
            f'{NEXT_PT * 2}main-1 wait info wait main-1 wait expect:ink:{HS_RESET_BOX} hold:ok wait wait {built} {red} '
            f'expect:noink:{HS_RESET_BOX} expect:noink:{HS_STAR_BOX} poweroff')
# A film reset (OK held on its name) puts back the film as built and leaves the COLOR's own settings alone: COLOR 1 has
# Clarity 1 of its own, FILM 1 gets Glow 2, its reset gives 0, and COLOR 1 still has Clarity 1 (slot +49, P + 81).
FILM_RESET_KEEPS_OWN = (f'{PM_OPEN} {PM_DOWN("Glow")} {{clarity}} expect:p:81=01 {PM_MOVE("Glow", "Picture Mode")}' + ' right wait' * 4
                        + f' expect:p:81=00 {PM_DOWN("Glow")} {{glow}} {{glow}} expect:p:81=fe {PM_MOVE("Glow", "Picture Mode")} '
                        f'hold:ok wait wait expect:p:81=00' + ' left wait' * 4 + ' expect:p:81=01 poweroff'
                        ).format(clarity='main+1 wait', glow='main-1 wait')
# The RGB pages' background (menu-order): one graph picture for the curve pages (rgbpics.rgb_graph) in the camera's grey
# graph's place, its two tints set per page (cv_tset): above the diagonal the colour's, below its complement's, as
# translucent as the camera's grey
# (luma over om-emu's dark menu, the graph's top-left corner and near the diagonal above it, then the same below: red 41
# / cyan 57, green 53 / magenta 45, blue 43 / yellow 65). The Tone page keeps the camera's grey (29) everywhere.
TC_HALVES = lambda a, b: (f'expect:pxy:554,160,{a - 3},{a + 3} expect:pxy:680,290,{a - 3},{a + 3} '
                          f'expect:pxy:834,440,{b - 3},{b + 3} expect:pxy:708,310,{b - 3},{b + 3}')
TONE_CURVE_TINT = (HS_ROW + f'{TC_HALVES(29, 29)} info wait {TC_HALVES(41, 57)} info wait {TC_HALVES(53, 45)} '
                   f'info wait {TC_HALVES(43, 65)} poweroff')
# Blacks +7 drawn as the camera's tone step applies it (menu-order): the black end lifted 8 x 7 / 1023 = 5.5 %
# (16 px), not 16 % (49 px, the drawing before).
FIVE_POINT_BLACKS_AS_APPLIED = (HS_ROW + 'main+1 wait ' * 7 + 'expect:p:79=07 '
                                'expect:ink:544,426,552,440 expect:noink:556,388,566,406 poweroff')

# The end points drawn whole over the graph's edge (menu-order): the Tone page's black point at the bottom-left corner
# (544, 449) shows below the graph from the first draw (y 452, x 539..549). Past the curve's end (Blacks -7: the curve
# is 0 up to about 6 %) it slides right along the bottom (x 559..569), the corner left empty. Whites +7 slides the
# white point left along the top (y 146, x 819..827). The same on an RGB page (Red's black point -7, x 557..567).
TONE_END_DOT_WHOLE = HS_ROW + 'expect:ink:536,452,548,452 poweroff'
TONE_BLACK_DOT_SLIDES = (HS_ROW + 'main-1 wait ' * 7 + 'expect:p:79=f9 expect:ink:552,452,566,452 '
                         'expect:noink:530,452,538,454 poweroff')
TONE_WHITE_DOT_SLIDES = (HS_ROW + NEXT_PT * 4 + 'main+1 wait ' * 7 + 'expect:p:80=07 expect:ink:812,146,826,146 '
                         'expect:noink:840,144,852,146 poweroff')
RGB_BLACK_DOT_SLIDES = (HS_ROW + f'{HS_TO_RGB} ' + 'main-1 wait ' * 7 + 'expect:ink:550,452,565,452 '
                        'expect:noink:530,452,538,454 poweroff')

# The curve pages' title (menu-order): "Curves" over the INFO guide, where the camera's own titles are (x 400..500,
# rows 460..493), on the Tone page and on the RGB pages; the guide's frame and key stay in place (FIVE_POINT_GUIDE_KEY).
CURVES_TITLE = HS_ROW + f'expect:ink:165,470,270,490 {HS_TO_RGB} expect:ink:165,470,270,490 poweroff'   # #159 camera-titles-5: at the left
# One grid on every curve page (menu-order): lines every 75 px (luma 102) on the Tone page as on the RGB pages (the
# camera's graph had only the middle ones), and on the RGB pages the points not selected grey (102) as on the Tone
# page, the selected one white.
# menu-order ("should say Tone, then Red, then Green, then Blue"): the RGB pages' guide names the colour (a
# white pixel of each word where the other two words have none)
GUIDE_RGB = 'expect:pxy:250,535,240,255 info wait expect:pxy:315,535,240,255 info wait expect:pxy:210,537,240,255'   # #159 camera-titles-6: the guide 197 px left
CURVES_GUIDE_COLOUR = HS_ROW + f'{HS_TO_RGB} {GUIDE_RGB} poweroff'
CURVES_GRID = (HS_ROW + f'expect:pxy:619,250,95,110 {HS_TO_RGB} expect:pxy:619,250,95,110 expect:pxy:694,300,95,110 '
               'expect:pxy:544,449,240,255 poweroff')


def no_scene_set_in_update(hits):
    """SCENE_IN_UPDATE hits: no sc_set between gr_upd or gr_end and the update's end."""
    inside, errors = False, []
    for n, _ in hits:
        if n in ('gr_upd', 'gr_end'):
            inside = True
        elif n in ('pe_back', 'pe_ret'):
            inside = False
        elif inside:
            errors.append('sc_set during the Picture Mode update')
    return errors


NOISE_FILTER_OFF_ROW = (f's1 wait wait {NR_ROW_STAR(False)} poke:{NF_BYTE:x}=fe wait {NR_ROW_STAR(False)} '
                        f'pokep:{NR_SLOT_COLOR2}=01 wait {NR_ROW_STAR(True)} poweroff')

# The wheel's dial label (#64) names the page: Saturation -> Hue -> Luminance -> Shadows -> Highlights -> Saturation.
# As on the camera, INFO on a single color turns ALL on, and the label stays Sat. The checks read a descriptor's
# stream size (+12), which differs per picture (worked out below from the drawing code).
U32 = lambda v: v.to_bytes(4, 'little').hex()
U16 = lambda v: v.to_bytes(2, 'little').hex()
VDESC = 0xa4cf688c                # the dial label ("Vivid"), 70 x 30
# The label and guide sizes come from the same drawing code as build.py: with and without Pillow's raqm text layout
# the pictures differ by a few bytes (the release builds use raqm, research/setup.sh), so they are worked out here.
import mkicons, mklabels  # noqa: E402
LABEL_SIZE = {t: len(mklabels.encode11(bytes(mklabels.render(mklabels.bitmap(t)).flatten()), 70, 30))
              for t in ('Sat', 'Hue', 'Lum', 'Tint')}
LABEL_SIZE['blank'] = len(mklabels.encode11(bytes(70 * 30), 70, 30))   # v0.41-a2: the Balance step's empty label
LABEL_IS = lambda name: f'expect:mem:{VDESC + 12:x}={U32(LABEL_SIZE[name])}'
OPEN_WHEEL = f"s1 ok ok {'down ' * _PM_AT['Color wheel']}wait"
# wheel-hsl-view h4: Hue -> Sat -> Lum -> Hue (feature/picture-mode: by INFO, was Delete). split-tone row: the tint wheels (Shadows, Highlights) are
# the next row's, stepped by INFO there; back on the wheel row the label is Hue again (fix/hsl-start-on-hue: the row opens
# on Hue, the first of H -> S -> L; before, on Saturation).
OPEN_SPLIT = f'{OPEN_WHEEL} down wait'
WHEEL_PAGE_LABELS = (f'{OPEN_WHEEL} {LABEL_IS("Hue")} info wait {LABEL_IS("Sat")} info wait {LABEL_IS("Lum")} '
                     f'info wait {LABEL_IS("Hue")} down wait {LABEL_IS("Tint")} info wait {LABEL_IS("blank")} '   # v0.41-a2: Balance, no "Tint"
                     f'info wait {LABEL_IS("Tint")} up wait {LABEL_IS("Hue")} poweroff')
# On Saturation, GDESC (a single color) reads "Saturation [INFO]" (wheel-hsl-view: the H / S / L bar in its place) and
# SDESC (all colors: never shown, the dial steps over it) stays the camera's.
GDESC, SDESC = 0xa49ecdf8, 0xa49edf88
# wheel-hsl-view: on the Color (one colour), Hue and Luminance pages GDESC holds the H / S / L bar of the colour under
# the cursor, byte for byte as card/mkhbar.py draws it (the page's field framed). Shadows gets its own guide back, and
# the half-press the camera's.
import mkguides, mkhbar  # noqa: E402
_HB = mkhbar.pieces()
HBAR_IS = lambda c, h, s, l, axis: (lambda b: f'expect:mem:{GDESC + 2:x}={U16(mkhbar.PW)}{U16(mkhbar.PH)} '
                                             f'expect:mem:{GDESC + 12:x}={U32(len(b))} expect:mem:{GDESC:x}+10*={b.hex()}')(
    mkhbar.stream(c, h, s, l, axis, _HB))
# split-tone bar w7 (2026-11-23): on the Split toning row the guide's descriptor holds card/mkstwheel.py's bar (the
# H / S / L bar's place and style: S Shadows strength, B Tone Balance, H Highlights strength), byte for byte, for COLOR
# k's Shadows colour / strength, Highlights colour / strength (strength 0..10), Tone Balance and the page mode (0
# Shadows, 1 Highlights, 2 Balance); its colours in hv_buf (HV_ST). The guide widgets' static
# rectangles: the band's and the bar's (GUIDE_PLACE).
import mkstwheel  # noqa: E402
_ST = mkstwheel.pieces()
RECT_IS = lambda a, xv, xr, y, w, h: f'expect:mem:{a:x}={U16(xv)}{U16(y)}{U16(w)}{U16(h)}{U16(xr)}{U16(y)}{U16(w)}{U16(h)}'
# menu-order: the frame's rectangle the camera's slider band's (viewfinder 800 x 90, rear 900 x 90 at y 510)
GUIDE_PLACE = (f'expect:mem:61451e40={U16(0)}{U16(510)}{U16(800)}{U16(90)}{U16(0)}{U16(510)}{U16(900)}{U16(90)} '
               f'{RECT_IS(0x61451e50, 5, 55, 509, mkhbar.PW, mkhbar.PH)}')   # v0.41-a3: + the hint's 50 rows; #159: 790 wide at x 5 / 55, 91 rows at y 509
STRIP_IS = lambda sc, ss, hc, hs, b, mode: (lambda s: f'expect:mem:{GDESC + 2:x}={U16(mkhbar.PW)}{U16(mkhbar.PH)} '
                                                       f'expect:mem:{GDESC + 12:x}={U32(len(s))} expect:mem:{GDESC:x}+10*={s.hex()}')(
    mkstwheel.stream(sc, ss, hc, hs, b, mode, _ST))
# menu-order: the Halation and Film Grain pages (card/mkrowpage.py) in the same picture, byte for byte: page p (0
# Halation, 1 Film Grain), Strength s, Radius / Size b (1..3)
import mkrowpage  # noqa: E402
_PG = mkrowpage.pieces()
# ... and its sliders' knob colour in palette 62's spare entry (mkrowpage.pal: lime on both pages)
PAGE_COLOURS = lambda p: f'expect:mem:{mkhbar.PAL_TABLE + 4 * mkhbar.SLOT0:x}=' + ''.join(U32(c) for c in mkrowpage.pal(p))
PAGE_V = lambda p, v0, v1: (lambda x: f'expect:mem:{GDESC + 2:x}={U16(mkhbar.PW)}{U16(mkhbar.PH)} '
                                       f'expect:mem:{GDESC + 12:x}={U32(len(x))} expect:mem:{GDESC:x}+10*={x.hex()}')(
    mkrowpage.stream(p, v0, v1, _PG))
PAGE_IS = lambda p, s, b: PAGE_V(p, s, b - 1)     # Halation / Film Grain: Strength s, Radius / Size b (1..3)
# hsl-swatches: the bars' colours (card/mkhbar.py hsl_colours, card/mkstwheel.py split_colours): the swatch in palette 62's
# entry HB_SLOT0 (hvbars.s hv_sw; on the screen: its middle, rear (177, 554), differs from the bar's ground at (157,
# 525), and the camera's swatch beside "Color", its middle (747, 127), is the same), and what hvbars.s paints in the sliders' windows (camera only: om-emu does not run CPU 1's renderer): hv_buf's
# kind (1 H / S / L, 2 Split toning, 3 its Balance step, 0 nothing), the buffer it goes with (the bar's stream, as in GDESC) and the
# published stops (card/mkhbar.py hv_body)
HV_IS = lambda kind, cols, stream: (f'expect:mem:{mkhbar.PAL_TABLE + 4 * mkhbar.SW:x}={U32(mkhbar.sw_argb(cols))} '
                                    f'expect:pxdiff:177,554,157,525 '
                                    f'expect:mem:{{hv_buf}}={U32(kind)} expect:mem:{{hv_buf}}+4*={stream[:16].hex()} '
                                    f'expect:mem:{{hv_buf}}+8*={"".join(U32(x) for x in mkhbar.hv_body(cols))}')
HV_HSL = lambda c, h, s, l, axis: HV_IS(1, mkhbar.hsl_colours(c, h, s, l), mkhbar.stream(c, h, s, l, axis, _HB))
HV_ST = lambda sc, ss, hc, hs, b, mode, cur=None: HV_IS(3 if mode == 2 else 2, mkstwheel.split_colours(sc, ss, hc, hs, b, mode, cur),
                                             mkstwheel.stream(sc, ss, hc, hs, b, mode, _ST))
HV_OFF = 'expect:mem:{hv_buf}=00000000'
SHADOWS_GUIDE = len(mkguides.encode11(bytes(mkguides.build('Shadows').flatten()), 175, 50))
WHEEL_HSL_BAR = (f'{OPEN_WHEEL} {HBAR_IS(0, 0, 0, 0, 2)} info wait {HBAR_IS(0, 0, 0, 0, 0)} main+1 wait main+1 wait main+1 wait {HBAR_IS(0, 0, 3, 0, 0)} '
                 f'info wait info wait {HBAR_IS(0, 0, 3, 0, 2)} main+1 wait main+1 wait {HBAR_IS(0, 2, 3, 0, 2)} '
                 f'sub-1 wait {HBAR_IS(1, 0, 0, 0, 2)} sub+1 wait info wait info wait main-1 wait {HBAR_IS(0, 2, 3, -1, 1)} '
                 f'down wait {STRIP_IS(0, 0, 0, 0, 0, 0)} '
                 f's1 wait expect:mem:{GDESC + 2:x}={U16(175)}{U16(50)} '
                 f'expect:mem:{GDESC + 12:x}={U32(4022)}{U32(0xa49ebe40)} poweroff')
# the H and L sliders follow the Saturation down to -5; the swatch keeps the colour it has at H, S, L 0 (card/mkhbar.py
# hsl_colours)
HSL_LOW_SAT = (f'{OPEN_WHEEL} info wait {"main-1 wait " * 5}{HV_HSL(0, 0, -5, 0, 0)} '
               f'expect:mem:{mkhbar.PAL_TABLE + 4 * mkhbar.SW:x}={U32(mkhbar.sw_argb(mkhbar.hsl_colours(0, 0, 0, 0)))} poweroff')
# hsl-swatches: the bar's colours (hv_buf, HV_HSL) follow the colour under the cursor and its H / S / L, each step
WHEEL_BAR_COLOURS = (f'{OPEN_WHEEL} {HV_HSL(0, 0, 0, 0, 2)} info wait {HV_HSL(0, 0, 0, 0, 0)} info wait info wait main+1 wait main+1 wait '
                     f'{HV_HSL(0, 2, 0, 0, 2)} sub-1 wait {HV_HSL(1, 0, 0, 0, 2)} poweroff')
# feature/picture-mode (owner: "the info button should cycle through the H/S/L"): INFO steps the HSL pages in the
# bar's order H -> S -> L (P+AXIS 2 Hue -> 0 Saturation -> 1 Luminance -> 2; h4's order, which was Delete's), one
# colour kept (cursor 2197 = 1). Delete on another Picture Mode row does nothing (the next INFO on the wheel is a
# plain INFO: it steps, all colours stay off).
AXIS_IS = lambda a: f'expect:p:684={a:02x}'
WHEEL_INFO_STEPS_HSL = (f'{OPEN_WHEEL} {AXIS_IS(2)} info wait {AXIS_IS(0)} info wait {AXIS_IS(1)} '
                        f'info wait {AXIS_IS(2)} info wait {AXIS_IS(0)} expect:val:2197=1 poweroff')
# fix/hsl-start-on-hue (owner, 2026-12-15: "it always defaults to the S when in reality it should default to H"): each
# arrival on the colour wheel row opens it on Hue (P+AXIS 2, dial label Hue, the bar's H field), the first of the bar's
# H -> S -> L. The rear dial there sets the Hue (the bar's h), not the Saturation (setting 928). Coming back from the
# row above, from the Split toning row below and after leaving Picture Mode, it opens on Hue again, the Hue kept.
WHEEL_OPENS_ON_HUE = (f'{OPEN_WHEEL} {AXIS_IS(2)} {LABEL_IS("Hue")} {HBAR_IS(0, 0, 0, 0, 2)} main+1 wait '
                      f'{HBAR_IS(0, 1, 0, 0, 2)} expect:val:928=0 info wait {AXIS_IS(0)} up wait down wait {AXIS_IS(2)} '
                      f'{LABEL_IS("Hue")} {HBAR_IS(0, 1, 0, 0, 2)} info wait info wait {AXIS_IS(1)} down wait up wait '
                      f'{AXIS_IS(2)} {LABEL_IS("Hue")} menu wait menu wait s1 wait wait {OPEN_WHEEL} {AXIS_IS(2)} '
                      f'{HBAR_IS(0, 1, 0, 0, 2)} poweroff')
WHEEL_DELETE_OFF_ROW = (f'{OPEN_WHEEL} down wait down wait delete wait up wait up wait {AXIS_IS(2)} info wait {AXIS_IS(0)} '
                        f'expect:val:2197=1 poweroff')
# split-tone row (2026-11-22): the Shadows / Highlights wheels are their own Picture Mode row, right under the colour
# wheel's. The row opens the wheel on Shadows (P+AXIS 5: dial label Tint, the Shadows guide), INFO steps Shadows <->
# Highlights (6), Delete does nothing there, and each arrival starts on Shadows again. The colour wheel row is back on
# Hue when you return to it (fix/hsl-start-on-hue; before, Saturation).
HIGHLIGHTS_GUIDE = len(mkguides.encode11(bytes(mkguides.build('Highlights').flatten()), 175, 50))
GUIDE_IS = lambda size: f'expect:mem:{GDESC + 2:x}={U16(175)}{U16(50)} expect:mem:{GDESC + 12:x}={U32(size)}'
SPLIT_ROW_OPENS = (f'{OPEN_SPLIT} {AXIS_IS(5)} {LABEL_IS("Tint")} {STRIP_IS(0, 0, 0, 0, 0, 0)} up wait {AXIS_IS(2)} {GUIDE_PLACE} '
                   f'{LABEL_IS("Hue")} info wait {AXIS_IS(0)} down wait {AXIS_IS(5)} info wait {AXIS_IS(6)} '
                   f'down wait up wait {AXIS_IS(5)} up wait {AXIS_IS(2)} poweroff')
SPLIT_ROW_INFO = (f'{OPEN_SPLIT} info wait {AXIS_IS(6)} {STRIP_IS(0, 0, 0, 0, 0, 2)} info wait {AXIS_IS(6)} '
                  f'{STRIP_IS(0, 0, 0, 0, 0, 1)} info wait {AXIS_IS(5)} {STRIP_IS(0, 0, 0, 0, 0, 0)} delete wait {AXIS_IS(5)} '
                  f'info wait {AXIS_IS(6)} {STRIP_IS(0, 0, 0, 0, 0, 2)} up wait down wait {AXIS_IS(5)} '
                  f'{STRIP_IS(0, 0, 0, 0, 0, 0)} poweroff')
# The rear dial on the row sets the page's tint: COLOR 1's slot +55..+58 (P + 87: Shadows colour, strength code,
# Highlights colour, strength code; three clicks = strength 3 = code -2, one click = code -1), where the wheel pages
# kept them since v0.26. The colour wheel's own values stay: Saturation of the first colour (setting 928) 0, the
# H / S / L bar 0 / 0 / 0.
TINTS_ARE = lambda hx: f'expect:p:87={hx}'
SPLIT_ROW_DIAL = (f'{OPEN_SPLIT} {TINTS_ARE("00000000")} main+1 wait main+1 wait main+1 wait {TINTS_ARE("00fe0000")} '
                  f'info wait info wait main+1 wait {TINTS_ARE("00fe00ff")} expect:val:928=0 up wait {AXIS_IS(2)} '
                  f'{HBAR_IS(0, 0, 0, 0, 2)} {TINTS_ARE("00fe00ff")} poweroff')
# The row's '*' (rear screen, right of its picture; the box is plain without it) follows the tints alone, and the colour
# wheel row's '*' the wheel's values alone (before: one row, one '*' for both).
SPLIT_STAR, WHEEL_STAR = STAR_BOX('Split toning'), STAR_BOX('Color wheel')
SPLIT_ROW_STAR = (f'{OPEN_SPLIT} expect:noink:{SPLIT_STAR} main+1 wait expect:ink:{SPLIT_STAR} up wait '
                  f'expect:noink:{WHEEL_STAR} expect:ink:{SPLIT_STAR} main+1 wait expect:ink:{WHEEL_STAR} poweroff')
# #175 (htreguier; owner, 2026-12-15: "Shorter bars"): the H / S / L and Split toning bars end left of the camera's
# "Reset [OK Hold]" (rear x 604..783, y 528..577): nothing beside it, changed or not.
# hsl-swatches (camera, 2026-12-15): the camera draws the hint before the band, which hid it; rowtitle.s rt_reset draws it
# again over the bars' picture. Shown on a changed page, gone once the value is back.
RESET_HINT = '602,526,785,579'
RESET_BESIDE = 'expect:noink:575,514,601,577 expect:noink:786,514,845,577'
RESET_ON = f'expect:ink:{RESET_HINT} {RESET_BESIDE}'
RESET_OFF = f'expect:noink:{RESET_HINT} {RESET_BESIDE}'
BARS_CLEAR_RESET = (f'{OPEN_WHEEL} {RESET_OFF} main+1 wait {RESET_BESIDE} expect:ink:150,514,560,577 sub+1 wait '
                    f'{RESET_BESIDE} sub-1 wait down wait main+1 wait {RESET_BESIDE} expect:ink:150,514,560,577 poweroff')
RESET_OVER_THE_BAND = (f'{OPEN_WHEEL} {RESET_OFF} main+1 wait {RESET_ON} main-1 wait {RESET_OFF} '
                       f'down wait {RESET_OFF} main+1 wait {RESET_ON} main-1 wait {RESET_OFF} poweroff')
# picture-mode p3 (owner, p2 on the camera: "lets just remove the delete key. spinning the wheel does it good
# enough"): Delete does nothing on the colour wheel, on any page. The front dial on Hue (the page it opens on) steps
# from colour 1 to 12 and back.
WHEEL_DELETE_NOTHING = (f'{OPEN_WHEEL} delete wait {AXIS_IS(2)} expect:val:2197=1 sub+1 wait expect:val:2197=12 '
                        f'delete wait {AXIS_IS(2)} expect:val:2197=12 sub-1 wait expect:val:2197=1 {HBAR_IS(0, 0, 0, 0, 2)} '
                        f'info wait {AXIS_IS(0)} delete wait {AXIS_IS(0)} info wait {AXIS_IS(1)} delete wait {AXIS_IS(1)} '
                        f'expect:val:2197=1 poweroff')
# w7: the bar follows the tints and Tone Balance: strength 3 on Shadows' first colour; the front dial to colour 2 and a
# click there makes it the tint (strength 1); INFO -> Balance: the dial sets Tone Balance (slot +33, P + 65), the
# tints stay; INFO -> Highlights: strength 2 on colour 2; Tone Balance +1 on the Balance step again; the H / S / L bar is back
# (its colours, its place) on the colour wheel row. Each bar's colours in hv_buf (HV_ST, HV_HSL).
SPLIT_STRIP = (f'{OPEN_SPLIT} {STRIP_IS(0, 0, 0, 0, 0, 0)} {HV_ST(0, 0, 0, 0, 0, 0)} main+1 wait main+1 wait main+1 wait '
               f'{STRIP_IS(0, 3, 0, 0, 0, 0)} {HV_ST(0, 3, 0, 0, 0, 0)} sub-1 wait sub-1 wait main+1 wait '
               f'{STRIP_IS(2, 1, 0, 0, 0, 0)} info wait {STRIP_IS(2, 1, 0, 0, 0, 2)} {HV_ST(2, 1, 0, 0, 0, 2)} main-1 wait '
               f'{STRIP_IS(2, 1, 0, 0, -1, 2)} expect:p:65=ff {TINTS_ARE("02ff0000")} info wait {STRIP_IS(2, 1, 0, 0, -1, 1)} '
               f'main+1 wait main+1 wait {STRIP_IS(2, 1, 2, 2, -1, 1)} {HV_ST(2, 1, 2, 2, -1, 1)} info wait info wait main+1 wait '
               f'info wait {STRIP_IS(2, 1, 2, 2, 0, 1)} up wait {HBAR_IS(2, 0, 0, 0, 2)} {HV_HSL(2, 0, 0, 0, 2)} {GUIDE_PLACE} down wait '
               f'{STRIP_IS(2, 1, 2, 2, 0, 0)} {HV_ST(2, 1, 2, 2, 0, 0)} poweroff')
# w8 (owner, w7 on the camera): on the Balance step the front dial does nothing (the cursor 2197 + k and the bar stay);
# when INFO goes to Shadows or Highlights the cursor goes back to that tint's colour (value = slice + 1), when it has one.
CUR_IS = lambda v: f'expect:val:2197={v}'
SPLIT_BALANCE_NO_DIAL = (f'{OPEN_SPLIT} sub-1 wait sub-1 wait main+1 wait {CUR_IS(3)} info wait {STRIP_IS(2, 1, 0, 0, 0, 2)} '
                         f'sub-1 wait sub+1 wait sub+1 wait {CUR_IS(3)} {STRIP_IS(2, 1, 0, 0, 0, 2)} poweroff')
SPLIT_CURSOR_BACK = (f'{OPEN_SPLIT} sub-1 wait sub-1 wait main+1 wait {CUR_IS(3)} info wait info wait {AXIS_IS(6)} {CUR_IS(3)} '
                     f'sub-1 wait sub-1 wait sub-1 wait main+1 wait {CUR_IS(6)} {TINTS_ARE("02ff05ff")} info wait {AXIS_IS(5)} '
                     f'{CUR_IS(3)} info wait {CUR_IS(3)} info wait {AXIS_IS(6)} {CUR_IS(6)} poweroff')
# The bars' middle is the band's, y 554.5: the swatch box's outline (black, over white) rows 536 and 573, the ground
# outside them (docs/DESIGN.md B3).
BAR_CENTRED = ('expect:pxsame:177,535,177,574 expect:pxsame:177,536,177,573 expect:pxsame:177,537,177,572 '
               'expect:pxdiff:177,535,177,536 expect:pxdiff:177,573,177,574 expect:pxdiff:177,536,177,537')
# The swatch beside "Color" (the camera's 6 pictures, TSW) shows the bar's swatch on the colour wheel and Split toning
# rows, on Split toning the colour the dials are on, and is the camera's again after Picture Mode closes.
TSW = [0xa4cf6ac4 + 284 * i for i in range(6)]
SWATCHES_SAME = 'expect:pxsame:747,127,177,554'
TSW_STOCK = ' '.join(f'expect:mem:{d + 12:x}={U32(260)}{U32(d - 260)}' for d in TSW)
SWATCH_MATCHES = (f'{OPEN_WHEEL} {SWATCHES_SAME} main+1 wait main+1 wait {SWATCHES_SAME} sub-1 wait {SWATCHES_SAME} '
                  f'sub-1 wait {SWATCHES_SAME} info wait main-1 wait main-1 wait {SWATCHES_SAME} down wait {SWATCHES_SAME} '
                  f'main+1 wait {SWATCHES_SAME} sub-1 wait sub-1 wait {CUR_IS(5)} {HV_ST(2, 1, 0, 0, 0, 0, 4)} {SWATCHES_SAME} '
                  f's1 wait wait {TSW_STOCK} poweroff')
# After INFO put the cursor back on Shadows' colour, the dials work from it: the rear dial changes that tint (it wrote
# Highlights' colour over it), the front dial steps from its slice.
SPLIT_DIALS_AFTER_INFO = (f'{OPEN_SPLIT} main+1 wait info wait info wait {AXIS_IS(6)} sub-1 wait sub-1 wait main+1 wait '
                          f'{TINTS_ARE("00ff02ff")} info wait {AXIS_IS(5)} {CUR_IS(1)} main+1 wait {TINTS_ARE("000102ff")} '
                          f'sub-1 wait {CUR_IS(2)} main+1 wait {TINTS_ARE("01ff02ff")} info wait info wait {AXIS_IS(6)} '
                          f'{CUR_IS(3)} main+1 wait {TINTS_ARE("01ff0201")} poweroff')
# w7 / p4: the camera's own wheel stays on the Split toning row's Shadows and Highlights (as on the colour wheel row),
# and on its Balance step too (hv_bg dims it, camera only): the display update
# (0x60b1ced8) gets d0 = 0 ("the wheel") on the row's three steps, 1 on the rows without a wheel.
SPLIT_KEEPS_WHEEL = f'{OPEN_WHEEL} down wait main+1 wait info wait main+1 wait info wait info wait up wait poweroff'
def split_row_keeps_wheel(hits):
    got = [(step, d0) for _, _, step, d0 in hits if step in ('down', 'main+1', 'info', 'up')]
    want = [('down', 1)] * (_PM_AT['Color wheel'] - 1) + [('down', 0), ('down', 0), ('main+1', 0), ('info', 0),
                                                           ('main+1', 0), ('info', 0), ('info', 0), ('up', 0)]
    return [] if got == want else [f'the display update\'s "no wheel" argument per step: {got}, not {want}']
# The row pages run on the Balance step's footing (rowpages.s) but ask for no camera wheel: down every row, the
# display update gets "the wheel" (d0 = 0) on the Color wheel and Split toning rows alone.
ROWS_NO_WHEEL = 's1 ok ok wait ' + 'down wait ' * (len(PM_ROWS) - 1) + 'poweroff'
def only_wheel_rows_ask(hits):
    got = [d0 for _, _, step, d0 in hits if step == 'down']
    return [] if got.count(0) == 2 else [f'the display update\'s "no wheel" argument per row: {got}, two 0s wanted']
# p4: Tone Balance set on the Balance step is kept (saved at the half-press, there after a power cycle) and shows
# on the bar's B field and in P + 65 as before.
BALANCE_KEPT = (f'{OPEN_SPLIT} info wait main+1 wait main+1 wait expect:p:65=02 {STRIP_IS(0, 0, 0, 0, 2, 2)} '
                f'menu wait wait s1 wait wait poweroff')
BALANCE_KEPT_AGAIN = f's1 wait wait expect:p:65=02 {OPEN_SPLIT} {STRIP_IS(0, 0, 0, 0, 2, 0)} info wait {STRIP_IS(0, 0, 0, 0, 2, 2)} poweroff'
# v0.41-a2 (Fanatic on Discord, owner: "lets make these happen"): on the Balance step the camera's right-hand "Color"
# (front dial mark, word, swatch) and "Tint" with its value go too; the bar's B field shows the value. (The wheel
# record's +11 / +2 at 0 in sp_case, a blank dial label from xb_vl.) Shadows, Highlights and the colour wheel row
# keep them, and the rear dial still sets Balance.
COLOR_WORDS, TINT_WORDS = '600,100,780,150', '660,452,780,492'
SPLIT_BALANCE_NO_LABELS = (f'{OPEN_SPLIT} {LABEL_IS("Tint")} expect:ink:{COLOR_WORDS} expect:ink:{TINT_WORDS} info wait '
                           f'{AXIS_IS(6)} {LABEL_IS("blank")} expect:noink:{COLOR_WORDS} expect:noink:{TINT_WORDS} main+1 wait '
                           f'{STRIP_IS(0, 0, 0, 0, 1, 2)} {LABEL_IS("blank")} expect:noink:{COLOR_WORDS} expect:noink:{TINT_WORDS} '
                           f'info wait {AXIS_IS(6)} {LABEL_IS("Tint")} expect:ink:{COLOR_WORDS} expect:ink:{TINT_WORDS} '
                           f'up wait {LABEL_IS("Hue")} expect:ink:{COLOR_WORDS} expect:ink:{TINT_WORDS} poweroff')
# v0.41-a2 / a3: over the H / S / L bar its INFO hint ("H/S/L [INFO]" as the camera's guides, mkhbar.hint_rows; HBAR_IS
# compares the whole picture), left-aligned with the row pages' titles, in the picture's 50 new rows (400 x 114 at y 464, GUIDE_PLACE). The rows left and
# right of the hint stay clear (a5: the Split toning bar's hint, wider, is checked by its own test).
HINT_BOX, HINT_LEFT, HINT_RIGHT = '176,468,330,512', '120,466,158,508', '380,466,555,508'   # beside it: over the band (y 510);
# #159 camera-titles-4: the word in the camera's title font, right-aligned to the key, reaches x 163 ("H/S/L")
WHEEL_INFO_HINT = (f'{OPEN_WHEEL} {GUIDE_PLACE} {HBAR_IS(0, 0, 0, 0, 2)} expect:ink:{HINT_BOX} expect:noink:{HINT_LEFT} '
                   f'expect:noink:{HINT_RIGHT} info wait expect:ink:{HINT_BOX} down wait up wait expect:ink:{HINT_BOX} poweroff')
# v0.41-a4 / a5 (owner, a3 on the camera: "a title like the added to H/S/L wheel to the Split Tone"; then "it should
# say split tone"): over the Split toning bar its own hint, "Split Tone [INFO]" (mkstwheel.HINT) in the same design and
# place, on all three steps; STRIP_IS compares the whole picture (hint and bar) with mkstwheel.stream. The rows left
# and right of it stay clear. Back on the colour wheel row, "H/S/L [INFO]" again.
SPLIT_HINT_LEFT, SPLIT_HINT_RIGHT = '120,466,140,508', '400,466,555,508'   # clear of the band (y 510); #159: "Split Tone" from x 143
SPLIT_INFO_HINT = (f'{OPEN_SPLIT} {GUIDE_PLACE} {STRIP_IS(0, 0, 0, 0, 0, 0)} expect:ink:{HINT_BOX} '
                   f'expect:noink:{SPLIT_HINT_LEFT} expect:noink:{SPLIT_HINT_RIGHT} '
                   f'info wait {STRIP_IS(0, 0, 0, 0, 0, 2)} expect:ink:{HINT_BOX} info wait {STRIP_IS(0, 0, 0, 0, 0, 1)} '
                   f'expect:ink:{HINT_BOX} up wait {HBAR_IS(0, 0, 0, 0, 2)} expect:ink:{HINT_BOX} poweroff')
# v0.41-a3 (owner on the camera: "we need to figure out how to get rid of that dial icon on balance"): the rear dial's
# mark (MDESC, 36 x 24) holds our blank picture on the Balance step and the camera's everywhere else: Shadows,
# Highlights, the colour wheel row, and after leaving Picture Mode from Balance with a half-press (ed_trig).
MDESC, MSTOCK_P, MSTOCK_S = 0xa43682d4, 0xa4368164, 366
MARK_BLANK = len(mklabels.encode11(bytes(36 * 24), 36, 24))
MARK_IS = lambda stock: (f'expect:mem:{MDESC + 12:x}={U32(MSTOCK_S)}{U32(MSTOCK_P)}' if stock else
                         f'expect:mem:{MDESC + 12:x}={U32(MARK_BLANK)}')
MARK_BOX = '620,455,658,490'
SPLIT_BALANCE_NO_MARK = (f'{OPEN_SPLIT} {MARK_IS(True)} expect:ink:{MARK_BOX} info wait {MARK_IS(False)} '
                         f'expect:noink:{MARK_BOX} main+1 wait {MARK_IS(False)} expect:noink:{MARK_BOX} info wait {MARK_IS(True)} '
                         f'expect:ink:{MARK_BOX} info wait info wait {MARK_IS(False)} up wait {MARK_IS(True)} expect:ink:{MARK_BOX} '
                         f'down wait info wait {MARK_IS(False)} s1 wait wait {MARK_IS(True)} poweroff')
# Picture Mode's rows from the top as hb_pu notes each one (hb_item) are PM_ROWS, in its order.
PM_ORDER = ('s1 wait wait ok wait ok wait ' + ' '.join(f'down wait expect:mem:{{hb_item}}={U16(i)}'
                                                       for i in list(PM_ROWS.values())[1:]) + ' poweroff')
def newest_looks():
    def key(d):
        n, _, pre = d.name.lstrip('v').partition('-')
        return [int(x) for x in n.split('.')], pre == '', pre
    rel = max((d for d in (REPO / 'releases').iterdir() if d.name.startswith('v') and (d / 'LOOKS.BIN').exists()), key=key)
    return rel / 'LOOKS.BIN'


# A film that has tints as built (FILM 4 of the release's LOOKS.BIN: its record +53..+56) shows them on the row with
# no '*'; a click on another colour changes the tint and the '*' comes.
SPLIT_ROW_FILM = lambda looks: (
    's1 wait wait ok wait ok wait' + ' right wait' * 7 + ' ' + PM_DOWN('Split toning') +
    f' {AXIS_IS(5)} {TINTS_ARE(looks[32 + 64 * 3 + 53:32 + 64 * 3 + 57].hex())} expect:noink:{SPLIT_STAR} '
    f'main+1 wait expect:ink:{SPLIT_STAR} poweroff')
SDESC_STOCK_SIZE = 4471
SDESC_IS = lambda width, size: f'expect:mem:{SDESC + 2:x}={U16(width)} expect:mem:{SDESC + 12:x}={U32(size)}'
WHEEL_SAT_GUIDES = (f'{OPEN_WHEEL} info wait {HBAR_IS(0, 0, 0, 0, 0)} {SDESC_IS(180, SDESC_STOCK_SIZE)} '
                    f'sub+1 wait expect:val:2197=12 sub-1 wait info wait {SDESC_IS(180, SDESC_STOCK_SIZE)} poweroff')
# On Hue, ed_get calls the label code (vl_s). Its caller gets a2 back as it was. v0.20..v0.30.3 handed back the call's
# return address in a2: the call wrote it over ed_get's saved a2.
WHEEL_READOUT_KEEPS_A2 = f'keep:{{ed_get}}:{{g_ret}}:a2 {OPEN_WHEEL} info wait info wait wait expect:kept poweroff'
# The same on Shadows: tn_get calls the label code on its readout.
TONE_READOUT_KEEPS_A2 = (f'keep:{{tn_get}}:{{t_ret}}:a2 {OPEN_SPLIT} wait '
                         f'{LABEL_IS("Tint")} expect:kept poweroff')
# The front dial puts all colors (cursor 255) between slices 1 and 12. On every page, Saturation included, it steps
# over: 1 -> 12 -> 1. There is no "Sat. All".
CURSOR = 2197                     # COLOR 1's wheel cursor: slice 1..12, 255 = all colors
WHEEL_DIAL_SKIPS_ALL = (f'{OPEN_WHEEL} {LABEL_IS("Hue")} sub+1 wait expect:val:{CURSOR}=12 sub-1 wait expect:val:{CURSOR}=1 '
                        f'info wait {LABEL_IS("Sat")} sub+1 wait expect:val:{CURSOR}=12 '
                        f'sub-1 wait expect:val:{CURSOR}=1 poweroff')
# Left on Luminance, the half-press puts the wheel back on Saturation and the camera's "Vivid" back for the other
# screens. The wheel opens again on Hue.
# A rear dial click on Hue and on Shadows: the screen refresh writes only COLOR 1's cursor, with its own value. The
# sector id's write before it re-checked 37 more settings (~375k of ~1.09M instructions a click). The screen follows
# each click, and a click back gives the same frame as before (om-emu does not draw the wheel itself). The first click
# on a page puts the '*' up, so the frames are compared from the second on.
WHEEL_STEP_WRITE = (f'main+1 wait fhash:a mids:{{manager}} main+1 wait expect:mids:{CURSOR} fhash:b '
                    f'expect:fdiff:a:b main-1 wait fhash:c expect:fsame:a:c')
WHEEL_STEP_WRITES_CURSOR = (f'{OPEN_WHEEL} {LABEL_IS("Hue")} {WHEEL_STEP_WRITE} '
                            f'down wait {LABEL_IS("Tint")} {WHEEL_STEP_WRITE} poweroff')
# The same on the Extras page (P + AXIS = 3). INFO does not reach it in this build (W_EXTRAS 0), so the test puts the
# page byte there from Hue.
EXTRAS_STEP_WRITES_CURSOR = (f'{OPEN_WHEEL} {LABEL_IS("Hue")} pokep:0x{{AXIS}}=03 wait '
                             f'{WHEEL_STEP_WRITE} poweroff')
# The Mix page and the RGB page: a dial click's refresh writes only the
# H&S panel's mode (2191) with its own value. The H&S id's write before it (976 / 978 + 3k) re-checked 37 more
# settings, ~355k of ~2.6M instructions a click. The picture follows each click, and a click back gives the frame
# before it. The first click on a page puts the '*' up, so the frames are compared from the second on.
OPEN_MIX = f's1 wait wait ok wait ok wait {PM_DOWN("Color Mix")}'
# The Color Mix page (menu-order): its ring over the live view, no graph (the camera's grey square and its middle
# lines gone: luma 10, om-emu's dark menu, at the square's corner and on its middle line), split in thirds by grey
# lines from the centre between the colours (luma 102 straight down from it, between green and blue).
MIX_THIRDS = f'{OPEN_MIX} expect:pxy:554,160,5,15 expect:pxy:590,300,23,33 expect:pxy:693,410,95,110 poweroff'
# menu-order ("3 concentric circles with 3 radial lines that line up with them"): rings at strength -7, 0, +7
# (radius 63, 98, 133 round the centre 694, 300: the wheel as tall as the curve graph), the blue third's tint between
# them, the splits ending at the outer ring
MIX_RINGS = (f'{OPEN_MIX} expect:pxy:561,300,95,110 expect:pxy:596,300,95,110 expect:pxy:631,300,95,110 '
             'expect:pxy:578,300,23,33 expect:pxy:613,300,23,33 expect:pxy:693,410,95,110 expect:pxy:693,440,5,15 poweroff')
# menu-order ("a transparent colored background behind each third-slice"): the wheel is a picture, each
# colour's third in the RGB graph's tint toward it, more see-through (luma: red 27, green 33, blue 28), clear outside
# the outer ring
MIX_WHEEL_TINT = (f'{OPEN_MIX} expect:pxy:694,185,22,32 expect:pxy:760,350,28,38 expect:pxy:590,300,23,33 '
                  'expect:pxy:554,160,5,15 poweroff')
# menu-order ("Add a title label to the color mix page, like ... Channel Swap"): "Color Mix" over its guide
MIX_TITLE = f'{OPEN_MIX} expect:ink:165,470,320,490 poweroff'   # #159 camera-titles-5: at the left
# The Mix page's guide names its colour too, under "Color Mix"; INFO steps the colour there as well.
MIX_GUIDE_COLOUR = f'{OPEN_MIX} {GUIDE_RGB} poweroff'
PANEL_MODE = 2191
PANEL_STEP_WRITE = lambda dial: (f'{dial}+1 wait fhash:a mids:{{manager}} {dial}+1 wait expect:mids:{PANEL_MODE} '
                                 f'fhash:b expect:fdiff:a:b {dial}-1 wait fhash:c expect:fsame:a:c')
# v0.41-a6 (owner, a5 on the camera: "All the info icons look different. the text and icon need to all be the same";
# option B): the Color Mix and RGB curves pages' "Color [INFO]" is drawn as the tone curve's "Sh/Hi [INFO]" (rgbpics.guide5):
# its white key is 60 px, x 459..518 on screen as Sh/Hi's (a5's mkguides key was 62 px, white to x 520).
COLOR_GUIDE_KEY = 'expect:noink:307,545,309,560 expect:ink:309,545,310,560'   # menu-order: "Red [INFO]", the key to x 309 (#159 camera-titles-6: 197 px left)
COLOR_GUIDE_STYLE = f'{OPEN_MIX} {COLOR_GUIDE_KEY} {PM_MOVE("Color Mix", "Highlight & Shadow")} {HS_TO_RGB} {COLOR_GUIDE_KEY} poweroff'
MIX_STEP_WRITES_MODE = (f'{OPEN_MIX} {PANEL_STEP_WRITE("main")} {PANEL_STEP_WRITE("sub")} {PM_MOVE("Color Mix", "Highlight & Shadow")} {HS_TO_RGB} '
                        f'{PANEL_STEP_WRITE("main")} poweroff')
VIVID_SIZE = 1660                 # the camera's own dial label picture
WHEEL_RESET_LABEL = (f'{OPEN_WHEEL} info wait info wait {LABEL_IS("Lum")} menu wait menu wait s1 wait wait '
                     f'expect:mem:{VDESC + 12:x}={U32(VIVID_SIZE)} {OPEN_WHEEL} {LABEL_IS("Hue")} poweroff')
# Picture Mode closes after 30 s idle (#75, stock 8 s), counted again from each key or dial turn. The super control
# panel and the white balance screen keep 8 s. A dial turn every 12 s keeps the wheel open for 48 s.
WAITS = lambda n: 'wait ' * n     # a wait, a dial or an expect token runs 1.2 s, a key 1.35 s
PICTURE_MODE, SHOOTING = 'expect:gui:ID_ST_DIRECT_PICTUREMODE_ART', 'expect:gui:ID_ST_CA_REQ_DISP'
PANEL, WHITE_BALANCE = 'expect:gui:ID_ST_MENU_DTL_SCP', 'expect:gui:ID_ST_DIRECT_WB'
OPEN_PICTURE_MODE, OPEN_WHITE_BALANCE = 's1 wait wait ok wait ok wait', 's1 wait wait ok wait right wait ok wait'
PICTURE_MODE_IDLE_30S = (f'{OPEN_PICTURE_MODE} {WAITS(12)}{PICTURE_MODE} down {WAITS(14)}{PICTURE_MODE} '
                         f'{WAITS(11)}{SHOOTING} poweroff')
PANEL_IDLE_8S = f's1 wait wait ok {PANEL} {WAITS(8)}{SHOOTING} poweroff'
WHEEL_DIAL_KEEPS_OPEN = lambda dial: f'{OPEN_WHEEL} ' + f'{dial}+1 {WAITS(9)}' * 4 + f'{PICTURE_MODE} poweroff'
PICTURE_MODE_KEEPS_OPEN = lambda token: f'{OPEN_PICTURE_MODE} {token} {WAITS(9)}{PICTURE_MODE} poweroff'
# These tests count the idle time in tokens, so they take the driver's fixed wait after every token (SETTLE=0).
FIXED_WAIT = (('SETTLE', '0'),)
WHITE_BALANCE_IDLE_8S = f'{OPEN_WHITE_BALANCE} {WHITE_BALANCE} down {WAITS(9)}{SHOOTING} poweroff'
# A touch re-arms the screen's idle time through shared code (0x612a8db3, our s_tch). In Picture Mode a tap on the
# COLOR 2 tab gives 30 s. A tap on the super control panel goes through the same code and keeps its 8 s.
COLOR2_TAB, PANEL_TAP = 'tap:393:550', 'tap:360:300'
TOUCH_ARM_KEPT = 'keep:{s_tch}:{TMR_ARM}:d1'   # the hook ran and left the time as it was
PICTURE_MODE_TOUCH_30S = (f'{OPEN_PICTURE_MODE} {COLOR2_TAB} {WAITS(16)}{PICTURE_MODE} {WAITS(9)}{SHOOTING} poweroff')
PANEL_TOUCH_8S = f's1 wait wait ok {PANEL} {TOUCH_ARM_KEPT} {PANEL_TAP} {WAITS(7)}expect:kept {SHOOTING} poweroff'
# Of the camera's 35 touch layouts only Picture Mode's re-arms id 500. A tap on the function screen (the panel, up,
# ok) reaches s_tch with its own timer, id 512 at 8000 ms, and the screen still closes after 8 s.
FUNCTION = 'expect:gui:ID_ST_MENU_FUNC_DIRECT'
FUNCTION_TOUCH_8S = (f's1 wait wait ok wait up wait ok {FUNCTION} hit:{{s_tch}}:d0=512,d1=8000 tap:150:100 '
                     f'{WAITS(4)}{FUNCTION} {WAITS(2)}expect:hit {SHOOTING} poweroff')

# A film switch writes only the camera settings it changes (pf_put): through the Picture Mode list from COLOR 1 to FILM 1,
# then FILM 2 and FILM 3, all three on COLOR 1. Each switch's writes of COLOR 1's 18 settings must equal the settings
# whose value changed. Before, all 18 were written each time. No '*' after, as before.
COLOR_1 = 0
FILM_WRITES = f'wcount:{{manager}}:{{pf_ids}}:{COLOR_1} right wait expect:wcount'
FILM_SWITCH_WRITES = ('wait wait s1 wait wait ok wait ok wait ' + 'right wait ' * 3 +
                      ' '.join([FILM_WRITES] * 3) + ' menu wait wait s1 wait wait poweroff')
FILM_3_LINE = r'^Picture mode: COLOR 1, FILM 3\b'
NO_STAR_LINE = r'^Films with changes \(a \* in the camera\): none$'

# fwver 1 (2026-11-18): our line on the camera's Firmware Version page (MENU > wrench tab 6 > Firmware Version > OK;
# firmware/src/fwver.s). fv_back is the page build's end (its ret), reached only through fv_add; there (20,sp) is the
# block the page shows: +0 the line count, +4 + 124 k line k's label record ({u16 4, .., u16 string id}), +520 + 10 k
# line k's value text. om-emu's body version is 0.0 and it has no lens: FV_LENS takes the build's Lens branch.
FV_WALK = 'menu wait left wait up wait up wait' + ' right wait' * 6 + ' down wait' * 5
FV_AT = 'atmem:{fv_back}:sp+14*'
FV_LENS = 'poke:6120b22b=ca'                     # beq 0x6120b230 -> bra: "Lens : 0.0" as line 1
ST_FWV = 0x7f64                                  # "Caduceus" (editor.s ST_FWV)


def FV_HEX(name):
    return name.encode('utf-16-le').hex() + '0000'


def FV_NAME(name):                               # the version text fv_add shows (fv_ver, 16 letters of room)
    return f'poke:{{fv_ver}}={FV_HEX(name)}'


def FV_LINE(k, name):                            # line k: our label, then the name, whole
    return (f'{FV_AT}+{4 + 124 * k:x}=0400 {FV_AT}+{8 + 124 * k:x}={ST_FWV & 255:02x}{ST_FWV >> 8:02x} '
            f'{FV_AT}+{0x208 + 10 * k:x}={FV_HEX(name)}')


def fv_not_run(hits):
    return [f'fv_add ran {len(hits)} times with no menu opened'] if hits else []


@dataclass
class Boot:
    tokens: str
    expect: list = field(default_factory=list)     # regexes, each must match a debug log line
    reject: list = field(default_factory=list)     # regexes no debug log line may match
    mode_dial: int = MODE_DIAL_P
    photo_switch: int = PHOTO_SWITCH_PHOTO    # None leaves PSET0 unset: the movie switch
    no_log: bool = False                           # no debug log may be on the card after this boot
    card: dict = field(default_factory=dict)   # OM3MOD file name -> a FIXTURES key put on the card before this boot,
                                               # or None to remove the file
    watch: tuple = ()                              # build symbols: each time the code reaches one is a hit
    regs: bool = False                             # each hit also carries its step's token and d0
    hits: object = None                            # fn([(symbol, path at a0)] in run order) -> errors
    tids: bool = False                             # hits get (symbol, path at a0, task id, the HLS_EVENT task's id)
    env: tuple = ()                                # (name, value) pairs added to the driver's environment
    saved: tuple = ()                              # (offset, hex bytes) the camera's saved store M must hold after
                                                   # this boot (om-emu's S-NVRAM file, written at power-off)

LEVER_POS2 = (('LEVER0', '2'),)   # the driver starts the Fn lever at position 2


def LeverBoot(*args, env=(), **kw):
    """A Boot with the Fn lever at position 2 at the start (#31's tests)."""
    return Boot(*args, env=LEVER_POS2 + tuple(env), **kw)


EDITS_MAGIC, EDITS_LEN = 0x54334d4f, 16 + 24 * 68    # TWMAGIC, TW_LEN in firmware/src/editor.s


def edits_file():
    """A valid EDITS.BIN with no record valid: magic, length, CRC-32 of the rest."""
    rest = bytes(EDITS_LEN - 12)
    return struct.pack('<III', EDITS_MAGIC, EDITS_LEN, zlib.crc32(rest)) + rest


def other_set(looks, names, order, prefix=''):
    """#86: a LOOKS.BIN the camera never had, from the newest release's: film j gets record order[j] and its name
    (prefix + that name, 15 letters at most); the CRC (+8, over 12..) fixed. Every record stays a valid film."""
    b = bytearray(looks)
    for j, src in enumerate(order):
        b[32 + 64 * j:96 + 64 * j] = looks[32 + 64 * src:96 + 64 * src]
        name = (prefix + names[src]).encode('latin1')[:15]
        b[1312 + 16 * j:1328 + 16 * j] = name + bytes(16 - len(name))
    struct.pack_into('<I', b, 8, zlib.crc32(bytes(b[12:])))
    return bytes(b)


WB_MODE_CODE = {'auto': 0, 'sunny': 1, 'shade': 2, 'cwb': 12}   # a mode's index in the camera's table 0x615d1944


def film_wb_set(looks, films):
    """#88: a LOOKS.BIN from the newest release's with film j's WB from films {j: (mode, Kelvin or None, A-B, G-M)}:
    record +36 shift on, +37 / +38 the shift, +59..+62 the film WB (balanced base-11 pairs, docs/FORMATS.md); the
    CRC (+8, over 12..) fixed."""
    def pair(v):
        hi = 0
        while v > 5:
            v, hi = v - 11, hi + 1
        while v < -5:
            v, hi = v + 11, hi - 1
        return bytes([v & 255, hi & 255])
    b = bytearray(looks)
    for j, (mode, kelvin, ab, gm) in films.items():
        o = 32 + 64 * j
        b[o + 36:o + 39] = bytes([1 if ab or gm else 0, ab & 255, gm & 255])
        b[o + 59:o + 63] = pair((kelvin - 2000) // 100 - 60 if mode == 'cwb' else 0) + pair(WB_MODE_CODE[mode])
    struct.pack_into('<I', b, 8, zlib.crc32(bytes(b[12:])))
    return bytes(b)


# #88: FILM 1 Custom WB 3200 K, A-B +3 (A3), G-M -2 (M2); FILM 2 Shade, G-M +4; FILM 3 Auto, A-B -5; FILM 4 Sunny, no
# shift. WB_NEW changes FILM 1 only (5000 K, A-B -3, G-M +1).
FILMS_WB = {0: ('cwb', 3200, 3, -2), 1: ('shade', None, 0, 4), 2: ('auto', None, -5, 0), 3: ('sunny', None, 0, 0)}
FILMS_WB_NEW = {**FILMS_WB, 0: ('cwb', 5000, -3, 1)}


CK_G_4CW = 0x80 | 3 << 5 | 2 << 3 | 4    # card grain: a film's G, Film Grain 4, Coarse, Halation Radius Wide


def crc_fix(rest):
    """A CURVES.BIN's bytes 12.. -> bytes 8.. with their CRC-32 (bytes 8..11) made again."""
    return struct.pack('<I', zlib.crc32(rest)) + rest


# v0.30 test 9: CURVES.BIN (each film's built-in curves and mix, docs/FORMATS.md), made from the newest release's
# LOOKS.BIN. Film 1 (COLOR 1, look 2: PICK_FILM_2) gets values; B changes them; BAD has a wrong CRC.
FIXTURES = {
    'DEBUG_ON': lambda looks, names: DEBUG_TXT.read_bytes(),         # the debug log switched on again
    'CURVES_A': lambda looks, names: mkcurves.build(looks, {names[1]: {'r': [1, 0, 0, 0, -1], 'mix': [1, 2, 0, 0, 0, 0]}}),
    'CURVES_B': lambda looks, names: mkcurves.build(looks, {names[1]: {'g': [0, 2, 0, 0, 0], 'mix': [0, 0, 0, 0, -1, 3]}}),
    # film '*': FILM 1 with built-in curves, a mix and grain (made-up values)
    'CURVES_F1': lambda looks, names: mkcurves.build(looks, {names[0]: {'r': [0, 1, 3, 0, -1], 'g': [-1, 0, 2, 0, -2],
                                                                   'b': [-2, 1, 3, 0, -2], 'mix': [-1, -2, 3, 0, -2, 0],
                                                                   'grain': 0x89}}),
    'CURVES_BAD': lambda looks, names: (lambda b: b[:40] + bytes([b[40] ^ 1]) + b[41:])(FIXTURES['CURVES_A'](looks, names)),
    # #125: a valid file made for other films (each LOOKS record's last byte changed before its check): matches none
    'CURVES_NONE': lambda looks, names: mkcurves.build(
        bytes(b ^ 1 if 32 <= i < 1312 and (i - 32) % 64 == 63 else b for i, b in enumerate(looks)),
        {names[1]: {'g': [0, -3, 0, 0, 0], 'mix': [0, 0, -2, 0, 0, 0]}}),
    # #125: a pair's CURVES.BIN for the set LOOKS_WB (films 1-4 new records): matches all 20 only after the new films
    'CURVES_WB': lambda looks, names: mkcurves.build(FIXTURES['LOOKS_WB'](looks, names),
                                                     {names[1]: {'b': [0, 0, 2, 0, 0], 'mix': [0, 0, 0, 1, 0, 0]}}),
    # card grain (CURVES.BIN v2), for LOOKS_GRAIN (FILM 2 with Grain High): FILM 2 as CURVES_A with its G: Film Grain 4,
    # Grain Size Coarse, Halation Radius Wide (0x80 | 3 << 5 | 2 << 3 | 4); A the same without G (v1); BAD a G without
    # bit 7; V1 the same G in a version-1 file (outside the CRC: only the version word changed)
    'LOOKS_GRAIN': lambda looks, names: (lambda b: b[:8] + crc_fix(b[12:32 + 64 + 51] + b'\x03' + b[32 + 64 + 52:]))(looks),
    'CURVES_GRAIN': lambda looks, names: mkcurves.build(FIXTURES['LOOKS_GRAIN'](looks, names), {
        names[1]: {'r': [1, 0, 0, 0, -1], 'mix': [1, 2, 0, 0, 0, 0], 'grain': CK_G_4CW}}),
    'CURVES_GRAIN_A': lambda looks, names: mkcurves.build(FIXTURES['LOOKS_GRAIN'](looks, names), {
        names[1]: {'r': [1, 0, 0, 0, -1], 'mix': [1, 2, 0, 0, 0, 0]}}),
    'CURVES_GRAIN_BAD': lambda looks, names: (lambda b: b[:8] + crc_fix(b[12:70] + bytes([0x04]) + b[71:]))(
        FIXTURES['CURVES_GRAIN'](looks, names)),
    'CURVES_GRAIN_V1': lambda looks, names: (lambda b: b[:4] + b'\x01' + b[5:])(FIXTURES['CURVES_GRAIN'](looks, names)),
    # Channel Swap: CURVES_GRAIN with FILM 2's Channel Swap (entry byte 19) R-G; BAD one out of range (6)
    'CURVES_SWAP': lambda looks, names: (lambda b: b[:8] + crc_fix(b[12:71] + bytes([1]) + b[72:]))(FIXTURES['CURVES_GRAIN'](looks, names)),
    'CURVES_SWAP_BAD': lambda looks, names: (lambda b: b[:8] + crc_fix(b[12:71] + bytes([11]) + b[72:]))(FIXTURES['CURVES_GRAIN'](looks, names)),   # black and white: 6..10 valid now
    'CURVES_SWAP_BW': lambda looks, names: (lambda b: b[:8] + crc_fix(b[12:71] + bytes([9]) + b[72:]))(FIXTURES['CURVES_GRAIN'](looks, names)),
    'BUNDLES_HUE': lambda looks, names: fwbuild.make_file({0: {'hue': [3] + [0] * 11, 'light': [0] * 12}}),
    'EDITS_EMPTY': lambda looks, names: edits_file(),
    # #86: set B, every film another (the 20 records in reverse order, names "B ..."); set ONE, only films 19 and 20
    # changed (their records swapped, names kept)
    'LOOKS_B': lambda looks, names: other_set(looks, names, range(19, -1, -1), 'B '),
    # FILMS.BIN, the films' card files as parts (card/mkfilms.py)
    'FILMS_B': lambda looks, names: mkfilms.build({'LOOKS.BIN': FIXTURES['LOOKS_B'](looks, names)}),
    'FILMS_SAME': lambda looks, names: mkfilms.build({'LOOKS.BIN': looks}),
    'FILMS_CURVES_A': lambda looks, names: mkfilms.build({'LOOKS.BIN': looks, 'CURVES.BIN': FIXTURES['CURVES_A'](looks, names)}),
    'FILMS_NOT': lambda looks, names: b'OMFX' + mkfilms.build({'CURVES.BIN': FIXTURES['CURVES_A'](looks, names)})[4:],
    'LOOKS_ONE': lambda looks, names: other_set(looks, names, [*range(18), 19, 18]),
    'LOOKS_WB': lambda looks, names: film_wb_set(looks, FILMS_WB),
    'LOOKS_WB_NEW': lambda looks, names: film_wb_set(looks, FILMS_WB_NEW),
}
# #88: from COLOR 1 on the shooting screen, FILM 1 (the list runs COLOR 1-4, then the films); then the next film. Both
# leave the super control panel's cursor on its Picture Mode cell.
PICK_FILM_1 = 'ok wait ok wait right wait right wait right wait right wait ok wait wait'
PICK_NEXT_FILM, PICK_FILM_BEFORE = 'ok wait ok wait right wait ok wait wait', 'ok wait ok wait left wait ok wait wait'
# Film '*' (owner, camera, v0.41.1: FILM 1 showed "FILM 1*" in the Picture Mode list while FILM 2 was on, and no '*' once
# picked): a film whose colour mix was changed and changed back (the mix no longer follows the film's built-in, its
# values the same) is unchanged. fl_fch's check of its saved changes ran after cv_jset, whose ck_cmp moves a1, and
# compared bytes elsewhere with the film's record. FILM 1 on COLOR 1, a Mix click and back, then FILM 2: the list's
# FILM 1 cell has no '*' (the star sits right of "FILM", x 364..378 at the top of the cell). FILM 1 gets built-in
# curves, a mix and grain (CURVES_F1): with none the bytes compared happened to match.
FILM1_STAR_BOX = '364,520,378,530'
MIX_BACK_NO_STAR = [f's1 wait wait {PICK_FILM_1} s1 wait wait poweroff',
                    f'{OPEN_MIX} main+1 wait main-1 wait menu wait menu wait wait s1 wait wait poweroff',
                    f's1 wait wait {PICK_NEXT_FILM} s1 wait wait ok wait ok wait expect:noink:{FILM1_STAR_BOX} poweroff']
# The camera's own WB fine-tune, from the shooting screen: the panel's WB cell (right of Picture Mode), its WB± row
# (the third), OK, A-B one step towards A, OK (back to shooting). The panel's cursor stays on the WB cell: back with
# PANEL_TO_PICTURE_MODE (the panel, left, OK: the Picture Mode list).
WB_SCREEN_A_PLUS_1 = 'ok wait right wait ok wait down wait down wait ok wait right wait ok wait wait'
PANEL_TO_PICTURE_MODE = 'ok wait left wait ok wait'
# Picture Mode's WB Compensation row, OK: the camera's fine-tune screen for the look; A-B one step to A
WB_ROW_A_PLUS_1 = f'{PM_DOWN("WB Compensation")} ok wait right wait'
# Stills fine-tune ids (table 0x615d1944: A-B id, G-M = + 13): Custom WB, Shade, Auto, Sunny; movie Auto and Custom WB
CWB_AB, CWB_GM, SHADE_AB, SHADE_GM, AUTO_AB, SUNNY_AB, SUNNY_GM = 1592, 1605, 1587, 1600, 1580, 1584, 1597
MOVIE_AUTO_AB, MOVIE_CWB_AB = 1606, 1618
SLOT1_AB, SLOT1_GM = 58, 59                      # COLOR 1's slot +26 (A-B) / +27 (G-M) at P + 32 + 26, for expect:p:
WB_LINE = lambda wb: rf'^White balance: {wb} \['
# #99: the Creative Dial (cdial:N, om-emu's positions: 1 COLOR, 2 the camera's standard picture modes, family 898).
# On the standard modes, the camera's own Auto WB compensation one step to A (the panel's cursor on Picture Mode); then
# COLOR, whose Picture Mode page opens at the turn: FILM 3 (Auto, B5 in LOOKS_WB) six films on from COLOR 1.
TO_STANDARD, TO_COLOR = 'cdial:2 wait wait', 'cdial:1 wait wait'
HP = 's1 wait wait'
STANDARD_OWN_A1 = f's1 wait wait {TO_STANDARD} {HP} {WB_SCREEN_A_PLUS_1} expect:val:{AUTO_AB}=1'
PAGE_TO_FILM_3 = 'right wait ' * 6 + 'ok wait wait'
# #208: where a '*' is drawn: the WB menu's first seven modes (Auto, Sunny, Shade, Cloudy, Incandescent, Fluorescent,
# Underwater) and its WB row on the left, the super control panel's WB cell (WB Auto), the shooting screen's WB Auto.
WB_LIST_STARS = ('136,518,156,536', '246,518,266,526', '358,518,378,536', '470,518,490,530', '582,518,602,530',
                 '698,518,718,536', '816,518,836,530')
WB_ROW_STAR, WB_PANEL_STAR = '78,84,96,100', '398,326,414,340'
WB_LIVE_STAR = '884,424,897,431'
NO_INK = lambda *boxes: ' '.join(f'expect:noink:{b}' for b in boxes)
INK = lambda *boxes: ' '.join(f'expect:ink:{b}' for b in boxes)
WB_MENU_NO_STAR = NO_INK(WB_ROW_STAR, *WB_LIST_STARS)
WB_MENU_AUTO_STAR = f'{INK(WB_ROW_STAR, WB_LIST_STARS[0])} {NO_INK(*WB_LIST_STARS[1:])}'
# From the shooting screen: the panel, its WB cell, the WB menu (the panel's cursor on Picture Mode, or on WB already);
# in the menu, the WB+- row's one step to A / B / G, OK back to the shooting screen.
PANEL, TO_WB_MENU, WB_MENU_AGAIN = 'ok wait', 'right wait ok wait wait', 'ok wait wait'
STEP_A, STEP_B = (f'down wait down wait ok wait {d} wait ok wait wait' for d in ('right', 'left'))
SHADE_STEP_G = 'down wait ok wait up wait ok wait wait'    # Shade has no row between WB and WB+-
PICK_FILM_3 = f'{PICK_FILM_1} {PICK_NEXT_FILM} {PICK_NEXT_FILM}'
# Shooting menu 1 > Custom Mode > C1 > Assign > Set, from the shooting screen (as BOOT1_ASSIGN_C1), and the camera's
# own WB screen again with the panel's cursor still on the WB cell.
ASSIGN_C1 = 'menu wait' + ' right wait' * 7 + ' ok wait ok wait down wait ok wait ok wait menu wait menu wait menu wait wait'
WB_SCREEN_AGAIN_A_PLUS_1 = 'ok wait ok wait down wait down wait ok wait right wait ok wait wait'
# #173: a custom mode saved before Caduceus (Assign made before any films are in, so no films of ours: the camera's own
# Assign, as on stock firmware) keeps its own COLOR values: COLOR 1's saturation (made-up values) written into the
# camera's settings store before the Assign (ASSIGN_C1 before the first half-press; the store's words at 0x629535a4,
# the live copy's halves at 0x629599a2, om-emu). Then FILM 1 on COLOR 1 in P, and a power-on into C1 the camera's way: on the camera the first look comes
# while the mode's code still reads 0 (the dial decides), before the camera recalls C1's own settings (k4, #54). om-emu
# reports the code at once, so the pokes stand for that state (code 0, dial on C1, a first look due), then the real
# turn recalls C1's saturation over FILM 1. Without the fix the look at the real code saw the same group and set and
# put nothing back: COLOR 1 kept C1's red saturation +2 under FILM 1 (Portra 400: -1), so the film showed a '*'.
C1_OWN_SAT = struct.pack('<12i', 2, 1, 0, -1, -2, -3, 2, 1, 0, -1, -2, -3)
C1_STOCK_ASSIGN = (f'wait wait wait poke:629535a4={C1_OWN_SAT.hex()} '
                   f'poke:629599a2={struct.pack("<12h", *struct.unpack("<12i", C1_OWN_SAT)).hex()} {ASSIGN_C1} ')
POWER_ON_IN_C1_CAMERA_ORDER = (f'poke:{{rc_in}}+18*=00 poke:{UI_MODE_DIAL:x}={MODE_DIAL_C1:02x} poke:{{cm_init}}=00 '
                               f'poke:{{rc_pend}}=01 wait wait wait mode:{MODE_DIAL_C1} wait wait wait s1 wait wait')
# #174: the same kind of C1 saved with WB Sunny (setting 1578 = 6, its store word at 0x62953fcc, om-emu; P back on
# Auto), FILM 1 (WB Auto as built) on COLOR 1 in P, a turn to C1: the camera recalls C1's WB, and the film gets its
# own back (Auto). Before: the film ran with Sunny, and the next pick away saved Sunny into FILM 1 (a '*' on it).
WB_STORE = '62953fcc'
C1_STOCK_ASSIGN_SUNNY = f'wait wait wait poke:{WB_STORE}=06000000 {ASSIGN_C1} poke:{WB_STORE}=00000000 '
# From the shooting screen: the RGB row, the rear dial once on Red's first point, out.
OPEN_RGB = f'ok wait ok wait {PM_DOWN("Highlight & Shadow")} {HS_TO_RGB}'
# borders: Picture Mode's Border row; COLOR 1's slot +50 is P + 82
OPEN_BORDER = f'ok wait ok wait {PM_DOWN("Border")}'
# border preview (2026-11-17): with a Border on the look, the shooting screen's grid shows the border's inner edge as
# a frame line. Rear screen 900 x 600, 4:3: the picture x 50..850, y 0..599; Border 3 is 26 px in (bd_run's width), so
# the left line is on x 75..76 and the top one on y 25..26. Each line is checked against a point beside it on om-emu's
# blank live view. In video (16:9, y 47..553) the left line would be on x 21..22.
BORDER_LINE_ON = 'expect:pxdiff:75,300,100,300 expect:pxdiff:200,25,200,40'
BORDER_LINE_OFF = 'expect:pxsame:75,300,100,300 expect:pxsame:200,25,200,40'
BORDER_LINE_OFF_VIDEO = 'expect:pxsame:22,250,40,250 expect:pxsame:75,300,100,300'
BORDER_TO_3 = f'{OPEN_BORDER}' + ' right wait' * 3 + ' expect:p:82=03 menu wait wait s1 wait wait'
# screen info (feature/screen-info s2): Custom menu > 4. Information > Camera Info Settings > Information 1, its fifth row
# (the first of ours, Shooting Mode) unticked, out to shooting. The rear screen's mode icon (900 x 600): (48, 575) is
# on its white camera body, (300, 450) live view; in video (62, 574) is on the movie mode icon. The record in M +
# 0x3C000 holds Information 1's hide mask at +12 (bit 0 = Shooting Mode).
SI_HIDE_MODE = ('menu wait left wait left wait down wait ok wait down wait right wait' + ' down wait' * 4 +
                ' ok wait menu wait menu wait menu wait')
SI_MASK1 = 'expect:mem:6295c70c=01000000'
SI_MODE_ON, SI_MODE_OFF = 'expect:pxdiff:48,575,300,450', 'expect:pxsame:48,575,300,450'
SI_MODE_ON_VIDEO = 'expect:pxdiff:62,574,300,450'
# s3: Exposure Comp. split in two rows. Information 1's ninth row (Exposure Level Meter, bit 15) unticked: the meter's
# centre tick (522, 575) goes, the +/- value's "0" (623, 566) stays.
SI_HIDE_METER = ('menu wait left wait left wait down wait ok wait down wait right wait' + ' down wait' * 8 +
                 ' ok wait menu wait menu wait menu wait')
SI_METER_ON, SI_METER_OFF = 'expect:pxdiff:522,575,300,450', 'expect:pxsame:522,575,300,450'
SI_EV_ON = 'expect:pxdiff:623,566,300,450'
# rt1 (owner, 2026-11-25): Remaining Files split in two rows. Information 1's 20th row (Remaining Files, bit 12) now
# hides only the shots left, "803" ((247, 7) on its 8); the 21st (Remaining Movie Time, bit 17) only the movie time
# left beside it, "[10:45]" ((350, 18) on its bracket).
SI_INFO1 = 'menu wait left wait left wait down wait ok wait down wait right wait'
SI_OUT = ' ok wait menu wait menu wait menu wait'
SI_HIDE_FILES = SI_INFO1 + ' down wait' * 19 + SI_OUT
SI_HIDE_MOVIE_TIME = SI_INFO1 + ' down wait' * 20 + SI_OUT
SI_SHOTS_ON, SI_SHOTS_OFF = 'expect:pxdiff:247,7,300,450', 'expect:pxsame:247,7,300,450'
SI_TIME_ON, SI_TIME_OFF = 'expect:pxdiff:350,18,300,450', 'expect:pxsame:350,18,300,450'
BORDER_TO_0 = f'{OPEN_BORDER}' + ' left wait' * 3 + ' expect:p:82=00 menu wait wait s1 wait wait'
BORDER_TO_M3 = f'{OPEN_BORDER}' + ' left wait' * 3 + ' expect:p:82=fd menu wait wait s1 wait wait'   # black -3
BORDER_FROM_M3 = f'{OPEN_BORDER}' + ' right wait' * 3 + ' expect:p:82=00 menu wait wait s1 wait wait'
# #127 band on om-emu's flat Y 11 live view (rear screen, 4:3: the picture x 50..850, the band inside it).
BAND_WHITE = 'expect:pxy:60,300,200,255'
BAND_BLACK = 'expect:pxy:60,300,0,5'
BAND_OUTLINE = 'expect:pxy:51,300,90,115 expect:pxy:60,300,0,5'
# #207: the band's left, top and right strips at Border 3, dark on a screen without the band
BAND_AREA_DARK = 'expect:pxy:60,300,0,60 expect:pxy:300,12,0,60 expect:pxy:835,300,0,60'
MONITOR_IN_PLACE = 'sw:fw_2403=1 wait wait expect:gui:ID_ST_CA_REQ_DISP'   # the rear super control panel
MONITOR_SELFIE = 'sw:fw_2403=0 wait wait'                                  # om-emu's start: live view
TAP_WIFI = 'tap:108:20 wait wait expect:gui:ID_ST_INTERNAL_WIFI_FROM_REC'
# The Device Connection page of a camera already set up for a phone. om-emu has no Wi-Fi chip to ask for it, so stock code
# is patched: the icon opens GUI page 159, and its panel 447 opens at live view's own state 0x0108, as on the camera.
DEVICE_CONNECTION_PAGE = ('poke:6128074b=ca05 poke:6128079f=ca25 poke:612807dd=2c9f00 '   # the page picked: always 159
                          'poke:6120ff21=2c0108fc836458ce622cbf018501cbcb')                # state 0x0108, then panel 447
TAP_DEVICE_CONNECTION = f'{DEVICE_CONNECTION_PAGE} tap:108:20 wait wait wait expect:mem:6037e8cc=bf01 expect:mem:62ce5864=0108'
BAND_NO_INNER = 'expect:pxy:74,300,0,5 expect:pxy:300,24,0,5'  # just inside the shipped line (x 76, y 26)
BAND_OFF = 'expect:pxsame:60,300,300,300'
BAND_NO_THIN_LINE = 'expect:pxy:75,300,250,255 expect:pxy:76,300,0,15 expect:pxy:300,25,250,255 expect:pxy:300,26,0,15'
BAND_OFF_VIDEO = 'expect:pxsame:10,250,40,250'
EVF_OSD_PLANC = 0x9bb8862c   # the VSC's channel 1 (viewfinder) OSD1..3 PLANC: om-emu's E147 VSC + 0x8000 + 0x62c
BAND_GLYPHS = 'px:522,579,145,576 expect:pxy:522,579,200,230 expect:pxy:145,576,0,5'
# On the page the right band is in view: Border 3 covers x 824..849, 4 x 816..849 (y 300).
PAGE_BAND_3 = 'expect:pxy:835,300,200,255'
PAGE_BAND_4 = 'expect:pxy:820,300,200,255'
PAGE_BAND_TOP = 'expect:pxy:835,60,200,255'
PAGE_NOT_4 = 'expect:pxsame:820,300,300,300'
PAGE_BLACK_3 = 'expect:pxy:835,300,0,5 expect:pxy:849,300,90,115 expect:pxy:825,300,0,5'
PAGE_OFF = 'expect:pxsame:835,300,300,300'
# The slider's end pictures (y 554..583) are the Border icon: a black frame in a gray ring at '-' (x 58), a white
# frame at '+' (x 810), gray sky inside. Shading's own '-' box has a white center and its '+' box a gray one.
SWATCH_MINUS = 'expect:pxy:58,568,0,5 expect:pxy:56,568,100,130 expect:pxy:70,564,140,155'
SWATCH_PLUS = 'expect:pxy:810,568,240,255 expect:pxy:820,564,140,155'
# a stock slider (Sharpness): the bar's ground (Y 29) where the swatches go
NO_SWATCH = 'expect:pxy:58,568,20,40 expect:pxy:810,568,20,40'
# gentler Shading: the camera's own Shading row; setting 912 = COLOR 1's
OPEN_SHADING = f'ok wait ok wait {PM_DOWN("Shading")}'
SHADING_TO_M3 = f'{OPEN_SHADING}' + ' left wait' * 3 + ' expect:val:912=-3 menu wait wait s1 wait wait'
OPEN_CORRECTIONS = f'ok wait ok wait {PM_DOWN("Corrections")}'
# border-dial-direction (2026-11-18): a dial click on the Border row steps it the way it steps the camera's own
# Contrast row (COLOR 1's setting 908).
CONTRAST_COLOR_1 = 908
# #86: FILM 2 picked on COLOR 1, then its Contrast (the camera's own row) one step up, saved at the half-press. Set ONE
# leaves FILM 2 as it is, so the change and its '*' stay.
CONTRAST_ON_FILM_2 = (f's1 wait wait {PICK_FILM_2} s1 wait wait ok wait ok wait ' + PM_DOWN('Contrast') +
                      ' main+1 wait menu wait wait s1 wait wait poweroff')
FILM_2_CHANGED = r'^Films with changes \(a \* in the camera\): 2$'
DIAL_AS_CONTRAST = (f's1 wait wait ok wait ok wait ' + PM_DOWN('Contrast') +
                    f' main+1 wait expect:val:{CONTRAST_COLOR_1}=1 sub+1 wait sub+1 wait expect:val:{CONTRAST_COLOR_1}=-1' +
                    ' ' + PM_MOVE('Contrast', 'Border') + ' right wait right wait expect:p:82=02 main+1 wait expect:p:82=03'
                    ' sub+1 wait sub+1 wait expect:p:82=01 menu wait wait s1 wait wait poweroff')
# dial direction (2026-11-18): the same for Glow, Halation, Split Tone Balance and Film Grain. Contrast first, then
# the row (moves from Contrast): right twice, the rear dial once (+1), the front dial twice (-2). The
# values: COLOR 1's slot byte (P + 32 + slot) after each step. Glow / Clarity's is the value shown.
# Film Grain's byte is its level (strength 2, 3, 1 -> 1, 2, 1), so its strength is also checked in the debug log.
CONTRAST_CLICKS = (f's1 wait wait ok wait ok wait ' + PM_DOWN('Contrast') + f' main+1 wait expect:val:{CONTRAST_COLOR_1}=1'
                   f' sub+1 wait sub+1 wait expect:val:{CONTRAST_COLOR_1}=-1')
BAR_DIAL = lambda moves, off, two, three, one: (
    f'{CONTRAST_CLICKS} {moves} right wait right wait expect:p:{off}={two} main+1 wait expect:p:{off}={three}'
    f' sub+1 wait sub+1 wait expect:p:{off}={one} menu wait wait s1 wait wait poweroff')
# menu-order: Glow / Clarity is a page of one value (slot +49: - Glow, + Clarity). The rear dial steps it, and so does
# the front dial, as on the camera's own one-slider pages (docs/DESIGN.md A5): Contrast's sub+1 = -1, so +1 -> 0 -> -1
GLOW_DIAL = (f'{CONTRAST_CLICKS} {PM_MOVE("Contrast", "Glow")} main+1 wait main+1 wait expect:p:81=02 main-1 wait '
             'expect:p:81=01 sub+1 wait expect:p:81=00 sub+1 wait expect:p:81=ff menu wait wait s1 wait wait poweroff')
# menu-order: Halation and Film Grain are pages of two values: the rear dial steps Strength as Contrast's (+1 up), the
# front dial the Radius / Size as Contrast's (sub+1 down)
PAGE_DIAL = lambda row, off, two, one: (f'{CONTRAST_CLICKS} {PM_MOVE("Contrast", row)} main+1 wait main+1 wait expect:p:{off}={two}'
                                        f' main-1 wait expect:p:{off}={one} sub+1 wait menu wait wait s1 wait wait poweroff')
HALATION_DIAL = PAGE_DIAL('Halation', 62, '02', '01')
# menu-order: Corrections, Vignette Correction and Noise Filter on one page (Vignette on the rear dial: slot +52, 0 On /
# 1 Off; Noise Filter on the front, slot +51: 1 Std, 2 Low, 3 Off), drawn as card/mkrowpage.py page 2 (front value:
# Noise Filter + 2); the row's '*' counts both. The front dial steps as Contrast's (sub+1 down) and stops at Off and
# High (slot +51 = 4).
CORRECTIONS_PAGE = (f's1 wait wait {OPEN_CORRECTIONS} {PAGE_V(2, 1, 2)} expect:noink:{STAR_BOX('Corrections')} '
                    f'main-1 wait expect:p:84=01 {PAGE_V(2, 0, 2)} expect:ink:{STAR_BOX('Corrections')} '
                    f'main+1 wait expect:p:84=00 expect:noink:{STAR_BOX('Corrections')} sub+1 wait expect:p:83=02 '
                    f'{PAGE_V(2, 1, 1)} expect:ink:{STAR_BOX('Corrections')} sub+1 wait sub+1 wait expect:p:83=03 {PAGE_V(2, 1, 0)} '
                    f'sub-1 wait sub-1 wait {PAGE_V(2, 1, 2)} sub-1 wait expect:p:83=04 {PAGE_V(2, 1, 3)} '
                    f'sub-1 wait {PAGE_V(2, 1, 3)} poweroff')
# The page reads the COLOR on screen's own Noise Filter: COLOR 2 (Picture Mode's row one step right) set to Off
# (slot +51 = 3) shows Off while COLOR 1 keeps Std
CORRECTIONS_COLOR_2 = (f's1 wait wait pokep:{NR_SLOT_COLOR2}=03 wait ok wait ok wait right wait '
                       f'{PM_DOWN("Corrections")} {PAGE_V(2, 1, 0)} poweroff')
# menu-order: the wheel screen's frame draws the camera's slider band (900 x 90 at y 510, from its layout): its ground
# (Y 29) left of our page, also with Picture Mode opened straight onto a row page, and under the colour wheel's bar
BAND_AT = 'expect:pxy:50,590,25,35'
ROW_BAND = (f's1 wait wait {OPEN_CORRECTIONS} {BAND_AT} {PM_MOVE("Corrections", "Glow")} {BAND_AT} '
            f'{PM_MOVE("Glow", "Color wheel")} {BAND_AT} poweroff')
# row-page band (owner's camera, 2026-12-13): the camera does not draw its band (the frame's picture 10957) under the
# row pages, so each page paints the band's grey itself from the band's top row down. The frame's three state entries
# go back to stock (10172 / 10173 / 10172) first, as the camera shows it; then a blank point in the page's band rows
# (right of the sliders' +, x 830, y 580) must still have the band's luma.
NO_CAMERA_BAND = 'poke:61451d60=bc27 poke:61451d70=bd27 poke:61451d80=bc27'
OWN_BAND_AT = 'expect:pxy:300,512,25,35'   # #159 camera-titles-4: inside the page, over its rows (830,580 is under Vignette's On box now)
OWN_BAND = (f'{NO_CAMERA_BAND} s1 wait wait {OPEN_CORRECTIONS} {OWN_BAND_AT} {PM_MOVE("Corrections", "Glow")} {OWN_BAND_AT} '
            f'{PM_MOVE("Glow", "Halation")} {OWN_BAND_AT} {PM_MOVE("Halation", "Film Grain")} {OWN_BAND_AT} poweroff')
# #159 (owner, 2026-12-13: "they should go screen edge to screen edge like all the other color profile adjustments"):
# with the camera's own band off (as on the camera), the row pages' band grey left and right of the page out to the
# screen's edges and under it to the bottom (rowtitle.s rt_band), and the rows from x 60 as the camera's Contrast slider.
EDGE_BAND_AT = 'expect:pxy:10,560,25,35 expect:pxy:890,560,25,35 expect:pxy:450,596,25,35 expect:ink:58,530,70,560'
EDGE_BAND = (f'{NO_CAMERA_BAND} s1 wait wait {OPEN_CORRECTIONS} {EDGE_BAND_AT} {PM_MOVE("Corrections", "Glow")} {EDGE_BAND_AT} '
             f'{PM_MOVE("Glow", "Halation")} {EDGE_BAND_AT} poweroff')
# #159 camera-titles-3 (owner's photo: "the top of the titles get slightly cut off"; "the not shown live, can we make
# that match camera theme more?"): the title and the note in the camera's title box (letters from y 460, as Contrast's;
# rowtitle.s lifts the clip's top for them; camera-titles-2 had both from y 466 / 474).
CAM_PLACE_AT = 'expect:ink:380,460,520,463 expect:ink:655,470,835,486'
# camera-titles-5 (owner: "the not shown live on glow/clarity, halation, and grain is too big. we should shrink that a
# bit"; "if it has something to the left (curves map, color circle, etc.) the title should be ... like H/S/L"; "all of
# the glow/clarity looks bad ... (like contrast)"; "on corrections the word Vignette gets cut off at the bottom"): the
# note a small picture (its letters from y 467, the camera's title's from 460: none over y 464 at the note's place);
# Curves' and Color Mix's titles from x 165 (none in the middle, where camera-titles-4 had them); Glow / Clarity's value
# on the title line at Contrast's place (x 666..698) and its knob Contrast's size (lime 36 rows across, y 538..573 at 0);
# Vignette's letters clear of the screen's bottom rows (y 596..599).
SMALL_NOTE = (f's1 wait wait ok wait ok wait {PM_DOWN("Halation")} expect:noink:600,455,845,464 expect:ink:655,470,835,486 '
              f'{PM_MOVE("Halation", "Film Grain")} expect:noink:600,455,845,464 poweroff')
# camera-titles-9 (owner on camera-titles-8: the C "still gets cut off slightly"): left-aligned from a fixed start, at
# camera-titles-7's place over the key ("Curves" from x 198, none at 191..194 where camera-titles-8 put it)
CURVE_TITLE_LEFT = (f's1 wait wait ok wait ok wait {PM_DOWN("Highlight & Shadow")} expect:ink:200,465,300,490 expect:noink:186,465,194,490 '
                    f'expect:noink:120,465,155,490 expect:noink:350,465,540,490 {PM_MOVE("Highlight & Shadow", "Color Mix")} '
                    f'expect:ink:180,465,320,490 expect:noink:120,465,155,490 expect:noink:350,465,540,490 poweroff')
GLOW_CONTRAST = (f's1 wait wait ok wait ok wait {PM_DOWN("Glow")} expect:ink:676,465,700,490 expect:pxy:449,541,150,255 '
                 f'expect:pxy:449,570,150,255 poweroff')
VIGNETTE_CLEAR = f's1 wait wait {OPEN_CORRECTIONS} expect:noink:100,598,300,599 poweroff'   # (the 'g' with its outline)
# #159 camera-titles-10 (docs/DESIGN.md C10, C11; owner: "Yes, do both"): the knob in the camera's lime, 212, 255, 0
# (luma ~213; the old 211, 235, 0 was ~201), on Halation and on Glow / Clarity; Glow / Clarity's knob 36 px of lime as
# the camera's, on the camera's own pixels (x 432..467, y 538..573, centred 449.5, 555.5: lime at all four ends, black
# just left of it), and its dot over the centre (x 447..452).
KNOB_AS_CAMERA = (f's1 wait wait ok wait ok wait {PM_DOWN("Halation")} expect:pxy:416,534,208,218 {PM_MOVE("Halation", "Glow")} '
                  f'expect:pxy:432,555,208,218 expect:pxy:467,555,208,218 expect:pxy:449,538,208,218 expect:pxy:449,573,208,218 '
                  f'expect:pxy:431,555,0,40 expect:pxy:452,527,240,255 poweroff')
# A two-row page's dial signs are the camera's own pictures (docs/DESIGN.md B16): 42 px of ink from x 59, the rear dial's
# on the top row, the front dial's below (white at points our smaller drawn signs did not reach).
ROW_DIAL_SIGNS = (f's1 wait wait ok wait ok wait {PM_DOWN("Halation")} expect:pxy:64,525,240,255 '
                  f'expect:pxy:91,579,240,255 poweroff')
# The end steps on the line's ends, as the camera's (docs/DESIGN.md A5, B4): Halation's line x 416..786 (y 534, Strength;
# y 579, Radius). Strength 0 and 5, Radius Tight: the knob's lime on the line's end column, the band's grey just past
# the knob (where the line went on before: half a step of line past each end knob).
# A one-slider page's title as the camera's (docs/DESIGN.md A3, B2, B16): Glow / Clarity shows the camera's rear dial
# sign at the title line's right end (white at x 870, y 478, as Contrast's) and its value as the camera's pictures:
# at 0 "±" (its lower bar at x 668, y 485), at -1 "−" in the same cell (its bar at y 477, nothing at y 485).
GLOW_TITLE = (f's1 wait wait ok wait ok wait {PM_DOWN("Glow")} expect:pxy:870,478,240,255 expect:pxy:668,485,240,255 '
              'sub+1 wait expect:pxy:668,485,0,40 expect:pxy:668,477,240,255 expect:pxy:870,478,240,255 poweroff')
SLIDER_ENDS = (f's1 wait wait ok wait ok wait {PM_DOWN("Halation")} expect:pxy:416,534,208,218 expect:pxy:400,534,20,40 '
               + 'main+1 wait ' * 5 + 'expect:pxy:786,534,208,218 expect:pxy:802,534,20,40 '
               'sub+1 wait expect:pxy:416,579,208,218 expect:pxy:400,579,20,40 poweroff')
# #159 camera-titles-6 (owner on camera-titles-5: "the rows are way to close on halation and grain, and they straight up
# overlap in corrections"; "the tone info on curves and blue info etc on color mix also need to move to the left"; "wb
# comp should move to the left as well"): Corrections' two rows of text with clear rows between them (y 545..550); the
# curve and mix pages' INFO key and its frame from x 163 (none at 360..540, where they were); WB Compensation's title
# from x ~163 (none at 470..600, where its centred title ended).
KEYS_LEFT = (f's1 wait wait ok wait ok wait {PM_DOWN("Highlight & Shadow")} expect:ink:165,530,340,575 '
             f'expect:noink:350,530,540,575 {PM_MOVE("Highlight & Shadow", "Color Mix")} expect:ink:165,530,340,575 '
             f'expect:noink:350,530,540,575 poweroff')
# camera-titles-7 (owner: "why is channel swap to the left side now? it should still be centered"; "The film sim title
# ... is also now to the left"): WB Compensation's title rect is also Channel Swap's and the film list's, so it stays
# the camera's (centred: "Channel Swap" from x ~333, none at 160..300); the rows' text centred on their bars again (no
# letters over y 514 on Halation and Corrections; camera-titles-6 had them from 510); the curve and mix titles centred
# over their key (x 163..342: none at 120..165).
TITLE_BOX_KEPT = (f's1 wait wait ok wait ok wait {PM_DOWN("Channel Swap")} expect:ink:340,465,560,495 '
                  f'expect:noink:160,465,300,495 {PM_MOVE("Channel Swap", "WB Compensation")} expect:noink:160,465,280,495 poweroff')
ROWS_ON_BARS = (f's1 wait wait {OPEN_CORRECTIONS} expect:noink:100,511,300,513 {PM_MOVE("Corrections", "Halation")} '
                f'expect:noink:100,511,300,513 poweroff')
CAM_PLACE = (f's1 wait wait ok wait ok wait {PM_DOWN("Halation")} {CAM_PLACE_AT} {PM_MOVE("Halation", "Film Grain")} '
             f'{CAM_PLACE_AT} poweroff')
# #159: the H/S/L and Split Tone hints' words drawn by the camera, right-aligned to the INFO key (its place in the
# pictures left clear): ink in the word's place on the colour wheel and Split toning pages, the key where it was.
CAM_HINT_AT = 'expect:ink:175,470,255,500 expect:ink:265,475,315,500'
CAM_HINT_HSL = 'expect:ink:187,466,195,468 expect:noink:244,470,252,472'   # the camera's letters (taller), not the old bold ones
CAM_HINT = (f's1 wait wait ok wait ok wait {PM_DOWN("Color wheel")} {CAM_HINT_AT} {CAM_HINT_HSL} {PM_MOVE("Color wheel", "Split toning")} '
            f'{CAM_HINT_AT} poweroff')
# #159: the row pages' titles drawn by the camera in its own font (rowtitle.s: DrawText at the end of the picture
# object's draw), centred as the camera's slider titles: ink where the camera's title goes (centre x ~449), none where
# the picture's own title was (left-aligned from x 181); the colour wheel page (the same screen) gets no title.
CAM_TITLE_IN = 'expect:ink:400,468,500,500'
CAM_TITLE_OLD = 'expect:noink:120,468,330,500'
CAM_TITLE = (f's1 wait wait ok wait ok wait {PM_DOWN("Halation")} {CAM_TITLE_IN} {CAM_TITLE_OLD} '
             f'main+1 wait {CAM_TITLE_IN} {CAM_TITLE_OLD} {PM_MOVE("Halation", "Film Grain")} {CAM_TITLE_IN} {CAM_TITLE_OLD} '
             f'{PM_MOVE("Film Grain", "Color wheel")} expect:noink:330,462,500,500 poweroff')
# #159 camera-titles-4 (owner's photos of camera-titles-3: "*not live is not the same wording as grain and halation. those
# say not shown live"; "noise filter/vignette dont seem equal distance from the bottom edge"; Channel Swap's left cell "in the
# same format/size/text as the other things"): the pages' two rows fill the band (y 510..599:
# Vignette's On box down to y 597, camera-titles-3's to 583);
# Channel Swap's left cell laid out as the camera's "(icon) ±0" cells (its word right of the icon, x 55..92).
# Glow / Clarity has no note: live view shows both. Its slider's ends are named "Glow" (from x 138) and "Clarity"
# (to x 762), with nothing between them.
GLOW_NO_NOTE = (f's1 wait wait ok wait ok wait {PM_DOWN("Glow")} expect:ink:140,575,186,596 expect:ink:695,575,760,596 '
                'expect:noink:195,576,425,596 expect:noink:475,576,688,596 poweroff')
ROWS_FILL = f's1 wait wait {OPEN_CORRECTIONS} expect:pxy:650,596,100,125 poweroff'
SWAP_CELL = f's1 wait wait ok wait ok wait {PM_DOWN("Channel Swap")} expect:ink:80,100,92,120 poweroff'
# menu-order: Glow / Clarity as a page of one slider, - Glow, + Clarity (page 3: step 5 + the value)
GLOW_PAGE = (f's1 wait wait ok wait ok wait {PM_DOWN("Glow")} {PAGE_V(3, 5, 0)} main+1 wait {PAGE_V(3, 6, 0)} '
             f'main-1 wait main-1 wait {PAGE_V(3, 4, 0)} expect:p:81=ff poweroff')
# p4: Tone Balance has no row of its own: on the Split toning row's Balance step the rear dial steps it as Contrast
# (+1 up), and the front dial does nothing there (w8).
BALANCE_DIAL = (f'{CONTRAST_CLICKS} {PM_MOVE("Contrast", "Split toning")} info wait main+1 wait expect:p:65=01 main+1 wait expect:p:65=02 '
                f'sub+1 wait sub+1 wait expect:p:65=02 main-1 wait expect:p:65=01 menu wait wait s1 wait wait poweroff')
GRAIN_DIAL = PAGE_DIAL('Film Grain', 85, '01', '01')
# better grain g2: the Film Grain strength row (Grain Size under it); COLOR 1's level byte +53 is P + 85
OPEN_GRAIN = f'ok wait ok wait {PM_DOWN("Film Grain")}'
GRAIN_2_COARSE = '^Film Grain on COLOR 1-4: 2 Coarse, Off, Off, Off$'
# Halation with its Radius on one page (menu-order; the Radius kept in the curves record's spare byte G with the
# grain, the debug log's NOW lines)
OPEN_HALATION = f'ok wait ok wait {PM_DOWN("Halation")}'
PAGE_GROUND = lambda xy: f'expect:pxy:{xy},26,32'
PAGE_CLEAR = 'expect:pxy:860,475,8,14'           # right of the note
RADIUS_LINE = lambda r: f'^Halation Radius on COLOR 1-4: {r}, Medium, Medium, Medium$'   # menu-order: Bloom retired, as built reads Medium
# Channel Swap: the Channel Swap row; kept in the curves record's flags byte, bits 3..5
OPEN_SWAP = f'ok wait ok wait {PM_DOWN("Channel Swap")}'
SWAP_LINE = lambda c1: f'^Channel Swap on COLOR 1-4: {c1}, Off, Off, Off$'
GRAIN_2_MEDIUM = '^Film Grain on COLOR 1-4: 2 Medium, Off, Off, Off$'
GRAIN_LINE = lambda g: f'^Film Grain on COLOR 1-4: {g}, Off, Off, Off$'
EDIT_RGB = f'{OPEN_RGB} main+1 wait menu wait wait'


# crop modes: from 4:3 on the shooting screen, the super control panel's Image Aspect cell, the main dial n steps along
# the camera's list 4:3, 16:9, 3:2, 1:1, 3:4, then ours 5:4, XPan, 21:9 (n = 1 16:9, 6 XPan, 7 21:9).
def PICK_ASPECT(n):
    return 'ok down down right right' + ' main+1 wait' * n


# Shooting menu 2 > 2. Other Shooting Functions > Digital Tele-converter (its first row): On, and out.
TELE_ON = 'menu wait sub+5 wait right wait ok wait down wait ok wait wait menu wait s1 wait wait'
# The Live Control Panel after PICK_ASPECT (the cursor on Image Aspect): two cells left is Drive, Single -> Sequential SH2.
DRIVE_SH2 = 'ok wait left wait left wait' + ' main+1 wait' * 5 + ' ok wait wait s1 wait wait'


# Custom menu > 4. Information > EVF Style (setting 453: 1, 2, 3; om-emu starts at 3), its picker left to Style n, out.
def EVF_STYLE(n):
    return 'menu wait left wait left wait ok wait' + ' left wait' * (3 - n) + ' ok wait menu wait s1 wait wait'


# Custom menu > Grid Settings > Displayed Grid > thirds (the 4th row), back to shooting.
GRID_THIRDS = 'menu left ok wait down ok wait down wait down wait down wait ok wait s1 wait wait'


# #104: Custom menu > Grid Settings > Displayed Grid, the list's row n (0 Off .. 6 the camera's last, 7 Cross, 8 Ticks).
def GRID_PICK(n):
    return 'menu wait left wait ok wait down wait ok wait' + ' down wait' * n + ' ok wait s1 wait wait'


# #167 lv9: Custom menu > 5. Grid/Other Displays > Grid Settings, rows 5 and 6 (after the camera's four): Level Color
# (Tilted) two down from White (Yellow), Level Color (Level) two down from Green (Blue), each through its pop-up list
LEVEL_COLOURS = ('menu wait ok wait down wait down wait down wait down wait down wait ok wait down wait down wait ok wait '
                 'down wait ok wait down wait down wait ok wait')


# #167 lv14: ... Grid Settings, row 5, Level Gauge, through its pop-up; again: the menu opened a second time in the
# power-on reopens on the Grid page, so OK goes straight in. lv17: the camera's own first (the default; lv18 named
# Standard), Caduceus below it: caduceus=True steps down to it, False up to Standard.
def LEVEL_GAUGE(caduceus, again=False):
    return (('menu wait ok wait' if again else 'menu wait left wait ok wait') + ' down wait' * 4 + ' ok wait'
            + (' down wait' if caduceus else ' up wait') + ' ok wait')


# #167 lv17 (owner: "I want the default to still be the om one, users can opt into ours"): the line on (Level Gauge >
# Caduceus) from a camera started blank, then out of the menu (the shooting screen's panel made again, with the line's
# boxes). Menus opened again in that power-on reopen on the Grid page: LEVEL_COLOURS and LEVEL_SHOWS go straight in.
LEVEL_ON = 's1 wait wait ' + LEVEL_GAUGE(True) + ' s1 wait wait'


# #167 lv19 (owner, on main: "sporatic reboots and sometimes the level line doesnt show up"): the four level widgets'
# layout records as a panel made at the wrong moment finds them, put in after Level Gauge > Caduceus wrote the line's:
# the camera's own (a panel made before hzc_bxs's write) or half-written (the camera's place with the line's size,
# made during it). The menu opened and closed then makes the panel again from them.
LEVEL_STOCK_RECS = 'poke:614329a6=8c01920111003400be01920111003400 poke:614329c6=8301920111003400b501920111003400 poke:614329d6=7a0192011a003400ac0192011a003400 poke:614329e6=7201920122003400a401920122003400'
LEVEL_TORN_RECS = 'poke:614329a6=8c019201a8020802be019201a8020802 poke:614329c6=83019201a8020802b5019201a8020802 poke:614329d6=7a01920154010802ac01920154010802 poke:614329e6=7201920154010802a401920154010802'


# #167 lv11: ... Grid Settings, row 8 (lv14; lv11..lv13 row 7), Level Line Shows (after the two colour rows); lv17: after
# LEVEL_ON, through its pop-up: N down from Both
def LEVEL_SHOWS(n):
    return 'menu wait ok wait' + ' down wait' * 7 + ' ok wait' + ' down wait' * n + ' ok wait'


def CROP_ASPECT_IS(v):                           # Image Aspect in the camera's settings image (M + 0x2c2) is v
    return f'expect:mem:629209c2={v:02x}'


def CROP_NOW(now):
    return rf'^CROP MODES \(built-in \d+\): Image Aspect now {now};'


def CROP_SAVED(v):                               # crop built-in 1: the camera's saved settings hold Image Aspect v (both
    return ((0x2c2, f'{v:02x}'), (0x32458, f'{v:02x}'))   # copies in store M), as for its own ratios


# #97: Custom Menu > Button Settings > Button Function (photo) > Delete (the 11th row) -> Magnify (two rows up from Off
# in its picker, first column), back to shooting. om-emu's AF-ON and Fn keys do not reach the button functions; Delete does.
DELETE_MAGNIFY = 'menu left left left left left ok ok' + ' down' * 10 + ' ok wait up up left ok wait menu wait menu wait'
# #101: the same row -> Keystone Comp. (its picker is 4 wide: from Off, 7 rows up and one right). Held, Delete posts
# its long press (om-emu: while Keystone is open); the camera's long-press handler for a Keystone state (0x610a4327, AF-ON's
# long press there) runs the function's long-press step by the pressed button's setting: for Keystone, KEYSTONE_LONG.
DELETE_KEYSTONE = 'menu left left left left left ok ok' + ' down' * 10 + ' ok wait' + ' up' * 7 + ' right ok wait menu wait menu wait'
KEYSTONE_LONG = '61083d86'
# #213: the arrow pad on Direct Function, then the up row's picker (it opens on Exp. Comp.); and Delete = CP
ARROW_ROWS = 'menu left left left left left ok ok wait' + ' down' * 5 + ' ok wait left wait ok wait'
UP_PICKER = f'{ARROW_ROWS} down wait ok wait'
UP_ISO = f'{UP_PICKER} left ok wait menu wait menu wait'
UP_FOCUS_STACKING = f'{UP_PICKER} down ok wait menu wait menu wait'
UP_RAW = f'{UP_PICKER} up ok wait menu wait menu wait'
DELETE_CP = 'menu left left left left left ok ok' + ' down' * 10 + ' ok wait' + ' up' * 9 + ' right ok wait menu wait menu wait'
STACKING_LONG = '610a6d0d'                                 # Focus Stacking's state 0x5933: AF-ON's long press
RAW_RELEASE, RAW_DIAL_RELEASE = '610ab19f', '610ab277'     # RAW's states 0x5902, choices open 0x5903: AF-ON's release
CP_DIAL_RELEASE = '610a74a2'                               # CP's choices open (0x593d): AF-ON's release
ISO_RELEASE = '610a8d32'                                   # ISO's state 0x5936: AF-ON's release
# #97: Shooting Menu 1 > Image Aspect (the menu opens on the Setup tab's first page: seven pages on), its own screen
OPEN_IMAGE_ASPECT = 'menu' + ' right' * 7 + ' down down down ok wait'
# #97: on that screen, the row names (RAW, Large ...) left of the sizes (rear screen 900 x 600)
ASPECT_ROW_NAMES = 'expect:ink:90,290,180,320'
# #97: CapThr_ThroughImage::getZoomArea after its ratio -> row chain (a3 = the row: 0 4:3, 2 16:9); its miss jumps away
ZOOM_ROW = '60c154c3'


def CROP_ZOOM_MAPPED():                          # #97: zoom table reads given the crop's base (cr_zm), at least one
    return r'^CROP MODES \(built-in \d+\): .*; zoom reads given the base [1-9]\d*'


def CROP_AF_BASE():                              # crop built-in 5, cb7: the AF module's Image Aspect reads given the
    return r'^CROP MODES \(built-in \d+\): .*; AF ratio given the base [1-9]\d*'   # crop's base (cr_afi), at least one


def CROP_MAGNIFY(n):                              # crop built-in 2: magnify rows narrowed to the crop (cr_zl); n a regex
    return rf'^CROP MODES \(built-in \d+\): .*; magnify kept to the crop {n}(?!\d)'


def CROP_ZB(x0, y0, x1, y1):                      # cr_zb as cr_zl leaves it: the corners {x0, y0, x1, y0, x0, y1, x1, y1}
    return struct.pack('<8H', x0, y0, x1, y0, x0, y1, x1, y1).hex()




# framelines-1: a frame line at a row / column of the shooting screen: that pixel differs from one 10 px inside the
# picture on om-emu's blank live view (x 300 for rows, y 300 for columns; viewfinder x 600, y 384)
def FRAME_AT_ROW(y, x=300, p='diff'):
    return f'expect:px{p}:{x},{y},{x},{y + 10 if y < 300 else y - 10}'


def NO_FRAME_AT_ROW(y):
    return FRAME_AT_ROW(y, p='same')


def FRAME_AT_COL(x, y=300, p='diff'):
    return f'expect:px{p}:{x},{y},{x + 10 if x < 450 else x - 10},{y}'


def NO_FRAME_AT_COL(x):
    return FRAME_AT_COL(x, p='same')


# #220: Shooting Menu 2 > 1. Computational Modes > Focus Stacking > On, from the shooting screen of a fresh camera
STACKING_ON = 'menu wait sub+5 wait down down down ok wait ok wait down wait ok wait menu wait menu wait'


def EVF_FRAME_AT_ROW(y):
    return f'expect:pxdiff:600,{y},600,{y + 12 if y < 384 else y - 12}'


def EVF_NO_FRAME_AT_ROW(y):
    return f'expect:pxsame:600,{y},600,{y + 12 if y < 384 else y - 12}'


def EVF_FRAME_AT_COL(x):
    return f'expect:pxdiff:{x},384,{x + 12 if x < 512 else x - 12},384'


def SCP_ASPECT(n):
    return 'ok wait' + (' main+1 wait' * n if n > 0 else ' main-1 wait' * -n) + ' ok wait wait'


# #184: the full Super Control Panel's Image Aspect cell (rear screen, between the row lines at y 455 / 525) has a label
FULL_SCP_ASPECT_INK = 'expect:ink:460,460,670,520'


# A valid films block in camera memory: BUNDLES.BIN and EDITS.BIN on the card change nothing, their lines as without.
CARD_FILES_UNUSED_LINES = [
    r"^Films: from the camera's memory; films block in camera memory at power-on: valid",
    r'^Loaded: films \(LOOKS\) yes, film changes and pictures \(EDITS\) yes, TONES yes$',
    r'^Card files: all match this firmware$',
    r"^  EDITS\.BIN: on the card, not used \(kept in the camera's memory\)$",
    r"^  BUNDLES\.BIN: on the card, not used \(kept in the camera's memory\)$",
    r'^COLOR 1: its own settings, no film$',
]

CARD_FILE_READS = ('fopen',)
# The driver's own watch (tools/emulator/session_ed1.mjs): WBOOT arms it before the session's lab exists. A hit there
# with WTID read memory through readers not yet declared (ReferenceError, driver exit 1). The getter runs at start-up.
WATCH_FROM_START_UP = ('getter',)


def watch_hit_seen(hits):
    return [] if hits else ['no getter hit']


def film_wb_code_waits_for_the_first_look(hits):
    """Separate WB shifts (2026-11-21): from switch-on (WATCH from the lab's start), nothing answers or stores a film's
    WB shift before the first look (cm_go: the films in): no fw_gv (a film's shift given to the camera's screens), no
    fw_sv (a slot's shift read, also for a photo), no fw_dif (the shift compared for the WB '*'), no fw_ued (a change by
    the camera's screens caught). After it they run: the WB screen on a film reads and writes the film's shift."""
    names = [h[0] for h in hits]
    first = names.index('cm_go') if 'cm_go' in names else len(names)
    early = sorted({n for n in names[:first] if n != 'cm_go'})
    errors = [f'ran before the first look: {early}'] if early else []
    if 'cm_go' not in names:
        errors.append('no first look (cm_go)')
    for n in ('fw_gv', 'fw_ued'):
        if n not in names[first:]:
            errors.append(f'{n} did not run after the first look')
    return errors


def no_card_file_reads(hits):
    """fopen hits: DEBUG.TXT asked (so the probe sees fopen), BUNDLES.BIN and EDITS.BIN never."""
    paths = [s or '' for _, s in hits]
    return ([] if any(p.endswith('DEBUG.TXT') for p in paths) else [f'no fopen of DEBUG.TXT seen: {paths}']) + \
        [f'fopen {p}' for p in paths if p.endswith(('BUNDLES.BIN', 'EDITS.BIN'))]


LOG_GATE = ('lg_write', 'hl_ok', 'lg_out', 'lg_mkw')


def card_gate_first_event_only(hits):
    """lg_write to lg_out hits: the card gate hl_ok in the first event's write only (it finds DEBUG.TXT absent);
    #85: and the log writer task is never made (lg_mkw)."""
    gates, inside, made = [], False, 0
    for n, _ in hits:
        if n == 'lg_mkw':
            made += 1
        elif n == 'lg_write':
            gates.append(0)
            inside = True
        elif n == 'lg_out':
            inside = False
        elif inside:
            gates[-1] += 1
    if len(gates) < 2:
        return [f'lg_write ran {len(gates)} times, want 2 or more']
    return ([f'hl_ok in lg_write after the first event, per event: {gates}'] if any(gates[1:]) else []) + \
        ([f'the log writer task was made {made} times with DEBUG.TXT off'] if made else [])


# #85 (crombach): with DEBUG.TXT on, a quick second shot in Single waited for the card, because lg_write wrote CADLOG.TXT
# in the shutter's task (HLS_EVENT). The fix writes it from a task of its own (lg_wk). Watched: our fopen wrapper (the
# path at a0) and lg_write / lg_out, with each hit's task id. om-emu takes no photos and its card is never busy, so it
# shows where the write runs, not the shot timing (camera-only, research/TESTING.md "Past regressions").
LOG_WRITER = ('lg_write', 'lg_out', 'fopen')


def log_written_off_the_shutter_task(hits):
    """CADLOG.TXT opened at least once, never inside lg_write, never in the HLS_EVENT task; lg_write in that task."""
    errors, inside, opens = [], False, 0
    for n, s, tid, hls in hits:
        if n == 'lg_write':
            inside = True
            if tid != hls:
                errors.append(f'lg_write in task {tid}, not the HLS_EVENT task {hls}')
        elif n == 'lg_out':
            inside = False
        elif (s or '').endswith('CADLOG.TXT'):
            opens += 1
            if inside:
                errors.append('CADLOG.TXT opened inside lg_write (the shutter handler)')
            if tid == hls:
                errors.append(f'CADLOG.TXT opened in the HLS_EVENT task ({tid})')
    return errors + ([] if opens else ['CADLOG.TXT never opened'])


# glow-shots-1 (owner, 2026-11-19: "I cannot take more than one picture in a row if I have glow or halation on"): the
# log's third line times our code at each shutter event (the shutter waits for it), the background CADLOG.TXT writes
# and our passes on each photo. om-emu takes no photos and its counter barely moves, so the times themselves are
# camera-only; here: the line is there, every logged event is timed in the HLS_EVENT task after lg_write, and every
# background write is timed in the writer's task.
SHOT_TIMING_LINE = (r'^Shot timing \(ms\): our code at shutter events last \d+, longest \d+ \(event \d+\); '
                    r'log file writes last \d+, longest \d+; photos with our passes \(Halation, Border, CPU grain\) '
                    r'0, last 0, longest 0; Halation\'s last photo: pass A 0, map 0, pass C 0, pauses for the camera 0 '
                    r'\(0 ms\); stacks at Halation [0-9A-Fa-f]{8}, grain tile [0-9A-Fa-f]{8}; Halation\'s longest photo 0 '
                    r'\(pass A 0, map 0, pass C 0, pauses for the camera 0 \(0 ms\)\); longest single pause 0 ms$')
SHOT_TIMING = ('lg_write', 'lg_ptm', 'lg_wkw', 'lg_ums')


def shot_timing_measured(hits):
    """Each lg_write followed by lg_ptm in the HLS_EVENT task before the next event; each writer fwrite (lg_wkw)
    followed by one lg_ums in the writer's task."""
    errors, events, timed, writes, wtimed, open_event = [], 0, 0, 0, 0, False
    for n, _, tid, hls in hits:
        if n == 'lg_write':
            if open_event:
                errors.append('a shutter event without lg_ptm')
            events, open_event = events + 1, True
        elif n == 'lg_ptm':
            if tid != hls:
                errors.append(f'lg_ptm in task {tid}, not the HLS_EVENT task {hls}')
            if open_event:
                timed += 1
            open_event = False
        elif n == 'lg_wkw':
            writes += 1
        elif n == 'lg_ums' and tid != hls:
            wtimed += 1
    if open_event:
        errors.append('the last shutter event without lg_ptm')
    if not events or timed != events:
        errors.append(f'{events} shutter events, {timed} timed')
    if not writes or wtimed != writes:
        errors.append(f'{writes} background writes, {wtimed} timed')
    return errors


CK_WORDS = ['none', 'none (its film has some)', "its film's", 'changed']   # has values x 2 + differs from the built-in


def ck_line(mem, card, matches, on_builtin, with_values):
    """CADLOG's CURVES.BIN lines (debug log dl9, v0.30 test 10: START-UP's file line and NOW's line per COLOR):
    on_builtin / with_values are bit masks, bit k-1 for COLOR k."""
    words = [CK_WORDS[2 * (with_values >> k & 1) + (1 - (on_builtin >> k & 1))] for k in range(4)]
    return [rf"^CURVES\.BIN \(each film's built-in curves and mix\): in camera memory: {mem}; this power-on's card: {card}; "
            rf"films it matches: {matches}$",
            '^Curves / mix on COLOR 1-4: ' + re.escape(', '.join(words)) + '$']


# #114 fix114-2 (owner, 2026-11-27): ART BKT takes no COLOR 1-4. The camera keeps the ART BKT ticks in setting 35668,
# a word per picture-mode code from 0x62952724 (COLOR 1-4 = codes 0x417..0x41a), each COLOR's also in setting 63521
# (a byte each from 0x62959a43). Shooting Menu 2 > 3. Bracketing > ART BKT > ART BKT Setting (from the menu as a blank
# camera opens it after a half-press: Setup 1). On v0.41-beta3 the list's 36th row (down 35 from the top) is COLOR 1;
# without COLOR 1-4 the list has 44 rows and its 36th is Color Creator (code 0x249), the row after Monochrome Profile 4.
ABKT_TICK = lambda code: 0x62952724 + 4 * code
ABKT_COLOR1, ABKT_CREATOR = 0x417, 0x249
ABKT_LIST = 'menu wait' + ' right wait' * 17 + ' down wait' * 4 + ' ok wait down wait ok wait'
ABKT_OUT = ' menu wait menu wait menu wait menu wait'
# Film ISO (firmware/src/isocard.s, isoblock.s): card files OM3MOD/CODE.BIN (the code, from the build) and
# OM3MOD/FILMISO.BIN (each film's own ISO, card/mkfilmiso.py; LookLab writes the same). The films are the release's
# LOOKS.BIN, with made-up ISOs. Settings: 1701 = the ISO as picked, 6 = the ISO in use (Sv x 256: 800 = 2048,
# 1600 = 2304, L80 = 1194, L100 = 1280; 0 = Auto). From COLOR 1 on the shooting screen, with the super control panel
# left open on its Picture Mode cell (as PICK_FILM_1 / PICK_NEXT_FILM): FILM 1, then the next film each time; FI_CLOSE
# leaves the panel.
FI_FILM_1 = 'ok wait ok wait right wait right wait right wait right wait ok wait wait'
FI_NEXT = 'ok wait ok wait right wait ok wait wait'
FI_CLOSE = 'menu wait wait'
FI_FILM_2 = f'{FI_FILM_1} {FI_NEXT} {FI_CLOSE}'
# The panel's ISO cell (from the Picture Mode cell: up, up, right x 3; om-emu 2026-12-01), its dials, its ISO screen
FI_ISO_CELL = 'ok wait up wait up wait right wait right wait right wait'
FI_ISO_CELL_BACK = 'left wait left wait left wait down wait down wait'   # the panel's cursor back on Picture Mode
FI_ISO_IS = lambda v: f'expect:val:1701={v} expect:val:6={v}'
FI_CARD = {'CODE.BIN': 'ISOLOCK_BIN', 'FILMISO.BIN': 'FILMISO_A'}      # FILM 2 = 800, FILM 3 = 1600
FI_LOW_CARD = {'CODE.BIN': 'ISOLOCK_BIN', 'FILMISO.BIN': 'FILMISO_LOW'}   # FILM 2 = L80, FILM 3 = L100
FI_LINE = lambda rest: r'^Film ISO: code file 1; film ISO file \(1 valid, 2 bad, 0 none\) ' + rest
FI_HOOK_STOCK = 'expect:mem:603f1ea1=f1e6831f8c'   # the camera's Set(id, value) as stock: nothing written
FI_HOOK_IN = 'expect:mem:603f1ea1=dc'              # the card file's jump (its opcode, written last)
FI_NO_CARD = 'poke:{MS_A}=00000000 poke:{MS_B}=00000000 poke:{MS_C}=00000000'   # hl_ok: no medium mounted

# Peaking from the menu (firmware/src/peakmenu.s, peakhp.s, peakhooks.s): two rows added to the camera's MF Assist
# page (AF tab, page "7.MF" 15 pages left of where the menu opens, MF Assist its first row; our rows its 4th and 5th,
# om-emu 2026-12-04): "Peaking at half-press" (0 Off, 1 Keep on, 2 Half-press only) and "Peaking stays on" (0 Off,
# 1 On), kept in the camera's settings store (M +0x3FF00, 'OMPM'). OK on a row steps it to its next value in place
# (after the last, Off). om-emu draws no live view, so the tests watch the camera's own stopPeaking (0x60cedf72: it
# takes peaking off the picture), startPeaking's "restrict bits off" (0x60c0cf20), the hook sites' bytes and the GUI's
# MF Assist kind. The shooting sequence runs only with om-emu's components on (CAMAPP=3 in the driver); om-emu's
# power-off does not finish in that mode (S-SHUTDOWN, also on a build without this feature), so those runs end with a
# half-press click, whose release writes the debug log, and no power-off.
# Custom Menu > Button Settings > Button Function (photo) > Delete (the 11th row) -> Peaking (from Off: three rows up,
# one right; om-emu 2026-12-02), back to shooting. Delete reaches the button functions in om-emu (the #97 note).
PK_DELETE_PEAKING = ('menu left left left left left ok ok' + ' down' * 10 +
                     ' ok wait up up up right ok wait menu wait menu wait')
PK_STOP = '60cedf72'
# Dial Swap: the same Delete row -> Dial Swap (the entry just after Off in its picker: one right), back to shooting.
DS_DELETE = 'menu left left left left left ok ok' + ' down' * 10 + ' ok wait right ok wait menu wait menu wait'
# #137 Picture Mode on a button (pmbtn.s): the Delete row -> Picture Mode (just after Dial Swap: two right); the |o|
# button (om-emu 'lvkey', stills sid 1292, the third row) the same. |o| goes through the shared assignable-button event.
PM_DELETE = 'menu left left left left left ok ok' + ' down' * 10 + ' ok wait right right ok wait menu wait menu wait'
PM_LVKEY = 'menu left left left left left ok ok down down ok wait right right ok wait menu wait menu wait'
# The arrow pad (its row, the sixth) on Direct Function, then |o| (row 3, three up) set to Picture Mode: the owner's
# set-up (pm3: Up on Dial Swap needs it)
PM_PADLV = ('menu left left left left left ok ok wait down down down down down ok wait left wait ok wait up up up ok '
            'wait right right ok wait menu wait menu wait')
PM_LINE = lambda p, o, f: rf'^Picture Mode button: presses {p}, opened {o}, panel turned to Picture Mode {f}, checked \d+$'
FRONT_POS1, FRONT_POS2 = 0x612f2788, 0x612f2878   # the front dial's position-1 / position-2 tables (ds_res's answer)
# Lowest S/S on a dial: A's Dial Function (Custom Menu, its first page from the right), the rear dial's position-1 box
# set to ISO-A Lowest S/S (up four times from the stock Exposure Comp.: F-number, Off, ISO-A Upper Limit, ours), back
# to shooting.
LS_SET = ('s1 wait wait menu wait' + ' left' * 12 + ' wait down wait ok wait ok wait down wait ok wait up wait up wait up '
          'wait up wait ok wait s1 wait wait')
# ... set to ISO-A Upper Limit instead (up three times: the ring's last entry, after Lowest S/S).
LU_SET = ('s1 wait wait menu wait' + ' left' * 12 + ' wait down wait ok wait ok wait down wait ok wait up wait up wait up '
          'wait ok wait s1 wait wait')
# ... its position-2 rear box (the third) instead: ISO by default, down three times (WB, CWB Kelvin, ours).
LS_SET2 = ('s1 wait wait menu wait' + ' left' * 12 + ' wait down wait ok wait ok wait down wait ok wait right wait right '
           'wait down wait down wait down wait ok wait s1 wait wait')
# ... then EVF Style n from there (the menu opens again on Custom Menu 1; three pages right, 4. Information's first row,
# its picker left from Style 3), off: the next boot looks through the viewfinder in that style.
def LS_THEN_EVF_STYLE(n):
    return (' menu wait right wait right wait right wait ok wait' + ' left wait' * (3 - n) +
            ' ok wait menu wait s1 wait wait poweroff')


# The numbers the screen draws, read from the GUI variables (their records 16 B from 0x603701a4, the value's pointer at
# +8): the shutter speed's display code (33 +0: 1/250 = 25000, 1/400 = 40000), the ISO (38 +412, u32).
SPEED_SHOWN = lambda n: f'expect:mem:603703bc+0*+0={struct.pack("<I", n).hex()}'
ISO_SHOWN = lambda n: f'expect:mem:6037040c+0*+19c={struct.pack("<I", n).hex()}'


def second_updater_ran(hits):
    """The camera's second shooting-screen updater sent items (it does at viewfinder Styles 1 / 2 only)."""
    return [] if hits else ['the second updater never ran: not at viewfinder Style 1 / 2']


# ... then Delete set to Dial Swap from there (the menu opens again on Custom Menu 1, Dial Settings: Button Settings is
# just above; DS_DELETE's own path starts from the P menu's first page and does not reach it after LS_SET2).
LS_DEL = (' menu wait up wait ok wait ok wait' + ' down' * 10 + ' wait ok wait right wait ok wait s1 wait wait')
PK_CLEAR_16 = '60c0cf20'
PK_ENV = (('CAMAPP', '3'),)
PK_STOCK = ('expect:mem:60cc3c75=dd6ea20200e020 expect:mem:60cc49ae=a501c80e expect:mem:60cc5057=a501c80d '
            'expect:mem:60cc6399=ddb67c0200b014 expect:mem:60ced7d5=ddab43f2fff0d8')
PK_IN = ('expect:mem:60cc3c75=dd expect:mem:60cc3c7a=e020 expect:mem:60cc49ae=a501c802 expect:mem:60cc5057=a501c802 '
         'expect:mem:60cc6399=dd expect:mem:60cc639e=b014 expect:mem:60ced7d5=dd expect:mem:60ced7da=f0d8')
PK_PA_STOCK = 'expect:mem:610aae0f=dd972ffeff8008 expect:mem:61081b5f=dd58830300f018'
PK_PA_IN = 'expect:mem:610aae0f=dd expect:mem:610aae14=8008 expect:mem:61081b5f=dd expect:mem:61081b64=f018'
PK_ONNOW = 'expect:mem:62b7f7e8=03000000 expect:mem:6242a734=0300000001000000'   # the button's peaking on (kind 3)
PK_OFFNOW = 'expect:mem:62b7f7e8=00000000 expect:mem:6242a734=0000000000000000'
PK_END = 's1 wait wait wait'                       # the release writes the debug log (no power-off with CAMAPP=3)
# PEAK in the top row, in the [HDMI] indicator's place: a pixel inside its lettering that is clear in the remaining
# movie time's, and one beside both, on the rear screen (900 x 600; om-emu 2026-12-02): they differ only while it shows
PK_PIN = '411,19,470,20'
# the camera's own MF Assist > Peaking (setting 566) On: its second row, On right of Off; in a boot of its own
PK_CAMERA_PEAKING_ON = ('wait wait s1 wait wait menu' + ' left' * 15 + ' ok wait down ok wait right ok wait menu wait menu wait '
                        'menu wait expect:val:566=1 s1 wait wait poweroff')
PK_ARMED = f's1 wait wait {PK_DELETE_PEAKING} s1 wait wait delete wait wait'   # the button's peaking switched on
# the button's peaking on, then the shutter held half: stopPeaking calls while it is held (n), then the release
PK_HELD = lambda n: (f'{PK_ARMED} count:{PK_STOP}:* s1:down wait wait expect:count:{PK_STOP}={n} s1:up wait wait')
PK_ROWS = lambda r1, r2: ('menu' + ' left' * 15 + ' ok wait down down down' + ' ok wait' * r1 + ' down wait' +
                          ' ok wait' * r2 + ' menu wait menu wait menu wait')
PK_ROWS_ARE = lambda r1, r2: rf'^Peaking: at half-press \(0 Off, 1 Keep on, 2 Half-press only\) {r1}, stays on \(0 Off, 1 On\) {r2}, '
PK_LINE = lambda r1, r2, hooks, kept, only=0, showed=0, pc=None, pa=None: (
    PK_ROWS_ARE(r1, r2)
    + rf"hooks \(1 in, 2 the camera's bytes differ, 0 none\) {hooks}, half-presses that kept it {kept}"
    + rf'; half-press only {only}, half-presses that showed it {showed}'
    + r"; PEAK on the screen while it is on \(1 our picture in, 2 the camera's picture differs, 0 none\) "
    + (str(pc) if pc is not None else ('1' if hooks == 1 and r1 else '0'))
    + r'; always on: hooks {}, wanted {}, kind \(3 on\) {}, brought back {}, refused {}, button offs {}'.format(
        *(pa or (1 if hooks == 1 else 0, 0, r'\d+', 0, 0, r'\d+')))     # stays on's hooks go in with the others
    + r'\r?$')


def film_iso_waits_for_the_first_look(hits):
    """Film ISO: from switch-on nothing of it before the first look (cm_go): CODE.BIN is opened (pi_open) and
    checked (pi_tagref) only after it."""
    names = [h[0] for h in hits]
    first = names.index('cm_go') if 'cm_go' in names else len(names)
    early = sorted({n for n in names[:first] if n != 'cm_go'})
    errors = [f'Film ISO code ran before the first look: {early}'] if early else []
    if 'cm_go' not in names:
        errors.append('no first look (cm_go)')
    for n in ('pi_open', 'pi_tagref'):
        if n not in names[first:]:
            errors.append(f'{n} did not run after the first look')
    return errors


# Peaking from the menu: the two rows set (OK steps each in place), in a boot of their own
PK_SET = lambda r1, r2: Boot(f'wait wait s1 wait wait {PK_ROWS(r1, r2)} s1 wait wait poweroff',
                            expect=[PK_ROWS_ARE(r1 % 3, r2 % 2)])

TESTS = {
    'boot-smoke': [
        Boot('s1 wait wait poweroff', expect=[
            r'^Card files: all match this firmware$',
            r'^Loaded: films \(LOOKS\) yes,',
            r'^Loaded: GUIDES code block yes,',
            r'^Films: from the card',
            r'^Films block in camera memory: writes 1,',
        ]),
    ],
    # #31 listening fl1 (fnlever.s): each Fn lever flip the camera's lever routine handles and each Drive change through
    # SetValue is noted in the debug log. om-emu leaves section 6's ready bit clear, so the gate is opened by a poke (the
    # camera sets it while it starts). om-emu's lever bit: 1 = position 1, 0 = position 2. These tests start the lever
    # at position 2 (LeverBoot), where om-emu started E147 before 88e6502.
    'fn-lever-flips-in-debug-log': [
        LeverBoot('poke:a32de58c=ff030000 s1 wait wait lever:1 wait lever:0 wait s1 wait wait poweroff', expect=[
            r'^#31 lever fn \d+, movie fn \d+, pos 2, .*, flips 2, missed 0$',
            r'^#31 events:.* flip fn \d+ pos1( \| ev\d+ \w+ kept for the position left \d+ pos1)* \| ev\d+ flip fn \d+ pos2'
            r'( \| ev\d+ \w+ kept for the position left \d+ pos2)*$']),   # fl3: the values kept at each flip
    ],
    'fn-lever-drive-change-in-debug-log': [
        LeverBoot('poke:a32de58c=ff030000 s1 wait wait ok wait down wait down wait main+1 wait s1 wait wait poweroff',
             expect=[r'^#31 events:.* drive set \d+ pos\d']),
    ],
    'fn-lever-puts-drive-back': [            # Drive set on position 1 only: position 2 keeps the one it had
        LeverBoot(FN_ONE_DRIVE, expect=[
            r'^#31 events:.* flip fn \d+ pos2 \| .*drive put back (\d+) pos2 \| .*flip fn \d+ pos1 \| .*drive put back (?!\1)\d+ pos1$',
            r'^#31 kept: drive (\d+) / (?!\1)\d+, subject \d+ / \d+, last pos 1, live yes, put back 2, record writes \d+, '
            r'waiting 0 / 0$']),
    ],
    'fn-lever-drive-kept-over-power-off': [
        LeverBoot(FN_ONE_DRIVE),
        LeverBoot('poke:a32de58c=ff030000 s1 wait wait poweroff', expect=[       # om-emu starts on position 2
            r'^#31 events: \| ev\d+ live \d+ pos2 \| ev\d+ drive kept for the position left (\d+) pos2 \| .*drive put back (?!\1)\d+ pos2',
            r'^#31 kept: drive (\d+) / (?!\1)\d+, subject \d+ / \d+, last pos 2, live yes, put back 1, ']),
    ],
    # om-emu's panel writes it without SetValue, as a way fl2 missed. Control camapp 1: under om-emu 88e6502's camapp 3 a
    # Subject Detection change leaves the camera stuck (later lever flips unlogged, the power-off hung), stock too.
    'fn-lever-puts-subject-detection-back': [
        LeverBoot(f'poke:a32de58c=ff030000 s1 wait wait lever:1 wait {FN_SUBJECT_NEXT} s1 wait wait lever:0 wait s1 wait wait '
             'lever:1 wait s1 wait wait poweroff', expect=[
            r'^#31 events:.* flip fn \d+ pos2 \| .*subject kept for the position left (\d+) pos2 \| .*subject put back (?!\1)\d+ pos2 \| '
            r'.*flip fn \d+ pos1 \| .*subject put back \1 pos1$',
            r'^#31 kept: drive \d+ / \d+, subject (\d+) / (?!\1)\d+, last pos 1, live yes, put back 2, '],
             env=(('CAMAPP', '1'),)),
    ],
    # fl5 (fl4's camera test: a put back at the first release never reached the camera, yet was counted, and the next
    # flip kept the camera's values for that position). om-emu's camera always takes the write, so the tests mark a
    # put back as waiting by a poke: position 2's kept Drive 11 that the camera does not have (drive 0 now).
    'fn-lever-put-back-that-did-not-take-tried-again': [
        LeverBoot('poke:a32de58c=ff030000 s1 wait wait lever:1 wait s1 wait wait lever:0 wait s1 wait wait '
             'poke:{fnl_rk}=000b000001 poke:{fnl_pb}=0100 s1 wait wait poweroff', expect=[
            r'^#31 events:.* drive put back 11 pos2$',
            r'^#31 lever fn \d+, movie fn \d+, pos 2, drive 11, ',
            r'^#31 kept: drive 0 / 11, .*, waiting 0 / 1$']),
    ],
    'fn-lever-waiting-put-back-not-kept-at-a-flip': [     # tries used up: still waiting, so the flip keeps no Drive
        LeverBoot('poke:a32de58c=ff030000 s1 wait wait lever:1 wait s1 wait wait lever:0 wait s1 wait wait '
             'poke:{fnl_rk}=000b000001 poke:{fnl_pb}=0104 lever:1 wait s1 wait wait poweroff', expect=[
            r'^#31 events:.* flip fn \d+ pos1 \| ev\d+ subject kept for the position left \d+ pos1$',
            r'^#31 kept: drive 0 / 11, .*, last pos 1, .*, waiting 0 / 0$']),
    ],
    # fl6 (fl5's camera test: the lever moved while the camera was off reached the camera's lever store by a stock
    # path the hook does not see). The store is poked to position 2 while om-emu's lever stays on 1: at the next release
    # the move is caught and handled as a flip.
    'fn-lever-move-the-hook-missed-caught-at-a-release': [
        LeverBoot(f'poke:a32de58c=ff030000 s1 wait wait lever:1 wait {FN_DRIVE_NEXT} s1 wait wait poke:62b7f7d4=01000000 '
             's1 wait wait poweroff', expect=[
            r'^#31 events:.* missed flip fn \d+ pos2 \| ev\d+ drive kept for the position left (\d+) pos2 \| .*'
            r'drive put back (?!\1)\d+ pos2',
            r'^#31 lever fn \d+, movie fn \d+, pos 2, .*, missed 1$',
            r'^#31 kept: drive (\d+) / (?!\1)\d+, .*, last pos 2, ']),
    ],
    # fl7 (owner, 2026-12-05: "switch without the halfpress when the camera comes on"): a lever moved while the camera
    # was off gets its position's values at the GUI's first state change (the end of start-up, as the films and the
    # crop), before any shutter event; the first release checks them once more (waiting 0 / 1: they held).
    'fn-lever-moved-while-off-put-back-at-start-up': [
        LeverBoot(FN_ONE_DRIVE),
        LeverBoot('poke:a32de58c=ff030000 s1 wait wait poweroff', expect=[       # om-emu starts on position 2
            r'^#31 events: \| ev0 live 1 pos2 \| ev0 drive kept for the position left (\d+) pos2 \| .*'
            r'ev0 drive put back (?!\1)\d+ pos2',
            r'^#31 kept: drive (\d+) / (?!\1)\d+, .*, last pos 2, .*, waiting 0 / 1$']),
    ],
    # fl7: once live, a lever move the hook missed (the camera's "off" that does not end the power-on) is caught at the
    # next GUI state change (here the menu opened), before the next shutter event: the event number of the release
    # before it.
    'fn-lever-move-the-hook-missed-caught-at-a-screen-change': [
        LeverBoot(f'poke:a32de58c=ff030000 s1 wait wait lever:1 wait {FN_DRIVE_NEXT} s1 wait wait poke:62b7f7d4=01000000 '
             'menu wait menu wait wait s1 wait wait poweroff', expect=[
            r'^#31 events:.* \| ev3 missed flip fn \d+ pos2 \| ev3 drive kept for the position left (\d+) pos2 \| .*'
            r'ev3 drive put back (?!\1)\d+ pos2']),      # ev3: the release before; om-emu's own lever check then flips
                                                          # back to its lever (position 1), as the poke left them apart
    ],
    # #144: one set per mode (P / A / S / M / B, C1..C5), as the films' custom-mode record. FN_P_SET leaves P with a
    # Drive on position 1 (position 2 the one it had), the lever on position 1. In C1 (never assigned, Save Settings:
    # Reset) a Drive set on position 2 is C1's own: back in P, the flip to position 2 puts P's back, not C1's, and C1's
    # change is not kept (Reset: its set stays empty in the record).
    'fn-lever-custom-mode-keeps-its-own': [
        LeverBoot(f'{FN_P_SET} {FN_TO_C1} lever:0 wait s1 wait wait {FN_DRIVE_AGAIN} s1 wait wait lever:1 wait s1 wait wait '
                  f'mode:{MODE_DIAL_P} wait wait wait s1 wait wait lever:0 wait s1 wait wait poweroff', expect=[
            r'^#31 events:.* to C1 pos1 \| .*drive set (\d+) pos2 \| .* to P/A/S/M/B 0 pos1 \| .*flip fn \d+ pos2 \| '
            r'.*drive put back (?!\1)\d+ pos2$',
            r'^#31 modes: now P \| C1 drive 255 / 255, subject 255 / 255, pos 255 \| .* \| P drive (\d+) / (?!\1)\d+, '
            r'subject \d+ / \d+, pos 2$']),
    ],
    # Assign > Set to C1 copies P's set (with the values now for the lever's position): in C1 the flip to position 2
    # puts back P's position-2 Drive.
    'fn-lever-assign-copies-the-set-to-the-custom-mode': [
        LeverBoot(f'{FN_P_SET} {ASSIGN_C1} s1 wait wait {FN_TO_C1} lever:0 wait s1 wait wait poweroff', expect=[
            r'^#31 events:.* assigned to C1 pos1 \| .* to C1 pos1 \| .*flip fn \d+ pos2 \| .*drive put back (\d+) pos2',
            r'^#31 modes: now C1 \| C1 drive (\d+) / (?!\1)(\d+), subject \d+ / \d+, pos 1 \| .* \| P drive \1 / \2, ']),
    ],
    # Save Settings: Hold on C1 (after the Assign the menu opens on Custom Mode): a Drive set on position 2 in C1 is
    # kept in C1's set; P's stays as it was.
    'fn-lever-custom-mode-on-hold-keeps-its-changes': [
        LeverBoot(f'{FN_P_SET} {ASSIGN_C1} s1 wait wait {FN_C1_HOLD} s1 wait wait {FN_TO_C1} lever:0 wait s1 wait wait '
                  f'{FN_DRIVE_AGAIN} s1 wait wait lever:1 wait s1 wait wait poweroff', expect=[
            r'^#31 events:.* drive set (\d+) pos2 \| .*flip fn \d+ pos1 \| .*drive kept for the position left \1 pos1',
            r'^#31 modes: now C1 \| C1 drive \d+ / (\d+), subject \d+ / \d+, pos 1 \| .* \| P drive \d+ / (?!\1)\d+, ']),
    ],
    # Dial Swap (dialswap.s): Delete set to Dial Swap (DS_DELETE). om-emu starts with Fn Lever Function = mode2 (534 = 4),
    # the lever on position 2, so the dials have position 1's jobs; a press gives them position 2's (as mode1's flip).
    # The resolver's table is checked where ds_res hands it back (0x6108355a, a2): FRONT_POS1 / FRONT_POS2.
    'dial-swap-press-switches': [
        Boot(f's1 wait wait {DS_DELETE} s1 wait wait delete wait s1 wait wait poweroff', expect=[
            r'^Dial Swap: on, presses 1, ended by the lever 0, other callers \d+$']),   # others: the key's other events
    ],
    'dial-swap-front-dial-takes-position-2-job': [
        Boot(f's1 wait wait {DS_DELETE} s1 wait wait delete wait hit:6108355a:a2={FRONT_POS2} main+1 wait expect:hit '
             's1 wait wait poweroff', expect=[r'^Dial Swap: on, presses 1,']),
    ],
    'dial-swap-second-press-switches-back': [
        Boot(f's1 wait wait {DS_DELETE} s1 wait wait delete wait wait delete wait hit:6108355a:a2={FRONT_POS1} main+1 '
             'wait expect:hit s1 wait wait poweroff', expect=[r'^Dial Swap: off, presses 2, ended by the lever 0,']),
    ],
    'dial-swap-screen-follows-at-a-press': [   # the screen's state filler takes its position-2 branch (ds_f8 ->
        # 0x6122db53), so the screen picks the camera's position-2 marks builder; before the press it took 0x6122dc20
        Boot(f's1 wait wait {DS_DELETE} s1 wait wait hit:6122db53:d0=1 delete wait expect:hit s1 wait wait poweroff',
             expect=[r'^Dial Swap: on, presses 1,']),
    ],
    'dial-swap-ended-by-the-lever': [               # the lever's flip (fnlever.s) ends it; gate opened as fn-lever's
        LeverBoot(f'poke:a32de58c=ff030000 s1 wait wait {DS_DELETE} s1 wait wait delete wait lever:1 wait s1 wait wait '
             'poweroff', expect=[r'^Dial Swap: off, presses 1, ended by the lever 1,']),
    ],
    # #137 Picture Mode on a button (pmbtn.s): the press and release do OK's, and the panel OK opens comes up on
    # Picture Mode (ID_ST_DIRECT_PICTUREMODE_ART) instead.
    'picture-mode-button-opens-picture-mode': [
        Boot(f's1 wait wait {PM_DELETE} s1 wait wait delete wait {PICTURE_MODE} s1 wait wait poweroff',
             expect=[PM_LINE(1, 1, 1)]),
    ],
    'picture-mode-button-assignable-button': [      # |o|: the shared custom-button press / release (0x1000032 / 33)
        Boot(f's1 wait wait {PM_LVKEY} s1 wait wait lvkey wait {PICTURE_MODE} s1 wait wait poweroff',
             expect=[PM_LINE(1, 1, 1)]),
    ],
    'picture-mode-button-with-the-arrow-pad-on-direct-function': [   # |o| with ✥ = Direct Function (pm3)
        Boot(f's1 wait wait {PM_PADLV} s1 wait wait lvkey wait {PICTURE_MODE} s1 wait wait poweroff',
             expect=[PM_LINE(1, 1, 1)]),
    ],
    'picture-mode-button-keys-reach-picture-mode': [   # as from the panel (om-emu: the same frame): one step right
        Boot(f's1 wait wait {PM_DELETE} s1 wait wait delete wait right wait menu wait wait '     # from COLOR 1
             's1 wait wait poweroff', expect=[PM_LINE(1, 1, 1), r'^Picture mode: COLOR 2 \(']),
    ],
    'picture-mode-button-ok-still-opens-the-panel': [  # behaviour left alone: OK after the button opens the panel
        Boot(f's1 wait wait {PM_DELETE} s1 wait wait delete wait s1 wait wait ok wait {PANEL} s1 wait wait poweroff',
             expect=[PM_LINE(1, 1, 1)]),
    ],
    'picture-mode-button-arrow-not-assigned-left-alone': [   # pm5: ▼ as stock (not set to it): nothing of ours. An
        # arrow set to it needs the arrow pad on Direct Function, which om-emu's menu does not store (sid 158 reads
        # 1): an arrow that opens Picture Mode is camera-only
        Boot('s1 wait wait s1 wait wait down wait wait s1 wait wait poweroff', expect=[PM_LINE(0, 0, 0)]),
    ],
    'picture-mode-button-not-assigned': [           # behaviour left alone: no button set to it, OK opens the panel
        Boot(f's1 wait wait delete wait {SHOOTING} ok wait {PANEL} s1 wait wait poweroff', expect=[PM_LINE(0, 0, 0)]),
    ],
    'dial-swap-not-assigned-leaves-the-dials': [    # behaviour left alone: Delete not set to it, dials as stock
        Boot(f's1 wait wait delete wait hit:6108355a:a2={FRONT_POS1} main+1 wait expect:hit s1 wait wait poweroff',
             expect=[r'^Dial Swap: off, presses 0, ended by the lever 0, other callers 0$']),
    ],
    # Lowest S/S on a dial (minss.s), in A (mode dial 1): LS_SET puts it on the rear dial (position 1). om-emu's rear
    # dial: sub-1 = a step faster, sub+1 = slower. The log line: value (Auto or APEX Tv x 256), steps, on, off, shown,
    # marked (screen updates with the dial's mark on the shutter speed).
    'lowest-ss-faster-step-turns-it-on': [   # Auto -> the camera's own default speed, 1/250 (2048), shown lit
        Boot(f'{LS_SET} sub-1 wait s1 wait wait poweroff', mode_dial=MODE_DIAL_A, expect=[
            r'^Lowest S/S: 2048, dial steps 1, turned on 1, turned off 0, shown [1-9]\d*, marked [1-9]\d*$']),
    ],
    'lowest-ss-slower-step-at-auto-does-nothing': [   # Auto is the slow end: nothing changes, nothing shown
        Boot(f'{LS_SET} sub+1 wait s1 wait wait poweroff', mode_dial=MODE_DIAL_A, expect=[
            r'^Lowest S/S: Auto, dial steps 1, turned on 0, turned off 0, shown 0, marked [1-9]\d*$']),
    ],
    'lowest-ss-steps-in-thirds': [   # on, then two steps faster: 1/400 (2218)
        Boot(f'{LS_SET} sub-1 wait sub-1 wait sub-1 wait s1 wait wait poweroff', mode_dial=MODE_DIAL_A, expect=[
            r'^Lowest S/S: 2218, dial steps 3, turned on 1, turned off 0, shown']),
    ],
    'lowest-ss-past-60s-turns-it-off': [   # on at 1/250, 42 steps to 60", one more: Auto; two more: still Auto
        Boot(f'{LS_SET} sub-1 wait' + ' sub+1' * 45 + ' wait s1 wait wait poweroff', mode_dial=MODE_DIAL_A, expect=[
            r'^Lowest S/S: Auto, dial steps 46, turned on 1, turned off 1, shown']),
    ],
    'lowest-ss-stops-at-1-8000': [   # on at 1/250, 15 steps to 1/8000 (3328), five more: still 1/8000 (the camera's own end)
        Boot(f'{LS_SET} sub-1 wait' + ' sub-1' * 20 + ' wait s1 wait wait poweroff', mode_dial=MODE_DIAL_A, expect=[
            r'^Lowest S/S: 3328, dial steps 21, turned on 1, turned off 0, shown']),
    ],
    'lowest-ss-on-position-2-follows-dial-swap': [   # on the rear dial's position-2 box; a Dial Swap press brings it
        Boot(f'{LS_SET2}{LS_DEL} delete wait sub-1 wait s1 wait wait poweroff', mode_dial=MODE_DIAL_A,
             expect=[r'^Lowest S/S: 2048, dial steps 1, turned on 1,', r'^Dial Swap: on, presses 1,']),
    ],
    'lowest-ss-on-position-2-not-without-the-swap': [   # the same without the press: the rear dial keeps position 1's job
        Boot(f'{LS_SET2}{LS_DEL} sub-1 wait s1 wait wait poweroff', mode_dial=MODE_DIAL_A,
             expect=[r'^Lowest S/S: Auto, dial steps 0, turned on 0, turned off 0, shown 0, marked 0$',
                     r'^Dial Swap: off, presses 0,']),
    ],
    'lowest-ss-not-assigned-leaves-a-alone': [   # behaviour left alone: not chosen, the dials as stock
        Boot('s1 wait wait sub-1 wait main+1 wait sub+1 wait s1 wait wait poweroff', mode_dial=MODE_DIAL_A,
             expect=[r'^Lowest S/S: Auto, dial steps 0, turned on 0, turned off 0, shown 0, marked 0$',
                     r'^ISO upper limit: 3328, dial steps 0, stopped at the default 0, shown 0, marked 0$']),
    ],
    # ISO upper limit on a dial (minss.s lu_*), in A: LU_SET puts it on the rear dial (position 1). The camera's
    # default limit is ISO 25600 (Sv 3328), its default ISO 200 (1536); sub-1 = a step up (mode 1), sub+1 = down.
    # The log line: the limit (APEX Sv x 256), steps, steps stopped at the default, shown, marked.
    'iso-limit-dial-step-up': [   # 25600 -> 32000 (3413), shown lit
        Boot(f'{LU_SET} sub-1 wait s1 wait wait poweroff', mode_dial=MODE_DIAL_A, expect=[
            r'^ISO upper limit: 3413, dial steps 1, stopped at the default 0, shown [1-9]\d*, marked [1-9]\d*$']),
    ],
    'iso-limit-stops-at-the-default': [   # 21 steps down to ISO 200 (the default), 4 more: stopped there
        Boot(f'{LU_SET}' + ' sub+1' * 25 + ' wait s1 wait wait poweroff', mode_dial=MODE_DIAL_A, expect=[
            r'^ISO upper limit: 1536, dial steps 25, stopped at the default 4,']),
    ],
    'iso-limit-stops-at-102400': [   # 6 steps up to 102400 (3840), 4 more: still 102400 (the camera's own end)
        Boot(f'{LU_SET}' + ' sub-1' * 10 + ' wait s1 wait wait poweroff', mode_dial=MODE_DIAL_A, expect=[
            r'^ISO upper limit: 3840, dial steps 10, stopped at the default 0,']),
    ],
    'iso-limit-dial-marks-the-iso-at-rest': [   # on a dial, never turned: the ISO gets the mark, the limit not shown;
        # the shutter speed left alone
        Boot(f'{LU_SET} s1 wait wait poweroff', mode_dial=MODE_DIAL_A, expect=[
            r'^ISO upper limit: 3328, dial steps 0, stopped at the default 0, shown 0, marked [1-9]\d*$',
            r'^Lowest S/S: Auto, dial steps 0, turned on 0, turned off 0, shown 0, marked 0$']),
    ],
    'lowest-ss-dial-marks-the-speed-at-rest': [   # on a dial, never turned: the metered speed gets the dial's mark
        # (lit), the setting's value is not shown (owner, 2026-12-07: "so I know what function I am using")
        Boot(f'{LS_SET} s1 wait wait poweroff', mode_dial=MODE_DIAL_A, expect=[
            r'^Lowest S/S: Auto, dial steps 0, turned on 0, turned off 0, shown 0, marked [1-9]\d*$']),
    ],
    # ... in the viewfinder at Styles 1 / 2 too (on the camera the speed and the ISO stayed white there): the camera's
    # second updater fills both items again after ours, so it sent them without the mark at each update (level.s hz_h2).
    'lowest-ss-dial-marks-the-speed-at-viewfinder-style-1': [   # at rest and after a step: never sent without the mark
        Boot(f'{LS_SET}{LS_THEN_EVF_STYLE(1)}', mode_dial=MODE_DIAL_A),
        Boot('s1 wait wait varbad:33:20:0 wait sub-1 wait wait wait expect:novarbad s1 wait wait poweroff',
             mode_dial=MODE_DIAL_A, env=(('DEVICE', 'evf'),), watch=('hz_h2',), hits=second_updater_ran,
             expect=[r'^Lowest S/S: 2048, dial steps 1, turned on 1, turned off 0, shown [1-9]\d*, marked [1-9]\d*$']),
    ],
    # ... and the number: the minimum set (three steps: on, 1/320, 1/400) for 2 s, then the camera's own speed again.
    # om-emu has no exposure: its speed is always 1/250 and its ISO 200, whatever the minimum or the limit (a camera
    # would not go slower than the minimum while Auto ISO has room). Read right after the steps: with a watch on,
    # om-emu's microsecond clock runs ahead and the 2 s can end within one `wait`.
    'lowest-ss-value-shown-at-viewfinder-style-1': [
        Boot(f'{LS_SET}{LS_THEN_EVF_STYLE(1)}', mode_dial=MODE_DIAL_A),
        Boot(f's1 wait wait {SPEED_SHOWN(25000)} sub-1 sub-1 sub-1 {SPEED_SHOWN(40000)} wait wait wait '
             f'{SPEED_SHOWN(25000)} s1 wait wait poweroff', mode_dial=MODE_DIAL_A, env=(('DEVICE', 'evf'),),
             watch=('hz_h2',), hits=second_updater_ran),
    ],
    'lowest-ss-dial-marks-the-speed-at-viewfinder-style-2': [
        Boot(f'{LS_SET}{LS_THEN_EVF_STYLE(2)}', mode_dial=MODE_DIAL_A),
        Boot('s1 wait wait varbad:33:20:0 wait sub-1 wait wait wait expect:novarbad s1 wait wait poweroff',
             mode_dial=MODE_DIAL_A, env=(('DEVICE', 'evf'),), watch=('hz_h2',), hits=second_updater_ran),
    ],
    'iso-limit-dial-marks-the-iso-at-viewfinder-style-1': [
        Boot(f'{LU_SET}{LS_THEN_EVF_STYLE(1)}', mode_dial=MODE_DIAL_A),
        Boot('s1 wait wait varbad:38:407:0 wait sub-1 wait wait wait expect:novarbad s1 wait wait poweroff',
             mode_dial=MODE_DIAL_A, env=(('DEVICE', 'evf'),), watch=('hz_h2',), hits=second_updater_ran,
             expect=[r'^ISO upper limit: 3413, dial steps 1, stopped at the default 0, shown [1-9]\d*, marked [1-9]\d*$']),
    ],
    # ... and the number: the limit set (three steps: ISO 51200) for 2 s, then the camera's own ISO (om-emu's 200) again
    'iso-limit-value-shown-at-viewfinder-style-1': [
        Boot(f'{LU_SET}{LS_THEN_EVF_STYLE(1)}', mode_dial=MODE_DIAL_A),
        Boot(f's1 wait wait {ISO_SHOWN(200)} sub-1 sub-1 sub-1 {ISO_SHOWN(51200)} wait wait wait {ISO_SHOWN(200)} '
             's1 wait wait poweroff', mode_dial=MODE_DIAL_A, env=(('DEVICE', 'evf'),), watch=('hz_h2',),
             hits=second_updater_ran),
    ],
    'iso-limit-dial-leaves-the-speed-at-viewfinder-style-1': [   # behaviour left alone: no dial on the speed, no mark
        Boot(f'{LU_SET}{LS_THEN_EVF_STYLE(1)}', mode_dial=MODE_DIAL_A),
        Boot('s1 wait wait varbad:33:20:1 wait sub-1 wait wait wait expect:novarbad s1 wait wait poweroff',
             mode_dial=MODE_DIAL_A, env=(('DEVICE', 'evf'),), watch=('hz_h2',), hits=second_updater_ran),
    ],
    'films-from-camera-memory': [
        Boot('s1 wait wait poweroff', expect=[r'^Films: from the card']),
        Boot('s1 wait wait poweroff', expect=[
            r'^Films: .*; films block in camera memory at power-on: valid',
            r'^Films: from the camera',
        ], reject=[r'^Films: from the card']),
    ],
    'film-kept-with-half-press-after-pick': [
        Boot('s1 wait wait poweroff'),
        Boot(f'wait wait s1 wait wait {PICK_FILM_2} s1 wait wait poweroff', expect=[FILM_2_LINE]),
        Boot('wait wait s1 wait wait poweroff', expect=[FILM_2_LINE]),
    ],
    'film-kept-with-no-half-press-after-pick': [
        Boot('s1 wait wait poweroff'),
        Boot(f'wait wait s1 wait wait {PICK_FILM_2} poweroff'),
        Boot('wait wait s1 wait wait poweroff', expect=[FILM_2_LINE]),
    ],
    'custom-mode-film-over-dial-turn-while-off': [
        Boot(BOOT1_ASSIGN_C1),
        Boot(C1_TURN_WHILE_OFF, expect=[C1_FILM_LINE, C1_RECORD_LINE], mode_dial=MODE_DIAL_C1),
        Boot(C1_TURN_WHILE_OFF, expect=[P_FILM_LINE, C1_RECORD_LINE], mode_dial=MODE_DIAL_P),
    ],
    'dial-turn-before-first-half-press': [
        Boot(BOOT1_ASSIGN_C1),
        Boot(C1_TURN_BEFORE_HALF_PRESS, expect=[GROUP_C1_LINE, C1_FILM_LINE], mode_dial=MODE_DIAL_M),
    ],
    'live-dial-turn-waits-for-the-mode-code': [
        Boot(BOOT1_ASSIGN_C1),
        Boot(LIVE_TURN_M_TO_C1, expect=[GROUP_C1_LINE, C1_FILM_LINE, RESET_MODE_UNCHANGED_LINE],
             reject=[SWITCH_AT_DIAL_CODE],
             mode_dial=MODE_DIAL_M),
    ],
    'live-dial-turn-back-keeps-the-mode-choice': [
        Boot(BOOT1_ASSIGN_C1),
        Boot(LIVE_TURN_M_TO_C1_AND_BACK, expect=[P_FILM_LINE, RESET_MODE_UNCHANGED_LINE], reject=[SWITCH_AT_DIAL_CODE],
             mode_dial=MODE_DIAL_M),
    ],
    'live-dial-turn-to-b-switches-the-films': [
        Boot(BOOT1_ASSIGN_C1),
        Boot(LIVE_TURN_C1_TO_B, expect=[P_FILM_LINE], mode_dial=MODE_DIAL_C1),
    ],
    # #116: C5 brings back its own film after a live turn to C4 and back (and C4 its own after a turn from C5).
    'c5-keeps-its-film-after-a-turn-to-c4': [
        Boot(BOOT1_ASSIGN_C5_C4),
        Boot(C5_TO_C4_TO_C5, expect=[GROUP_C5_LINE, C5_FILM_LINE], mode_dial=MODE_DIAL_C5),
        Boot(C5_TO_C4, expect=[C4_FILM_LINE], mode_dial=MODE_DIAL_C5),
    ],
    # #116: C5's Save Settings: Hold is followed (setting 2176): a film picked on C5 stays after a turn to C4 and back.
    'c5-hold-keeps-a-film-picked-there': [
        Boot(BOOT1_C5_HOLD),   # (the log's Save Settings column fills by the 16th event: not checked here)
        Boot(C5_HOLD_PICKS, expect=[GROUP_C5_LINE, C5_FILM_LINE], mode_dial=MODE_DIAL_C5),
    ],
    'live-dial-turn-holds-the-label': [
        Boot(BOOT1_ASSIGN_C1),
        Boot(LIVE_TURN_HOLDS_THE_LABEL, expect=[P_FILM_LINE], mode_dial=MODE_DIAL_M),
    ],
    # #173: C1 saved on stock firmware: after a power-on in C1 its film is put back once the camera has recalled C1
    'stock-custom-mode-film-put-back-after-power-on': [
        Boot(f'{C1_STOCK_ASSIGN}s1 wait wait {PICK_FILM_1} s1 wait wait expect:val:928=-1 '
             f'{POWER_ON_IN_C1_CAMERA_ORDER} expect:val:928=-1 expect:val:933=0 expect:mem:{{lv_hold}}=00 poweroff',
             expect=[GROUP_C1_LINE, r'^C1 +Reset +not assigned']),
    ],
    # #174: C1 saved on stock firmware with its own WB: a turn to C1 puts the film's own WB back
    'stock-custom-mode-film-keeps-its-wb-after-a-turn': [
        Boot(f'{C1_STOCK_ASSIGN_SUNNY}s1 wait wait {PICK_FILM_1} s1 wait wait mode:{MODE_DIAL_C1} wait wait wait '
             f's1 wait wait expect:mem:{WB_STORE}=00000000 {PICK_NEXT_FILM} s1 wait wait {PICK_FILM_BEFORE} '
             's1 wait wait poweroff', expect=[GROUP_C1_LINE, NO_FILM_CHANGES, WB_LINE('Auto')]),
    ],
    # #86: set B taken in P, then a turn to C1 (assigned on the first set, Save Settings: Reset): C1's film is made from
    # set B's, no '*'; the next power-on's turn makes it again (the camera brings C1's own settings back each time).
    'new-film-set-made-again-in-a-custom-mode': [
        Boot(BOOT1_ASSIGN_C1),
        Boot(NEW_SET_IN_C1, expect=[GROUP_C1_LINE, NO_FILM_CHANGES, NEW_SET_LINE(20)], card={'LOOKS.BIN': 'LOOKS_B'}),
        Boot(NEW_SET_IN_C1, expect=[GROUP_C1_LINE, NO_FILM_CHANGES, CUSTOM_MODE_MADE_AGAIN]),
    ],
    # #86: set B taken in P: P keeps its selection (COLOR 2, FILM 6) with set B's films, no '*', also after a power-off.
    'new-film-set-made-again-in-p': [
        Boot(BOOT1_ASSIGN_C1),
        Boot('wait wait s1 wait wait s1 wait wait poweroff', expect=[P_FILM_LINE, NO_FILM_CHANGES, NEW_SET_LINE(20)],
             card={'LOOKS.BIN': 'LOOKS_B'}),
        Boot('wait wait s1 wait wait poweroff', expect=[P_FILM_LINE, NO_FILM_CHANGES]),
    ],
    # #86: set B taken in video, then off before any photo look: the marks are in the camera's memory already, so the
    # next power-on in P and the turn to C1 make their films from set B (no '*').
    'new-film-set-taken-in-video-made-again-in-photo': [
        Boot(BOOT1_ASSIGN_C1),
        Boot('wait wait s1 wait wait s1 wait wait poweroff', card={'LOOKS.BIN': 'LOOKS_B'},
             photo_switch=PHOTO_SWITCH_VIDEO),
        Boot(NEW_SET_IN_C1, expect=[GROUP_C1_LINE, NO_FILM_CHANGES, r'^New film sets taken this power-on: 0, '
                                    r'films changed in the last 0 of 20, COLORs made from the new films 3, ']),
    ],
    # Owner, 2026-12-01 ("lets change the rule"): swapping cards swaps films. Set B, then set ONE, then set B again:
    # B is taken again (before: ignored, it was in the ring of the last 16 sets); the same card once more takes nothing.
    'card-swap-takes-a-set-seen-before': [
        Boot(BOOT1_ASSIGN_C1),
        Boot('wait wait s1 wait wait poweroff', expect=[NEW_SET_LINE(20)], card={'LOOKS.BIN': 'LOOKS_B'}),
        Boot('wait wait s1 wait wait poweroff', expect=[r'^New film sets taken this power-on: 1, '],
             card={'LOOKS.BIN': 'LOOKS_ONE'}),
        Boot('wait wait s1 wait wait poweroff', expect=[r'^New film sets taken this power-on: 1, '],
             card={'LOOKS.BIN': 'LOOKS_B'}),
        Boot('wait wait s1 wait wait poweroff', expect=[r'^New film sets taken this power-on: 0, ']),
    ],
    # #86, what stays: a set that changes only films 19 and 20 leaves FILM 2 on COLOR 1 with its Contrast change.
    'new-film-set-keeps-changes-to-films-it-left': [
        Boot(CONTRAST_ON_FILM_2, expect=[FILM_2_LINE]),   # (the log asks one COLOR again per write: its '*' comes later)
        Boot('wait wait s1 wait wait s1 wait wait poweroff',
             expect=[FILM_2_LINE, FILM_2_CHANGED, r'^New film sets taken this power-on: 1, films changed in the last 2 of 20, '
                                     r'COLORs made from the new films 0'],
             card={'LOOKS.BIN': 'LOOKS_ONE'}),
    ],
    # #88: picking a film sets its WB mode and Kelvin in the camera (v0.28 film WB; kept as it was).
    'film-wb-mode-and-kelvin-set-on-pick': [
        Boot(f's1 wait wait {PICK_FILM_1} expect:val:107=3200 expect:val:1632=3200 s1 wait wait poweroff',
             expect=[WB_LINE('CWB 3200K')], card={'LOOKS.BIN': 'LOOKS_WB'}),
    ],
    # Separate WB shifts (2026-11-21, in place of #88's and #99's swapping): picking films leaves the camera's own WB
    # fine-tunes alone (0 here, stills and video); each film's shift is in its slot (FILM 1 A3 M2, FILM 2 G4, FILM 3 B5).
    'film-wb-shift-stays-in-the-film': [
        Boot(f's1 wait wait {PICK_FILM_1} expect:p:{SLOT1_AB}=03 expect:p:{SLOT1_GM}=fe expect:val:{CWB_AB}=0 '
             f'expect:val:{CWB_GM}=0 {PICK_NEXT_FILM} expect:p:{SLOT1_GM}=04 expect:val:{SHADE_GM}=0 '
             f'{PICK_NEXT_FILM} expect:p:{SLOT1_AB}=fb expect:val:{AUTO_AB}=0 '
             f'expect:val:{MOVIE_AUTO_AB}=0 expect:val:{MOVIE_CWB_AB}=0 s1 wait wait poweroff',
             expect=[WB_LINE('Auto')], card={'LOOKS.BIN': 'LOOKS_WB'}),
    ],
    # The photo's WB reads (7401: Auto's A-B; 34041 / 38521: the WB mode's): at the standard modes the camera's own
    # shift (A1); on FILM 3 the film's B5 in its place
    # (not A1 + B5: v0.21..v0.40 added them); on FILM 4 (no shift) none, though the camera's own Auto shift is A1.
    'photo-wb-reads-take-the-film-shift-in-place-of-the-cameras': [
        Boot(f'{STANDARD_OWN_A1} expect:cap:{{wb_get}}:7401=1 {TO_COLOR} {PAGE_TO_FILM_3} '
             f'expect:cap:{{wb_get}}:7401=-5 expect:cap:{{wb_get}}:34041=-5 expect:cap:{{wb_get}}:38521=0 '
             f'expect:val:{AUTO_AB}=1 {PICK_NEXT_FILM} expect:cap:{{wb_get}}:7401=0 {TO_STANDARD} '
             f'expect:cap:{{wb_get}}:7401=1 s1 wait wait poweroff', card={'LOOKS.BIN': 'LOOKS_WB'}),
    ],
    # The film remembers a WB Compensation changed in the super control panel (owner, 2026-11-19): A3 -> A4 there (into
    # the film; the camera's own stays 0), FILM 2 and back to FILM 1: A4 again, and FILM 1 has a '*'.
    'film-keeps-a-wb-shift-changed-in-the-panel': [
        Boot(f's1 wait wait {PICK_FILM_1} {WB_SCREEN_A_PLUS_1} expect:p:{SLOT1_AB}=04 expect:val:{CWB_AB}=0 '
             f'{PANEL_TO_PICTURE_MODE} right wait ok wait wait expect:p:{SLOT1_GM}=04 expect:p:{SLOT1_AB}=00 '
             f'{PICK_FILM_BEFORE} expect:p:{SLOT1_AB}=04 expect:val:{CWB_AB}=0 s1 wait wait poweroff',
             expect=[r'^Picture mode: COLOR 1, FILM 1\b', r'^Films with changes \(a \* in the camera\): 1$'],
             card={'LOOKS.BIN': 'LOOKS_WB'}),
    ],
    # #88: Picture Mode's WB Compensation row shows a change made in the super control panel at once (no half-press
    # between): the look's A-B is the camera's when Picture Mode opens.
    'picture-mode-row-shows-the-panel-wb-shift': [
        Boot(f's1 wait wait {PICK_FILM_1} {WB_SCREEN_A_PLUS_1} {PANEL_TO_PICTURE_MODE} expect:p:{SLOT1_AB}=04 '
             'menu wait wait s1 wait wait poweroff', card={'LOOKS.BIN': 'LOOKS_WB'}),
    ],
    # The WB Compensation row (the fine-tune screen it opens) changes the film's shift, not the camera's own.
    'picture-mode-row-wb-shift-stays-in-the-film': [
        Boot(f's1 wait wait {PICK_FILM_1} ok wait ok wait {WB_ROW_A_PLUS_1} expect:p:{SLOT1_AB}=04 '
             f'expect:val:{CWB_AB}=0 menu wait wait s1 wait wait poweroff', card={'LOOKS.BIN': 'LOOKS_WB'}),
    ],
    # #88 (bug in v0.40, om-emu): a new film set that changes the film on screen gives the camera that film's WB (mode,
    # Kelvin; its shift in its slot), and leaving the film after a power-off gives it no '*'. v0.40 left the old film's WB in the
    # camera, and leaving the film stored it into the new one with a '*'.
    'new-film-set-sets-the-film-wb': [
        Boot(f's1 wait wait {PICK_FILM_1} s1 wait wait poweroff', card={'LOOKS.BIN': 'LOOKS_WB'}),
        Boot(f'wait wait s1 wait wait expect:val:107=5000 expect:p:{SLOT1_AB}=fd expect:p:{SLOT1_GM}=01 '
             f'expect:val:{CWB_AB}=0 s1 wait wait poweroff', expect=[WB_LINE('CWB 5000K'), NO_FILM_CHANGES],
             card={'LOOKS.BIN': 'LOOKS_WB_NEW'}),
        Boot(f'wait wait s1 wait wait expect:p:{SLOT1_AB}=fd {PICK_NEXT_FILM} s1 wait wait poweroff',
             expect=[WB_LINE('Shade'), NO_FILM_CHANGES]),
    ],
    # Separate WB shifts (owner, 2026-11-21: "a half press isn't needed"; #99's cure in place of fix99-1..5): the
    # owner's four steps, no half-press between them. FILM 3 (B5): the WB screen shows B5, one step: B4 in the film,
    # the camera's own still 0. The standard modes: the screen shows the camera's own (nothing of a film given), one
    # step: A1 there, the film still B4. Back on the film: the screen shows B4, a step: B3 in the film, the camera's own
    # still A1. The standard modes again: A1.
    'wb-shift-separate-for-a-film-and-the-camera-modes': [
        Boot(f's1 wait wait {TO_STANDARD} {TO_COLOR} {PAGE_TO_FILM_3} expect:val:{AUTO_AB}=0 expect:p:{SLOT1_AB}=fb '
             f'last:{{fw_gv}} {WB_SCREEN_A_PLUS_1} expect:last:{{fw_gv}}:0=-5 expect:val:{AUTO_AB}=0 '
             f'expect:p:{SLOT1_AB}=fc {TO_STANDARD} last:{{fw_gv}} {WB_SCREEN_AGAIN_A_PLUS_1} '
             f'expect:last:{{fw_gv}}:0=none expect:val:{AUTO_AB}=1 expect:p:{SLOT1_AB}=fc {TO_COLOR} ok wait wait '
             f'{WB_SCREEN_A_PLUS_1} expect:last:{{fw_gv}}:0=-4 expect:val:{AUTO_AB}=1 expect:p:{SLOT1_AB}=fd '
             f'{TO_STANDARD} expect:val:{AUTO_AB}=1 s1 wait wait poweroff', card={'LOOKS.BIN': 'LOOKS_WB'},
             expect=[r'^Films with changes \(a \* in the camera\): 3$']),
    ],
    # The camera modes' own shift (A1) is never touched by films: through a turn to COLOR, the Picture Mode list past
    # FILM 1 (Custom WB A3 M2) to FILM 3 (B5), half-presses, a power-off on the film and the turn back.
    'camera-modes-wb-shift-untouched-by-films': [
        Boot(f'{STANDARD_OWN_A1} {TO_COLOR} {PAGE_TO_FILM_3} expect:val:{AUTO_AB}=1 expect:val:{CWB_AB}=0 '
             f'expect:val:{CWB_GM}=0 {HP} expect:val:{AUTO_AB}=1 {HP} poweroff', card={'LOOKS.BIN': 'LOOKS_WB'}),
        Boot(f'wait wait s1 wait wait expect:val:{AUTO_AB}=1 expect:p:{SLOT1_AB}=fb {TO_STANDARD} {HP} '
             f'expect:val:{AUTO_AB}=1 {TO_COLOR} {HP} expect:val:{AUTO_AB}=1 expect:p:{SLOT1_AB}=fb s1 wait wait poweroff',
             expect=[NO_FILM_CHANGES]),
    ],
    # From switch-on, nothing answers or stores a film's WB shift before the first look; afterwards the WB screen on a
    # film reads and writes it (.ext15).
    'film-wb-code-waits-for-the-first-look': [
        Boot(f'wait wait s1 wait wait {PICK_FILM_1} {WB_SCREEN_A_PLUS_1} {HP} poweroff', card={'LOOKS.BIN': 'LOOKS_WB'},
             watch=('cm_go', 'fw_gv', 'fw_sv', 'fw_dif', 'fw_ued'), hits=film_wb_code_waits_for_the_first_look),
    ],
    # #208: the WB '*' on a film means changed. FILM 3 (Auto, B5) as built: none on the panel and in the WB menu, its B5
    # still given to the menu (fw_gv). One step to A: on Auto only, the mode in use. One step back: none.
    'wb-star-on-a-film-only-while-its-shift-is-changed': [
        Boot(f's1 wait wait {PICK_FILM_3} {PANEL} {NO_INK(WB_PANEL_STAR)} last:{{fw_gv}} '
             f'{TO_WB_MENU} expect:last:{{fw_gv}}:0=-5 {WB_MENU_NO_STAR} {STEP_A} expect:p:{SLOT1_AB}=fc '
             f'{PANEL} {INK(WB_PANEL_STAR)} {WB_MENU_AGAIN} {WB_MENU_AUTO_STAR} {STEP_B} '
             f'expect:p:{SLOT1_AB}=fb {PANEL} {NO_INK(WB_PANEL_STAR)} {WB_MENU_AGAIN} '
             f'{WB_MENU_NO_STAR} poweroff', card={'LOOKS.BIN': 'LOOKS_WB'}),
    ],
    # #208: G-M alone counts, on the mode in use whatever its place in the list: FILM 2 (Shade, G4) none, at G5 on Shade only.
    'wb-star-for-a-g-m-change-on-the-mode-in-use': [
        Boot(f's1 wait wait {PICK_FILM_1} {PICK_NEXT_FILM} {PANEL} {TO_WB_MENU} {WB_MENU_NO_STAR} {SHADE_STEP_G} '
             f'expect:p:{SLOT1_GM}=05 expect:p:{SLOT1_AB}=00 {PANEL} {WB_MENU_AGAIN} {INK(WB_ROW_STAR, WB_LIST_STARS[2])} '
             f'{NO_INK(*WB_LIST_STARS[:2], *WB_LIST_STARS[3:])} poweroff', card={'LOOKS.BIN': 'LOOKS_WB'}),
    ],
    # #208: a COLOR without a film compares with 0: none, then A1 on Auto only.
    'wb-star-on-a-color-without-a-film': [
        Boot(f's1 wait wait {PANEL} {NO_INK(WB_PANEL_STAR)} {TO_WB_MENU} {WB_MENU_NO_STAR} {STEP_A} '
             f'{PANEL} {INK(WB_PANEL_STAR)} {WB_MENU_AGAIN} {WB_MENU_AUTO_STAR} poweroff'),
    ],
    # #208: the shooting screen's WB Auto, which the screen shows for one drawing after a pick, so one check each:
    # no '*' on an unchanged film though the camera's own shift is A1, one on the film changed by a step.
    'wb-star-on-the-shooting-screen': [
        Boot(f'{STANDARD_OWN_A1} {TO_COLOR} {PAGE_TO_FILM_3} {NO_INK(WB_LIVE_STAR)} {PANEL} '
             f'{TO_WB_MENU} {STEP_A} {INK(WB_LIVE_STAR)} poweroff', card={'LOOKS.BIN': 'LOOKS_WB'}),
    ],
    # #208: films from camera memory at the power-on, FILM 3 changed by a step before any half-press: the '*' is on the
    # shooting screen and the panel at once (camera, 2026-12-21, flashed build: none). The log names the shifts and the answer.
    'wb-star-before-the-first-half-press': [
        Boot(f's1 wait wait {PICK_FILM_3} {HP} poweroff', card={'LOOKS.BIN': 'LOOKS_WB'}),
        Boot(f'wait wait wait {PANEL} {NO_INK(WB_PANEL_STAR)} {TO_WB_MENU} {STEP_A} {INK(WB_LIVE_STAR)} {PANEL} '
             f'{INK(WB_PANEL_STAR)} {HP} poweroff',
             expect=[r'^WB star: A-B -4, G-M 0; film A-B -5, G-M 0; changed yes; last on a screen: yes']),
    ],
    # #208: the camera's own A1 gives an unchanged film no '*' on the panel; on the camera's own picture mode it shows
    # there and, in the WB menu, on Auto only, as on stock firmware.
    'wb-star-of-the-camera-modes-not-on-a-film': [
        Boot(f'{STANDARD_OWN_A1} {TO_COLOR} {PAGE_TO_FILM_3} {PANEL} {NO_INK(WB_PANEL_STAR)} menu wait wait '
             f'{TO_STANDARD} {PANEL} {INK(WB_PANEL_STAR)} {TO_WB_MENU} {WB_MENU_AUTO_STAR} poweroff',
             card={'LOOKS.BIN': 'LOOKS_WB'}),
    ],
    # #208: Natural straight after films with a shift, its own shifts 0: none.
    'wb-star-none-on-natural-after-films': [
        Boot(f's1 wait wait {PICK_FILM_3} {TO_STANDARD} {PANEL} {NO_INK(WB_PANEL_STAR)} '
             f'{TO_WB_MENU} {WB_MENU_NO_STAR} poweroff', card={'LOOKS.BIN': 'LOOKS_WB'}),
    ],
    # #208: in video the panel keeps the camera's own '*' (its own A1), with an unchanged film on COLOR 1.
    'wb-star-on-the-video-panel-as-stock': [
        Boot(f'{STANDARD_OWN_A1} {TO_COLOR} {PAGE_TO_FILM_3} {HP} poweroff', card={'LOOKS.BIN': 'LOOKS_WB'}),
        Boot(f'wait wait s1 wait wait {PANEL} {INK(WB_PANEL_STAR)} poweroff', photo_switch=PHOTO_SWITCH_VIDEO),
    ],
    # borders: the Border row steps -5..+5 (2026-11-18: - black, + white; right / left, no step past either end) into
    # COLOR 1's slot +50, and the value is kept over a power-off (saved at the half-press).
    'border-row-minus-5-to-5-kept': [
        Boot(f's1 wait wait {OPEN_BORDER}' + ' right wait' * 7 + ' expect:p:82=05 left wait left wait expect:p:82=03'
             ' menu wait wait s1 wait wait poweroff'),
        Boot(f'wait wait s1 wait wait expect:p:82=03 {OPEN_BORDER}' + ' left wait' * 10 + ' expect:p:82=fb'
             ' right wait right wait expect:p:82=fd menu wait wait s1 wait wait poweroff'),
        Boot(f'wait wait s1 wait wait expect:p:82=fd {OPEN_BORDER}' + ' right wait' * 3 + ' expect:p:82=00'
             ' menu wait wait s1 wait wait poweroff'),
    ],
    # border preview: a black Border (-3) gets the same frame line as a white one (+3), and Border 0 none.
    'border-preview-on-for-black': [
        Boot(f's1 wait wait {BORDER_LINE_OFF} {BORDER_TO_M3} {BORDER_LINE_ON} {BORDER_FROM_M3} {BORDER_LINE_OFF} poweroff'),
    ],
    # border-dial-direction: the rear and front dials step Border as they step Contrast (rear +1 up, front +1 down).
    'border-dial-steps-as-contrast': [Boot(DIAL_AS_CONTRAST)],
    # dial direction: the rear and front dials step Glow, Halation, Split Tone Balance and Film Grain as Contrast.
    'glow-dial-steps-as-contrast': [Boot(GLOW_DIAL)],
    'corrections-page-vignette-and-noise-filter': [Boot(CORRECTIONS_PAGE)],
    'corrections-page-reads-its-colour': [Boot(CORRECTIONS_COLOR_2)],
    'glow-page-one-slider': [Boot(GLOW_PAGE)],
    'row-pages-on-the-camera-slider-band': [Boot(ROW_BAND)],
    'row-pages-paint-their-own-band': [Boot(OWN_BAND)],
    'row-page-title-drawn-by-the-camera': [Boot(CAM_TITLE)],
    'row-pages-band-edge-to-edge': [Boot(EDGE_BAND)],
    'row-page-title-and-note-at-the-camera-place': [Boot(CAM_PLACE)],
    'bar-hints-drawn-by-the-camera': [Boot(CAM_HINT)],
    'glow-page-has-no-live-view-note': [Boot(GLOW_NO_NOTE)],
    'row-pages-rows-fill-the-band': [Boot(ROWS_FILL)],
    'channel-swap-cell-as-the-camera-cells': [Boot(SWAP_CELL)],
    'row-page-notes-small': [Boot(SMALL_NOTE)],
    'curve-page-titles-over-the-key': [Boot(CURVE_TITLE_LEFT)],
    'glow-page-as-contrast': [Boot(GLOW_CONTRAST)],
    'slider-knob-as-the-cameras': [Boot(KNOB_AS_CAMERA)],
    'slider-end-knob-on-line-end': [Boot(SLIDER_ENDS)],
    'row-page-dial-signs-the-cameras-pictures': [Boot(ROW_DIAL_SIGNS)],
    'glow-title-sign-and-plus-minus-zero': [Boot(GLOW_TITLE)],
    'corrections-vignette-clear-of-the-bottom': [Boot(VIGNETTE_CLEAR)],
    'row-pages-text-centred-on-the-bars': [Boot(ROWS_ON_BARS)],
    'curve-page-keys-at-the-left': [Boot(KEYS_LEFT)],
    'choice-page-title-box-kept': [Boot(TITLE_BOX_KEPT)],
    'halation-dial-steps-as-contrast': [Boot(HALATION_DIAL, expect=[RADIUS_LINE('Tight')])],
    'split-tone-balance-dial-steps-as-contrast': [Boot(BALANCE_DIAL)],
    'grain-dial-steps-as-contrast': [Boot(GRAIN_DIAL, expect=[GRAIN_LINE('1 Fine')])],
    # #127 band: Border +3 paints the picture's outer 26 px white on the shooting screen, -3 black with a gray outer edge.
    'border-band-white-at-plus': [Boot(f's1 wait wait {BAND_OFF} {BORDER_TO_3} {BAND_WHITE} poweroff')],
    # The shipped frame line (layer 1, index 125) at the band's inner edge is painted clear while the band shows.
    'border-band-hides-the-thin-line': [Boot(f's1 wait wait {BORDER_TO_3} {BAND_NO_THIN_LINE} poweroff')],
    # The thirds lines divide the picture inside the band (76..824, 26..574 at Border 3): x 324 / 575, y 207 / 391. They
    # end at the band: it is solid where a line crossed it (x 60 / 840, y 10). The thin line stays hidden.
    'border-band-grid-lines-scaled-into-the-band': [
        Boot(f's1 wait wait {BORDER_TO_3} {GRID_THIRDS} expect:pxy:324,300,20,32 expect:pxy:450,207,20,32 '
             f'expect:pxy:60,207,200,255 expect:pxy:840,207,200,255 expect:pxy:324,10,200,255 {BAND_NO_THIN_LINE} poweroff')],
    'border-band-black-at-minus': [Boot(f's1 wait wait {BORDER_TO_M3} {BAND_BLACK} poweroff')],
    'border-band-black-outline': [Boot(f's1 wait wait {BORDER_TO_M3} {BAND_OUTLINE} poweroff')],
    # The band covers the picture's last column (x1) as it does its last row: the camera's edge line sits on x1, so
    # the right outline showed 2 px plus the line beside it, the left 1 px plus the line on it (rear 4:3: x 850)
    'border-band-covers-the-last-column': [Boot(f's1 wait wait {BORDER_TO_M3} expect:pxy:850,300,50,115 poweroff')],
    'border-band-black-no-inner-line': [Boot(f's1 wait wait {BORDER_TO_M3} {BAND_NO_INNER} poweroff')],
    'border-band-off-at-0': [Boot(f's1 wait wait {BORDER_TO_3} {BAND_WHITE} {BORDER_TO_0} {BAND_OFF} poweroff')],
    # thirds shown: the grid's value is stock again at Border 0, so the line lookup finds its record and the band's
    # rebuild never ran (the old black band stayed, camera 2026-12-10)
    'border-band-off-at-0-with-a-grid': [
        Boot(f's1 wait wait {GRID_THIRDS} {BORDER_TO_M3} {BAND_BLACK} {BORDER_FROM_M3} {BAND_OFF} poweroff')],
    'border-band-waits-for-the-first-half-press': [
        Boot(f's1 wait wait {BORDER_TO_3} poweroff'),
        Boot(f'wait wait {BAND_OFF} s1 wait wait {BAND_WHITE} poweroff'),
    ],
    'border-band-not-in-video': [
        Boot(f's1 wait wait {BORDER_TO_3} poweroff'),
        Boot(f'wait wait s1 wait wait {BAND_OFF_VIDEO} poweroff', photo_switch=PHOTO_SWITCH_VIDEO),
    ],
    # #207: no band on a screen without the live picture. The rear super control panel with the monitor in its normal
    # position is open at live view's own GUI state, and its left grid line drew the band over it.
    'border-band-not-on-the-rear-control-panel': [
        Boot(f's1 wait wait {BORDER_TO_3} {BAND_WHITE} {MONITOR_IN_PLACE} {BAND_AREA_DARK} poweroff')],
    'border-band-back-after-the-rear-control-panel': [
        Boot(f's1 wait wait {BORDER_TO_3} {MONITOR_IN_PLACE} {MONITOR_SELFIE} {BAND_WHITE} poweroff')],
    # The reported screen (camera 2026-12-18: a pink band, the menu color's index 6).
    # No power-off: om-emu's does not end from here, with the Wi-Fi request unanswered.
    'border-band-not-on-device-connection': [
        Boot(f's1 wait wait {BORDER_TO_3} {BAND_WHITE} {TAP_DEVICE_CONNECTION} {BAND_AREA_DARK}')],
    # The first-time page of the same icon, at its own GUI state. The band was never on it: a guard.
    'border-band-not-on-connection-setup': [
        Boot(f's1 wait wait {BORDER_TO_3} {BAND_WHITE} {TAP_WIFI} {BAND_AREA_DARK} menu wait wait {BAND_WHITE} poweroff')],
    'border-band-not-on-playback': [
        Boot(f's1 wait wait {BORDER_TO_3} {BAND_WHITE} play wait wait {BAND_AREA_DARK} play wait wait {BAND_WHITE} poweroff')],
    # The live-view strip of direct settings keeps the band (GUI state 0x0405, panel 491).
    'border-band-on-the-direct-settings': [
        Boot(f's1 wait wait {BORDER_TO_3} right wait expect:gui:ID_ST_MENU_DIRECT {BAND_WHITE} poweroff')],
    # the bottom info bar's glyphs stay on top of the band: a bright and a black glyph pixel keep their luma at +3.
    'border-band-under-the-overlay': [Boot(f's1 wait wait {BAND_GLYPHS} {BORDER_TO_3} {BAND_GLYPHS} poweroff')],
    # #127 swatches: the Border row's slider ends in Shading's layout, a black box under '-' and a white one under '+';
    # Shading keeps its own pictures after the Border row was open.
    'border-swatch-minus-black': [Boot(f's1 wait wait {OPEN_BORDER} wait wait {SWATCH_MINUS} poweroff')],
    'border-swatch-solid-over-the-band': [Boot(f's1 wait wait {BORDER_TO_3} {OPEN_BORDER} wait wait expect:pxy:76,576,80,90 poweroff')],
    'border-swatch-plus-white': [Boot(f's1 wait wait {OPEN_BORDER} wait wait {SWATCH_PLUS} poweroff')],
    'no-swatch-on-other-rows': [
        Boot(f's1 wait wait {OPEN_BORDER} wait wait menu wait wait s1 wait wait ok wait ok wait {PM_DOWN("Sharpness")} '
             f'wait wait {NO_SWATCH} poweroff'),
    ],
    # #127 band on the COLOR / FILM page (the Border row open over live view): drawn at page open, redrawn per step.
    'border-band-on-editor-page': [Boot(f's1 wait wait {BORDER_TO_3} {OPEN_BORDER} wait {PAGE_BAND_3} poweroff')],
    'border-band-on-profile-open': [
        Boot(f's1 wait wait {BORDER_TO_3} ok wait ok wait wait {PAGE_BAND_TOP} down wait down wait {PAGE_BAND_TOP} poweroff')],
    'border-band-not-on-the-menu': [
        Boot(f's1 wait wait {BORDER_TO_3} ok wait ok wait wait {PAGE_BAND_3} menu wait wait expect:pxy:60,560,0,120 poweroff')],
    'border-band-wider-step-clears-nothing': [
        Boot(f's1 wait wait {BORDER_TO_3} {OPEN_BORDER} wait count:{{bz_both}}:* right wait {PAGE_BAND_4} expect:count:{{bz_both}}=1 poweroff')],
    'border-band-wider-step-draws-only-the-strip': [
        Boot(f's1 wait wait {BORDER_TO_3} {OPEN_BORDER} wait count:{{bz_cpu}}:32 right wait {PAGE_BAND_4} expect:count:{{bz_cpu}}=0 poweroff')],
    # stock's full layer-0 clear on the page goes round the band, so the band never leaves the screen for a frame (at
    # viewfinder Style 3 a press past -5 / +5 flickered, camera 2026-12-09; om-emu clears at page open). The clear's
    # own call clears only inside the band (Border 3 on 3:2: the band 50,0 800 x 599, B 26), and the band is there.
    'border-band-page-clear-goes-round-the-band': [
        Boot(f's1 wait wait {BORDER_TO_3} hit:610f74e6:d0=76,d1=26,a1=749 {OPEN_BORDER} wait {PAGE_BAND_3} expect:hit poweroff')],
    'border-band-redraws-on-step': [
        Boot(f's1 wait wait {BORDER_TO_3} {OPEN_BORDER} wait {PAGE_NOT_4} right wait {PAGE_BAND_4} poweroff'),
    ],
    'border-band-editor-black-at-minus': [
        Boot(f's1 wait wait {BORDER_TO_3} {OPEN_BORDER} wait' + ' left wait' * 6 + f' {PAGE_BLACK_3} poweroff'),
    ],
    'border-band-editor-off-at-0': [
        Boot(f's1 wait wait {BORDER_TO_3} {OPEN_BORDER} wait' + ' left wait' * 3 + f' {PAGE_OFF} poweroff'),
    ],
    'border-band-film-page': [
        Boot(f's1 wait wait {PICK_FILM_1} s1 wait wait {BORDER_TO_3} {OPEN_BORDER} wait {PAGE_BAND_3} poweroff'),
    ],
    # border preview: the frame line is there at Border 3 and gone at Border 0 (and not there before the Border).
    'border-preview-on-at-3-off-at-0': [
        Boot(f's1 wait wait {BORDER_LINE_OFF} {BORDER_TO_3} {BORDER_LINE_ON} {BORDER_TO_0} {BORDER_LINE_OFF} poweroff'),
    ],
    # #127: after a power-off and the first half-press the band stays on: it once sat in one of layer 0's two
    # alternating buffers and blinked (camera 2026-12-08).
    'border-band-steady-after-power-on': [
        Boot(f's1 wait wait {BORDER_TO_3} {BAND_WHITE} s1 wait wait poweroff'),
        Boot(f'wait wait s1 wait wait' + f' wait expect:pxy:200,12,250,255 {BAND_WHITE}' * 8 + ' poweroff'),
    ],
    # #127: the viewfinder sets OSD1-3 to level 89 (VSC PLANC 0xb2, 70 %), which made the band see-through there
    # (camera 2026-12-09). OSD1, the band's plane, keeps the full level (0x100); OSD2 / OSD3 keep the camera's.
    # #127: the camera's other level write (0x6020dc80, at power-on and after playback) puts the setter's stored
    # viewfinder level (89) on OSD1 too, past bz_osd1 (see-through after a power-on at the viewfinder, camera 2026-12-10)
    'border-band-solid-in-the-viewfinder-after-playback': [
        Boot(f's1 wait wait {OPEN_BORDER} menu wait wait play wait wait play wait wait s1 wait wait '
             f'expect:mem:{EVF_OSD_PLANC:x}=00010000b2000000b2000000 poweroff', env=(('DEVICE', 'evf'),)),
    ],
    'border-band-solid-in-the-viewfinder': [
        Boot(f's1 wait wait {OPEN_BORDER} menu wait wait s1 wait wait expect:mem:{EVF_OSD_PLANC:x}=00010000b2000000b2000000 '
             'poweroff', env=(('DEVICE', 'evf'),)),
    ],
    # hsl-swatches: the viewfinder's GUI is 100 px narrower than the rear screen's: the curve graph and the Color Mix
    # wheel stay inside their page box (80 px left of the rear's), and the H/S/L and Split Tone hints stay clear of the
    # left column (the shot is the 800 x 600 GUI x 1.28)
    'graphs-and-bar-hints-in-the-viewfinder': [
        Boot('s1 ok ok wait down wait expect:ink:586,568,602,584 expect:noink:990,140,1020,540 '
             'down wait main+1 wait main+1 wait expect:noink:150,595,200,630 expect:ink:205,595,270,630 '
             'down wait main+1 wait main+1 wait main+1 wait expect:noink:142,595,178,630 expect:ink:184,595,250,630 '
             'down wait expect:noink:975,220,1020,550 expect:ink:765,235,805,280 poweroff', env=(('DEVICE', 'evf'),)),
    ],
    # #127: at viewfinder Styles 1 / 2 OSD1 is not scaled as the grid's layer is, and the band sat 13 px inside the
    # picture (camera 2026-12-09). 16:9 at Style 1: the picture is x 1..1022, y 59..633 (the stock frame line).
    'border-band-viewfinder-style-1-at-the-edges': [
        Boot(f's1 wait wait {BORDER_TO_3} {PICK_ASPECT(1)} poweroff'),
        Boot(f's1 wait wait {EVF_STYLE(1)} wait expect:pxy:4,300,200,255 expect:pxy:512,62,200,255 '
             'expect:pxy:1019,300,200,255 expect:pxy:512,630,200,255 poweroff', env=(('DEVICE', 'evf'),)),
    ],
    # Style 1, the eye moved from the rear screen to the viewfinder: the band moves out to the picture's edges; back on
    # the rear screen it is where it was (the left band x 0..23).
    'border-band-viewfinder-style-1-after-the-eye-moves': [
        Boot(f's1 wait wait {BORDER_TO_3} {PICK_ASPECT(1)} poweroff'),
        Boot(f's1 wait wait {EVF_STYLE(1)} poweroff', env=(('DEVICE', 'evf'),)),
        Boot('s1 wait wait eye wait wait expect:pxy:4,300,200,255 expect:pxy:1019,300,200,255 '
             'tft wait wait expect:pxy:16,240,200,255 expect:pxy:24,240,0,20 poweroff'),
    ],
    # Style 1, the eye moved to the viewfinder: the grid's first line (x 364, rows 30..661) is at the viewfinder's
    # place at once. It was at the rear screen's (x 368, rows 43..650) until the band's next draw, so the camera's later
    # redraws of parts of the line showed it broken and offset (camera 2026-12-10).
    'border-band-grid-lines-follow-the-eye-at-once': [
        Boot(f's1 wait wait {GRID_THIRDS} {BORDER_TO_3} poweroff'),
        Boot(f's1 wait wait {EVF_STYLE(1)} poweroff', env=(('DEVICE', 'evf'),)),
        Boot('s1 wait wait eye expect:mem:{bl_r}=6c011e006c019502 poweroff'),
    ],
    # Viewfinder Style 1, Border 5: the thirds grid's horizontal lines stop at the band's inner edge, not across it.
    'border-band-viewfinder-style-1-grid-lines-stop-at-the-band': [
        Boot(f's1 wait wait {GRID_THIRDS} {BORDER_TO_3} {OPEN_BORDER} right wait right wait expect:p:82=05 menu wait wait s1 wait wait poweroff'),
        Boot(f's1 wait wait {EVF_STYLE(1)} wait expect:pxy:80,232,200,255 expect:pxy:940,232,200,255 expect:pxy:80,460,200,255 expect:pxy:940,460,200,255 poweroff',
             env=(('DEVICE', 'evf'),)),
    ],
    # Style 1 at 4:3, Border 5: the band is 50 px there (48 was the cap, camera 2026-12-09) and shows, x 62..958.
    # It covers the picture's last rows, 690 and 691 (a 2 px gap under the band: camera 2026-12-10).
    'border-band-viewfinder-style-1-border-5': [
        Boot(f's1 wait wait {BORDER_TO_3} {OPEN_BORDER} right wait right wait expect:p:82=05 menu wait wait s1 wait wait poweroff'),
        Boot(f's1 wait wait {EVF_STYLE(1)} wait expect:pxy:70,300,200,255 expect:pxy:950,300,200,255 '
             f'expect:pxy:512,690,200,255 expect:pxy:512,691,200,255 poweroff',
             env=(('DEVICE', 'evf'),)),
    ],
    # The frame line's stand-in pixel (bz_nol) is band-coloured inside the band: as a clear pixel at the band's
    # unwidened corner it left a see-through hole in the black band at Styles 1 / 2 (om-emu 2026-12-10, 4:3 x 62 y 13)
    'border-band-viewfinder-style-1-no-hole-at-the-corner': [
        Boot(f's1 wait wait {GRID_THIRDS} {BORDER_TO_M3} poweroff'),
        Boot(f's1 wait wait {EVF_STYLE(1)} wait scene:on wait wait expect:pxy:62,13,0,5 expect:pxy:61,13,0,5 poweroff',
             env=(('DEVICE', 'evf'),)),
    ],
    # #127: stock's full layer-0 clear in live view (the info bar shares layer 0 at Styles 1 / 2) puts the band back on
    # itself (bz_lvt), not only at the next frame-line draw: on the camera the band sometimes stayed off after a
    # power-on at the viewfinder. om-emu draws the frame line after each clear, so this checks the redraw runs.
    'border-band-back-after-a-live-view-clear': [
        Boot(f's1 wait wait {BORDER_TO_M3} {EVF_STYLE(1)} poweroff', env=(('DEVICE', 'evf'),)),
        Boot(f's1 wait wait count:{{bz_lvt}}:* menu wait wait menu wait wait wait expect:count:{{bz_lvt}}=1 '
             'expect:pxy:65,300,0,5 poweroff', env=(('DEVICE', 'evf'),)),
    ],
    # A band at another rect than the one drawn last clears the last one first: after the eye moves, the band can draw
    # once with the other display's rect (camera 2026-12-09; om-emu clears layer 0 there itself). A wider Border is
    # another rect; the same band, drawn on, is not.
    'border-band-clears-the-last-band-at-another-rect': [
        Boot(f's1 wait wait {BORDER_TO_3} count:{{bz_swp}}:* {OPEN_BORDER} right wait menu wait wait s1 wait wait '
             f'expect:count:{{bz_swp}}=2 count:{{bz_swp}}:* s1 wait wait expect:count:{{bz_swp}}=0 poweroff')],
    # The same at Style 3 stays where it was: the left band x 0..24, the picture beside it.
    'border-band-viewfinder-style-3-unchanged': [
        Boot(f's1 wait wait {BORDER_TO_3} {PICK_ASPECT(1)} poweroff'),
        Boot('s1 wait wait wait expect:pxy:10,300,200,255 expect:pxy:40,300,0,20 poweroff', env=(('DEVICE', 'evf'),)),
    ],
    # border preview: after a power-off the line waits for the first half-press (the start-up rule), then shows.
    'border-preview-waits-for-the-first-half-press': [
        Boot(f's1 wait wait {BORDER_TO_3} {BORDER_LINE_ON} s1 wait wait poweroff'),
        Boot(f'wait wait {BORDER_LINE_OFF} s1 wait wait {BORDER_LINE_ON} poweroff'),
    ],
    # border preview: video keeps its grid as it is (no line with Border 3 on the look, after a half-press).
    'border-preview-not-in-video': [
        Boot(f's1 wait wait {BORDER_TO_3} {BORDER_LINE_ON} s1 wait wait poweroff'),
        Boot(f'wait wait s1 wait wait {BORDER_LINE_OFF_VIDEO} poweroff', photo_switch=PHOTO_SWITCH_VIDEO),
    ],
    # screen info: unticking Shooting Mode on Information 1 saves the mask in M and the mode icon goes after the half-press.
    # #114 fix114-2: a COLOR 1 / COLOR 3 tick left in ART BKT (from an older build) is cleared at the half-press, both
    # its copies (35668 and the mirror 63521); the rows without a tick stay untouched.
    'art-bkt-color-tick-cleared-at-half-press': [
        Boot(f'wait wait poke:{ABKT_TICK(ABKT_COLOR1):x}=01000000 poke:{ABKT_TICK(ABKT_COLOR1 + 2):x}=01000000 '
             f'poke:62959a43=01 poke:62959a45=01 s1 wait wait '
             f'expect:mem:{ABKT_TICK(ABKT_COLOR1):x}={"00" * 16} '
             f'expect:mem:62959a43=00000000 expect:mem:{ABKT_TICK(0x19c):x}=01000000 poweroff'),
    ],
    # #114 fix114-2: the ART BKT Setting list has no COLOR 1-4 rows: its 36th row (where COLOR 1 was) is Color Creator,
    # and OK there ticks Color Creator, not a COLOR (beta3: COLOR 1).
    'art-bkt-list-skips-color-profiles': [
        Boot(f's1 wait wait {ABKT_LIST}' + ' down wait' * 35 + f' ok wait'
             f' expect:mem:{ABKT_TICK(ABKT_CREATOR):x}=01000000 expect:mem:{ABKT_TICK(ABKT_COLOR1):x}=00000000'
             f'{ABKT_OUT} poweroff'),
    ],
    'screen-info-hides-a-ticked-off-item': [
        Boot(f's1 wait wait {SI_MODE_ON} {SI_HIDE_MODE} {SI_MASK1} s1 wait wait {SI_MODE_OFF} poweroff'),
    ],
    # screen info: after a power-off the choice is kept, and nothing of ours runs before the first half-press (the
    # start-up rule): the record is not even read (si_ok 0) and the icon is there until the half-press.
    'screen-info-waits-for-the-first-half-press': [
        Boot(f's1 wait wait {SI_HIDE_MODE} {SI_MASK1} s1 wait wait poweroff'),
        Boot(f'wait wait {SI_MASK1} expect:mem:{{si_ok}}=00 {SI_MODE_ON} s1 wait wait {SI_MODE_OFF} poweroff'),
    ],
    # screen info s3: a split row hides only its own part: Exposure Level Meter unticked hides the meter, and the
    # exposure value (still under Exposure Comp.) stays.
    'screen-info-meter-row-keeps-the-value': [
        Boot(f's1 wait wait {SI_METER_ON} {SI_EV_ON} {SI_HIDE_METER} expect:mem:6295c70c=00800000 s1 wait wait '
             f'{SI_METER_OFF} {SI_EV_ON} poweroff'),
    ],
    # screen info rt1: Remaining Movie Time unticked hides the movie time left, and the shots left stay.
    'screen-info-movie-time-row-keeps-shots-left': [
        Boot(f's1 wait wait {SI_SHOTS_ON} {SI_TIME_ON} {SI_HIDE_MOVIE_TIME} expect:mem:6295c70c=00000200 s1 wait wait '
             f'{SI_TIME_OFF} {SI_SHOTS_ON} poweroff'),
    ],
    # screen info rt1: Remaining Files unticked hides the shots left, and the movie time left stays.
    'screen-info-remaining-files-keeps-movie-time': [
        Boot(f's1 wait wait {SI_SHOTS_ON} {SI_TIME_ON} {SI_HIDE_FILES} expect:mem:6295c70c=00100000 s1 wait wait '
             f'{SI_SHOTS_OFF} {SI_TIME_ON} poweroff'),
    ],
    # screen info: video keeps its screen as it is (the movie mode icon stays with Shooting Mode unticked).
    'screen-info-not-in-video': [
        Boot(f's1 wait wait {SI_HIDE_MODE} {SI_MASK1} s1 wait wait poweroff'),
        Boot(f'wait wait s1 wait wait {SI_MODE_ON_VIDEO} poweroff', photo_switch=PHOTO_SWITCH_VIDEO),
    ],
    # crop built-in 1 (2026-12-17): the camera saves XPan (Image Aspect 6) as itself, in both of its copies in store M
    # (until then: 16:9 + our tag, and the crop put back after start-up: #83, #105, xs1), and starts in it with its own
    # settings load: 6 before any half-press, and after one.
    'crop-xpan-saved-as-itself': [
        Boot(f's1 wait wait {PICK_ASPECT(6)} s1 wait wait poweroff', expect=[CROP_NOW(6)], saved=CROP_SAVED(6)),
        Boot(f'wait wait {CROP_ASPECT_IS(6)} expect:mem:62952b58=06 s1 wait wait {CROP_ASPECT_IS(6)} poweroff',
             expect=[CROP_NOW(6)], saved=CROP_SAVED(6)),
    ],
    # crop83-2 / built-in 1: several power cycles in a row, with and without a half-press: XPan kept (boots 2..4), then
    # 21:9 (boot 5) and 5:4 (boot 6, 5:4 not 4:3), each saved as itself.
    'crop-xpan-21-9-5-4-kept-over-power-cycles': [
        Boot(f's1 wait wait {PICK_ASPECT(6)} s1 wait wait poweroff', expect=[CROP_NOW(6)]),
        Boot(f'wait wait {CROP_ASPECT_IS(6)} poweroff'),
        Boot(f'wait wait {CROP_ASPECT_IS(6)} s1 wait wait {CROP_ASPECT_IS(6)} poweroff'),
        Boot(f'wait wait {CROP_ASPECT_IS(6)} poweroff', saved=CROP_SAVED(6)),
        Boot(f'wait wait {CROP_ASPECT_IS(6)} {SCP_ASPECT(1)} {CROP_ASPECT_IS(7)} poweroff', saved=CROP_SAVED(7)),
        Boot(f'wait wait {CROP_ASPECT_IS(7)} {SCP_ASPECT(-2)} {CROP_ASPECT_IS(5)} poweroff', saved=CROP_SAVED(5)),
        Boot(f'wait wait {CROP_ASPECT_IS(5)} s1 wait wait {CROP_ASPECT_IS(5)} poweroff', expect=[CROP_NOW(5)]),
    ],
    # #105 / xs1 (the owner's camera: XPan set, the shutter half-pressed while the camera starts -> 16:9 for the power-on):
    # with the crop saved as itself there is nothing to put back, so a half-press as the first thing keeps XPan.
    'crop-kept-after-a-half-press-at-start-up': [
        Boot(f's1 wait wait {PICK_ASPECT(6)} s1 wait wait poweroff', expect=[CROP_NOW(6)]),
        Boot(f's1 wait wait {CROP_ASPECT_IS(6)} s1 wait wait {CROP_ASPECT_IS(6)} poweroff', expect=[CROP_NOW(6)],
             saved=CROP_SAVED(6)),
    ],
    # #105: a custom mode keeps its own ratio: C1 assigned with 16:9, XPan picked in P; a live turn to C1 gives C1's 16:9,
    # and P keeps XPan.
    'crop-custom-mode-ratio-kept-after-start-up': [
        Boot(f's1 wait wait {PICK_ASPECT(1)} s1 wait wait {CROP_ASPECT_IS(3)} {ASSIGN_C1} {SCP_ASPECT(5)} '
             f'{CROP_ASPECT_IS(6)} s1 wait wait poweroff'),
        Boot(f's1 wait wait {CROP_ASPECT_IS(6)} {live_turn(MODE_DIAL_C1)} {CROP_ASPECT_IS(3)} wait wait wait wait wait '
             f'{CROP_ASPECT_IS(3)} s1 wait wait {CROP_ASPECT_IS(3)} poweroff'),
    ],
    # crop built-in 1: a custom mode can hold a crop, as one of the camera's own ratios: XPan picked, C1 assigned with it;
    # started on C1, the camera is in XPan.
    'crop-custom-mode-keeps-a-crop': [
        Boot(f's1 wait wait {PICK_ASPECT(6)} s1 wait wait {CROP_ASPECT_IS(6)} {ASSIGN_C1} s1 wait wait poweroff'),
        Boot(f'wait wait {CROP_ASPECT_IS(6)} s1 wait wait {CROP_ASPECT_IS(6)} poweroff', mode_dial=MODE_DIAL_C1),
    ],
    # crop built-in, SD card build (crop.s cr_sdr): after a start without our code the card code sets the crop again
    # once; a full firmware start (cr_sdl 0: only CADUCEUS.BIN's word table sets it) leaves it alone: XPan saved, the
    # full build started, nothing set again, decided "full firmware" (2) at Image Aspect 6, the crop kept. (The SD
    # start itself: sdcard41_test.py.)
    'crop-full-start-not-set-again': [
        Boot(f's1 wait wait {PICK_ASPECT(6)} s1 wait wait poweroff', expect=[CROP_NOW(6)]),
        Boot(f'wait wait s1 wait wait expect:mem:{{cr_sdw}}=02 expect:mem:{{cr_sda}}=06 expect:mem:{{cr_sdn}}=00000000 {CROP_ASPECT_IS(6)} '
             f'poweroff', expect=[CROP_NOW(6)]),
    ],
    # crop83-2: a ratio the user picks from a crop stays, even the crop's base (16:9 from XPan), and is saved as it is.
    'crop-user-pick-after-start-up-kept': [
        Boot(f's1 wait wait {PICK_ASPECT(6)} s1 wait wait poweroff', expect=[CROP_NOW(6)]),
        Boot(f'wait wait {CROP_ASPECT_IS(6)} {SCP_ASPECT(-5)} {CROP_ASPECT_IS(3)} wait wait wait {CROP_ASPECT_IS(3)} '
             f's1 wait wait {CROP_ASPECT_IS(3)} poweroff', expect=[CROP_NOW(3)], saved=CROP_SAVED(3)),
    ],
    # crop built-in 1: switched on in video with XPan saved (the movie side has its own ratio rules, which know no crop):
    # no fault, and the stills ratio is still XPan when the camera comes back to photo. om-emu sets the switch only after
    # its start-up, so this is the switch's later path, not a cold start in video (camera-only).
    'crop-saved-crop-through-video': [
        Boot(f's1 wait wait {PICK_ASPECT(6)} s1 wait wait poweroff', expect=[CROP_NOW(6)]),
        Boot('wait wait wait wait poweroff', photo_switch=PHOTO_SWITCH_VIDEO, saved=CROP_SAVED(6)),
        Boot(f'wait wait {CROP_ASPECT_IS(6)} s1 wait wait {CROP_ASPECT_IS(6)} poweroff', expect=[CROP_NOW(6)]),
    ],
    # crop modes: a stock ratio (16:9) is saved as it is and nothing is set at the first half-press.
    'crop-stock-ratio-left-alone': [
        Boot(f's1 wait wait {PICK_ASPECT(1)} s1 wait wait poweroff', expect=[CROP_NOW(3)], saved=CROP_SAVED(3)),
        Boot(f'wait wait {CROP_ASPECT_IS(3)} s1 wait wait poweroff', expect=[CROP_NOW(3)]),
    ],
    # crop round 2: the live view display set-up's picture area (rear screen, id 6 = XPan: 900 x 332) and the AF point
    # grid have rows for the crops: XPan / 21:9 take 16:9's grids (39 x 19, coarse 19 x 9), 5:4 takes 4:3's (39 x 27,
    # coarse 19 x 13). Since cb7 the AF module is given the base's ratio and does not read these rows; the crops' own
    # windows: crop-af-points-kept-to-the-strip.
    'crop-xpan-display-area-and-af-grid': [
        Boot('s1 wait wait expect:mem:602ed136=84034c01 expect:mem:60a3cd32=27001b00 expect:mem:60a3cd36=27001300 '
             'expect:mem:60a3cd3a=27001300 expect:mem:60a3cd5e=13000d00 expect:mem:60a3cd62=13000900 '
             'expect:mem:60a3cd66=13000900 poweroff'),
    ],
    # crop round 2: at XPan the thirds sit in the strip (rear screen: 16:9 picture y 47..552, XPan strip y 134..465):
    # a vertical line at x 300 inside the strip, none above it; a horizontal one at y 243 (the strip's first third).
    # #104 framing lines: Displayed Grid > Cross (the 8th row, after the camera's seven). Rear screen 900 x 600, 4:3:
    # a 2-px line at x 449..450 over the whole height and at y 299..300 over the picture (x 50..850); no thirds line at
    # x 316. At XPan (16:9's 0..899, the thirds at 300 / 600) the vertical line is at x 449..450 too (framing-lines-1:
    # 448..449, the owner saw it off to the left) and stays in the strip (y 134..465): drawn at y 200, not at y 100.
    'grid-cross-centre-lines': [
        Boot(f's1 wait wait {GRID_PICK(7)} expect:pxdiff:450,200,470,200 expect:pxdiff:200,300,200,320 '
             f'expect:pxsame:316,200,330,200 {PICK_ASPECT(6)} s1 wait wait expect:pxdiff:450,200,470,200 '
             'expect:pxsame:450,100,470,100 poweroff'),
    ],
    # #104: Displayed Grid > Ticks (the 9th row): short marks at the edges' middles and a small centre cross, no full
    # line (4:3: the top mark at y 20, the centre's arm at y 290, nothing at y 150); after a power-off it is still Ticks.
    'grid-ticks-short-marks': [
        Boot(f's1 wait wait {GRID_PICK(8)} expect:pxdiff:450,20,470,20 expect:pxdiff:450,290,470,290 '
             'expect:pxsame:450,150,470,150 expect:pxdiff:70,299,70,320 expect:pxsame:200,299,200,320 poweroff'),
        Boot('wait wait s1 wait wait expect:pxdiff:450,20,470,20 expect:pxsame:450,150,470,150 poweroff'),
    ],
    # #104 framing-lines-3: the Displayed Grid list draws our pictures for Cross / Ticks (44 x 34 at x 662..705, as the
    # camera's own icons), from switch-on (no half-press first). Cross (the list's top row, y 91..124): its upright at
    # x 683, a gap at x 673; Ticks (next row, y 123..156): the centre cross at y 140, nothing at y 132.
    'grid-list-shows-cross-and-ticks-icons': [
        Boot('wait wait menu wait left wait ok wait down wait ok wait' + ' down wait' * 7 +
             ' expect:pxdiff:683,100,673,100 expect:pxdiff:673,107,673,100 expect:pxdiff:683,140,683,132 menu wait menu wait'
             ' menu wait poweroff'),
    ],
    # #167 lv1 (level.s): the level gauge as a horizon line. Information 2 (om-emu's level display) after a tilt of
    # roll 3: a white line through the middle, its left half higher (x 200: rows 286..287), its right half lower (x 700:
    # rows 312..313); the camera's arc (its middle tick at 450, 430) and bar (600, 300) not drawn. Level: green rows
    # 299..300 (luma 149). The next INFO display (Image Only): no line.
    'level-horizon-line': [
        Boot(f'{LEVEL_ON} wait wait info wait tilt:3 wait expect:pxy:200,286,240,255 expect:pxy:700,313,240,255 '
             'expect:pxy:200,300,0,20 expect:pxy:450,430,0,20 expect:pxy:600,300,0,20 tilt:0 wait '
             'expect:pxy:200,299,140,160 expect:pxy:700,300,140,160 info wait expect:pxy:200,299,0,20 poweroff'),
    ],
    # #167 lv2 / lv4: swinging the camera through level. The camera sends its level display with byte 0 = 6 for one
    # update while its reading is not valid (lv3 log), and lv1 left that update to the camera's own arc and bar (a flash,
    # camera-seen). lv4 keeps the line shown and sends it as 2: no send with byte 0 = 6, and the line is still there.
    'level-horizon-line-through-level': [
        Boot(f'{LEVEL_ON} wait wait info wait varbad:60:0:6 tilt:-4 wait tilt:4 wait tilt:-4 wait tilt:4 wait expect:novarbad '
             'expect:pxy:200,283,240,255 expect:pxy:700,316,240,255 expect:pxy:450,430,0,20 poweroff'),
    ],
    # #167 lv3 / lv4 (diagnostic): the debug log's LEVEL line counts the shooting-screen updates (and of them the second
    # updater's, which om-emu never runs) by the level display's byte 0 and keeps the last changes; after Information 2 and a tilt, updates with byte 0 = 2 and a change with the line on
    # (byte 0 2, orientation 0, valid 1, line 1).
    'level-log-line': [
        Boot(f'{LEVEL_ON} wait wait info wait tilt:-4 wait tilt:4 wait s1 wait wait poweroff',
             expect=[r'^LEVEL \(#167 lv19\): updates [1-9]\d* \(second updater 0\); byte 0 seen: 0: \d+, 2: [1-9]\d*[;,].*'
                     r'; colours tilted 0, level 4, shows 0, gauge 1; .* \d+:2/0/1/1( |$)']),
    ],
    # #167 lv9 (owner, lv8: "could we be able to adjust the colors? ... like how the gridline colors are set"): Grid
    # Settings' two new rows, each with the camera's own pop-up list: Level Color (Tilted) -> Yellow (2), Level Color
    # (Level) -> Blue (6). The line's end mark (rear x 120, row 299) is yellow (luma 226) at roll 5 and blue (74) at
    # level, at once and again after a power-off (the settings store); the LEVEL line says so. Defaults (white 254,
    # green 149) are outside both ranges. The second boot starts on the level display (kept over the power-off).
    # #167 lv10 (owner, after mock-ups: "A: line moves"): the forward / back tilt moves the whole line, 8 px a degree of
    # the reading (om-emu's reading is a third of its pitch input: pitch 9 -> 3 degrees -> 24 px), up for a positive
    # reading: at x 200 the line on rows 276..277, nothing on its level rows; the end marks stay on rows 299..300.
    'level-line-moves-with-forward-back-tilt': [
        Boot(f'{LEVEL_ON} wait wait info wait tilt:0,9 wait expect:pxy:200,276,240,255 expect:pxy:200,299,0,20 '
             'expect:pxy:120,299,240,255 poweroff'),
    ],
    # #167 lv10 (owner: "when you flip the camera to portrait orientation the old style level gauges come back"): in
    # portrait the same line stands up through the middle: level (roll -90) green at x 449 (rows 150 and 50, the line
    # and its top mark), the gap round the middle clear, the camera's portrait arc (x 285) gone; roll -85, pitch 3 (a
    # reading of 1 degree): white, top to the right (x 455 at row 150, 429 at row 450).
    'level-line-in-portrait': [
        Boot(f'{LEVEL_ON} wait wait info wait tilt:-90,0 wait wait expect:pxy:449,150,140,160 expect:pxy:449,50,140,160 '
             'expect:pxy:450,300,0,20 expect:pxy:285,300,0,20 tilt:-85,3 wait wait expect:pxy:455,150,240,255 '
             'expect:pxy:429,450,240,255 poweroff'),
    ],
    # #167 lv11 (owner: "a way to choose if you want horziontol leveling, vertical leveling, or both"): Grid Settings >
    # Level Line Shows > Horizontal: the forward / back tilt no longer moves the line (pitch 9: still on rows 299..300 at
    # x 200, green as the side is level, nothing at row 276); a side tilt still turns it (roll 5: white end mark).
    'level-shows-side-tilt-only': [
        Boot(f'{LEVEL_ON} {LEVEL_SHOWS(1)} s1 wait wait info wait tilt:0,9 wait expect:pxy:200,299,140,160 '
             'expect:pxy:200,276,0,20 tilt:5,9 wait expect:pxy:120,299,240,255 poweroff',
             expect=[r'^LEVEL \(#167 lv19\): .*; colours tilted 0, level 4, shows 1, gauge 1; ']),
    ],
    # ... > Vertical: a side tilt no longer turns the line (roll 5: flat and green on rows 299..300 at x 200 and 700);
    # the forward / back tilt still moves it (pitch 9: white on row 276 at x 200 and 700).
    'level-shows-front-back-only': [
        Boot(f'{LEVEL_ON} {LEVEL_SHOWS(2)} s1 wait wait info wait tilt:5,0 wait expect:pxy:200,299,140,160 '
             'expect:pxy:700,299,140,160 tilt:5,9 wait expect:pxy:200,276,240,255 expect:pxy:700,276,240,255 poweroff'),
    ],
    # #167 lv13 (owner: "when the camera is pointing straight down, the old level guage is there instead of the new
    # one"): pointing straight down (display 11), the line, level and green across the middle (200,299), and no old
    # bar (450,416); 10 degrees short of straight down, the line off level and white, up by the lean (row 220).
    'level-line-pointing-down': [
        Boot(f'{LEVEL_ON} s1 wait wait info wait tilt:0,90 wait wait expect:pxy:200,299,140,160 expect:pxy:450,416,0,20 '
             'tilt:0,80 wait wait expect:pxy:200,220,240,255 expect:pxy:200,299,0,20 poweroff'),
    ],
    # ... pointing straight up (10) and upside down (5): the line, level and green, no old bar or arc.
    'level-line-pointing-up-and-upside-down': [
        Boot(f'{LEVEL_ON} s1 wait wait info wait tilt:0,-90 wait wait expect:pxy:200,299,140,160 expect:pxy:450,416,0,20 '
             'tilt:0,0 wait wait tilt:180,0 wait wait expect:pxy:200,299,140,160 expect:pxy:450,430,0,20 poweroff'),
    ],
    # #167 lv14 (owner: "allow me to choose default level gauges or cadiceus level gauges"); lv17 (owner: "I want the
    # default to still be the om one, users can opt into ours"): a camera started blank shows the camera's own gauges:
    # no line (200,299 dark), the arc with its lit ticks in their own places (the build leaves the four widgets' boxes
    # stock: roll 1, one tick under the middle at 450,430; roll -2, the ticks at 464,432), and again after a power-off.
    'level-gauge-camera-by-default': [
        Boot('s1 wait wait info wait tilt:1,0 wait wait expect:pxy:450,430,240,255 expect:pxy:200,299,0,20 '
             'tilt:-2,0 wait wait expect:pxy:464,432,240,255 poweroff'),
        Boot('wait wait tilt:-2,0 wait wait expect:pxy:464,432,240,255 expect:pxy:200,299,0,20 s1 wait wait poweroff',
             expect=[r'^LEVEL \(#167 lv19\): .*; colours tilted 0, level 4, shows 0, gauge 0; ']),
    ],
    # ... Level Gauge > Caduceus: the line, level and green, no tick (450,430 dark); then back to Standard: the camera's
    # ticks in their own places again (the stock boxes back once the menu closes).
    # #167 lv19: a panel made before the line's boxes went in (the camera's own boxes: om-emu shows only a stub of the
    # line, the owner's camera "sometimes the level line doesnt show up") or while they went in (a half-written box
    # reaching past the screen: om-emu draws the line off it): hzc_rep puts the widget's box right as it sets its
    # picture, landscape, portrait and the viewfinder; counted in the LEVEL line. Both caught on lv18's build.
    'level-line-panel-made-before-the-boxes': [
        Boot(f'{LEVEL_ON} {LEVEL_STOCK_RECS} menu wait wait menu wait wait info wait tilt:3 wait wait '
             'expect:pxy:200,286,240,255 expect:pxy:700,313,240,255 tilt:-90,0 wait wait expect:pxy:449,150,140,160 '
             'eye wait wait tilt:0,0 wait wait expect:pxy:300,384,110,126 s1 wait wait poweroff',
             expect=[r'^LEVEL \(#167 lv19\): .*, gauge 1; boxes put right [1-9]\d*, refused 0; the start before: no '
                     r'restart seen;']),
    ],
    'level-line-panel-made-half-way-through-the-boxes': [
        Boot(f'{LEVEL_ON} {LEVEL_TORN_RECS} menu wait wait menu wait wait info wait tilt:3 wait wait '
             'expect:pxy:200,286,240,255 expect:pxy:700,313,240,255 tilt:-90,0 wait wait expect:pxy:449,150,140,160 '
             's1 wait wait poweroff',
             expect=[r'^LEVEL \(#167 lv19\): .*; boxes put right [1-9]\d*, refused 0;']),
    ],
    # #167 lv19: the level's restart note (hz_bcin): one kept from the start before (as a restart leaves it: om-emu
    # starts with clear memory, so put in) is in the LEVEL line; one with a word that does not match its complement
    # (the camera, lv19: memory kept over a quick off / on, some bits lost) is not called a restart.
    'level-restart-note-in-the-log': [
        Boot('s1 wait wait poke:{hz_bprev}=4c56423102000000a08601000700000003000000000000000000000000000000fdffffff5f79fefff8fffffffcffffffffffffff s1 wait wait poweroff',
             expect=[r'^LEVEL \(#167 lv19\): .*; the start before: RESTARTED, level stage 2, its last update at '
                     r'\(us\) 100000, updates 7, boxes put right 3[;\r]']),
        Boot('s1 wait wait poke:{hz_bprev}=4c56423102000000a08601000700008003000000000000000000000000000000fdffffff5f79fefff8fffffffcffffffffffffff s1 wait wait poweroff',
             expect=[r'^LEVEL \(#167 lv19\): .*; the start before: memory kept over a quick off / on \(damaged\), not '
                     r'a restart;']),
    ],
    'level-gauge-caduceus-and-back-to-camera': [
        Boot(f'{LEVEL_ON} info wait tilt:0,0 wait wait expect:pxy:200,299,140,160 expect:pxy:450,430,0,20 '
             f'{LEVEL_GAUGE(False, True)} s1 wait wait tilt:1,0 wait wait expect:pxy:450,430,240,255 '
             'expect:pxy:200,299,0,20 poweroff'),
    ],
    'level-colours-picked-and-kept': [
        Boot(f'{LEVEL_ON} {LEVEL_COLOURS} s1 wait wait info wait tilt:5 wait expect:pxy:120,299,215,235 '
             'tilt:0 wait expect:pxy:120,299,64,84 poweroff'),
        Boot('wait wait tilt:5 wait expect:pxy:120,299,215,235 tilt:0 wait expect:pxy:120,299,64,84 '
             's1 wait wait poweroff', expect=[r'^LEVEL \(#167 lv19\): .*; colours tilted 2, level 6, shows 0, gauge 1; ']),
    ],
    # #167 lv5 (owner, lv4: "doesnt get steep enough", "the green line when level can have too much angle"): at roll
    # 15 the line follows (x 160: rows 222..223, x 740: rows 376..377; lv1..lv4 stopped at 10 degrees), and at roll 0.4
    # it is white, not green (green within 0.2 degree; lv1..lv4: 0.4).
    'level-horizon-line-steep-and-green': [
        Boot(f'{LEVEL_ON} wait wait info wait tilt:15 wait expect:pxy:160,222,240,255 expect:pxy:740,377,240,255 '
             'tilt:0.4 wait expect:pxy:200,298,240,255 poweroff'),
    ],
    # #167 lv8 (owner, lv7: "the outside indicator marks ... white when out of level, then green when in level"): the
    # short marks at the line's ends (rear x 110..137 and 762..789, rows 299..300) green when level, white at roll 5
    # (lv1..lv7: light grey at any roll).
    'level-horizon-line-marks-follow': [
        Boot(f'{LEVEL_ON} wait wait info wait tilt:0 wait expect:pxy:120,299,140,160 expect:pxy:775,300,140,160 '
             'tilt:5 wait expect:pxy:120,299,240,255 expect:pxy:775,300,240,255 poweroff'),
    ],
    # #167 lv1: the same line in the viewfinder (1024 x 768), round its middle: level, green rows 384..385 (luma 118);
    # roll -3, the left half lower (x 300: rows 394..396) and the right half higher (x 724: rows 373..375).
    'level-horizon-line-viewfinder': [
        Boot(f'{LEVEL_ON} wait wait eye wait info wait tilt:0 wait expect:pxy:300,384,110,126 expect:pxy:724,385,110,126 '
             'tilt:-3 wait expect:pxy:300,395,190,210 expect:pxy:724,374,190,210 expect:pxy:300,384,0,20 tft wait poweroff'),
    ],
    'crop-grid-thirds-in-the-xpan-strip': [
        Boot(f's1 wait wait {PICK_ASPECT(6)} s1 wait wait {GRID_THIRDS} '
             'expect:pxdiff:300,300,310,300 expect:pxsame:300,120,310,120 expect:pxdiff:450,243,450,250 poweroff'),
    ],
    # crop round 2: a stock ratio keeps the camera's own thirds (16:9: the line at x 300 runs above y 134; y 215).
    # framelines-1: the camera's aspect frame lines at the crop's edges (rear screen 900 x 600): XPan rows 134 / 465 and
    # none at 16:9's 47; 21:9 rows 107 / 492; 5:4 columns 75 / 825 and none at 4:3's 50; 4:3 back at 50 afterwards.
    'crop-frame-lines-at-the-crop-edges': [
        Boot(f's1 wait wait {PICK_ASPECT(6)} s1 wait wait {FRAME_AT_ROW(134)} {FRAME_AT_ROW(465)} {NO_FRAME_AT_ROW(47)} '
             f'{SCP_ASPECT(1)} s1 wait wait {FRAME_AT_ROW(107)} {FRAME_AT_ROW(492)} {NO_FRAME_AT_ROW(47)} '
             f'{SCP_ASPECT(-2)} s1 wait wait {FRAME_AT_COL(75)} {FRAME_AT_COL(825)} {NO_FRAME_AT_COL(50)} '
             f'{SCP_ASPECT(-5)} s1 wait wait {FRAME_AT_COL(50)} {FRAME_AT_COL(850)} {NO_FRAME_AT_COL(75)} poweroff'),
    ],
    # framelines-1: the camera's own ratios keep their frame lines: 16:9 rows 47 / 552, 1:1 columns 150 / 750, none at 3:2.
    'crop-frame-lines-stock-ratios-unchanged': [
        Boot(f's1 wait wait {PICK_ASPECT(1)} s1 wait wait {FRAME_AT_ROW(47)} {FRAME_AT_ROW(552)} {SCP_ASPECT(1)} s1 wait wait '
             f'{NO_FRAME_AT_ROW(47)} {NO_FRAME_AT_COL(50)} {SCP_ASPECT(1)} s1 wait wait {FRAME_AT_COL(150)} {FRAME_AT_COL(750)} '
             'poweroff'),
    ],
    # framelines-1: the viewfinder (om-emu's 1024 x 768, the GUI's 800 x 600 x 1.28): XPan rows 195 / 573 and none at
    # 16:9's 97; 5:4 columns 32 / 993 (4:3 has none there); 16:9 keeps rows 97 / 672.
    'crop-frame-lines-in-the-viewfinder': [
        Boot(f's1 wait wait {PICK_ASPECT(6)} s1 wait wait {EVF_FRAME_AT_ROW(195)} {EVF_NO_FRAME_AT_ROW(97)} '
             f'{SCP_ASPECT(-1)} s1 wait wait {EVF_FRAME_AT_COL(32)} {EVF_FRAME_AT_COL(993)} '
             f'{SCP_ASPECT(-4)} s1 wait wait {EVF_FRAME_AT_ROW(97)} {EVF_FRAME_AT_ROW(672)} poweroff', env=(('DEVICE', 'evf'),)),
    ],
    # crop built-in 4 (camera cb3: in viewfinder Style 1 / 2 "the outside gridlines are the 4:3 (for 5:4) and 16:9 for
    # the other two"): those styles draw no frame lines but a box round the picture, from table 0x60378140 (1024 x 768,
    # drawn one px up / left of its numbers), now read from cr_ebt. The crop's own: Style 1 XPan rows 157 / 533 and none
    # at 16:9's 59; 21:9 127 / 563 (the style stays 16:9's: the box still follows); 5:4 columns 80 / 942 and none at
    # 4:3's 51; 16:9 back at 59 / 632. Style 2 (its own test, from a fresh camera): XPan's rows too.
    'crop-frame-box-in-viewfinder-style-1': [
        Boot(f's1 wait wait {EVF_STYLE(1)} {PICK_ASPECT(6)} s1 wait wait eye wait wait {EVF_FRAME_AT_ROW(157)} '
             f'{EVF_FRAME_AT_ROW(533)} {EVF_NO_FRAME_AT_ROW(59)} {SCP_ASPECT(1)} s1 wait wait {EVF_FRAME_AT_ROW(127)} '
             f'{EVF_FRAME_AT_ROW(563)} {EVF_NO_FRAME_AT_ROW(59)} {SCP_ASPECT(-2)} s1 wait wait {EVF_FRAME_AT_COL(80)} '
             f'{EVF_FRAME_AT_COL(942)} expect:pxsame:51,384,63,384 {SCP_ASPECT(-4)} s1 wait wait {EVF_FRAME_AT_ROW(59)} '
             f'{EVF_FRAME_AT_ROW(632)} poweroff', env=(('DEVICE', 'evf'),)),
    ],
    'crop-frame-box-in-viewfinder-style-2': [
        Boot(f's1 wait wait {EVF_STYLE(2)} {PICK_ASPECT(6)} s1 wait wait eye wait wait {EVF_FRAME_AT_ROW(157)} '
             f'{EVF_FRAME_AT_ROW(533)} {EVF_NO_FRAME_AT_ROW(59)} poweroff', env=(('DEVICE', 'evf'),)),
    ],
    # #220: focus stacking's frame (0.86 of the picture) at a crop: rear XPan rows 157 / 440 and none at 16:9's 83; 21:9
    # rows 134 / 464; 5:4 columns 127 / 770 and none at 4:3's 107; 16:9 keeps rows 83 / 516. Viewfinder: XPan rows
    # 222 / 545, 21:9 rows 196 / 571, 5:4 columns 100 / 922, 16:9 rows 137 / 631. Before, the crops had 16:9's / 4:3's frame.
    'crop-focus-stacking-frame-in-the-strip': [
        Boot(f's1 wait wait {PICK_ASPECT(6)} s1 wait {STACKING_ON} s1 wait wait {FRAME_AT_ROW(157)} {FRAME_AT_ROW(440)} '
             f'{NO_FRAME_AT_ROW(83)} {SCP_ASPECT(1)} s1 wait wait {FRAME_AT_ROW(134)} {FRAME_AT_ROW(464)} '
             f'{SCP_ASPECT(-2)} s1 wait wait {FRAME_AT_COL(127)} {FRAME_AT_COL(770)} {NO_FRAME_AT_COL(107)} '
             f'{SCP_ASPECT(-4)} s1 wait wait {FRAME_AT_ROW(83)} {FRAME_AT_ROW(516)} poweroff'),
    ],
    'crop-focus-stacking-frame-in-the-viewfinder': [
        Boot(f's1 wait wait {PICK_ASPECT(6)} s1 wait {STACKING_ON} s1 wait wait eye wait wait {EVF_FRAME_AT_ROW(222)} '
             f'{EVF_FRAME_AT_ROW(545)} {EVF_NO_FRAME_AT_ROW(137)} {SCP_ASPECT(1)} s1 wait wait {EVF_FRAME_AT_ROW(196)} '
             f'{EVF_FRAME_AT_ROW(571)} {EVF_NO_FRAME_AT_ROW(137)} {SCP_ASPECT(-2)} s1 wait wait {EVF_FRAME_AT_COL(100)} '
             f'{EVF_FRAME_AT_COL(922)} {SCP_ASPECT(-4)} s1 wait wait {EVF_FRAME_AT_ROW(137)} {EVF_FRAME_AT_ROW(631)} poweroff',
             env=(('DEVICE', 'evf'),)),
    ],
    # framelines-1: video keeps its own frame: with XPan saved, a video boot draws no line at the strip's edge.
    'crop-frame-lines-not-in-video': [
        Boot(f's1 wait wait {PICK_ASPECT(6)} s1 wait wait {FRAME_AT_ROW(134)} poweroff'),
        Boot(f'wait wait s1 wait wait {NO_FRAME_AT_ROW(134)} poweroff', photo_switch=PHOTO_SWITCH_VIDEO),
    ],
    'crop-grid-stock-ratio-unchanged': [
        Boot(f's1 wait wait {PICK_ASPECT(1)} s1 wait wait {GRID_THIRDS} '
             'expect:pxdiff:300,120,310,120 expect:pxdiff:450,215,450,225 poweroff'),
    ],
    # crop round 3: the AF target screen at XPan draws its area outline (x 2) and the Single target (x 506..532), as at
    # 16:9 (the pinned om-emu showed neither before: the GUI's screen spec held ratio 6, which no layout table has).
    'crop-af-target-drawn-at-xpan': [
        Boot(f's1 wait wait {PICK_ASPECT(6)} s1 wait wait left wait wait main-1 wait '
             'expect:pxdiff:2,300,10,300 expect:pxdiff:506,300,500,300 menu wait s1 wait wait poweroff'),
    ],
    # crop built-in 5 (#204; owner: "focus should only cover visible strip just like every other crop mode"): the AF
    # target screen's Single target stops at the strip's edge, as at the camera's own ratios. XPan: 5 x up -> its top
    # edge at row 138 and none at 16:9's 63 (cb4: the target went on to 63, into the bar), 10 x down -> its top at
    # 410; back in the screen the target is Small (om-emu): 21:9 up -> its top at 113; 5:4 8 x right (om-emu's right
    # key moves the target left) -> its left edge at column 110 and none at 4:3's 51.
    'crop-af-target-kept-to-the-strip': [
        Boot(f's1 wait wait {PICK_ASPECT(6)} s1 wait wait left wait wait' + ' up wait' * 5 +
             ' expect:pxdiff:495,138,495,128 expect:pxsame:495,63,495,73' + ' down wait' * 10 +
             f' expect:pxdiff:495,410,495,400 expect:pxsame:495,485,495,495 menu wait s1 wait wait {SCP_ASPECT(1)} '
             's1 wait wait left wait wait' + ' up wait' * 8 + ' expect:pxdiff:580,113,580,103 menu wait s1 wait wait '
             f'{SCP_ASPECT(-2)} s1 wait wait left wait wait' + ' right wait' * 8 +
             ' expect:pxdiff:110,165,104,165 expect:pxsame:51,165,61,165 menu wait s1 wait wait poweroff'),
    ],
    # feffef on #210 (2026-12-21), 1: with the Digital Tele-converter on, the target screen showed the base's half-size
    # area and the target jumped to the far side at the strip's edge (the area was wider than the target's limits). XPan:
    # the outline's top at row 128, 6 x up -> the target stays at the top (its left edge x 518, rows 125..226), 11 x down
    # -> at the bottom. 5:4: the outline's left edge at column 104, 11 x right (the target goes left) -> it stays at the
    # left (rows 231..368, x 140), 19 x left -> at the right (x 633).
    'crop-af-target-with-the-tele-converter': [
        Boot(f's1 wait wait {PICK_ASPECT(6)} s1 wait wait {TELE_ON} left wait wait expect:pxdiff:100,128,100,140' +
             ' up wait' * 6 + ' expect:pxdiff:518,200,510,200 expect:pxsame:518,420,510,420' + ' down wait' * 11 +
             ' expect:pxdiff:518,420,510,420 expect:pxsame:518,200,510,200 menu wait s1 wait wait poweroff'),
    ],
    'crop-af-target-with-the-tele-converter-5-4': [
        Boot(f's1 wait wait {PICK_ASPECT(5)} s1 wait wait {TELE_ON} left wait wait expect:pxdiff:104,500,120,500' +
             ' right wait' * 11 + ' expect:pxdiff:140,300,130,300 expect:pxsame:633,300,625,300' + ' left wait' * 19 +
             ' expect:pxdiff:633,300,625,300 expect:pxsame:140,300,130,300 menu wait s1 wait wait poweroff'),
    ],
    # feffef on #210, 2: in Sequential SH2 the camera's 4:3 area is rows 2..24 (the outline y 47..555); 5:4 had 4:3's
    # width there, and the target went past the strip. 9 x right -> the target stays at the strip's left edge (x 110).
    'crop-af-target-in-sh2-5-4': [
        Boot(f's1 wait wait {PICK_ASPECT(5)} s1 wait wait {DRIVE_SH2} left wait wait expect:pxdiff:200,47,200,60' +
             ' right wait' * 9 + ' expect:pxdiff:110,300,104,300 expect:pxsame:663,300,655,300 menu wait s1 wait wait poweroff'),
    ],
    # feffef on #210, 3: with AF Area Pointer On2, in-focus squares in the bars: the AF module picked among the base's
    # points. Its window on the 39 x 27 point grid ({u16 rows, columns} at 0xa33ca38e, written by 0x60903e88) is the
    # crop's strip: XPan 13 x 39, 21:9 15 x 39, 5:4 27 x 35; the camera's 1:1 (27 x 29) and 16:9 (19 x 39) as they were.
    'crop-af-points-kept-to-the-strip': [
        Boot(f's1 wait wait {PICK_ASPECT(6)} s1 wait wait expect:mem:a33ca38e=0d002700 {SCP_ASPECT(1)} s1 wait wait '
             f'expect:mem:a33ca38e=0f002700 {SCP_ASPECT(-2)} s1 wait wait expect:mem:a33ca38e=1b002300 {SCP_ASPECT(-2)} '
             f's1 wait wait expect:mem:a33ca38e=1b001d00 {SCP_ASPECT(-2)} s1 wait wait expect:mem:a33ca38e=13002700 poweroff'),
    ],
    # ... with the Digital Tele-converter on: XPan / 21:9 7 x 19, 5:4 13 x 17, 16:9 9 x 19 as it was.
    'crop-af-points-with-the-tele-converter': [
        Boot(f's1 wait wait {PICK_ASPECT(6)} s1 wait wait {TELE_ON} expect:mem:a33ca38e=07001300 {SCP_ASPECT(1)} s1 wait '
             f'wait expect:mem:a33ca38e=07001300 {SCP_ASPECT(-2)} s1 wait wait expect:mem:a33ca38e=0d001100 '
             f'{SCP_ASPECT(-4)} s1 wait wait expect:mem:a33ca38e=09001300 poweroff'),
    ],
    # ... in Sequential SH2: 5:4 23 x 35, 4:3 23 x 39 as it was.
    'crop-af-points-in-sh2': [
        Boot(f's1 wait wait {PICK_ASPECT(5)} s1 wait wait {DRIVE_SH2} expect:mem:a33ca38e=17002300 '
             'ok wait right wait right wait' + ' main-1 wait' * 5 + ' ok wait wait s1 wait wait expect:mem:a33ca38e=17002700 poweroff'),
    ],
    # crop built-in 5: the camera's own ratios and video keep their areas. 16:9: up -> the target's top at 63; 4:3:
    # right -> its left edge at 51; video with XPan saved: up -> the same place as video with 4:3 saved (rows 76 / 86).
    'crop-af-target-stock-ratios-unchanged': [
        Boot(f's1 wait wait {PICK_ASPECT(1)} s1 wait wait left wait wait' + ' up wait' * 5 +
             f' expect:pxdiff:495,63,495,53 menu wait s1 wait wait {SCP_ASPECT(-1)} s1 wait wait left wait wait' +
             ' right wait' * 8 + ' expect:pxdiff:51,278,45,278 menu wait s1 wait wait poweroff'),
    ],
    # crop built-in 5, cb7 (camera cb5 / cb6: at XPan / 21:9 the camera focused closer to the centre than the target):
    # the AF module's own copy of Image Aspect (0xa33f2cb0, from 0x609b3c1f, which gives the camera's 17:9 as 16:9)
    # holds the crop's base: XPan / 21:9 3 (16:9), 5:4 1 (4:3), and the debug log counts those reads (cr_afi).
    'crop-af-module-takes-the-base-ratio': [
        Boot(f's1 wait wait {PICK_ASPECT(6)} s1 wait wait expect:mem:a33f2cb0=03 {SCP_ASPECT(1)} s1 wait wait '
             f'expect:mem:a33f2cb0=03 {SCP_ASPECT(-2)} s1 wait wait expect:mem:a33f2cb0=01 poweroff',
             expect=[CROP_AF_BASE()]),
    ],
    # ... and the camera's own ratios reach it as they are: 4:3 1, 16:9 3.
    'crop-af-module-stock-ratios-as-they-are': [
        Boot(f's1 wait wait {PICK_ASPECT(1)} s1 wait wait expect:mem:a33f2cb0=03 {SCP_ASPECT(-1)} s1 wait wait '
             'expect:mem:a33f2cb0=01 poweroff'),
    ],
    'crop-af-target-video-keeps-its-area': [
        Boot(f's1 wait wait {PICK_ASPECT(6)} s1 wait wait poweroff'),
        Boot('wait wait s1 wait wait left wait wait' + ' up wait' * 5 + ' expect:pxdiff:400,76,400,66 menu wait poweroff',
             photo_switch=PHOTO_SWITCH_VIDEO),
    ],
    # #97: Magnify (Delete = Magnify) at XPan: the live view's zoom area lookup (getZoomArea) finds 16:9's row (a3 2);
    # before, its chain had no row for 5 / 6 / 7 and it gave no area (0), whose limits adjustCoordinates then read from
    # address 0 (camera: black screen, a click, the camera stuck). After a power-off, at 5:4: 4:3's row (a3 0).
    # #101: Delete = Keystone. A short press opens Keystone and runs no long-press step; held, Delete's long press goes
    # down the Keystone state's AF-ON long-press entry, as AF-ON's does, and the camera's Keystone long-press step runs
    # once (the Keystone screen closes). Before, the long press found no entry and nothing ran.
    'delete-long-press-runs-the-function-long-press': [
        Boot(f's1 wait wait {DELETE_KEYSTONE} s1 wait wait count:{KEYSTONE_LONG}:* delete wait '
             f'expect:count:{KEYSTONE_LONG}=0 hold:delete wait expect:count:{KEYSTONE_LONG}=1 s1 wait wait poweroff'),
    ],
    # #213: an arrow's release and long press reach the function's state as AF-ON's do. Up = Focus Stacking: a press runs
    # no long-press step, a hold runs it once (its settings open). Before, the state had no entry for an arrow.
    'arrow-long-press-opens-the-function-settings': [
        Boot(f's1 wait wait {UP_FOCUS_STACKING} s1 wait wait count:{STACKING_LONG}:* up wait expect:count:{STACKING_LONG}=0 '
             f'up wait hold:up wait expect:count:{STACKING_LONG}=1 s1 wait wait poweroff'),
    ],
    'arrow-release-ends-the-function-press': [
        Boot(f's1 wait wait {UP_RAW} s1 wait wait count:{RAW_RELEASE}:* up wait '
             f'expect:count:{RAW_RELEASE}=1 s1 wait wait poweroff'),
    ],
    'arrow-release-ends-the-iso-press': [
        Boot(f's1 wait wait {UP_ISO} s1 wait wait count:{ISO_RELEASE}:* up wait expect:count:{ISO_RELEASE}=1 '
             's1 wait wait poweroff'),
    ],
    # Up = RAW: held with a dial turned, its release closes the choices
    'arrow-release-closes-the-dial-choices': [
        Boot(f's1 wait wait {UP_RAW} s1 wait wait count:{RAW_DIAL_RELEASE}:* up:down wait main+1 wait '
             f'expect:count:{RAW_DIAL_RELEASE}=0 up:up wait expect:count:{RAW_DIAL_RELEASE}=1 s1 wait wait poweroff'),
    ],
    # An arrow pressed while Delete holds CP's choices open does not close them
    'arrow-press-during-a-held-button-changes-nothing': [
        Boot(f's1 wait wait {DELETE_CP} s1 wait wait count:{CP_DIAL_RELEASE}:* delete:down wait main+1 wait up wait '
             f'expect:count:{CP_DIAL_RELEASE}=0 delete:up wait expect:count:{CP_DIAL_RELEASE}=1 s1 wait wait poweroff'),
    ],
    'crop-magnify-finds-its-zoom-area': [
        Boot(f's1 wait wait {PICK_ASPECT(6)} s1 wait wait {DELETE_MAGNIFY} s1 wait wait hit:{ZOOM_ROW}:a3=2 delete wait '
             'expect:hit delete wait s1 wait wait poweroff', expect=[CROP_NOW(6), CROP_ZOOM_MAPPED()]),
        Boot(f'wait wait {CROP_ASPECT_IS(6)} s1 wait wait {SCP_ASPECT(-1)} {CROP_ASPECT_IS(5)} s1 wait wait '
             f'hit:{ZOOM_ROW}:a3=0 delete wait expect:hit delete wait s1 wait wait poweroff', expect=[CROP_NOW(5), CROP_ZOOM_MAPPED()]),
    ],
    # crop built-in 2 (#204): Magnify keeps its frame inside the crop. adjustZoomFrameLimitPos took the base ratio's
    # rectangle since #97 (16:9's at XPan / 21:9: the frame could go into the bars); cr_zl narrows it to the strip,
    # centred: rear screen XPan y 134..466, 21:9 y 107..492, 5:4 x 75..825 (the crop frame lines' places). 4:3 keeps
    # the camera's own rectangle (nothing narrowed).
    'crop-magnify-kept-in-the-crop': [
        Boot(f's1 wait wait {PICK_ASPECT(6)} s1 wait wait {DELETE_MAGNIFY} s1 wait wait delete wait '
             f'expect:mem:{{cr_zb}}={CROP_ZB(0, 134, 900, 466)} delete wait delete wait s1 wait wait poweroff',
             expect=[CROP_NOW(6), CROP_MAGNIFY('[1-9]\\d*')]),
        Boot(f'wait wait s1 wait wait {SCP_ASPECT(1)} s1 wait wait delete wait expect:mem:{{cr_zb}}={CROP_ZB(0, 107, 900, 492)} '
             'delete wait delete wait s1 wait wait poweroff', expect=[CROP_NOW(7), CROP_MAGNIFY('[1-9]\\d*')]),
        Boot(f'wait wait s1 wait wait {SCP_ASPECT(-2)} s1 wait wait delete wait expect:mem:{{cr_zb}}={CROP_ZB(75, 0, 825, 600)} '
             'delete wait delete wait s1 wait wait poweroff', expect=[CROP_NOW(5), CROP_MAGNIFY('[1-9]\\d*')]),
        Boot(f'wait wait s1 wait wait {SCP_ASPECT(-5)} s1 wait wait delete wait delete wait delete wait s1 wait wait '
             'poweroff', expect=[CROP_NOW(1), CROP_MAGNIFY('0')]),
    ],
    # #97: the Image Aspect screen on XPan and 21:9 (after the first half-press: their sizes are in the code block)
    # shows the row names (RAW, Large ...) and a screen of its own for each; before, both kept 3:4's name and sizes and
    # the row names went (the screen's records had 4:3, 16:9, 3:2, 1:1 and 3:4 only).
    'crop-image-aspect-screen-shows-crop-sizes': [
        Boot(f's1 wait wait {OPEN_IMAGE_ASPECT}' + ' down wait' * 6 + f' {ASPECT_ROW_NAMES} fhash:xpan down wait '
             f'{ASPECT_ROW_NAMES} fhash:w21 expect:fdiff:xpan:w21 menu wait menu wait s1 wait wait poweroff'),
    ],
    # #184 (htreguier): with the monitor in its normal position the rear screen shows the full Super Control Panel (no
    # live view; om-emu: fw_2403 = 1). Its Image Aspect cell (0x611e26e4) has a value -> slot list of its own, so after
    # a half-press it was empty at 5:4 / XPan / 21:9. Now XPan, 21:9, 5:4 each draw a label in the cell (rear screen
    # y 457..524 between the rows' lines, the label at x 515..608), and 16:9 after XPan (16:9's slot, borrowed by XPan)
    # draws a label too, not XPan's.
    'crop-full-scp-cell-shows-crop-label': [
        Boot(f'sw:fw_2403=1 wait wait s1 wait wait {FULL_SCP_ASPECT_INK} {PICK_ASPECT(6)} s1 wait wait '
             f'{FULL_SCP_ASPECT_INK} fhash:xpan {SCP_ASPECT(1)} s1 wait wait {FULL_SCP_ASPECT_INK} {SCP_ASPECT(-2)} s1 '
             f'wait wait {FULL_SCP_ASPECT_INK} {SCP_ASPECT(-4)} s1 wait wait {FULL_SCP_ASPECT_INK} fhash:w169 '
             'expect:fdiff:xpan:w169 poweroff', expect=[CROP_NOW(3)]),
    ],
    # better grain g2: Film Grain's Strength steps 0..5 (no step past 5) and keeps the old level byte in step (5 -> High
    # 3, 2 -> Low 1); its Size (menu-order: the same page, the front dial) Medium -> Coarse; both kept over a power-off
    # (the debug log's NOW line).
    'grain-rows-strength-and-size-kept': [
        Boot(f's1 wait wait {OPEN_GRAIN}' + ' main+1 wait' * 7 + ' expect:p:85=03 main-1 wait main-1 wait main-1 wait'
             ' expect:p:85=01 sub-1 wait sub-1 wait menu wait wait s1 wait wait poweroff', expect=[GRAIN_2_COARSE]),
        Boot('wait wait s1 wait wait expect:p:85=01 poweroff', expect=[GRAIN_2_COARSE]),
    ],
    # Halation Radius: the row steps Bloom -> Tight -> Medium (a choice row: it wraps, Wide -> Bloom, as the others); a
    # Film Grain strength set after it keeps the radius (gs_wr / rz_gk), and the radius set back to Bloom keeps the
    # grain (rz_wr); all kept over a power-off.
    # Film ISO: FILM 2 has ISO 800 in FILMISO.BIN: picking it (ISO Auto before) sets 800 at once, as the panel closes
    'film-iso-film-sets-its-iso': [
        Boot(f's1 wait wait {FI_FILM_1} {FI_NEXT} {FI_ISO_IS(2048)} {FI_CLOSE} s1 wait wait poweroff', card=FI_CARD,
             expect=[r'^Now: P, .*ISO 800,', FI_LINE(r"1; this film's set ISO: ISO 800; ISO put back 2,")]),
    ],
    # ... FILM 1 has none: ISO stays as it was (Auto), nothing written
    'film-iso-film-without-iso-leaves-iso-alone': [
        Boot(f's1 wait wait {FI_FILM_1} {FI_ISO_IS(0)} {FI_CLOSE} s1 wait wait poweroff', card=FI_CARD,
             expect=[r'^Now: P, .*ISO Auto,', FI_LINE(r"1; this film's set ISO: none; ISO put back 0,")]),
    ],
    # ... the code file but no FILMISO.BIN: no hold anywhere, the camera as before
    'film-iso-no-iso-file-leaves-iso-alone': [
        Boot(f's1 wait wait {FI_FILM_2} {FI_ISO_IS(0)} s1 wait wait poweroff', card={**FI_CARD, 'FILMISO.BIN': None},
             expect=[r'^Now: P, .*ISO Auto,', FI_LINE(r"0; this film's set ISO: none; ISO put back 0,")]),
    ],
    # ... FILM 2 (800) -> FILM 3 (1600) -> FILM 4 (none): each at once; the ISO from before (Auto) back after FILM 3
    'film-iso-film-to-film-at-once': [
        Boot(f's1 wait wait {FI_FILM_1} {FI_NEXT} {FI_ISO_IS(2048)} {FI_NEXT} {FI_ISO_IS(2304)} {FI_NEXT} {FI_ISO_IS(0)} '
             f'{FI_CLOSE} s1 wait wait poweroff', card=FI_CARD,
             expect=[FI_LINE(r"1; this film's set ISO: none; .*earlier ISO kept: none \(given back 1\)")]),
    ],
    # ... the panel's ISO cell, both dials, and its ISO screen: ISO stays 800 (the card file's hook in Set)
    'film-iso-held-at-the-panel': [
        Boot(f's1 wait wait {FI_FILM_2} s1 wait wait {FI_ISO_CELL} main+1 wait {FI_ISO_IS(2048)} sub+1 wait '
             f'{FI_ISO_IS(2048)} ok wait main+1 wait {FI_ISO_IS(2048)} ok wait wait s1 wait wait poweroff', card=FI_CARD,
             expect=[r'^Now: P, .*ISO 800,', FI_LINE(r".*; ISO put back 2, held 3, refused 0;")]),
    ],
    # ... power off and on: the hold stays and the ISO from before is remembered (camera memory M); then a card
    # without FILMISO.BIN: no hold, the earlier ISO (Auto) back at the first half-press
    'film-iso-earlier-iso-comes-back': [
        Boot(f's1 wait wait {FI_FILM_2} s1 wait wait poweroff', card=FI_CARD, expect=[r'^Now: P, .*ISO 800,']),
        Boot(f'wait wait s1 wait wait {FI_ISO_IS(2048)} poweroff',
             expect=[FI_LINE(r"1; this film's set ISO: ISO 800; ISO put back 0, .*earlier ISO kept: ISO Auto \(given back 0\)")]),
        Boot(f'wait wait s1 wait wait {FI_ISO_IS(0)} poweroff', card={'FILMISO.BIN': None},
             expect=[r'^Now: P, .*ISO Auto,', FI_LINE(r"0; .*earlier ISO kept: none \(given back 1\)")]),
    ],
    # ... and a card without the code file: the flashed fallback gives it back
    'film-iso-no-code-file-gives-the-earlier-iso-back': [
        Boot(f's1 wait wait {FI_FILM_2} s1 wait wait poweroff', card=FI_CARD, expect=[r'^Now: P, .*ISO 800,']),
        Boot(f'wait wait s1 wait wait {FI_ISO_IS(0)} {FI_HOOK_STOCK} poweroff', card={'CODE.BIN': None},
             expect=[r'^Now: P, .*ISO Auto,', r'^Film ISO: code file 2, earlier ISO back without it 1']),
    ],
    # ... and switching on with no card at all (om-emu: the card's mount words cleared before the first half-press):
    # no code can load, the flashed fallback gives the earlier ISO back
    'film-iso-no-card-gives-the-earlier-iso-back': [
        Boot(f's1 wait wait {FI_FILM_2} s1 wait wait poweroff', card=FI_CARD, expect=[r'^Now: P, .*ISO 800,']),
        Boot(f'wait wait {FI_NO_CARD} s1 wait wait {FI_ISO_IS(0)} {FI_HOOK_STOCK} poweroff', no_log=True),
    ],
    # ... video is free: a video boot does nothing (no put-back, the earlier ISO still kept even with the file gone);
    # the next photo boot gives it back
    'film-iso-video-free': [
        Boot(f's1 wait wait {FI_FILM_2} s1 wait wait poweroff', card=FI_CARD, expect=[r'^Now: P, .*ISO 800,']),
        Boot('wait wait wait s1 wait wait poweroff', card={'FILMISO.BIN': None}, photo_switch=PHOTO_SWITCH_VIDEO,
             expect=[FI_LINE(r".*; ISO put back 0, held 0, refused 0; earlier ISO kept: ISO Auto \(given back 0\)")]),
        Boot('wait wait s1 wait wait poweroff', expect=[FI_LINE(r".*earlier ISO kept: none \(given back 1\)")]),
    ],
    # ... nothing before the first look (the start-up rule): the card file is opened only after it, and the camera's
    # Set keeps its stock bytes until then
    'film-iso-waits-for-the-first-look': [
        Boot(f'wait wait {FI_HOOK_STOCK} s1 wait wait {FI_HOOK_IN} poweroff', card=FI_CARD,
             watch=('cm_go', 'pi_open', 'pi_tagref'), hits=film_iso_waits_for_the_first_look),
    ],
    # ... ISO L80 / L100 are the camera's own values: its panel steps from Auto to L80 = 1194, L100 = 1280, then
    # ISO 200 = 1536, as the firmware's table (research/NOTES.md); no hold here
    'film-iso-low-values-are-the-cameras': [
        Boot(f's1 wait wait {FI_ISO_CELL} main+1 wait {FI_ISO_IS(1194)} main+1 wait {FI_ISO_IS(1280)} main+1 wait '
             f'{FI_ISO_IS(1536)} poweroff', card={**FI_CARD, 'FILMISO.BIN': None}),
    ],
    # ... FILM 2 = L80, FILM 3 = L100 in FILMISO.BIN: each set at once (from Auto), and Auto back with FILM 4 (none)
    'film-iso-low-film-to-film-at-once': [
        Boot(f's1 wait wait {FI_FILM_1} {FI_NEXT} {FI_ISO_IS(1194)} {FI_NEXT} {FI_ISO_IS(1280)} {FI_NEXT} {FI_ISO_IS(0)} '
             f'{FI_CLOSE} s1 wait wait poweroff', card=FI_LOW_CARD,
             expect=[FI_LINE(r"1; this film's set ISO: none; .*earlier ISO kept: none \(given back 1\)")]),
    ],
    # ... L80 held: the panel's ISO cell, both dials, and its ISO screen leave it at L80
    'film-iso-low-held-at-the-panel': [
        Boot(f's1 wait wait {FI_FILM_2} s1 wait wait {FI_ISO_CELL} main+1 wait {FI_ISO_IS(1194)} sub+1 wait '
             f'{FI_ISO_IS(1194)} ok wait main+1 wait {FI_ISO_IS(1194)} ok wait wait s1 wait wait poweroff', card=FI_LOW_CARD,
             expect=[r'^Now: P, .*ISO 80,', FI_LINE(r"1; this film's set ISO: ISO 80; ISO put back 2, held 3, refused 0;")]),
    ],
    # ... the user's own ISO (here L100, set on the panel) is kept while an L80 film holds, and comes back without it
    'film-iso-low-own-iso-comes-back': [
        Boot(f's1 wait wait {FI_ISO_CELL} main+1 wait main+1 wait {FI_ISO_IS(1280)} {FI_ISO_CELL_BACK} s1 wait wait '
             'poweroff', card={**FI_CARD, 'FILMISO.BIN': None}),
        Boot(f'wait wait s1 wait wait {FI_FILM_2} {FI_ISO_IS(1194)} s1 wait wait poweroff', card=FI_LOW_CARD,
             expect=[r'^Now: P, .*ISO 80,', FI_LINE(r"1; this film's set ISO: ISO 80; .*earlier ISO kept: ISO 100 ")]),
        Boot(f'wait wait s1 wait wait {FI_ISO_IS(1280)} poweroff', card={'FILMISO.BIN': None},
             expect=[r'^Now: P, .*ISO 100,', FI_LINE(r"0; .*earlier ISO kept: none \(given back 1\)")]),
    ],
    # ... a value that is not one of the camera's (1195, next to L80's 1194): the whole file is refused, ISO left alone
    'film-iso-iso-outside-the-list-refused': [
        Boot(f's1 wait wait {FI_FILM_2} {FI_ISO_IS(0)} s1 wait wait poweroff', card={**FI_CARD, 'FILMISO.BIN': 'FILMISO_OUT'},
             expect=[r'^Now: P, .*ISO Auto,', FI_LINE(r"2; this film's set ISO: none; ISO put back 0,")]),
    ],
    # ... a code file built for another firmware (its tag changed): refused, nothing of it runs, Set stays stock
    'film-iso-code-file-of-another-firmware-refused': [
        Boot(f's1 wait wait {FI_FILM_2} {FI_ISO_IS(0)} {FI_HOOK_STOCK} s1 wait wait poweroff',
             card={**FI_CARD, 'CODE.BIN': 'ISOLOCK_OTHER'}, expect=[r'^Film ISO: code file 6, ']),
    ],
    # Peaking from the menu (peakmenu.s): the two MF Assist rows
    # the rows as they come (Off, Off): the camera as stock, nothing of ours put in
    'peaking-menu-off-as-stock': [
        Boot(f'{PK_HELD(1)} {PK_STOCK} {PK_PA_STOCK} s1 wait wait wait', env=PK_ENV,
             expect=[PK_LINE(0, 0, 0, 0, pa=(0, 0, r'\d+', 0, 0, 0))]),
    ],
    # OK steps a row in place, and both are kept over a power-off (the settings store)
    'peaking-menu-rows-kept-over-a-power-off': [
        PK_SET(2, 1),
        Boot('wait wait s1 wait wait poweroff', expect=[PK_LINE(2, 1, 1, 0, 1, 0)]),
    ],
    # ... after the last value OK goes back to Off
    'peaking-menu-ok-after-the-last-is-off': [
        Boot(f'wait wait s1 wait wait {PK_ROWS(3, 2)} s1 wait wait poweroff',
             expect=[PK_LINE(0, 0, 0, 0, pa=(0, 0, 0, 0, 0, 0))]),
    ],
    # nothing before the first shutter event (the start-up rule): the sites are stock until it, changed after
    'peaking-hooks-wait-for-the-first-half-press': [
        PK_SET(1, 0),
        Boot(f'wait wait {PK_STOCK} {PK_PA_STOCK} s1 wait wait {PK_IN} {PK_PA_IN} poweroff', expect=[PK_LINE(1, 0, 1, 0)]),
    ],
    # Keep on: the camera does not stop peaking while the shutter is held half, and the button still ends it
    'peaking-kept-at-the-half-press': [
        PK_SET(1, 0),
        Boot(f'{PK_HELD(0)} {PK_IN} delete wait wait s1 wait wait wait', env=PK_ENV, expect=[PK_LINE(1, 0, 1, 1)]),
    ],
    # ... and at the full press the camera's own code stops it (no power-off, no log: om-emu cannot finish the shot)
    'peaking-stopped-at-the-full-press': [
        PK_SET(1, 0),
        Boot(f'{PK_HELD(0)[:-len(" s1:up wait wait")]} s2:down wait wait expect:count:{PK_STOP}=1', env=PK_ENV),
    ],
    # the camera's MF Assist > Peaking On is not our switch any more: with Keep on, peaking is kept, not hidden
    'peaking-menu-camera-peaking-row-is-not-the-switch': [
        Boot(PK_CAMERA_PEAKING_ON),
        PK_SET(1, 0),
        Boot(f'{PK_HELD(0)} {PK_IN} s1 wait wait wait', env=PK_ENV,     # kept at both half-presses
             expect=[PK_LINE(1, 0, 1, 2, 0, 0)]),
    ],
    # Half-press only: the button's peaking is hidden at once, the half-press shows it (startPeaking clears bit 16)
    'peaking-only-hidden-at-the-button-shown-at-the-half-press': [
        PK_SET(2, 0),
        Boot(f'{PK_ARMED} count:{PK_CLEAR_16}:10 wait expect:count:{PK_CLEAR_16}=0 s1:down wait wait '
             f'expect:count:{PK_CLEAR_16}=1 s1:up wait wait s1 wait wait wait', env=PK_ENV,
             expect=[PK_LINE(2, 0, 1, 0, 1, 2)]),
    ],
    # ... and the release hides it again: one stopPeaking at the release, none while the shutter is held half
    'peaking-only-hidden-again-at-the-release': [
        PK_SET(2, 0),
        Boot(f'{PK_ARMED} count:{PK_STOP}:* s1:down wait wait expect:count:{PK_STOP}=0 s1:up wait wait '
             f'expect:count:{PK_STOP}=1', env=PK_ENV),
    ],
    # ... and the full press stops it
    'peaking-only-stopped-at-the-full-press': [
        PK_SET(2, 0),
        Boot(f'{PK_ARMED} count:{PK_STOP}:* s1:down wait wait expect:count:{PK_STOP}=0 s2:down wait wait '
             f'expect:count:{PK_STOP}=1', env=PK_ENV),
    ],
    # PEAK shows while the button's peaking is on, and goes when the button switches it off
    'peaking-icon-shown-while-peaking-is-on': [
        PK_SET(1, 0),
        Boot(f'{PK_ARMED} wait expect:pxdiff:{PK_PIN} delete wait wait wait expect:pxsame:{PK_PIN} s1 wait wait wait',
             env=PK_ENV),
    ],
    # ... not with the first row Off
    'peaking-icon-not-when-the-row-is-off': [
        Boot(f'{PK_ARMED} wait expect:pxsame:{PK_PIN} s1 wait wait wait', env=PK_ENV),
    ],
    # ... and with Half-press only it shows while peaking is hidden, held half and after the release
    'peaking-icon-shown-while-peaking-is-hidden': [
        PK_SET(2, 0),
        Boot(f'{PK_ARMED} wait expect:pxdiff:{PK_PIN} s1:down wait wait expect:pxdiff:{PK_PIN} s1:up wait wait '
             f'expect:pxdiff:{PK_PIN} delete wait wait wait expect:pxsame:{PK_PIN}', env=PK_ENV),
    ],
    # Stays on: the button's peaking comes back once the shooting screen is back (not while the menu is open)
    'peaking-always-on-back-after-the-menu': [
        PK_SET(1, 1),
        Boot(f'{PK_ARMED} {PK_PA_IN} menu wait wait {PK_OFFNOW} menu wait wait {PK_ONNOW} {PK_END}',
             env=PK_ENV, expect=[PK_LINE(1, 1, 1, 1, pa=(1, 1, 3, 1, 0, 0))]),
    ],
    # ... nor while the super control panel is open; back once it closes
    'peaking-always-on-back-after-the-panel': [
        PK_SET(1, 1),
        Boot(f'{PK_ARMED} ok wait wait {PK_OFFNOW} ok wait wait {PK_OFFNOW} ok wait wait {PK_ONNOW} {PK_END}',
             env=PK_ENV, expect=[PK_LINE(1, 1, 1, 1, pa=(1, 1, 3, 1, 0, 0))]),
    ],
    # ... after a turn of the mode dial (P -> M) and after the lens is taken off
    'peaking-always-on-back-after-the-mode-dial': [
        PK_SET(1, 1),
        Boot(f'{PK_ARMED} mode:9 wait wait wait {PK_ONNOW} {PK_END}', env=PK_ENV,
             expect=[PK_LINE(1, 1, 1, 1, pa=(1, 1, 3, 1, 0, 0))]),
    ],
    'peaking-always-on-back-after-a-lens-change': [
        PK_SET(1, 1),
        Boot(f'{PK_ARMED} lenslock wait wait wait {PK_ONNOW} {PK_END}', env=PK_ENV,
             expect=[PK_LINE(1, 1, 1, 0, pa=(1, 1, 3, 1, 0, 0))]),
    ],
    # the button's off is the user's: it stays off through the menu and a half-press
    'peaking-always-on-button-off-stays-off': [
        PK_SET(1, 1),
        Boot(f'{PK_ARMED} delete wait wait {PK_OFFNOW} menu wait wait menu wait wait {PK_OFFNOW} s1 wait wait wait '
             f'{PK_OFFNOW} {PK_END}', env=PK_ENV, expect=[PK_LINE(1, 1, 1, 0, pa=(1, 0, 0, 0, 0, 1))]),
    ],
    # photo modes only: not in video (back once the switch is on photo again), not in B
    'peaking-always-on-not-in-video': [
        PK_SET(1, 1),
        Boot(f'{PK_ARMED} pset:1 wait wait wait {PK_OFFNOW} pset:2 wait wait wait {PK_ONNOW}', env=PK_ENV),
    ],
    'peaking-always-on-not-in-b': [
        PK_SET(1, 1),
        Boot(f'{PK_ARMED} mode:8 wait wait wait {PK_OFFNOW} {PK_END}', env=PK_ENV,
             expect=[PK_LINE(1, 1, 1, 0, pa=(1, 1, 0, 0, 0, 0))]),
    ],
    # power-on with a lens without contacts: on at the first half-press (nothing of ours before it)
    'peaking-always-on-at-power-on-with-a-manual-lens': [
        PK_SET(1, 1),
        Boot(f'wait wait lenslock wait wait menu wait wait menu wait wait {PK_OFFNOW} {PK_PA_STOCK} s1 wait wait {PK_PA_IN} '
             f'{PK_ONNOW} {PK_END}', env=PK_ENV, expect=[PK_LINE(1, 1, 1, 0, pa=(1, 1, 3, 1, 0, 0))]),
    ],
    # ... and not with an electronic lens
    'peaking-always-on-not-at-power-on-with-an-af-lens': [
        PK_SET(1, 1),
        Boot(f'wait wait s1 wait wait {PK_PA_IN} menu wait wait menu wait wait {PK_OFFNOW} {PK_END}',
             env=PK_ENV, expect=[PK_LINE(1, 1, 1, 0, pa=(1, 0, 0, 0, 0, 0))]),
    ],
    # the second row Off: the menu ends the button's peaking, as stock
    'peaking-always-on-needs-its-row': [
        PK_SET(1, 0),
        Boot(f'{PK_ARMED} menu wait wait menu wait wait {PK_OFFNOW} {PK_END}', env=PK_ENV,
             expect=[PK_LINE(1, 0, 1, 0, pa=(1, 0, 0, 0, 0, 0))]),
    ],
    # ... and on by itself with the first row Off (the half-press then as stock: peaking stopped while held)
    'peaking-always-on-without-the-first-row': [
        PK_SET(0, 1),
        Boot(f'{PK_HELD(1)} menu wait wait {PK_OFFNOW} menu wait wait {PK_ONNOW} {PK_END}', env=PK_ENV,
             expect=[PK_LINE(0, 1, 1, 0, pa=(1, 1, 3, 1, 0, 0))]),
    ],
    # menu-order: on the Halation page the front dial steps the Radius (Medium as built -> Tight, no step past it); a
    # Film Grain strength set after it keeps the radius (gs_wr / rz_gk), and the radius set back to Medium keeps the
    # grain (rz_wr); all kept over a power-off.
    'halation-radius-row-kept-with-grain': [
        Boot(f's1 wait wait {OPEN_HALATION} sub+1 wait sub+1 wait down wait main+1 wait main+1 wait'
             ' menu wait wait s1 wait wait poweroff', expect=[RADIUS_LINE('Tight'), GRAIN_2_MEDIUM]),
        Boot('wait wait s1 wait wait poweroff', expect=[RADIUS_LINE('Tight'), GRAIN_2_MEDIUM]),
        Boot(f'wait wait s1 wait wait {OPEN_HALATION} sub-1 wait menu wait wait s1 wait wait poweroff',
             expect=[RADIUS_LINE('Medium'), GRAIN_2_MEDIUM]),
    ],
    # One films file (filmsfile.s): OM3MOD/FILMS.BIN holds the films' card files as parts. A part is read as
    # its own file would be; it wins over that file; a name FILMS.BIN does not hold, or a FILMS.BIN that is not one,
    # leaves the card's own file as before.
    'films-file-carries-the-looks': [
        Boot(BOOT1_ASSIGN_C1),
        Boot('wait wait s1 wait wait poweroff', expect=[NEW_SET_LINE(20)], card={'LOOKS.BIN': None, 'FILMS.BIN': 'FILMS_B'}),
        Boot('wait wait s1 wait wait poweroff', expect=[r'^New film sets taken this power-on: 0, ']),
    ],
    'films-file-wins-over-its-own-file': [
        Boot(BOOT1_ASSIGN_C1),
        Boot('wait wait s1 wait wait poweroff', expect=[r'^New film sets taken this power-on: 0, '],
             card={'LOOKS.BIN': 'LOOKS_B', 'FILMS.BIN': 'FILMS_SAME'}),
    ],
    'films-file-carries-the-curves': [
        Boot(f's1 wait wait {PICK_FILM_2} s1 wait wait poweroff', card={'CURVES.BIN': None, 'FILMS.BIN': 'FILMS_CURVES_A'},
             expect=[FILM_2_LINE, *ck_line('yes', 'taken', 20, 15, 1)]),
    ],
    'films-file-without-a-part-leaves-its-own-file': [
        Boot(f's1 wait wait {PICK_FILM_2} s1 wait wait poweroff', card={'CURVES.BIN': 'CURVES_A', 'FILMS.BIN': 'FILMS_SAME'},
             expect=[FILM_2_LINE, *ck_line('yes', 'taken', 20, 15, 1)]),
    ],
    'films-file-not-one-is-left-alone': [
        Boot(f's1 wait wait {PICK_FILM_2} s1 wait wait poweroff', card={'CURVES.BIN': None, 'FILMS.BIN': 'FILMS_NOT'},
             expect=[FILM_2_LINE, *ck_line('no', 'none', 0, 15, 0)]),
    ],
    'films-file-carries-the-film-iso': [
        Boot(f's1 wait wait {FI_FILM_2} s1 wait wait poweroff', card={**FI_CARD, 'FILMISO.BIN': None, 'FILMS.BIN': 'FILMS_ISO_A'},
             expect=[r'^Now: P, .*ISO 800,']),
    ],
    # Channel Swap: the row writes COLOR 1's swap, kept over a power cycle, back to Off
    'channel-swap-row-kept': [
        Boot(f's1 wait wait {OPEN_SWAP} right wait menu wait wait s1 wait wait poweroff', expect=[SWAP_LINE('R-G')]),
        Boot('wait wait s1 wait wait poweroff', expect=[SWAP_LINE('R-G')]),
        Boot(f'wait wait s1 wait wait {OPEN_SWAP}' + ' right wait' * 4 + ' menu wait wait s1 wait wait poweroff',
             expect=[SWAP_LINE('BRG')]),
        Boot(f'wait wait s1 wait wait {OPEN_SWAP}' + ' left wait' * 5 + ' menu wait wait s1 wait wait poweroff',
             expect=[SWAP_LINE('Off')]),
    ],
    # Channel Swap: the swap leaves the film's curves following CURVES.BIN as they were (the flags' other bits);
    # Channel Swap: with a file, a swap set by hand makes the mix (which carries the swap) the user's own, so a new
    # file's mix does not reach COLOR 1 ("changed") until the film is picked again or the Mix row is reset
    'channel-swap-keeps-the-curves-file-flags': [
        Boot(f's1 wait wait {PICK_FILM_2} s1 wait wait poweroff', card={'CURVES.BIN': 'CURVES_A'},
             expect=[*ck_line('yes', 'taken', 20, 15, 1), SWAP_LINE('Off')]),
        Boot(f'wait wait s1 wait wait {OPEN_SWAP} right wait menu wait wait s1 wait wait poweroff',
             expect=[*ck_line('yes', 'the same', 20, 15, 1), SWAP_LINE('R-G')]),
        Boot('wait wait s1 wait wait poweroff', card={'CURVES.BIN': 'CURVES_B'},
             expect=[*ck_line('yes', 'taken', 20, 14, 1), SWAP_LINE('R-G')]),
    ],
    # Channel Swap: a CURVES.BIN v2 entry's byte 19 gives its film's Channel Swap; it follows the file (with the
    # mix) until set on the camera, then stays the user's own
    'channel-swap-follows-the-film': [
        Boot(f's1 wait wait {PICK_FILM_2} s1 wait wait poweroff', card={'LOOKS.BIN': 'LOOKS_GRAIN', 'CURVES.BIN': 'CURVES_SWAP'},
             expect=[FILM_2_LINE, *ck_line('yes', 'taken', 20, 15, 1), SWAP_LINE('R-G')]),
        Boot('wait wait s1 wait wait poweroff', card={'CURVES.BIN': 'CURVES_GRAIN'},
             expect=[*ck_line('yes', 'taken', 20, 15, 1), SWAP_LINE('Off')]),
        Boot('wait wait s1 wait wait poweroff', card={'CURVES.BIN': 'CURVES_SWAP'},
             expect=[*ck_line('yes', 'taken', 20, 15, 1), SWAP_LINE('R-G')]),
        Boot(f'wait wait s1 wait wait {OPEN_SWAP} right wait menu wait wait s1 wait wait poweroff',
             expect=[*ck_line('yes', 'the same', 20, 15, 1), SWAP_LINE('G-B')]),
        Boot('wait wait s1 wait wait poweroff', card={'CURVES.BIN': 'CURVES_GRAIN'},
             expect=[*ck_line('yes', 'taken', 20, 15, 1), SWAP_LINE('G-B')]),
    ],
    # Black and white: B&W (6) .. B&W Green (10) after BRG on the row, kept over a power cycle (the filter in the
    # curves slot's +1, kept by cv_load), back to Off
    'channel-swap-bw-row-kept': [
        Boot(f's1 wait wait {OPEN_SWAP}' + ' right wait' * 6 + ' menu wait wait s1 wait wait poweroff', expect=[SWAP_LINE('B&W')]),
        Boot('wait wait s1 wait wait poweroff', expect=[SWAP_LINE('B&W')]),
        Boot(f'wait wait s1 wait wait {OPEN_SWAP}' + ' right wait' * 4 + ' menu wait wait s1 wait wait poweroff',
             expect=[SWAP_LINE('B&W Green')]),
        Boot('wait wait s1 wait wait poweroff', expect=[SWAP_LINE('B&W Green')]),
        Boot(f'wait wait s1 wait wait {OPEN_SWAP}' + ' left wait' * 10 + ' menu wait wait s1 wait wait poweroff',
             expect=[SWAP_LINE('Off')]),
    ],
    # Black and white: a CURVES.BIN v2 entry's byte 19 = 9 gives its film B&W Red (6..10 were out of range before)
    'channel-swap-bw-follows-the-film': [
        Boot(f's1 wait wait {PICK_FILM_2} s1 wait wait poweroff', card={'LOOKS.BIN': 'LOOKS_GRAIN', 'CURVES.BIN': 'CURVES_SWAP_BW'},
             expect=[FILM_2_LINE, *ck_line('yes', 'taken', 20, 15, 1), SWAP_LINE('B&W Red')]),
    ],
    'channel-swap-out-of-range-not-valid': [
        Boot(f's1 wait wait {PICK_FILM_2} s1 wait wait poweroff',
             card={'LOOKS.BIN': 'LOOKS_GRAIN', 'CURVES.BIN': 'CURVES_SWAP_BAD'},
             expect=[FILM_2_LINE, *ck_line('no', 'not valid', 0, 15, 0), SWAP_LINE('Off')]),
    ],
    'curves-file-kept-in-camera': [
        Boot(f's1 wait wait {PICK_FILM_2} s1 wait wait poweroff', card={'CURVES.BIN': 'CURVES_A'},
             expect=[FILM_2_LINE, *ck_line('yes', 'taken', 20, 15, 1)]),
        Boot('wait wait s1 wait wait poweroff', card={'CURVES.BIN': None},
             expect=[FILM_2_LINE, *ck_line('yes', 'none', 20, 15, 1)]),
        Boot('wait wait s1 wait wait poweroff', card={'CURVES.BIN': 'CURVES_A'},
             expect=[*ck_line('yes', 'the same', 20, 15, 1)]),
    ],
    'curves-file-new-values-follow-edits-stay': [
        Boot(f's1 wait wait {PICK_FILM_2} s1 wait wait poweroff', card={'CURVES.BIN': 'CURVES_A'},
             expect=[*ck_line('yes', 'taken', 20, 15, 1)]),
        Boot('wait wait s1 wait wait poweroff', card={'CURVES.BIN': 'CURVES_B'},
             expect=[*ck_line('yes', 'taken', 20, 15, 1)]),
        Boot(f'wait wait s1 wait wait {EDIT_RGB} s1 wait wait poweroff',
             expect=[*ck_line('yes', 'the same', 20, 14, 1)]),
        Boot('wait wait s1 wait wait poweroff', card={'CURVES.BIN': 'CURVES_A'},
             expect=[*ck_line('yes', 'taken', 20, 14, 1)]),
    ],
    # #125: a card whose CURVES.BIN matches none of the camera's films (another card's standard pair) is not taken:
    # the copy in M and the films' built-ins stay (on v0.41-beta4 it was taken, 0 films matched, the built-ins went
    # flat); a matching new file is still taken afterwards
    'curves-file-matching-no-film-not-taken': [
        Boot(f's1 wait wait {PICK_FILM_2} s1 wait wait poweroff', card={'CURVES.BIN': 'CURVES_A'},
             expect=[FILM_2_LINE, *ck_line('yes', 'taken', 20, 15, 1)]),
        Boot('wait wait s1 wait wait poweroff', card={'CURVES.BIN': 'CURVES_NONE'},
             expect=[FILM_2_LINE, *ck_line('yes', re.escape('not taken (it matches none of the films), the copy kept'),
                                           20, 15, 1)]),
        Boot('wait wait s1 wait wait poweroff', card={'CURVES.BIN': 'CURVES_A'},
             expect=[*ck_line('yes', 'the same', 20, 15, 1)]),
        Boot('wait wait s1 wait wait poweroff', card={'CURVES.BIN': 'CURVES_B'},
             expect=[*ck_line('yes', 'taken', 20, 15, 1)]),
    ],
    # #125, what stays: a new pair (a film set the camera never had and its CURVES.BIN) is taken, matched against the
    # new films (all 20; 16 against the old ones)
    'curves-file-of-a-new-film-set-taken': [
        Boot(f's1 wait wait {PICK_FILM_2} s1 wait wait poweroff', card={'CURVES.BIN': 'CURVES_A'},
             expect=[*ck_line('yes', 'taken', 20, 15, 1)]),
        Boot('wait wait s1 wait wait poweroff', card={'LOOKS.BIN': 'LOOKS_WB', 'CURVES.BIN': 'CURVES_WB'},
             expect=[*ck_line('yes', 'taken', 20, 15, 1)]),
    ],
    # card grain (owner, 2026-12-01: LookLab's export lost the grain): a CURVES.BIN v2 entry's G gives its film's Film
    # Grain strength, Grain Size and Halation Radius; they follow the file (a v1 file: the level's grain, Medium,
    # Bloom) until changed on the camera, then stay the user's own
    'curves-file-grain-and-radius-follow-the-film': [
        Boot(f's1 wait wait {PICK_FILM_2} s1 wait wait poweroff', card={'LOOKS.BIN': 'LOOKS_GRAIN', 'CURVES.BIN': 'CURVES_GRAIN'},
             expect=[FILM_2_LINE, *ck_line('yes', 'taken', 20, 15, 1), GRAIN_LINE('4 Coarse'), RADIUS_LINE('Wide')]),
        Boot('wait wait s1 wait wait poweroff', card={'CURVES.BIN': 'CURVES_GRAIN_A'},
             expect=[FILM_2_LINE, *ck_line('yes', 'taken', 20, 15, 1), GRAIN_LINE('5 Medium'), RADIUS_LINE('Medium')]),
        Boot('wait wait s1 wait wait poweroff', card={'CURVES.BIN': 'CURVES_GRAIN'},
             expect=[*ck_line('yes', 'taken', 20, 15, 1), GRAIN_LINE('4 Coarse'), RADIUS_LINE('Wide')]),
        Boot(f'wait wait s1 wait wait {OPEN_HALATION} sub+1 wait down wait main-1 wait menu wait wait s1 wait wait poweroff',
             expect=[GRAIN_LINE('3 Coarse'), RADIUS_LINE('Medium')]),
        Boot('wait wait s1 wait wait poweroff', card={'CURVES.BIN': 'CURVES_GRAIN_A'},
             expect=[*ck_line('yes', 'taken', 20, 15, 1), GRAIN_LINE('3 Coarse'), RADIUS_LINE('Medium')]),
    ],
    'curves-file-grain-out-of-range-not-valid': [
        Boot(f's1 wait wait {PICK_FILM_2} s1 wait wait poweroff',
             card={'LOOKS.BIN': 'LOOKS_GRAIN', 'CURVES.BIN': 'CURVES_GRAIN_BAD'},
             expect=[FILM_2_LINE, *ck_line('no', 'not valid', 0, 15, 0), GRAIN_LINE('5 Medium'), RADIUS_LINE('Medium')]),
        Boot('wait wait s1 wait wait poweroff', card={'CURVES.BIN': 'CURVES_GRAIN_V1'},
             expect=[*ck_line('no', 'not valid', 0, 15, 0), GRAIN_LINE('5 Medium')]),
    ],
    'curves-file-none-or-not-valid': [
        Boot(f's1 wait wait {PICK_FILM_2} s1 wait wait poweroff',
             expect=[FILM_2_LINE, *ck_line('no', 'none', 0, 15, 0)]),
        Boot('wait wait s1 wait wait poweroff', card={'CURVES.BIN': 'CURVES_BAD'},
             expect=[*ck_line('no', 'not valid', 0, 15, 0)]),
    ],
    'card-edits-and-bundles-unused-with-films-in-camera': [
        Boot('s1 wait wait poweroff'),
        Boot('wait wait s1 wait wait poweroff', card={'BUNDLES.BIN': 'BUNDLES_HUE', 'EDITS.BIN': 'EDITS_EMPTY'},
             expect=CARD_FILES_UNUSED_LINES),
        Boot('wait wait s1 wait wait poweroff', card={'DEBUG.TXT': None}, no_log=True, watch=CARD_FILE_READS,
             hits=no_card_file_reads),
    ],
    'grid-row-gives-the-bottom-bar-back': [
        Boot(GRID_ROW_AND_BACK),
    ],
    'tone-page-front-dial-picks-the-point-rear-moves-it': [
        Boot(FIVE_POINT_PAGE),
    ],
    'tone-page-back-on-returning-to-the-row': [
        Boot(FIVE_POINT_LEAVES),
    ],
    'tone-page-header-in-the-cameras-places': [
        Boot(FIVE_POINT_HEADER),
    ],
    'five-point-curve-star-only-when-changed-from-the-film': [
        Boot(FIVE_POINT_STAR(newest_looks().read_bytes())),
    ],
    'five-point-curve-star-without-a-film-is-any-value-set': [
        Boot(FIVE_POINT_STAR_NO_FILM),
    ],
    'five-point-curve-reset-goes-back-to-the-film': [
        Boot(FIVE_POINT_RESET(newest_looks().read_bytes())),
    ],
    'five-point-curve-reset-of-blacks-whites-goes-back-to-the-film': [
        Boot(FIVE_POINT_RESET_BW(newest_looks().read_bytes())),
    ],
    'five-point-curve-reset-without-a-film-gives-0': [
        Boot(FIVE_POINT_RESET_NO_FILM),
    ],
    'color-star-and-reset-count-color-mix': [Boot(PROFILE_STAR('Color Mix', 'main+1 wait', 'main-1 wait'))],
    'color-star-and-reset-count-rgb-curves': [
        Boot(PROFILE_STAR('Highlight & Shadow', 'info wait main+1 wait', 'info wait main-1 wait')),
    ],
    'color-star-and-reset-count-channel-swap': [Boot(PROFILE_STAR('Channel Swap', 'right wait', 'left wait'))],
    'color-star-and-reset-count-grain-size': [Boot(PROFILE_STAR('Film Grain', 'sub-1 wait', 'sub+1 wait'))],
    'color-star-and-reset-count-halation-radius': [Boot(PROFILE_STAR('Halation', 'sub-1 wait', 'sub+1 wait'))],
    'color-star-and-reset-count-color-mix-on-color-4': [Boot(COLOR4_STAR)],
    'color-own-star-counts-color-mix-while-a-film-is-on': [Boot(OWN_STAR_WITH_A_FILM_ON)],
    'color-own-star-off-while-a-film-is-on': [Boot(NO_OWN_STAR_WITH_A_FILM_ON)],
    'color-reset-clears-the-curves-record': [Boot(PROFILE_RESET)],
    'curves-reset-on-tone-resets-all-curves': [Boot(CURVES_RESET(0))],
    'curves-reset-on-red-resets-all-curves': [Boot(CURVES_RESET(1))],
    'curves-reset-on-green-resets-all-curves': [Boot(CURVES_RESET(2))],
    'curves-reset-on-blue-resets-all-curves': [Boot(CURVES_RESET(3))],
    'curves-reset-on-red-with-only-tone-changed': [Boot(CURVES_RESET_ONLY_TONE)],
    'curves-reset-then-a-dial-with-ok-held-leaves-tone': [Boot(CURVES_RESET_THEN_DIAL)],
    'curves-reset-guide-counts-all-curves': [Boot(CURVES_GUIDE_SHARED)],
    'curves-reset-keeps-color-mix-and-the-bw-filter': [Boot(CURVES_RESET_KEEPS)],
    'film-reset-keeps-the-colors-own-settings': [Boot(FILM_RESET_KEEPS_OWN)],
    'curves-reset-goes-back-to-the-film': [
        Boot(CURVES_RESET_FILM(newest_looks().read_bytes()), card={'CURVES.BIN': 'CURVES_F1'}),
    ],
    'five-point-curve-guide-key-is-the-cameras-size': [
        Boot(FIVE_POINT_GUIDE_KEY),
    ],
    'tone-page-guide-reads-tone': [
        Boot(FIVE_POINT_GUIDE_NAMES),
    ],
    'five-point-curve-draws-blacks-as-the-camera-applies-them': [
        Boot(FIVE_POINT_BLACKS_AS_APPLIED),
    ],
    'mix-page-ring-split-in-thirds': [
        Boot(MIX_THIRDS),
    ],
    'mix-page-three-rings-for-the-strength': [
        Boot(MIX_RINGS),
    ],
    'mix-page-titled-color-mix': [
        Boot(MIX_TITLE),
    ],
    'mix-page-thirds-tinted-for-their-colour': [
        Boot(MIX_WHEEL_TINT),
    ],
    'mix-page-guide-names-the-colour': [
        Boot(MIX_GUIDE_COLOUR),
    ],
    'curve-pages-guide-names-the-colour': [
        Boot(CURVES_GUIDE_COLOUR),
    ],
    'curve-pages-titled-curves': [
        Boot(CURVES_TITLE),
    ],
    # camera test 2 of #152 (owner, 2026-12-13): on the camera the Curves title was cut to the guide's stock 50 rows.
    # cv_gfd finds the guide picture's object near its frame's (om-emu: at 0x1a0) and grows it; its debug log line.
    # camera test 3 (2026-12-13): the camera never looks the guide frame up (frame lookups 0), so the guide picture's
    # own lookup (16247 / 16248) finds the object in the caller's frame (cv_gpd; om-emu: frame word 48).
    'curves-title-guide-found-at-its-own-lookup': [
        Boot(HS_ROW + 'info wait wait s1 wait wait',
             expect=[r"^Curves title at the guide's own lookup: lookups [1-9]\d* \(last return [0-9A-Fa-f]{8}\), "
                     r'object found [1-9]\d* \(frame word \d+, at 6[0-3][0-9A-Fa-f]{6}\), grown \d+, put back \d+, not found 0']),
    ],
    'curves-title-guide-object-found-and-grown': [
        Boot(HS_ROW + 'wait s1 wait wait',
             expect=[r'^Curves title: guide frame lookups [1-9]\d*, from another caller \d+ \(last [0-9A-Fa-f]{8}\), '
                     r'guide object found [1-9]\d* \(offset 000001[Aa]0\), grown [1-9]\d*, put back \d+, not found 0 ']),
    ],
    'curve-pages-share-the-grid-and-grey-points': [
        Boot(CURVES_GRID),
    ],
    'tone-page-end-dot-drawn-whole-over-the-edge': [
        Boot(TONE_END_DOT_WHOLE),
    ],
    'tone-page-black-dot-slides-along-the-bottom': [
        Boot(TONE_BLACK_DOT_SLIDES),
    ],
    'tone-page-white-dot-slides-along-the-top': [
        Boot(TONE_WHITE_DOT_SLIDES),
    ],
    'rgb-page-black-dot-slides-along-the-bottom': [
        Boot(RGB_BLACK_DOT_SLIDES),
    ],
    'tone-page-draws-whites-at-the-curve-end': [
        Boot(FIVE_POINT_WHITES_DRAWN),
    ],
    'tone-curve-info-steps-through-the-rgb-colours': [
        Boot(TONE_CURVE_STEPS),
    ],
    'tone-curve-rgb-pages-tinted-toward-the-colour': [
        Boot(TONE_CURVE_TINT),
    ],
    'tone-curve-star-counts-the-rgb-curves': [
        Boot(TONE_CURVE_STAR),
    ],
    'wb-to-highlight-shadow-sets-the-scene-in-the-row-refresh': [
        Boot(WB_HS_SWITCH, watch=SCENE_IN_UPDATE, hits=no_scene_set_in_update),
    ],
    'debug-log-written-at-releases-only': [
        Boot('s1 wait wait s1 wait wait s1 wait wait poweroff', expect=[DEBUG_LOG_RELEASES_ONLY]),
    ],
    'debug-log-card-write-off-the-shutter-task': [
        Boot('s1 wait wait s1 wait wait s1 wait wait poweroff', expect=[DEBUG_LOG_RELEASES_ONLY], watch=LOG_WRITER,
             tids=True, hits=log_written_off_the_shutter_task),
    ],
    'debug-log-times-the-shutter-events-and-writes': [
        Boot('s1 wait wait s1 wait wait s1 wait wait poweroff', expect=[DEBUG_LOG_RELEASES_ONLY, SHOT_TIMING_LINE],
             watch=SHOT_TIMING, tids=True, hits=shot_timing_measured),
    ],
    'debug-log-off-writes-no-log': [
        Boot('s1 wait wait s1 wait wait s1 wait wait poweroff', card={'DEBUG.TXT': None}, no_log=True, watch=LOG_GATE,
             hits=card_gate_first_event_only),
    ],
    'noise-filter-row-follows-the-camera-setting': [
        Boot(NOISE_FILTER_OFF_ROW),
    ],
    # #72: switching films fast in the Picture Mode list rebooted the camera; the group's record (cm_hp) was kept at
    # every step. Now none while the list stays open (FILM 1 <-> FILM 2 and the films after), once as it closes (OK).
    'film-list-keeps-the-record-once-as-it-closes': [
        Boot('s1 wait wait ok wait ok wait' + ' right wait' * 5 + ' count:{cm_hp}:*' + ' left wait right wait' * 6 +
             ' right wait' * 6 + ' expect:count:{cm_hp}=0 ok wait wait expect:count:{cm_hp}=1 menu wait wait'
             ' s1 wait wait poweroff'),
    ],
    # #72: the super control panel's dials step the films too: no record keep while it stays open, one as it closes.
    'control-panel-dial-keeps-the-record-once-as-it-closes': [
        Boot('s1 wait wait ok wait count:{cm_hp}:*' + ' main+1 wait' * 8 + ' expect:count:{cm_hp}=0 menu wait wait'
             ' expect:count:{cm_hp}=1 s1 wait wait poweroff'),
    ],
    # border preview: with no Border on any COLOR, the grid read (bl_gv) asks the GUI for no picture mode (111): a
    # menu open and close makes the camera's own 26 reads, as stock on om-emu 88e6502 (with the extra read: 52).
    # #167 lv15: with the driver's fixed wait (SETTLE=0): its settle, which decides when the next key goes in, ends the
    # menu's steps one shooting-screen update later on some builds whose code moved (27 reads; 26 on all of them with
    # the fixed wait). Crop built-in 7 (main merged into feature/crop-built-in, 2026-12-18): 27 there even with the
    # fixed wait (both parents 26; idle reads the same, a longer menu window 39 vs 38: one more update in the window),
    # so 26 or 27 (owner: "allow 26 or 27"); the bug this guards against gives 52
    'border-preview-grid-read-asks-only-what-it-needs': [
        Boot('s1 wait wait count:{gui_get}:6f menu wait wait menu wait wait expect:count:{gui_get}=26..27 poweroff',
             env=(('SETTLE', '0'),)),
    ],
    'color-wheel-dial-label-follows-the-page': [
        Boot(WHEEL_PAGE_LABELS),
    ],
    'color-wheel-dial-label-resets-with-the-page': [
        Boot(WHEEL_RESET_LABEL),
    ],
    'color-wheel-readout-keeps-the-callers-a2': [
        Boot(WHEEL_READOUT_KEEPS_A2),
    ],
    'color-wheel-front-dial-skips-all-colors': [
        Boot(WHEEL_DIAL_SKIPS_ALL),
    ],
    'color-wheel-tone-readout-keeps-the-callers-a2': [
        Boot(TONE_READOUT_KEEPS_A2),
    ],
    'color-wheel-hsl-bar-shows-the-colour': [
        Boot(WHEEL_HSL_BAR),
    ],
    'color-wheel-hsl-bar-sets-its-own-colours': [
        Boot(WHEEL_BAR_COLOURS),
    ],
    'hsl-bar-true-at-low-saturation-swatch-at-default': [
        Boot(HSL_LOW_SAT),
    ],
    'color-wheel-info-steps-hue-saturation-luminance': [
        Boot(WHEEL_INFO_STEPS_HSL),
    ],
    'color-wheel-opens-on-hue': [
        Boot(WHEEL_OPENS_ON_HUE),
    ],
    'color-wheel-delete-does-nothing': [
        Boot(WHEEL_DELETE_NOTHING),
    ],
    'hsl-and-split-tone-bars-leave-room-for-reset': [
        Boot(BARS_CLEAR_RESET),
    ],
    'reset-hint-over-the-band': [
        Boot(RESET_OVER_THE_BAND),
    ],
    # the viewfinder's hint: x 524..703, y 528..577 of its 800 x 600 GUI, x 1.28 on the shot
    'reset-hint-over-the-band-in-the-viewfinder': [
        Boot('s1 ok ok wait down wait down wait expect:noink:669,674,902,741 main+1 wait expect:ink:669,674,902,741 '
             'down wait expect:noink:669,674,902,741 main+1 wait expect:ink:669,674,902,741 poweroff', env=(('DEVICE', 'evf'),)),
    ],
    # hsl-swatches: hv_pub notes viewfinder Styles 1 / 2, where hv_view takes the rear screen's rectangles
    'bar-gradients-note-the-viewfinder-style': [
        Boot(f's1 wait wait {OPEN_WHEEL} expect:mem:{{hv_style}}=02000000 poweroff', env=(('DEVICE', 'evf'),)),
        Boot(f's1 wait wait {EVF_STYLE(1)} {OPEN_WHEEL} expect:mem:{{hv_style}}=01000000 poweroff', env=(('DEVICE', 'evf'),)),
    ],
    'split-tone-row-opens-the-shadows-wheel': [
        Boot(SPLIT_ROW_OPENS),
    ],
    'split-tone-row-info-steps-shadows-balance-highlights': [
        Boot(SPLIT_ROW_INFO),
    ],
    'split-tone-row-dial-sets-the-tints-only': [
        Boot(SPLIT_ROW_DIAL),
    ],
    'split-tone-row-star-follows-the-tints': [
        Boot(SPLIT_ROW_STAR),
    ],
    'split-tone-bar-shows-and-sets-the-tints-and-balance': [
        Boot(SPLIT_STRIP),
    ],
    'split-tone-row-balance-ignores-the-front-dial': [
        Boot(SPLIT_BALANCE_NO_DIAL),
    ],
    'split-tone-row-cursor-goes-back-to-the-tint': [
        Boot(SPLIT_CURSOR_BACK),
    ],
    'color-swatch-matches-the-bar-swatch': [
        Boot(SWATCH_MATCHES),
    ],
    'bars-centred-in-the-band': [
        Boot(f'{OPEN_WHEEL} {BAR_CENTRED} down wait {BAR_CENTRED} poweroff'),
    ],
    'split-tone-dials-work-on-the-colour-info-went-back-to': [
        Boot(SPLIT_DIALS_AFTER_INFO),
    ],
    'split-tone-row-wheel-except-on-balance': [
        Boot(SPLIT_KEEPS_WHEEL, watch=('C3D_UPD',), regs=True, hits=split_row_keeps_wheel),
    ],
    'row-pages-ask-for-no-camera-wheel': [
        Boot(ROWS_NO_WHEEL, watch=('C3D_UPD',), regs=True, hits=only_wheel_rows_ask),
    ],
    'split-tone-balance-kept-over-a-power-cycle': [
        Boot(BALANCE_KEPT),
        Boot(BALANCE_KEPT_AGAIN),
    ],
    'split-tone-balance-hides-color-and-tint': [
        Boot(SPLIT_BALANCE_NO_LABELS),
    ],
    'color-wheel-bar-has-an-info-hint': [
        Boot(WHEEL_INFO_HINT),
    ],
    'split-tone-bar-has-an-info-hint': [
        Boot(SPLIT_INFO_HINT),
    ],
    # menu-order: Halation's and Film Grain's rows open their page (no camera wheel, no "Color" / "Tint", no dial
    # mark): the rear dial steps Strength, the front dial Radius / Size, each on the page at once; INFO changes nothing;
    # the row's '*' follows the Radius alone too
    # menu-order (owner: "darken the background ... to match the default firmware's sliders"; "move the title and helper
    # text outside the box, as is done for contrast"): the two bars on the Contrast bar's ground (palette 62's
    # 0x99282828, luma 29 over om-emu's black), the title band clear over the live view
    'halation-and-grain-pages-on-the-camera-slider-ground': [
        Boot(f's1 wait wait ok wait ok wait {PM_DOWN("Contrast")} {PAGE_GROUND("300,580")} poweroff'),
        Boot(f's1 wait wait {OPEN_HALATION} {PAGE_GROUND("395,545")} {PAGE_GROUND("290,560")} {PAGE_CLEAR} '
             f'down wait {PAGE_GROUND("395,545")} {PAGE_CLEAR} poweroff'),
    ],
    # hsl-swatches: a row page (its own picture in the bars' buffers) paints no bar colours; the H / S / L bar's come back
    'colour-bars-not-painted-on-row-pages': [
        Boot(f'{OPEN_WHEEL} {HV_HSL(0, 0, 0, 0, 0)} {PM_MOVE("Color wheel", "Halation")} {HV_OFF} '
             f'{PM_MOVE("Halation", "Color wheel")} {HV_HSL(0, 0, 0, 0, 0)} poweroff'),
    ],
    # hsl-swatches (owner: the H/S/L and Split Tone hints sat closer to the band than the other pages' titles): the
    # hints' word and INFO key on the titles' line (docs/DESIGN.md B2), Halation's title rows 460..493: ink there, the
    # rows under their outline and shadow (to 498: the slash, the key) down to the band (y 510) clear
    'bar-hints-on-the-titles-line': [
        Boot(f'{OPEN_WHEEL} expect:ink:140,460,400,493 expect:noink:140,500,400,508 down wait '
             f'expect:ink:140,460,400,493 expect:noink:140,500,158,508 poweroff'),   # under "S" (the "p" descends)
    ],
    'halation-and-grain-page-knobs-lime': [
        Boot(f's1 wait wait {OPEN_HALATION} {PAGE_COLOURS(0)} down wait {PAGE_COLOURS(1)} up wait {PAGE_COLOURS(0)} poweroff'),
    ],
    'halation-and-grain-pages-show-both-values': [
        Boot(f's1 wait wait {OPEN_HALATION} {AXIS_IS(6)} {PAGE_IS(0, 0, 2)} {LABEL_IS("blank")} {MARK_IS(False)} '
             f'expect:noink:{COLOR_WORDS} expect:noink:{STAR_BOX("Halation")} sub-1 wait {PAGE_IS(0, 0, 3)} '
             f'expect:ink:{STAR_BOX("Halation")} main+1 wait expect:p:62=01 {PAGE_IS(0, 1, 3)} info wait {PAGE_IS(0, 1, 3)} '
             f'down wait {PAGE_IS(1, 0, 2)} sub+1 wait {PAGE_IS(1, 0, 1)} main+1 wait main+1 wait {PAGE_IS(1, 2, 1)} '
             f'up wait {PAGE_IS(0, 1, 3)} menu wait wait s1 wait wait poweroff',
             expect=[RADIUS_LINE('Wide'), GRAIN_LINE('2 Fine')]),
    ],
    # ... and the rows around them get the camera's own back: Border's slider, the Split toning row's Shadows page and bar
    'halation-page-leaves-the-other-rows-as-they-were': [
        Boot(f's1 wait wait {OPEN_HALATION} {PAGE_IS(0, 0, 2)} {PM_MOVE("Halation", "Split toning")} {AXIS_IS(5)} '
             f'{STRIP_IS(0, 0, 0, 0, 0, 0)} {MARK_IS(True)} {LABEL_IS("Tint")} poweroff'),
    ],
    'split-tone-balance-hides-the-dial-mark': [
        Boot(SPLIT_BALANCE_NO_MARK),
    ],
    'picture-mode-rows-in-order': [
        Boot(PM_ORDER),
    ],
    'split-tone-row-shows-a-films-tints': [
        Boot(SPLIT_ROW_FILM(newest_looks().read_bytes())),
    ],
    'color-wheel-delete-on-another-row-does-nothing': [
        Boot(WHEEL_DELETE_OFF_ROW),
    ],
    'color-wheel-saturation-guide-names-the-page': [
        Boot(WHEEL_SAT_GUIDES),
    ],
    'picture-mode-closes-after-30-s-idle': [
        Boot(PICTURE_MODE_IDLE_30S, env=FIXED_WAIT),
    ],
    'super-control-panel-closes-after-8-s-idle': [
        Boot(PANEL_IDLE_8S, env=FIXED_WAIT),
    ],
    'picture-mode-rear-dial-restarts-the-idle-time': [
        Boot(WHEEL_DIAL_KEEPS_OPEN('main'), env=FIXED_WAIT),
    ],
    'picture-mode-front-dial-restarts-the-idle-time': [
        Boot(WHEEL_DIAL_KEEPS_OPEN('sub'), env=FIXED_WAIT),
    ],
    'picture-mode-up-key-restarts-the-idle-time': [
        Boot(PICTURE_MODE_KEEPS_OPEN('up'), env=FIXED_WAIT),
    ],
    'picture-mode-touch-restarts-the-idle-time': [
        Boot(PICTURE_MODE_TOUCH_30S, env=FIXED_WAIT),
    ],
    'super-control-panel-touch-keeps-8-s': [
        Boot(PANEL_TOUCH_8S, env=FIXED_WAIT),
    ],
    'function-screen-touch-keeps-8-s': [
        Boot(FUNCTION_TOUCH_8S, env=FIXED_WAIT),
    ],
    'white-balance-closes-after-8-s-idle': [
        Boot(WHITE_BALANCE_IDLE_8S, env=FIXED_WAIT),
    ],
    'color-wheel-dial-step-writes-the-cursor-only': [
        Boot(WHEEL_STEP_WRITES_CURSOR),
    ],
    'extras-dial-step-writes-the-cursor-only': [
        Boot(EXTRAS_STEP_WRITES_CURSOR),
    ],
    'mix-and-rgb-color-guide-as-the-tone-curves': [
        Boot(COLOR_GUIDE_STYLE),
    ],
    'mix-and-rgb-dial-step-writes-the-panel-mode-only': [
        Boot(MIX_STEP_WRITES_MODE),
    ],
    'driver-watch-from-start-up-reads-thread-ids': [
        Boot('wait poweroff', watch=WATCH_FROM_START_UP, env=(('WTID', '1'),), hits=watch_hit_seen),
    ],
    'film-switch-writes-only-changed-settings': [
        Boot('s1 wait wait poweroff'),
        Boot(FILM_SWITCH_WRITES, expect=[FILM_3_LINE, NO_STAR_LINE]),
    ],
    'film-mix-touched-back-no-star': [
        Boot(MIX_BACK_NO_STAR[0], card={'CURVES.BIN': 'CURVES_F1'}),
        Boot(MIX_BACK_NO_STAR[1]),
        Boot(MIX_BACK_NO_STAR[2], expect=[r'^Picture mode: COLOR 1, FILM 2\b']),
    ],
    'video-boot-after-photo-boot': [
        Boot('s1 wait wait poweroff'),
        Boot(VIDEO_BOOT, expect=VIDEO_BOOT_LINES, photo_switch=PHOTO_SWITCH_VIDEO),
    ],
    # fwver 1: the page gets our line under the camera's own: 2 lines, line 1 "Caduceus : " + the build's name (drawn:
    # label and value), the Body line as it was (om-emu: "0.0"), and OK goes back to the same menu screen.
    'firmware-version-page-shows-our-line': [
        Boot(f's1 wait wait {FV_WALK} fhash:menu {FV_AT}=02 {FV_AT}+80=0400 {FV_AT}+84={ST_FWV & 255:02x}{ST_FWV >> 8:02x} '
             f'{FV_AT}+208=30002e0030000000 ok wait wait expect:atmem expect:ink:270,305,420,360 '
             'expect:ink:480,305,550,360 ok wait wait fhash:back expect:fsame:menu:back poweroff'),
    ],
    # ... a name of 14 letters (the most with one camera line) shows whole: the value boxes are wider (build.py DATA)
    'firmware-version-long-name-shows-whole': [
        Boot(f's1 wait wait {FV_NAME("v0.00-longname")} {FV_WALK} {FV_AT}=02 {FV_LINE(1, "v0.00-longname")} '
             'ok wait wait expect:atmem expect:ink:565,305,770,360 poweroff'),
    ],
    # ... the build's own name (VERSION's first word without its "v") fits after a Lens line: v0.40-beta's "v0.40-beta"
    # (10 letters) did not, and the camera showed no line of ours with a lens on (owner, 2026-11-18).
    'firmware-version-build-name-fits-after-a-lens': [
        Boot(f's1 wait wait {FV_LENS} {FV_WALK} {FV_AT}=03 ok wait wait expect:atmem poweroff'),
    ],
    # ... after a Lens line ours is the third (9 letters of room) ...
    'firmware-version-our-line-after-a-lens': [
        Boot(f's1 wait wait {FV_LENS} {FV_NAME("v0.00-abc")} {FV_WALK} {FV_AT}=03 {FV_LINE(2, "v0.00-abc")} '
             'ok wait wait expect:atmem expect:ink:270,340,420,390 poweroff'),
    ],
    # ... and a name that does not fit there is left out whole (never cut short): 2 lines, nothing in a third row.
    'firmware-version-name-too-long-left-out': [
        Boot(f's1 wait wait {FV_LENS} {FV_NAME("v0.00-abcd")} {FV_WALK} {FV_AT}=02 '
             'ok wait wait expect:atmem expect:noink:270,366,420,392 poweroff'),
    ],
    # ... and fv_add never runs while the camera starts, idles or powers off (the start-up rule)
    'firmware-version-line-not-at-start-up': [
        Boot('wait poweroff', watch=('fv_add',), hits=fv_not_run),
    ],
}

# Tests the current release fails, with the reason. They do not fail a run. Remove an entry once main passes it.
KNOWN_FAILURES = {}   # v0.30 test 8: 'film-kept-with-no-half-press-after-pick' passes with PR #56 (early load)
# Errors a test's runner turns into a failure of that test, not of the whole run.
RUNNER_ERRORS = (subprocess.TimeoutExpired, RuntimeError, OSError, ValueError, KeyError, IndexError)


def check_emu_pin(emu):
    """Exits unless om-emu is at the pinned commit. Warns when the pin is older than EMU_MAX_AGE_DAYS."""
    pin = EMU_PIN.relative_to(REPO)
    m = EMU_PIN_LINE.fullmatch(EMU_PIN.read_text().strip())
    if not m:
        sys.exit(f"{pin}: expected one line, 'COMMIT YYYY-MM-DD' with the full 40-character commit")
    pinned, checked = m.groups()
    emu_rev = git('rev-parse', 'HEAD', cwd=pathlib.Path(emu).parent) or '?'
    if emu_rev != pinned:
        sys.exit(f'om-emu is at {emu_rev[:7]}, but {pin} names {pinned[:7]}: run research/setup.sh')
    age = (datetime.date.today() - datetime.date.fromisoformat(checked)).days
    if age > EMU_MAX_AGE_DAYS:
        print(f'om-emu: the pin was last checked {age} days ago. Run tools/emulator/bump_om_emu.sh.', file=sys.stderr)


def git(*args, cwd=REPO):
    r = subprocess.run(['git', *args], cwd=cwd, capture_output=True, text=True)
    return r.stdout.strip() if r.returncode == 0 else None


def pass_path(cwd=REPO):
    d = git('rev-parse', '--absolute-git-dir', cwd=cwd)
    return pathlib.Path(d, PASS_FILE) if d else None


def read_pass(cwd=REPO):
    p = pass_path(cwd)
    try:
        return json.loads(p.read_text()) if p else None
    except (OSError, ValueError):
        return None


def record_pass(build):
    """Writes the pass that pr_gate.py checks, only for committed code: a dirty tree is not what a PR proposes."""
    head, dirty, p = git('rev-parse', 'HEAD'), git('status', '--porcelain'), pass_path()
    try:
        built = json.loads((build / 'build.json').read_text()).get('source_sha256')
    except (OSError, ValueError):
        built = None
    if built != source_digest(REPO):
        print('No pass recorded for the pull request check: the build is not from this checkout, build it again')
    elif head and dirty == '' and p:
        p.write_text(json.dumps({'head': head, 'build': str(build)}))
        print(f'Pass recorded on {head[:12]} for the pull request check')
    else:
        print('No pass recorded for the pull request check: commit your changes, then run the suite again')


ARG_MAX_ONE = 131072   # Linux's limit on one command-line argument (MAX_ARG_STRLEN)


def tokens_arg(tokens, d):
    """tokens for DRIVER, or @FILE in d when the list is over ARG_MAX_ONE."""
    if len(tokens.encode()) < ARG_MAX_ONE:
        return tokens
    fd, path = tempfile.mkstemp(dir=d, prefix='tokens-', suffix='.txt')
    os.close(fd)
    pathlib.Path(path).write_text(tokens)
    return '@' + path


def node(*args, env=None, timeout=BOOT_TIMEOUT_S):
    return subprocess.run(['node', *map(str, args)], env=env, capture_output=True, text=True, timeout=timeout)


def card_tool(emu, *args):
    r = node(f'{emu}/bin/card.mjs', *args)
    if r.returncode:
        raise RuntimeError(f'card.mjs {" ".join(map(str, args))}: {r.stderr.strip()}')


def make_card(emu, build, looks, path):
    card_tool(emu, 'new', path)
    card_tool(emu, 'mkdir', path, 'OM3MOD')
    for local, name in [(build / 'GUIDES.BIN', 'GUIDES.BIN'), (build / 'LABELS.BIN', 'LABELS.BIN'),
                        (looks, 'LOOKS.BIN'), (DEBUG_TXT, 'DEBUG.TXT')]:
        card_tool(emu, 'put', path, local, f'OM3MOD/{name}')


def read_log(emu, card, dest):
    """The boot's debug log, then removed from the card so the next boot cannot pass on a stale one."""
    r = node(f'{emu}/bin/card.mjs', 'get', card, LOG_PATH, dest)
    if r.returncode:
        return None
    card_tool(emu, 'rm', card, LOG_PATH)
    return [l.rstrip() for l in dest.read_bytes().decode('latin1').replace('\r', '').split('\n') if l.strip()]


def put_card_files(emu, card, files, fixtures, dest):
    """A copy of the card with each file put (from fixtures) or removed."""
    shutil.copy(card, dest)
    for fname, key in files.items():
        path = fname[1:] if fname.startswith('/') else f'OM3MOD/{fname}'   # '/...': from the card's root (a photo)
        node(f'{emu}/bin/card.mjs', 'rm', dest, path)                  # absent is fine
        if key is not None:
            parts = path.split('/')[:-1]                               # e.g. DCIM/100OLYMP/
            for k in range(1, len(parts) + 1):
                node(f'{emu}/bin/card.mjs', 'mkdir', dest, '/'.join(parts[:k]))   # (may exist)
            card_tool(emu, 'put', dest, fixtures[key], path)
    return dest


def make_fixtures(out, looks):
    d = out / 'fixtures'
    d.mkdir(parents=True, exist_ok=True)
    data = looks.read_bytes()
    names = [data[1312 + 16 * j:1328 + 16 * j].rstrip(b'\0').decode('latin1') for j in range(20)]
    paths = {}
    for k, make in FIXTURES.items():
        paths[k] = d / f'{k}.BIN'
        paths[k].write_bytes(make(data, names))
    return paths


def elf_symbols(path):
    """name -> address, from an ELF32 little-endian file's symbol tables."""
    b = path.read_bytes()
    shoff, = struct.unpack_from('<I', b, 0x20)
    shentsize, shnum = struct.unpack_from('<HH', b, 0x2e)
    secs = [struct.unpack_from('<10I', b, shoff + i * shentsize) for i in range(shnum)]
    syms = {}
    for _, kind, _, _, off, size, link, *_ in secs:
        if kind != 2:    # SHT_SYMTAB
            continue
        names = secs[link][4]
        for o in range(off, off + size, 16):
            n, value = struct.unpack_from('<II', b, o)
            syms[b[names + n:b.index(b'\0', names + n)].decode()] = value
    return syms


def boot_key(boot):
    return (boot.tokens, boot.mode_dial, boot.photo_switch, tuple(sorted(boot.card.items())), boot.watch, boot.hits,
            boot.env, boot.tids)


@functools.lru_cache(maxsize=None)
def writer_env(build):
    """#85: the debug log's writer task (lg_wk), made at the first logged event with DEBUG.TXT on the card. om-emu
    refuses to start a task entry it does not model, so session_ed1.mjs allows OM_WORKER_ENTRY's."""
    entry = elf_symbols(build / 'p.elf').get('lg_wk')
    return {'OM_WORKER_ENTRY': f'{entry:x}'} if entry is not None else {}


def run_boot(emu, build, d, i, boot, card, syms, fixtures=None):
    """Boot i in d, from card, with d/nv.bin as the camera's settings -> (next card, log lines or None, errors, a
    fatal error or None). syms caches the build's symbols for tokens that name them."""
    nxt = d / f'card{i}.omsd'
    if boot.card:
        card = put_card_files(emu, card, boot.card, fixtures, d / f'card{i}-in.omsd')
    tokens = boot.tokens
    if '{' in tokens or boot.watch:
        if not syms:
            syms.update({k: f'{v:x}' for k, v in elf_symbols(build / 'p.elf').items()})
        tokens = tokens.format_map(syms)
    env = {**os.environ, 'OM_EMU_MODEL': MODEL, 'NV_FILE': str(d / 'nv.bin'), 'MODE0': str(boot.mode_dial),
           'PSET0': str(boot.photo_switch)}
    env.update(writer_env(build))
    if boot.watch:
        env.update(WATCH=','.join(syms[n] for n in boot.watch), WSTR='1', WBOOT='1')
    if boot.tids:
        env.update(WTID='1')
    env.update(boot.env)
    try:
        r = node(DRIVER, emu, build / 'main.bin', card, d / f'boot{i}.json', nxt, tokens_arg(tokens, d), env=env)
    except subprocess.TimeoutExpired:
        return nxt, None, [], f'boot {i}: no result after {BOOT_TIMEOUT_S} s'
    (d / f'boot{i}.log').write_text(r.stdout + r.stderr)
    if r.returncode:
        return nxt, None, [], f'boot {i}: driver exit {r.returncode} (boot{i}.log)'
    if not nxt.exists():
        return nxt, None, [], f'boot {i}: driver saved no card (boot{i}.log)'
    errors = []
    if boot.tokens.split()[-1] == 'poweroff' and not json.loads((d / f'boot{i}.json').read_text())['log'][-1].get('power_off'):
        errors.append(f'boot {i}: the firmware did not power off (boot{i}.json)')
    if boot.hits:
        name = {int(syms[n], 16): n for n in boot.watch}
        hits = [(name[int(h['pc'], 16)], h.get('s'), *((h.get('tid'), h.get('hls')) if boot.tids else ()),
                 *((h['step'].split('#')[0], h['d0']) if boot.regs else ()))
                for h in json.loads((d / f'boot{i}.json').read_text())['hits']]
        errors += [f'boot {i}: {e} (boot{i}.json)' for e in boot.hits(hits)]
    if boot.saved:
        m = base64.b64decode(json.loads((d / 'nv.bin').read_text())['M'])
        for off, want in boot.saved:
            got = m[off:off + len(want) // 2].hex()
            if got != want:
                errors.append(f'boot {i}: saved M + {off:#x}: {got}, not {want} (nv.bin)')
    return nxt, read_log(emu, nxt, d / f'cadlog{i}.txt'), errors, None


def check_log(i, boot, lines):
    """boot i's expect and reject against its log lines -> errors, and whether the test must stop."""
    if boot.no_log:
        return ([f'boot {i}: unwanted {LOG_PATH} on the card'] if lines is not None else []), False
    if lines is None:
        return ([f'boot {i}: no {LOG_PATH} on the card'], True) if boot.expect or boot.reject else ([], False)
    return ([f'boot {i}: no line matches {p}' for p in boot.expect if not any(re.search(p, l) for l in lines)] +
            [f'boot {i}: unwanted line {l!r}' for p in boot.reject for l in lines if re.search(p, l)]), False


def run_shared(emu, build, d, boot, card0, fixtures=None):
    """A first boot that several tests share, run once in d -> run_boot's result, its errors naming d."""
    d.mkdir(parents=True, exist_ok=True)
    (d / 'nv.bin').unlink(missing_ok=True)
    try:
        nxt, lines, errors, fatal = run_boot(emu, build, d, 1, boot, card0, {}, fixtures)
    except RUNNER_ERRORS as e:
        nxt, lines, errors, fatal = None, None, [], f'boot 1: runner error: {e}'
    return nxt, lines, [f'{e}, shared boot in {d}' for e in errors], fatal and f'{fatal}, shared boot in {d}'


def run_test(name, boots, emu, build, card0, out, first=None, fixtures=None):
    """first: run_shared's result for boots[0], used in its place."""
    d = out / name
    d.mkdir(parents=True, exist_ok=True)
    (d / 'nv.bin').unlink(missing_ok=True)
    card, errors, syms = card0, [], {}
    for i, boot in enumerate(boots, 1):
        if i == 1 and first:
            card, lines, errs, fatal = first
            if not fatal and (card.parent / 'nv.bin').exists():
                shutil.copy(card.parent / 'nv.bin', d / 'nv.bin')
        else:
            card, lines, errs, fatal = run_boot(emu, build, d, i, boot, card, syms, fixtures)
        if fatal:
            return name, [fatal]
        found, stop = check_log(i, boot, lines)
        errors += errs + found
        if stop:
            return name, errors
    return name, errors


def run_audit(emu, build, out):
    """om-emu's patch audit: no patched byte where the camera's boot does not load it, no task started at power-on."""
    d = out / AUDIT
    d.mkdir(parents=True, exist_ok=True)
    r = node(f'{emu}/bin/session.mjs', '--model', MODEL, '--main', build / 'main.bin', '--loaded', 'auto', AUDIT_TOKENS)
    (d / 'session.log').write_text(r.stdout + r.stderr)
    summary = next((json.loads(l) for l in r.stdout.splitlines() if l.startswith('{"summary"')), None)
    if r.returncode or not summary:
        return AUDIT, [f'session.mjs exit {r.returncode}, no summary (session.log)']
    audit = summary.get('patch_audit')
    if not isinstance(audit, dict) or not {'unloaded', 'tasks'} <= audit.keys():
        return AUDIT, ['no patch_audit unloaded and tasks in the summary (session.log)']
    return AUDIT, [f'{k}: {json.dumps(audit[k])}' for k in ('unloaded', 'tasks') if audit[k]]


def run_stacking(emu, build, out, card):
    """Actual eligibility routine with controlled lens-query results; capture stays camera-only."""
    d = out / STACKING
    d.mkdir(parents=True, exist_ok=True)
    r = node(REPO / 'tools/emulator/focus_stacking.mjs', emu, build / 'main.bin', card, d / 'cases.json',
             env={**os.environ, 'OM_EMU_MODEL': MODEL})
    (d / 'session.log').write_text(r.stdout + r.stderr)
    if r.returncode:
        return STACKING, [f'eligibility test exit {r.returncode}: {r.stdout[-2000:]} {r.stderr[-1000:]}']
    return STACKING, []


def run_halation(emu, build, out, card):
    """hl_run on HALATION_CASES in om-emu: bit-exact with the model, registers and sp back, nothing past the frame."""
    d = out / HALATION
    r = subprocess.run([sys.executable, HALATION_CHECK, build, '--out', d, '--jobs', '1', '--card', card,
                        '--only', *HALATION_CASES], capture_output=True, text=True, timeout=BOOT_TIMEOUT_S,
                       env={**os.environ, 'OM3_EMU': emu})
    d.mkdir(parents=True, exist_ok=True)
    (d / 'check.log').write_text(r.stdout + r.stderr)
    if r.returncode == 0:
        return HALATION, []
    return HALATION, [l for l in r.stdout.splitlines() if l.startswith('DIFF')] or [f'emu_check.py exit {r.returncode} (check.log)']


def run_border(emu, build, out, card):
    """bd_run on research/border/emu_check.py's default cases in om-emu: bit-exact with the model, registers and sp
    back, nothing past the frame, levels 0 and 6 untouched."""
    d = out / BORDER
    r = subprocess.run([sys.executable, BORDER_CHECK, build, '--out', d, '--card', card], capture_output=True,
                       text=True, timeout=BOOT_TIMEOUT_S, env={**os.environ, 'OM3_EMU': emu})
    d.mkdir(parents=True, exist_ok=True)
    (d / 'check.log').write_text(r.stdout + r.stderr)
    if r.returncode == 0:
        return BORDER, []
    return BORDER, [l for l in r.stdout.splitlines() if l.startswith('DIFF')] or [f'emu_check.py exit {r.returncode} (check.log)']
def run_shading(emu, build, out, card):
    """vg_run on research/shading/emu_check.py's default cases in om-emu: bit-exact with firmware/shading.py, registers
    and sp back, nothing past the frame, levels 0, 6 and -6 untouched."""
    d = out / SHADING
    r = subprocess.run([sys.executable, SHADING_CHECK, build, '--out', d, '--card', card], capture_output=True,
                       text=True, timeout=BOOT_TIMEOUT_S, env={**os.environ, 'OM3_EMU': emu})
    d.mkdir(parents=True, exist_ok=True)
    (d / 'check.log').write_text(r.stdout + r.stderr)
    if r.returncode == 0:
        return SHADING, []
    return SHADING, [l for l in r.stdout.splitlines() if l.startswith('DIFF')] or [f'emu_check.py exit {r.returncode} (check.log)']


def run_shtake(emu, build, out, card0):
    """xb_sh (`call xb_sh,[d2,d3],20`, a3 = the capture, d1 / a1 kept) on a fake capture whose +37722 is in a scratch
    area: boot 1 sets COLOR 1's Shading to -3 in Picture Mode, then three calls (the capture's byte -3 as the camera
    copies it, 0 as in a burst's later frame, and 7, not a copy of it: left alone); boot 2 leaves Shading at 0."""
    sym, xb = elf_symbols(build / 'p.elf'), elf_symbols(build / 'xb10000000.elf')
    target = f"W(P+{sym['XPTR']})+{xb['xb_sh'] - 0x10000000:#x}"
    lvl, nt, nd = sym['vg_lvl'], sym['vg_nt'], sym['vg_nd']
    def case(name, byte):
        mem = [['B', 'dd'], ['B+1', '=(B+0x10)-B'], ['B+5', 'c014'], ['B+0x10', 'dc'],
               ['B+0x11', f'=({target})-(B+0x10)'], ['B+0x100', f'{byte & 255:02x}'],
               [f'{lvl:#x}', '00'], [f'{nt:#x}', '00000000'], [f'{nd:#x}', '00000000']]
        return {'name': name, 'pc': 'B', 'stop': ['B+7'], 'max': 50000, 'mem': mem,
                'regs': {'a3': f'B+0x100-{37722}', 'd1': '0x12345678', 'a1': '0x2468ace0', 'a2': '0x13579bdf'},
                'read': [['B+0x100', 1], [f'{lvl:#x}', 1], [f'{nt:#x}', 4], [f'{nd:#x}', 4]],
                'restore': [[f'{lvl:#x}', '00'], [f'{nt:#x}', '00000000'], [f'{nd:#x}', '00000000']]}
    errors = []
    boots = (('shading-3', f's1 wait wait {SHADING_TO_M3} ncall', [case('capture-byte-3', -3), case('capture-byte-0', 0),
                                                                  case('capture-byte-other', 7)],
              {'capture-byte-3': (-3, 0, 0xfd, 1, 0), 'capture-byte-0': (-3, 0, 0xfd, 1, 1),
               'capture-byte-other': (0, 7, 0, 0, 1)}),   # test 4: not -3 or 0 there -> left alone, no vignette
             ('shading-0', 's1 wait wait ncall', [case('shading-off', 0)], {'shading-off': (0, 0, 0, 0, 0)}))
    for sub, tokens, spec, want in boots:
        d = out / SHTAKE / sub
        d.mkdir(parents=True, exist_ok=True)
        res = run_ncall(emu, build, d, card0, tokens, spec)
        if isinstance(res, str):
            errors.append(f'{sub}: {res}')
            continue
        for o in spec:
            r = res[o['name']]
            if r['steps'] >= 50000:
                errors.append(f"{sub} {o['name']}: xb_sh did not return (out.json)")
                continue
            d0 = int(r['regs']['d0'], 16)
            d0 = d0 - (1 << 32) if d0 >= 1 << 31 else d0
            got = (d0, *(int.from_bytes(bytes.fromhex(m), 'little') for m in r['mem']))
            if got != want[o['name']]:
                errors.append(f"{sub} {o['name']}: level, capture byte, VG_LVL, taken over, differed = {got}, "
                              f"not {want[o['name']]}")
            for k, v in (('d1', '12345678'), ('a1', '2468ace0'), ('a2', '13579bdf')):
                if r['regs'][k] != v:
                    errors.append(f"{sub} {o['name']}: {k} {r['regs'][k]}, not {v}")
    return SHTAKE, errors


def tone_strength(code):
    """a stored strength code -5..5 -> strength 0..10 (st_run; research/splittone/model.py strength)"""
    return 2 * code if code >= 0 else -2 * code - 1


def look_model(table, ks, kh, balance, curves):
    """st_run's R, G, B tables from one stock table: split toning (research/splittone/model.py bend28), plus each
    channel's curve delta (research/rgbcurves/model.py), then the clamp and each part's running max."""
    c = 2048 - 256 * balance
    f1, f2 = 134217728 // c, 134152192 // (4095 - c)
    out = []
    for ch in range(3):
        p = curves_model.prm(curves[ch]) if any(curves[ch]) else None
        for part in (table[:256], table[256:]):
            mx = 0
            for t in part:
                u = (t * f1) >> 16 if t < c else (((t - c) * f2) >> 16) + 2048
                s = 4095 - u
                d = (ks[ch] * (((u * s >> 12) * s) >> 12) + kh[ch] * (((u * u >> 12) * s) >> 12)) >> 9
                if p:
                    d += curves_model.d_at(p, t)
                mx = max(mx, max(0, min(4095, t + d)))
                out.append(mx)
    return out


def run_ncall(emu, build, d, card0, tokens, spec, timeout=BOOT_TIMEOUT_S):
    """One boot of the driver in d: tokens ending in ncall, which runs spec's calls -> {name: result}, or an error."""
    (d / 'spec.json').write_text(json.dumps(spec))
    env = {**os.environ, 'OM_EMU_MODEL': MODEL, 'NCALL': str(d / 'spec.json'), 'NOUT': str(d / 'out.json'),
           **writer_env(build)}
    r = node(DRIVER, emu, build / 'main.bin', card0, d / 'boot.json', d / 'card.omsd', tokens_arg(tokens, d), env=env,
             timeout=timeout)
    (d / 'boot.log').write_text(r.stdout + r.stderr)
    if r.returncode or not (d / 'out.json').exists():
        return f'driver exit {r.returncode}, no ncall result (boot.log)'
    return {o['name']: o for o in json.loads((d / 'out.json').read_text())['out']}


def run_photocode(emu, build, out, card0):
    """ex_fill (the per-photo EXIF fill) on a scratch EXIF block, FILM 2 on COLOR 1: the UserComment's text is the
    om3.2 code alone, "om3.2.<64>" (60 before Channel Swap, photo-code-4); ImageDescription keeps "FILM 2 Name". As set (the half-press before: ex_rk 0):
    the code reads back COLOR 1's curves, mix, Film Grain strength and Grain Size (made-up values put into live[0]).
    As built (ex_rk -1): the film's CURVES.BIN values (put into ck_bi: curves, mix and, card grain, its G byte, 0xa1:
    strength 1, Fine, Halation Radius Tight, carried as it is), its level's strength, Medium. Taking a photo stays
    camera-only."""
    import photocode
    d = out / PHOTOCODE
    d.mkdir(parents=True, exist_ok=True)
    sym = elf_symbols(build / 'p.elf')
    hx = lambda vals: bytes(v & 255 for v in vals).hex()
    six = lambda five: [five[0], 0, *five[1:]]               # a slot's curve: 6 values, the second unused
    set_c = {'r': [1, -2, 3, -4, 5], 'g': [0, 6, 0, -6, 0], 'b': [-7, 0, 2, 0, 7]}
    set_m = [3, -1, 0, 4, -5, 2]
    blt_c = {'r': [0, 1, 0, -1, 0], 'g': [2, 0, 0, 0, -2], 'b': [0, 0, -3, 0, 0]}
    blt_m = [-2, 5, 1, 0, 0, -6]
    slot = lambda c, m: [*six(c['r']), *six(c['g']), *six(c['b']), *m]
    live0 = sym['cv_ram'] + 16
    def case(name, mem):
        return {'name': name, 'pc': 'B', 'stop': ['B+7'], 'max': 400000,
                'mem': [['B', 'dd'], ['B+1', '=(B+0x10)-B'], ['B+5', 'f014'], ['B+0x10', 'dc'],
                        ['B+0x11', f"={sym['ex_fill']:#x}-(B+0x10)"], ['B+0x400', '00' * 0x1100], *mem],
                'regs': {'a0': 'B+0x400'}, 'read': [[f'B+0x400+{3972}', 117], [f'B+0x400+{0x5a8}', 32]]}
    spec = [case('as-set', [[f"{sym['ex_rk']:#x}", '00000000'], [f'{live0:#x}', hx(slot(set_c, set_m))],
                            [f'{live0 + 25:#x}', '94'],                      # G: given, Coarse (2 << 3), strength 4
                            [f"{sym['ex_rec'] + 51:#x}", '03']]),            # value 51, the grain level: High
            case('as-built', [[f"{sym['ex_rk']:#x}", 'ffffffff'], [f'{live0 + 25:#x}', '94'],
                              [f"{sym['ck_bi']:#x}", hx(slot(blt_c, blt_m) + [0xa1, 0]) * 20]])]   # G: 0x80 | Tight << 5 | Fine | 1; Channel Swap: swap 0
    res = run_ncall(emu, build, d, card0, f's1 wait wait {PICK_FILM_2} s1 wait wait ncall', spec)
    if isinstance(res, str):
        return PHOTOCODE, [res]
    errors = []
    for o in spec:
        r = res[o['name']]
        if r['steps'] >= 400000:
            errors.append(f"{o['name']}: ex_fill did not return (out.json)")
            continue
        text = bytes.fromhex(r['mem'][0]).decode('latin-1')
        if not re.fullmatch(r'om3\.2\.[A-Za-z0-9_-]{64} {47}', text):
            errors.append(f"{o['name']}: the UserComment is {text!r}")
            continue
        code = text.strip()
        rec, got = photocode.decode(code), photocode.extras(code)
        if o['name'] == 'as-set':
            want = {'curves': set_c, 'mix': set_m, 'grain': 4, 'size': 'Coarse', 'swap': 0}
        else:
            want = {'curves': blt_c, 'mix': blt_m, 'grain': photocode.LEVEL_STRENGTH[min(rec[51], 3)], 'size': 'Medium', 'swap': 0}
            g = photocode._body2(code)[44]       # card grain: the film's G (its level here is Off, so readers skip it)
            if g != 0xa1 or (rec[63] >> 2) & 3 != 1:
                errors.append(f'as-built: G {g:#x}, radius {(rec[63] >> 2) & 3}: not the film\'s 0xa1, Tight ({code})')
        if got != want:
            errors.append(f"{o['name']}: the code reads {got}, not {want} ({code})")
        if o['name'] == 'as-set' and rec[51] != 3:
            errors.append(f'as-set: value 51 (the level) is {rec[51]}, not 3 ({code})')
        if photocode.encode(rec)[6:] != code[6:49]:
            errors.append(f"{o['name']}: the first 43 characters are not the 64 values as om3.1 codes them ({code})")
        if not bytes.fromhex(r['mem'][1]).startswith(b'FILM 2'):
            errors.append(f"{o['name']}: ImageDescription is {bytes.fromhex(r['mem'][1])!r}")
    return PHOTOCODE, errors


def run_photoswap(emu, build, out, card0):
    """ex_fill on a scratch EXIF block, FILM 2 on COLOR 1 (as run_photocode): byte 45 of the om3.2 code is the
    Channel Swap row's value. As set (ex_rk 0): COLOR 1's flags byte (live[0] +24: bit 7, the swap in bits 3..5) and,
    for black and white (6), the filter in the slot's +1. As built (ex_rk -1): the film's built-in (ck_bi +25 the swap
    or 6, +1 the filter). Bytes 46 / 47 are 0, and the rest of the code is the same as without a swap."""
    import photocode
    d = out / PHOTOSWAP
    d.mkdir(parents=True, exist_ok=True)
    sym = elf_symbols(build / 'p.elf')
    live0 = sym['cv_ram'] + 16
    def case(name, mem):
        return {'name': name, 'pc': 'B', 'stop': ['B+7'], 'max': 400000,
                'mem': [['B', 'dd'], ['B+1', '=(B+0x10)-B'], ['B+5', 'f014'], ['B+0x10', 'dc'],
                        ['B+0x11', f"={sym['ex_fill']:#x}-(B+0x10)"], ['B+0x400', '00' * 0x1100], *mem],
                'regs': {'a0': 'B+0x400'}, 'read': [[f'B+0x400+{3972}', 117]]}
    def as_set(name, flags, filt):
        return case(name, [[f"{sym['ex_rk']:#x}", '00000000'], [f'{live0:#x}', '00' * 26],
                           [f'{live0 + 1:#x}', f'{filt:02x}'], [f'{live0 + 24:#x}', f'{flags:02x}']])
    def as_built(name, swap, filt):
        entry = [0] * 26
        entry[1], entry[25] = filt, swap
        return case(name, [[f"{sym['ex_rk']:#x}", 'ffffffff'], [f"{sym['ck_bi']:#x}", bytes(entry).hex() * 20]])
    want = {'set-off': 0, 'set-flags-not-set': 0, 'set-r-b': 3, 'set-brg': 5, 'set-bw': 6, 'set-bw-red': 9,
            'set-bw-green': 10, 'built-off': 0, 'built-g-b': 2, 'built-bw-yellow': 7}
    spec = [as_set('set-off', 0x80, 0), as_set('set-flags-not-set', 3 << 3, 0), as_set('set-r-b', 0x80 | 3 << 3, 0),
            as_set('set-brg', 0x80 | 5 << 3, 0), as_set('set-bw', 0x80 | 6 << 3, 0),
            as_set('set-bw-red', 0x80 | 6 << 3, 3), as_set('set-bw-green', 0x80 | 6 << 3, 4),
            as_built('built-off', 0, 0), as_built('built-g-b', 2, 0), as_built('built-bw-yellow', 6, 1)]
    res = run_ncall(emu, build, d, card0, f's1 wait wait {PICK_FILM_2} s1 wait wait ncall', spec)
    if isinstance(res, str):
        return PHOTOSWAP, [res]
    errors, first = [], {}
    for o in spec:
        r = res[o['name']]
        if r['steps'] >= 400000:
            errors.append(f"{o['name']}: ex_fill did not return (out.json)")
            continue
        text = bytes.fromhex(r['mem'][0]).decode('latin-1')
        if not re.fullmatch(r'om3\.2\.[A-Za-z0-9_-]{64} {47}', text):
            errors.append(f"{o['name']}: the UserComment is {text!r}")
            continue
        code = text.strip()
        b = photocode._body2(code)
        if b[45] != want[o['name']] or photocode.extras(code)['swap'] != want[o['name']]:
            errors.append(f"{o['name']}: byte 45 is {b[45]}, not {want[o['name']]} ({code})")
        if b[46] or b[47]:
            errors.append(f"{o['name']}: the spare bytes 46 / 47 are {b[46]}, {b[47]}, not 0 ({code})")
        kind = o['name'].split('-')[0]                    # the 64 values do not move with the swap
        if first.setdefault(kind, b[:32]) != b[:32]:
            errors.append(f"{o['name']}: the first 64 values differ from {kind}-off's ({code})")
    return PHOTOSWAP, errors


def run_grainmix(emu, build, out, card0):
    """s_c1e on a register image as the init 0x605047c1 leaves it, for strengths 1 / 3 / 5 and a tile not written."""
    d = out / GRAINMIX
    d.mkdir(parents=True, exist_ok=True)
    sym, xb = elf_symbols(build / 'p.elf'), elf_symbols(build / 'xb10000000.elf')
    fx1 = f"W(P+{sym['XPTR']})+{xb['xb_fx1'] - 0x10000000:#x}"
    word = lambda v: (v & 0xffffffff).to_bytes(4, 'little').hex()
    image = {136: 0xfe000000, 160: 0xfe000000, 180: 0x02000000, 184: 512}    # the init's Y / Cb offsets and minima
    def case(name, strength, bad):
        mem = [['B', 'dd'], ['B+1', '=(B+0x10)-B'], ['B+5', 'f01c'], ['B+0x10', 'dc'],
               ['B+0x11', f"={sym['s_c1e']:#x}-(B+0x10)"], ['B+0x200', '00' * 0x100],
               *[[f'B+0x200+{o}', word(v)] for o, v in image.items()],
               [fx1, f'{strength:02x}'], [f"{sym['tg_bad']:#x}", '01' if bad else '00']]
        return {'name': name, 'pc': 'B', 'stop': ['B+7'], 'max': 20000, 'mem': mem,
                'regs': {'a2': 'B+0x200', 'd0': '1024'}, 'read': [['B+0x200', 0x100]],
                'restore': [[f"{sym['tg_bad']:#x}", '00']]}
    spec = [case(f'strength{s}', s, False) for s in GRAIN_GAINS] + [case('tile-not-written', 3, True)]
    res = run_ncall(emu, build, d, card0, 's1 wait wait ncall', spec)
    if isinstance(res, str):
        return GRAINMIX, [res]
    errors = []
    for o in spec:
        r = res[o['name']]
        img = bytes.fromhex(r['mem'][0])
        at = lambda off: int.from_bytes(img[off:off + 4], 'little')
        if r['steps'] >= 20000:
            errors.append(f"{o['name']}: s_c1e did not return (out.json)")
            continue
        if o['name'] == 'tile-not-written':
            want = {148: 0, 152: 0, 136: image[136], 160: image[160], 180: image[180]}
        else:
            y, c = GRAIN_GAINS[int(o['name'][-1])]
            want = {96: 0x04000400, 100: 1024, 148: c << 16 | y, 152: c,
                    136: 0xfe00ff40, 160: 0xfe00fe00, 180: 0x02000000}
        for off, v in want.items():
            if at(off) != v:
                errors.append(f"{o['name']}: register image +{off} is {at(off):#010x}, not {v:#010x}")
    return GRAINMIX, errors


def run_crophist(emu, build, out, card0):
    """cr_trim for each CROPHIST_CASES entry: `call cr_trim,[],0` with a1 -> the area."""
    d = out / CROPHIST
    d.mkdir(parents=True, exist_ok=True)
    sym = elf_symbols(build / 'p.elf')
    hw = lambda v: b''.join(x.to_bytes(2, 'little') for x in v).hex()
    def case(name, aspect, area):
        mem = [['B', 'dd'], ['B+1', f"={sym['cr_trim']:#x}-B"], ['B+5', '0000'], ['B+0x400', hw(area)],
               ['0x629209c2', f'{aspect:02x}']]
        return {'name': name, 'pc': 'B', 'stop': ['B+7'], 'max': 20000, 'mem': mem, 'regs': {'a1': 'B+0x400'},
                'read': [['B+0x400', 8]], 'restore': [['0x629209c2', '01']]}
    spec = [case(n, a, area) for n, (a, area, _) in CROPHIST_CASES.items()]
    res = run_ncall(emu, build, d, card0, 's1 wait wait ncall', spec)
    if isinstance(res, str):
        return CROPHIST, [res]
    errors = []
    for n, (_, _, want) in CROPHIST_CASES.items():
        r = res[n]
        if r['steps'] >= 20000:
            errors.append(f'{n}: cr_trim did not return (out.json)')
            continue
        got = bytes.fromhex(r['mem'][0])
        got = tuple(int.from_bytes(got[2 * i:2 * i + 2], 'little') for i in range(4))
        if got != want:
            errors.append(f'{n}: area {got}, not {want}')
    return CROPHIST, errors


def run_croppl(emu, build, out, card0):
    """The stock 0x61101381 / 0x60c7c18a results, the label sites and elements stock; cr_pbk1 for CROPPL_KIND; the
    picture getter for CROPPL_PICTURE."""
    d = out / CROPPL
    d.mkdir(parents=True, exist_ok=True)
    sym = elf_symbols(build / 'p.elf')
    word = lambda v: v.to_bytes(4, 'little').hex()
    half = lambda v: v.to_bytes(2, 'little').hex()
    pbk = f"{sym.get('cr_pbk', 0):#x}"
    spec = [{'name': 'gui class', 'pc': 'B', 'stop': ['B'], 'read': [['W(0x603713a4)', 2]] +
             [[hex(a), len(h) // 2] for a, h in CROPPL_STOCK_BYTES.items()] + [[hex(e), 12] for e in CROPPL_ELEMENTS]}]
    for (w, h), _ in CROPPL_STOCK.items():
        spec.append({'name': f'stock label {w}x{h}', 'pc': 'B', 'stop': ['B+7'], 'max': 5000,
                     'mem': [['B', 'dd'], ['B+1', '=0x61101381-B'], ['B+5', '8004']], 'regs': {'d0': str(w), 'd1': str(h)}})
    for (c, k, w, h), _ in CROPPL_QUALITY.items():
        spec.append({'name': f'quality {c} {k} {w}x{h}', 'pc': 'B', 'stop': ['B+7'], 'max': 5000,
                     'mem': [['B', 'dd'], ['B+1', '=0x60c7c18a-B'], ['B+5', 'f014'], ['SP+4', word(w)], ['SP+8', word(h)]],
                     'regs': {'d0': '1', 'd1': str(c), 'a1': str(k)}})
    for (w, h), _ in CROPPL_KIND.items():
        spec.append({'name': f'kind {w}x{h}', 'pc': 'B', 'stop': ['0x61113424'], 'max': 2000,
                     'mem': [['B', 'dc'], ['B+1', f"={sym.get('cr_pbk1', 0):#x}-B"], ['B+0x300', half(w) + half(h)],
                             ['SP+2844', '78563412']],
                     'regs': {'d0': '4', 'd1': '0x11', 'a2': 'B+0x300', 'a3': 'B+0x302'}, 'read': [[pbk, 1]]})
    for (g, k, pic), _ in CROPPL_PICTURE.items():
        spec.append({'name': f'picture {g} {k} {pic}', 'pc': 'B', 'stop': ['B+7'], 'max': 50000,
                     'mem': [['B', 'dd'], ['B+1', '=0x610f5611-B'], ['B+5', '0000'], ['W(0x603713a4)', f'{g:02x}'],
                             [pbk, f'{k:02x}']],
                     'regs': {'d0': str(pic)}, 'restore': [['W(0x603713a4)', '01'], [pbk, '00']]})
    res = run_ncall(emu, build, d, card0, 's1 wait wait ncall', spec)
    if isinstance(res, str):
        return CROPPL, [res]
    errors = []
    ok = lambda r, n: r['steps'] < n
    reg = lambda r, k: int(r['regs'][k], 16)
    mem = res['gui class']['mem']
    if bytes.fromhex(mem[0])[0] != 1:
        errors.append(f'the GUI state at the calls is {mem[0]}, not shooting (class 1): the restore would be wrong')
    for (a, want), got in zip(CROPPL_STOCK_BYTES.items(), mem[1:1 + len(CROPPL_STOCK_BYTES)]):
        if got != want:
            errors.append(f'{a:#x} is {got}, not the stock {want}')
    for (e, lst), got in zip(CROPPL_ELEMENTS.items(), mem[1 + len(CROPPL_STOCK_BYTES):]):
        if bytes.fromhex(got) != bytes([2, 5, 0, 0]) + lst.to_bytes(4, 'little') + (lst + 80).to_bytes(4, 'little'):
            errors.append(f'element {e:#x} is {got}, not stock')
    for (w, h), want in CROPPL_STOCK.items():
        r = res[f'stock label {w}x{h}']
        got = reg(r, 'd0') if ok(r, 5000) else 'no return'
        if got != want:
            errors.append(f'the stock label code of {w} x {h}: {got}, not {want} (0x61101381 changed)')
    for (c, k, w, h), want in CROPPL_QUALITY.items():
        r = res[f'quality {c} {k} {w}x{h}']
        got = reg(r, 'd0') if ok(r, 5000) else 'no return'
        if got != want:
            errors.append(f'the stock record mode of class {c}, {w} x {h}: {got}, not {want} (0x60c7c18a changed)')
    for (w, h), want in CROPPL_KIND.items():
        r = res[f'kind {w}x{h}']
        if not ok(r, 2000):
            errors.append(f'cr_pbk1 {w} x {h}: did not reach 0x61113424')
            continue
        got = bytes.fromhex(r['mem'][0])[0]
        regs = (reg(r, 'd0'), reg(r, 'd1'), reg(r, 'd2'), reg(r, 'a0'))
        if got != want or regs != (4, 0x11, 0x12345678, 78):
            errors.append(f'cr_pbk1 {w} x {h}: kind {got} (not {want}), d0 d1 d2 a0 {[hex(x) for x in regs]}')
    ent = sym.get('cr_ent', 0)
    for (g, k, pic), want in CROPPL_PICTURE.items():
        r = res[f'picture {g} {k} {pic}']
        if not ok(r, 50000):
            errors.append(f'picture {pic} (GUI class {g}, kind {k}): the getter did not return')
            continue
        a0 = reg(r, 'a0')
        ours = (a0 - ent) // 4 if ent <= a0 < ent + 36 and (a0 - ent) % 4 == 0 else None
        if ours != want:
            errors.append(f'picture {pic} (GUI class {g}, kind {k}): {f"ours {ours}" if ours is not None else f"{a0:#x}"}, '
                          f'not {f"ours {want}" if want is not None else "the stock one"}')
    return CROPPL, errors


def run_cropq(emu, build, out, card0):
    """0x60c7c18a for CROPQ_NOTE (result and note), cr_pqg for CROPQ_GUI, 0x6110130d for CROPQ_PICTURE."""
    d = out / CROPQ
    d.mkdir(parents=True, exist_ok=True)
    sym = elf_symbols(build / 'p.elf')
    word = lambda v: v.to_bytes(4, 'little').hex()
    half = lambda v: v.to_bytes(2, 'little').hex()
    note = [[f"{sym.get(n, 0):#x}", s] for n, s in (('cr_pqm', 4), ('cr_pqw', 2), ('cr_pqh', 2))]
    spec = []
    for (c, k, w, h), _ in CROPQ_NOTE.items():
        spec.append({'name': f'lookup {c} {k} {w}x{h}', 'pc': 'B', 'stop': ['B+7'], 'max': 5000,
                     'mem': [['B', 'dd'], ['B+1', '=0x60c7c18a-B'], ['B+5', 'f014'], ['SP+4', word(w)], ['SP+8', word(h)],
                             [note[0][0], word(0)]],
                     'regs': {'d0': '1', 'd1': str(c), 'a1': str(k)}, 'read': [[a, s] for a, s in note]})
    for (mode, w, h, m, nw, nh), _ in CROPQ_GUI.items():
        spec.append({'name': f'gui {mode} {w}x{h} {m} {nw}x{nh}', 'pc': 'B', 'stop': ['0x611133d5'], 'max': 2000,
                     'mem': [['B', 'dc'], ['B+1', f"={sym.get('cr_pqg', 0):#x}-B"], ['SP+1012', word(5)],
                             ['SP+1016', word(mode)], ['SP+872', half(w) + half(h)],
                             [note[0][0], word(m)], [note[1][0], half(nw)], [note[2][0], half(nh)]]})
    for (ft, mode), _ in CROPQ_PICTURE.items():
        spec.append({'name': f'picture {ft} {mode}', 'pc': 'B', 'stop': ['B+7'], 'max': 50000,
                     'mem': [['B', 'dd'], ['B+1', '=0x6110130d-B'], ['B+5', 'e020']], 'regs': {'d0': str(ft), 'd1': str(mode)}})
    res = run_ncall(emu, build, d, card0, 's1 wait wait ncall', spec)
    if isinstance(res, str):
        return CROPQ, [res]
    errors = []
    reg = lambda r, k: int(r['regs'][k], 16)
    for (c, k, w, h), (want, wnote) in CROPQ_NOTE.items():
        r = res[f'lookup {c} {k} {w}x{h}']
        if r['steps'] >= 5000:
            errors.append(f'0x60c7c18a class {c}, {w} x {h}: did not return')
            continue
        got = reg(r, 'd0')
        m = int.from_bytes(bytes.fromhex(r['mem'][0]), 'little')
        nw, nh = (int.from_bytes(bytes.fromhex(r['mem'][i]), 'little') for i in (1, 2))
        if got != want:
            errors.append(f'0x60c7c18a class {c}, compression {k}, {w} x {h}: {got}, not the stock {want}')
        if m != wnote or (wnote and (nw, nh) != (w, h)):
            errors.append(f'0x60c7c18a class {c}, compression {k}, {w} x {h}: noted {m} for {nw} x {nh}, not {wnote}')
    for (mode, w, h, m, nw, nh), want in CROPQ_GUI.items():
        r = res[f'gui {mode} {w}x{h} {m} {nw}x{nh}']
        got = (reg(r, 'd0'), reg(r, 'd1')) if r['steps'] < 2000 else 'no return'
        if got != (5, want):
            errors.append(f'cr_pqg: mode {mode}, {w} x {h}, noted {m} for {nw} x {nh}: d0 / d1 {got}, not (5, {want})')
    for (ft, mode), want in CROPQ_PICTURE.items():
        r = res[f'picture {ft} {mode}']
        got = reg(r, 'd0') if r['steps'] < 50000 else 'no return'
        if got != want:
            errors.append(f'0x6110130d file type {ft}, record mode {mode}: {got}, not {want}')
    return CROPQ, errors
SETTLE = 'settle-ends-where-the-fixed-wait-ends'
# Keys with no wait between them, so the driver's settle decides when each next key goes in.
SETTLE_TOKENS = 's1 wait wait ok ok down down down info info info info main+1 sub+1 fhash:end s1 poweroff'


def run_settle(emu, build, out, card0):
    """The same keys from a blank camera, once with the driver's settle and once with its fixed wait (SETTLE=0):
    every step's state, the last screen and the debug log are the same."""
    d = out / SETTLE
    runs = {}
    for name, env in (('settle', ()), ('fixed', (('SETTLE', '0'),))):
        (d / name).mkdir(parents=True, exist_ok=True)
        (d / name / 'nv.bin').unlink(missing_ok=True)
        _, lines, errs, fatal = run_boot(emu, build, d / name, 1, Boot(SETTLE_TOKENS, env=env), card0, {})
        if fatal or errs:
            return SETTLE, [f'{name}: {e}' for e in [fatal, *errs] if e]
        steps = json.loads((d / name / 'boot1.json').read_text())['log']
        screen = [l for l in (d / name / 'boot1.log').read_text().splitlines() if l.startswith('FHASH ')]
        # #167: the LEVEL line counts the shooting screen's updates, which follow how long each wait runs: left out here
        runs[name] = steps, screen, [l for l in lines if not l.startswith('LEVEL (')]
    errors = []
    for what, a, b in zip(('step states', 'last screen', 'debug log'), runs['settle'], runs['fixed']):
        if a != b:
            errors.append(f'{what} differ between settle and fixed wait ({SETTLE}/settle, {SETTLE}/fixed)')
    return SETTLE, errors


def run_graintile(emu, build, out, card0):
    """tg_fill on GRAINTILE_CASES (size, the tile's bus address), FLUSH stubbed: the tile equals the model's byte for
    byte, the fast way (band + strips) taken only when the tile is in one window segment, and no failure."""
    import numpy as np
    spec_ = importlib.util.spec_from_file_location('tile_model', REPO / 'research/grain/tile_model.py')
    tm = importlib.util.module_from_spec(spec_)
    spec_.loader.exec_module(tm)
    d = out / GRAINTILE
    d.mkdir(parents=True, exist_ok=True)
    sym = elf_symbols(build / 'p.elf')
    tg = f"{sym['tg_sb']:#x}"                        # tg_sb, tg_n, tg_nb, tg_ms, tg_nf; tg_own, tg_bad, tg_w
    spec = [{'name': name, 'pc': 'B', 'stop': ['B+7'], 'max': 100000000,
             'mem': [['B', 'dd'], ['B+1', f"={sym['tg_fill']:#x}-B"], ['B+5', 'f028'],    # call tg_fill,[..],40
                     [f"{sym['FLUSH']:#x}", 'dfc010'], [f"{sym['tg_own']:#x}", f'{w:02x}'],
                     [f"{sym['tg_bad']:#x}", '00']],
             'regs': {'d0': hex(bus)}, 'read': [[hex(bus), 1536 * 3072], [tg, 23]]}
            for name, w, bus in GRAINTILE_CASES]
    res = run_ncall(emu, build, d, card0, 's1 wait wait ncall', spec, timeout=GRAINTILE_TIMEOUT_S)
    if isinstance(res, str):
        return GRAINTILE, [res]
    errors, nf0 = [], 0
    for (name, w, bus), o in zip(GRAINTILE_CASES, spec):
        r = res[name]
        if r['steps'] >= o['max']:
            errors.append(f'{name}: tg_fill did not return (out.json)')
            continue
        tile = np.frombuffer(bytes.fromhex(r['mem'][0]), np.uint8).reshape(1536, 3072)
        sb, n, nb, ms, nf = struct.unpack_from('<5I', bytes.fromhex(r['mem'][1]))
        bad = bytes.fromhex(r['mem'][1])[21]
        fast = (bus & 0x07ffffff) + 1536 * 3072 <= 0x08000000
        if bad or nb:
            errors.append(f'{name}: the tile failed (tg_bad {bad}, tg_nb {nb})')
        if nf - nf0 != fast:
            errors.append(f"{name}: made {'the full way' if fast else 'the fast way'}, not "
                          f"{'the fast way' if fast else 'the full way'} (tg_nf {nf})")
        nf0 = nf
        want = (tm.g6_tile if fast else tm.g6_full)(w, sb)
        if not np.array_equal(tile, want):
            rows = sorted(set(np.nonzero(tile != want)[0].tolist()))
            errors.append(f'{name}: {int((tile != want).sum())} bytes differ from the model, rows {rows[:12]}')
    return GRAINTILE, errors


# Black and white: tg_fill with tg_own = Medium + 8 (xb_tex's size for a black and white COLOR) makes the grey tile:
# every Cb / Cr byte 128, the Y bytes those of the model's colour tile (the random rings are drawn the same).
GRAINBW = 'grain-tile-bw-has-no-colour'


def run_grainbw(emu, build, out, card0):
    import numpy as np
    spec_ = importlib.util.spec_from_file_location('tile_model', REPO / 'research/grain/tile_model.py')
    tm = importlib.util.module_from_spec(spec_)
    spec_.loader.exec_module(tm)
    d = out / GRAINBW
    d.mkdir(parents=True, exist_ok=True)
    sym = elf_symbols(build / 'p.elf')
    bus = 0xb0100000
    spec = [{'name': 'medium-bw', 'pc': 'B', 'stop': ['B+7'], 'max': 100000000,
             'mem': [['B', 'dd'], ['B+1', f"={sym['tg_fill']:#x}-B"], ['B+5', 'f028'],    # call tg_fill,[..],40
                     [f"{sym['FLUSH']:#x}", 'dfc010'], [f"{sym['tg_own']:#x}", f'{2 | 8:02x}'],
                     [f"{sym['tg_bad']:#x}", '00']],
             'regs': {'d0': hex(bus)}, 'read': [[hex(bus), 1536 * 3072], [f"{sym['tg_sb']:#x}", 23]]}]
    res = run_ncall(emu, build, d, card0, 's1 wait wait ncall', spec, timeout=GRAINTILE_TIMEOUT_S)
    if isinstance(res, str):
        return GRAINBW, [res]
    r = res['medium-bw']
    if r['steps'] >= spec[0]['max']:
        return GRAINBW, ['tg_fill did not return (out.json)']
    tile = np.frombuffer(bytes.fromhex(r['mem'][0]), np.uint8).reshape(1536, 3072)
    meta = bytes.fromhex(r['mem'][1])
    sb, bad, w = struct.unpack_from('<I', meta)[0], meta[21], meta[22]
    errors = []
    if bad:
        errors.append(f'the tile failed (tg_bad {bad})')
    if w != 2:
        errors.append(f'tg_w {w}, not 2 (Medium)')
    if not (tile[:, 1::2] == 128).all():
        errors.append(f'{int((tile[:, 1::2] != 128).sum())} Cb / Cr bytes are not 128')
    want = tm.g6_tile(2, sb)
    if not np.array_equal(tile[:, 0::2], want[:, 0::2]):
        errors.append(f'{int((tile[:, 0::2] != want[:, 0::2]).sum())} Y bytes differ from the colour tile\'s')
    return GRAINBW, errors


def run_dial(emu, build, out, card0):
    """The RGB page open: one rear-dial event carrying several clicks (a fast turn on the camera) moves the selected
    value by all of them, clamped to -7..+7. om-emu's dial tokens send one click an event, so the test calls cv_ev."""
    d = out / DIAL
    d.mkdir(parents=True, exist_ok=True)
    sym = elf_symbols(build / 'p.elf')
    def call(name, clicks):
        return {'name': name, 'pc': hex(sym['cv_ev']), 'stop': [hex(sym['pm_ev'])], 'max': 200000,
                'regs': {'d0': hex(REAR_DIAL), 'a1': str(clicks)},
                'read': [[hex(sym['cv_k']), 4], [hex(sym['cv_c']), 2], [hex(sym['cv_ram'] + CV_LIVE), CV_SLOTS]]}
    res = run_ncall(emu, build, d, card0, f's1 wait wait {OPEN_RGB} ncall', [call(n, c) for n, c in DIAL_CASES])
    if isinstance(res, str):
        return DIAL, [res]
    def value(o):
        k, (c, p) = int.from_bytes(bytes.fromhex(o['mem'][0]), 'little'), bytes.fromhex(o['mem'][1])
        b = bytes.fromhex(o['mem'][2])[CV_ESZ * k + 6 * c + (p + 1 if p else 0)]
        return b - 256 if b > 127 else b
    errors, v = [], value(res[DIAL_CASES[0][0]])
    for name, clicks in DIAL_CASES[1:]:
        v = max(-7, min(7, v - clicks))     # the rear dial: a1 < 0 raises the value
        got = value(res[name])
        if got != v:
            errors.append(f'{name}: the value is {got}, {clicks} clicks from the last should give {v} (out.json)')
    return DIAL, errors


def engine_job(sym):
    """-> (the fake COLOR job's memory, its tables' read, cv_ram's live[0] address, a look's calls(name, look, mem))"""
    # The fake COLOR still of research/splittone/probe_test.py: at B the development function's call (whole: the stage
    # leaves gs_c's mark in that function's frame for st_run), stopped after the RGB stage, then at the tone hook's end;
    # context C at B+0x200
    # (C+4 request R at B+0x400, C+12 output O at B+0x1000, C+48 11), R+8 its id with key 11 (COLOR), R+14 0x1000.
    job = [['B', 'dd'], ['B+1', f'={DEV_FN:#x}-B'], ['B+5', 'f030'],
           ['B+0x200', '00' * 0x100], ['B+0x400', '00' * 0x800], ['B+0x1000', '00' * 0x1000],
           ['B+0x204', '=B+0x400'], ['B+0x20c', '=B+0x1000'], ['B+0x230', '=11'],
           ['B+0x408', '00000b00'], ['B+0x40e', '0010'], ['B+0x400+1660', '40143018' * 2]]
    tables = ['B+0x1000+1252', 3 * TABLE_BYTES]
    live0 = f'{sym["cv_ram"] + CV_LIVE:#x}'
    def calls(name, look, extra=()):
        slot, balance, curves = look
        cv = bytes(v & 255 for ch in curves for v in ch) + bytes(CV_SLOTS - 18)
        mem = job + [['P+87', slot.hex()], ['P+65', f'{balance & 255:02x}'], [live0, cv.hex()], *extra]
        base = {'pc': 'B', 'regs': {'a0': 'B+0x200'}, 'max': 5000000, 'mem': mem, 'read': [tables]}
        return [{**base, 'name': name + ':stage', 'stop': [hex(RGB_STAGE_RET)]},
                {**base, 'name': name, 'stop': [hex(TONE_NEXT)], 'read': [tables, [f'{sym["st_k"]:#x}', 36]]}]
    return job, tables, live0, calls


u16s = lambda h: list(struct.unpack(f'<{len(h) // 4}H', bytes.fromhex(h)))


def run_engine(emu, build, out, card0):
    """The look engine in om-emu, called on a fake COLOR job: the camera's RGB stage, then our tone hook (st_run).
    The tables must match look_model, and sd_crc zlib's CRC-32."""
    d = out / ENGINE
    d.mkdir(parents=True, exist_ok=True)
    sym = elf_symbols(build / 'p.elf')
    job, tables, live0, calls = engine_job(sym)
    spec = [c for name, look in ENGINE_CASES.items() for c in calls(name, look)]
    spec.append({'name': 'reset', 'pc': 'B', 'stop': ['B'], 'max': 1,
                 'mem': [['P+87', '00000000'], ['P+65', '00'], [live0, bytes(CV_SLOTS).hex()]]})
    crc_data = bytes((i * 151 + 7) & 255 for i in range(CRC_BYTES))
    for n in (1, 5, CRC_BYTES):
        spec.append({'name': f'crc{n}', 'pc': 'B', 'stop': ['B+7'], 'max': 1000000,
                     'mem': [['B', 'dd'], ['B+1', f'={sym["sd_crc"]:#x}-B'], ['B+5', 'c00c'], ['B+0x100', crc_data.hex()]],
                     'regs': {'d0': '0xffffffff', 'd1': str(n), 'a0': 'B+0x100'}})
    res = run_ncall(emu, build, d, card0, 's1 ncall', spec)
    if isinstance(res, str):
        return ENGINE, [res]
    errors = []
    for name, (slot, balance, curves) in ENGINE_CASES.items():
        before, after = u16s(res[name + ':stage']['mem'][0]), u16s(res[name]['mem'][0])
        st_k = [b - 256 if b > 127 else b for b in bytes.fromhex(res[name]['mem'][1])]
        k = [[st_k[3 * col + ch] * tone_strength(code - 256 if code > 127 else code) if col < 12 else 0
              for ch in range(3)] for col, code in (slot[0:2], slot[2:4])]
        want = look_model(before[:TABLE_ENTRIES], *k, balance, curves)
        if after != want:
            bad = next(i for i in range(len(want)) if after[i] != want[i])
            errors.append(f'{name}: table entry {bad} is {after[bad]}, the model says {want[bad]} (out.json)')
    for n in (1, 5, CRC_BYTES):
        got, want = int(res[f'crc{n}']['regs']['d0'], 16), zlib.crc32(crc_data[:n]) ^ 0xffffffff
        if got != want:
            errors.append(f'sd_crc over {n} bytes: {got:08x}, CRC-32 {want:08x}')
    return ENGINE, errors


def run_video(emu, build, out, card0):
    """#68: a photo pass of a look with split toning and curves, then a video pass of it (rc_in pointing at a mode
    block with code 10). The video pass must leave the RGB stage's tables unchanged."""
    d = out / VIDEO
    d.mkdir(parents=True, exist_ok=True)
    sym = elf_symbols(build / 'p.elf')
    calls = engine_job(sym)[3]
    look = ENGINE_CASES[VIDEO_CASE]
    # the mode block in the free gap between context C (B+0x200, 0x100 B) and request R (B+0x400)
    mode = lambda code: [[f'{sym["rc_in"]:#x}', '=B+0x300'], ['B+0x300', '00' * 32], ['B+0x300+24', f'{code:02x}']]
    res = run_ncall(emu, build, d, card0, 's1 ncall',
                    calls('photo', look, mode(PHOTO_MODE)) + calls('video', look, mode(VIDEO_MODE)))
    if isinstance(res, str):
        return VIDEO, [res]
    errors = []
    before, after = u16s(res['video:stage']['mem'][0]), u16s(res['video']['mem'][0])
    if u16s(res['photo']['mem'][0]) == u16s(res['photo:stage']['mem'][0]):
        errors.append('the photo pass left the tables unchanged: the look did not run (out.json)')
    if after != before:
        bad = next(i for i in range(len(before)) if after[i] != before[i])
        errors.append(f'video: table entry {bad} is {after[bad]}, the camera wrote {before[bad]} (out.json)')
    return VIDEO, errors


def run_gates(emu, build, out, card0):
    """The live-view gates, called at their hook sites: before section 6 is ready the stock path (and d0 = 11 at
    lv_skip, as the stock arrives there), once it is ready our code (mx_go, tone, s_lv6, gs_c)."""
    d = out / GATES
    d.mkdir(parents=True, exist_ok=True)
    sym = elf_symbols(build / 'p.elf')
    word = lambda v: [f'{SEC_READY:#x}', v.to_bytes(4, 'little').hex()]
    sites = {   # name: (pc, regs, mem, stock stop, our stop)
        'mx': (MX_SITE, {'a0': 'B', 'd2': 'B', 'a1': 'B+0x40', 'a2': 'B+0x40'}, [], MX_ROW, sym['mx_go']),
        'tone': (TONE_SITE, {'d3': 'B'}, [], TONE_NEXT, sym['tone']),
        'lv': (LV_SITE, {'d2': '0', 'a3': 'B', 'a0': 'B+0x200'}, [['B', '00' * 0x200], ['B+0x200', '0b']], LV_SKIP,
               sym['s_lv6']),
        'gs': (GS_SITE, {}, [], GS_COPY, sym['gs_c']),
    }
    spec = []
    for name, (pc, regs, mem, stock, ours) in sites.items():
        for case, v in (('not-ready', SEC_NOT6), ('ready', SEC_WITH6)):
            spec.append({'name': f'{name}:{case}', 'pc': hex(pc), 'regs': regs, 'mem': [*mem, word(v)],
                         'stop': [hex(stock), hex(ours), hex(LV_X)], 'max': 200, 'restore': [word(SEC_OMEMU)]})
    res = run_ncall(emu, build, d, card0, 'ncall', spec)
    if isinstance(res, str):
        return GATES, [res]
    errors = []
    for name, (pc, regs, mem, stock, ours) in sites.items():
        for case, want in (('not-ready', stock), ('ready', ours)):
            o = res[f'{name}:{case}']
            got = int(o['regs']['pc'], 16)
            if got != want:
                errors.append(f'{name}, section 6 {case.replace("-", " ")}: reached {got:#x}, not {want:#x} '
                              f'({"the stock code" if want == stock else "our code"}) (out.json)')
            elif name == 'lv' and case == 'not-ready' and int(o['regs']['d0'], 16) != 11:
                errors.append(f'lv, section 6 not ready: d0 {o["regs"]["d0"]} at lv_skip, the stock path has 11')
    return GATES, errors


COMBINERS = {'stills': (0x60504ecd, 96, 148), 'live': (0x60504f15, 148, 96)}   # set-up, sharp gain's +, blurred gain's +
COMBINER_END = 0x60504f6a                        # both set-ups' ret
COLOR_KEY = 11                                   # context +48: the job key of a COLOR development
SOFT_FOCUS_FLAG = 0x80                           # request +12: the Soft Focus pass
# slot +49 -> the sharp input's gain (1024 = 1.0); the blurred input's is 1024 - it
BLEND_GAINS = {0: 1024, 1: 1100, 2: 1180, 3: 1260, 4: 1340, 5: 1420, -1: 942, -2: 881, -3: 819, -4: 748, -5: 666}


def run_clarity(emu, build, out, card0):
    """Clarity (slot +49 1..5) and Glow (-1..-5) of COLOR 1: live view's request gets the stock Soft Focus flag for
    both, not for 0 and not in video, and the camera's live view combiner is set up with the same gains as the stills
    one, on the same inputs. What the image processor makes of them is camera-only."""
    d = out / CLARITY
    d.mkdir(parents=True, exist_ok=True)
    sym = elf_symbols(build / 'p.elf')
    image = 7988                                                 # (context +8) + this: the combiner's register image
    slot = lambda v: ['P+81', f'{v & 255:02x}']
    spec = []
    for v in BLEND_GAINS:
        for name, (pc, _, _) in COMBINERS.items():
            spec.append({'name': f'{name}:{v}', 'pc': hex(pc), 'regs': {'a2': 'B+0x200'}, 'stop': [hex(COMBINER_END)],
                         'max': 20000, 'read': [['B+0x600+96', 8], ['B+0x600+148', 8]],
                         'mem': [['B', '00' * 0x800], ['B+0x204', '=B+0x400'], ['B+0x208', f'=B+0x600-{image}'],
                                 ['B+0x230', f'={COLOR_KEY}'], ['B+0x400+10', '0b'], slot(v)]})
        for name, mode in (('photo', PHOTO_MODE), ('video', VIDEO_MODE)):
            spec.append({'name': f'{name}:{v}', 'pc': hex(LV_SITE), 'stop': [hex(LV_SKIP), hex(LV_X)], 'max': 20000,
                         'regs': {'d2': '0', 'a3': 'B', 'a0': 'B+0x200', 'a2': 'B+0x300'}, 'read': [['B+0x300+12', 4]],
                         'mem': [['B', '00' * 0x800], ['B+0x200', '0b'], [f'{sym["rc_in"]:#x}', '=B+0x400'],
                                 ['B+0x400+24', f'{mode:02x}'], slot(v)]})
    res = run_ncall(emu, build, d, card0, 's1 wait wait ncall', spec)
    if isinstance(res, str):
        return CLARITY, [res]
    pair = lambda g: struct.pack('<HHi', g & 0xffff, g & 0xffff, g).hex()
    errors = []
    for v, w in BLEND_GAINS.items():
        for name, (_, sharp, blurred) in COMBINERS.items():
            got = dict(zip((96, 148), res[f'{name}:{v}']['mem']))
            for what, at, gain in (('sharp', sharp, w), ('blurred', blurred, 1024 - w)):
                if got[at] != pair(gain):
                    errors.append(f'{name}, value {v}: the {what} gain is {got[at]}, want {gain} (out.json)')
        for name, want in (('photo', SOFT_FOCUS_FLAG if v else 0), ('video', 0)):
            got = int.from_bytes(bytes.fromhex(res[f'{name}:{v}']['mem'][0]), 'little')
            if got != want:
                errors.append(f'{name} live view, value {v}: request flags {got:#x}, want {want:#x} (out.json)')
    return CLARITY, errors


# (setting or None for each, pass) -> most instructions, uncached loads, uncached stores of one development pass: about
# 3 % over the counts of 2026-12-19 (research/perf/emu_perf.py). A higher cost needs a reason, not just a new number.
COST_BUDGET = {('none', 'same'): (3120, 186, 113), ('none', 'rebuild'): (14180, 228, 1174),
               (None, 'same'): (3860, 186, 137), (None, 'same2'): (3860, 186, 137),
               (None, 'rebuild'): (16240, 244, 1332), (None, 'first'): (87900, 1094, 2324)}
COST_STACK = 364                                 # bytes, the stock's own deepest


def run_cost(emu, build, out, card0):
    """One live view development pass per setting (research/perf/emu_perf.py): instructions, uncached loads and stores
    within COST_BUDGET, no FLUSH or LOCK, the stack no deeper than the stock's, and the tone tables kept by the passes
    where nothing changed. Instructions, not time."""
    sys.path.insert(0, str(REPO / 'research/perf'))
    import emu_perf
    d = out / COST
    d.mkdir(parents=True, exist_ok=True)
    res = run_ncall(emu, build, d, card0, 's1 ncall', emu_perf.spec(build, elf_symbols(build / 'p.elf')))
    if isinstance(res, str):
        return COST, [res]
    errors, last = [], None
    for name, r in res.items():
        if name == 'reset':
            continue
        setting, pas = name.split('/')
        if r['steps'] >= emu_perf.MAX_STEPS:
            errors.append(f'{name}: the development function did not return (out.json)')
            continue
        c, tables = r['cost'], r['mem'][0]
        got = (r['steps'], c['read'], c['write'])
        for key in ((setting, pas), (None, pas)):
            for what, n, most in zip(('instructions', 'uncached loads', 'uncached stores'), got, COST_BUDGET.get(key, ())):
                if n > most:
                    errors.append(f'{name}: {n} {what}, the budget is {most} (out.json)')
        if c['flush'] or c['lock']:
            errors.append(f'{name}: {c["flush"]} FLUSH, {c["lock"]} LOCK calls, want none (out.json)')
        if c['stack'] > COST_STACK:
            errors.append(f'{name}: {c["stack"]} bytes of stack, the stock takes {COST_STACK} (out.json)')
        if pas != 'first' and tables != last:
            errors.append(f'{name}: the tone tables changed (out.json)')
        last = tables
    return COST, errors


WB_KEYS = {'A-B': 34041, 'G-M': 38521}           # the capture's WB fine-tune reads (wb_get)
CALL_REGS_D2_D3 = 0xc0                           # a call's register list [d2,d3]


def call_spec(name, fn, imm, d0, mem=(), count=()):
    """An ncall of `call fn,[d2,d3],imm` at B with d0, d1 0, a0 0 (a getter call's registers), stopped after it.
    count: addresses, each one's hits during the call in the result's count."""
    stub = [['B', 'dd'], ['B+1', f'={fn:#x}-B'], ['B+5', f'{CALL_REGS_D2_D3:02x}{imm:02x}']]
    return {'name': name, 'pc': 'B', 'stop': ['B+7'], 'max': 200000, 'mem': stub + list(mem),
            'regs': {'d0': str(d0), 'd1': '0', 'a0': '0'}, 'count': list(count)}


s8 = lambda v: v - 256 if v > 127 else v
# Separate WB shifts (2026-11-21): on a COLOR profile wb_get gives the profile's slot shift (+26 A-B / +27 G-M when
# +25 & 0x81 == 1, else 0) in place of the camera's own read (v0.21..v0.40 added it; #88 gave the stock read alone).
# Each case: slot +25..+27 for COLOR 1..4 and what the reads give. The test camera is on COLOR 1.
WB_CASES = [('none', [(0, 0, 0)] * 4, (0, 0)),
            ('color-1', [(1, 3, 0xfe), (0, 0, 0), (0, 0, 0), (0, 0, 0)], (3, -2)),
            ('color-1-off', [(0x81, 3, 0xfe), (0, 0, 0), (0, 0, 0), (0, 0, 0)], (0, 0)),
            ('color-1-out-of-range', [(1, 9, 0xf0), (0, 0, 0), (0, 0, 0), (0, 0, 0)], (0, 0)),
            ('color-2-only', [(0, 0, 0), (1, 5, 5), (0, 0, 0), (0, 0, 0)], (0, 0))]
WB = 'wb-reads-give-the-film-shift-on-color'


def run_wb(emu, build, out, card0):
    """wb_get on each WB_KEYS read, per WB_CASES look: COLOR 1's slot shift, 0 when it has none."""
    d = out / WB
    d.mkdir(parents=True, exist_ok=True)
    sym = elf_symbols(build / 'p.elf')
    spec = [call_spec('mode', sym['getter'], 12, 63153)]
    for name, slots, _ in WB_CASES:
        mem = [[f'P+{32 + 64 * k + 25}', bytes(s).hex()] for k, s in enumerate(slots)]
        spec += [call_spec(f'{name}:{k}', sym['wb_get'], 12, key, mem) for k, key in WB_KEYS.items()]
    res = run_ncall(emu, build, d, card0, 's1 wait wait ncall', spec)
    if isinstance(res, str):
        return WB, [res]
    if int(res['mode']['regs']['d0'], 16) & 255 != 1:
        return WB, [f"the camera is not on COLOR 1 (getter 63153: {res['mode']['regs']['d0']}, out.json)"]
    errors = []
    for name, slots, wants in WB_CASES:
        for k, want in zip(WB_KEYS, wants):
            got = s8(int(res[f'{name}:{k}']['regs']['d0'], 16) & 255)
            if got != want:
                errors.append(f'{name} {k}: wb_get gives {got}, want {want} (out.json)')
    return WB, errors


# hl_pp's per-hue Hue / Lightness (slot +0..+23, -7..7, on when +31 & 2) into the COLOR stage's 12 output records,
# entered at hl_pp_cb, after its color_builder call, on a fake context C at B+0x200, output O at B+0x1000.
# Keep HUE_TAB in sync with hue_tab, HL_LIGHT and HL_PERM with hl_lut in firmware/src/editor.s.
HL = 'hue-lightness-follows-the-look'
HUE_TAB = [  # #172: hue raw per UI colour (rows) and step -7..7 (columns), = hue_tab in firmware/src/editor.s
    [6020, 5160, 4300, 3440, 2580, 1720, 860, 0, -860, -1720, -2580, -3440, -4300, -5160, -6020],
    [6020, 5160, 4300, 3440, 2580, 1720, 860, 0, -860, -1720, -2580, -3440, -4300, -5160, -6020],
    [6020, 5160, 4300, 3440, 2580, 1720, 860, 0, -860, -1720, -2580, -3440, -4300, -5160, -6020],
    [6020, 5160, 4300, 3440, 2580, 1720, 860, 0, -860, -1720, -2580, -3440, -4300, -5160, -6020],
    [6020, 5160, 4300, 3440, 2580, 1720, 860, 0, -860, -1720, -2580, -3440, -4300, -5160, -6020],
    [6020, 5160, 4300, 3440, 2580, 1720, 860, 0, -860, -1720, -2580, -3440, -4300, -5160, -6020],
    [6020, 5160, 4300, 3440, 2580, 1720, 860, 0, -860, -1720, -2580, -3440, -4300, -5160, -6020],
    [6020, 5160, 4300, 3440, 2580, 1720, 860, 0, -860, -1720, -2580, -3440, -4300, -5160, -6020],
    [6020, 5160, 4300, 3440, 2580, 1720, 860, 0, -860, -1720, -2580, -3440, -4300, -5160, -6020],
    [6020, 5160, 4300, 3440, 2580, 1720, 860, 0, -860, -1720, -2580, -3440, -4300, -5160, -6020],
    [6020, 5160, 4300, 3440, 2580, 1720, 860, 0, -860, -1720, -2580, -3440, -4300, -5160, -6020],
    [6020, 5160, 4300, 3440, 2580, 1720, 860, 0, -860, -1720, -2580, -3440, -4300, -5160, -6020],
]
HL_LIGHT = [-300, -250, -200, -150, -100, -50, -25, 0, 25, 50, 100, 150, 200, 250, 300]
HL_PERM = [0, 2, 4, 6, 8, 10, 1, 3, 5, 7, 9, 11]
HL_REC, HL_REC_STEP, HL_FILL = 854, 24, 0x55     # O + 854: record 0's hue field, then lightness at +4
HL_LOOK = [(3 * i) % 15 - 7 for i in range(12)] + [7 - (2 * i) % 15 for i in range(12)]
HL_CASES = [('none', None), ('color-1', 0), ('color-2-only', 1)]


def run_hl(emu, build, out, card0):
    """hl_pp per HL_CASES (the H/L look on no slot, on COLOR 1 (active), on COLOR 2): the records get the look's LUT
    values only when COLOR 1 has it, else stay as they were. With no slot's H/L on, hl_pp calls no getter."""
    d = out / HL
    d.mkdir(parents=True, exist_ok=True)
    sym = elf_symbols(build / 'p.elf')
    span = HL_REC_STEP * 12
    look = bytes(v & 255 for v in HL_LOOK)
    spec = [call_spec('mode', sym['getter'], 12, 63153)]
    for name, slot in HL_CASES:
        mem = [['B+0x200', '00' * 0x100], ['B+0x20c', '=B+0x1000'], [f'B+0x1000+{HL_REC}', f'{HL_FILL:02x}' * span]]
        for k in range(4):
            mem += [[f'P+{32 + 64 * k}', (look if k == slot else bytes(24)).hex()],
                    [f'P+{32 + 64 * k + 31}', '02' if k == slot else '00']]
        spec.append({'name': name, 'pc': f'{sym["hl_pp_cb"]:#x}', 'stop': [hex(sym['color_resume'])],
                     'max': 200000, 'mem': mem, 'regs': {'a2': 'B+0x200'}, 'read': [[f'B+0x1000+{HL_REC}', span]],
                     'count': [sym['getter']]})
    res = run_ncall(emu, build, d, card0, 's1 wait wait ncall', spec)
    if isinstance(res, str):
        return HL, [res]
    if int(res['mode']['regs']['d0'], 16) & 255 != 1:
        return HL, [f"the camera is not on COLOR 1 (getter 63153: {res['mode']['regs']['d0']}, out.json)"]
    errors = []
    for name, slot in HL_CASES:
        want = bytearray([HL_FILL] * span)
        if slot == 0:
            for r, w in enumerate(HL_PERM):
                struct.pack_into('<H', want, HL_REC_STEP * r, HUE_TAB[w][HL_LOOK[w] + 7] & 0xffff)
                struct.pack_into('<H', want, HL_REC_STEP * r + 4, HL_LIGHT[HL_LOOK[12 + w] + 7] & 0xffff)
        got = bytes.fromhex(res[name]['mem'][0])
        if res[name]['regs']['pc'] != f"{sym['color_resume']:x}":
            errors.append(f'{name}: hl_pp did not reach color_resume (out.json)')
        elif got != want:
            bad = next(i for i in range(span) if got[i] != want[i])
            errors.append(f'{name}: output byte {HL_REC + bad} is {got[bad]:02x}, want {want[bad]:02x} (out.json)')
        calls = res[name]['count'][0]
        if calls != (slot is not None):
            errors.append(f'{name}: hl_pp calls the getter {calls} times, want {int(slot is not None)} (out.json)')
    return HL, errors


# Live look (2026-11-18): the camera's development function 0x605196b4, run whole on a fake live-view job (request
# R+14 0x0030, the RGB stage's curve cache at R+1524 as a live job has it), one pass a case on the same output O. The
# camera rebuilds O's tone tables only when C+60 asks; lv_ref (from hook_mx, the function's first stage) sets bit 3
# (8) on the pass after a change of a tone input of ours (split toning, Tone Balance, Blacks / Whites, the curves).
LIVE = 'live-view-tone-tables-follow-a-change'
LIVE_TONE = 8
LIVE_SPLIT_A, LIVE_SPLIT_B = bytes([8, 5, 1, 5]), bytes([3, 2, 1, 5])   # COLOR 1's slot +55..+58
# name: (pokes before the pass, C+60 before, C+60 after, the tables: 'same' as the last pass, 'new', or None)
LIVE_CASES = [
    ('first', [['P+87', LIVE_SPLIT_A.hex()]], 0, LIVE_TONE, 'new'),
    ('unchanged', [], 0, 0, 'same'),
    ('hue-only', [['P+32', '02']], 0, 0, 'same'),
    ('split-toning', [['P+87', LIVE_SPLIT_B.hex()]], 0, LIVE_TONE, 'new'),
    ('unchanged-again', [], 0, 0, 'same'),
    ('curves', [['LIVE0', '000002040200']], 0, LIVE_TONE, 'new'),
    ('tone-balance', [['P+65', '02']], 0, LIVE_TONE, 'new'),
    ('blacks', [['P+79', '03']], 0, LIVE_TONE, 'same'),
    ('other-bits-kept', [['P+88', '04']], 0x40, 0x40 | LIVE_TONE, 'new'),
    ('still', [['P+88', '03'], ['B+0x40e', '0010']], 0, 0, None),
    ('live-after-still', [['B+0x40e', '3000']], 0, LIVE_TONE, None),
    ('video', [['P+88', '01'], ['B+0x300+24', f'{VIDEO_MODE:02x}']], 0, LIVE_TONE, 'new'),
    ('video-split-toning', [['P+88', '05']], 0, 0, 'same'),
    ('video-blacks', [['P+79', '05']], 0, LIVE_TONE, 'same'),
    ('video-unchanged', [], 0, 0, 'same'),
]
LIVE_LAST_PHOTO = [['P+88', '03']]       # the look 'live-after-still' built (video's change is not one of ours)


def live_job(sym):
    """-> (cv_ram's live[0] address, the memory of a fake live-view job: run DEV_FN on it at B with a0 = B+0x200)"""
    live0 = f'{sym["cv_ram"] + CV_LIVE:#x}'
    job = [['B', 'dd'], ['B+1', f'={DEV_FN:#x}-B'], ['B+5', 'f030'],
           ['B+0x200', '00' * 0x100], ['B+0x400', '00' * 0x800], ['B+0x1000', '00' * 0x1000],
           ['B+0x204', '=B+0x400'], ['B+0x20c', '=B+0x1000'], ['B+0x230', '=11'],
           ['B+0x408', '00000b00'], ['B+0x40e', '3000'], ['B+0x400+1660', '40143018' * 2],
           ['B+0x400+1524', '=B+0x3000'], ['B+0x3000', '00' * 0x1800],
           [f'{sym["rc_in"]:#x}', '=B+0x300'], ['B+0x300', '00' * 32], ['B+0x300+24', f'{PHOTO_MODE:02x}']]
    return live0, job


def run_livelook(emu, build, out, card0):
    """LIVE_CASES in order, each a pass of the development function on the same fake live-view job: C+60 after the
    pass as the case says (our bit only after a change of a tone input, in a photo mode, not on a still; the camera's
    own bits kept), the tables as the case says. Blacks: the luminance LUT remapped (tone: O+3828 = O+3832). Then a
    fresh job with the last photo look: its tables must equal those the last bit-set pass built."""
    d = out / LIVE
    d.mkdir(parents=True, exist_ok=True)
    sym = elf_symbols(build / 'p.elf')
    live0, job = live_job(sym)
    clean = [['P+32', '00'], ['P+65', '00'], ['P+79', '00'], ['P+87', '00000000'], [live0, bytes(CV_SLOTS).hex()]]
    read = [['B+0x1000+1252', 3 * TABLE_BYTES], ['B+0x23c', 4], ['B+0x1000+3828', 4]]
    def case(name, mem, c60):
        mem = [[live0 if a == 'LIVE0' else a, v] for a, v in mem] + [['B+0x23c', c60.to_bytes(4, 'little').hex()]]
        return {'name': name, 'pc': 'B', 'regs': {'a0': 'B+0x200'}, 'max': 5000000, 'mem': mem, 'stop': ['B+7'],
                'read': read}
    first = LIVE_CASES[0]
    spec = [case(first[0], job + clean + first[1], first[2])]
    spec += [case(n, mem, c0) for n, mem, c0, _, _ in LIVE_CASES[1:]]
    spec.append(case('fresh-job', job + LIVE_LAST_PHOTO, 0))
    spec.append({'name': 'reset', 'pc': 'B', 'stop': ['B'], 'max': 1, 'mem': clean})
    res = run_ncall(emu, build, d, card0, 's1 ncall', spec)
    if isinstance(res, str):
        return LIVE, [res]
    base = int(json.loads((d / 'out.json').read_text())['B'], 16)
    word = lambda h: int.from_bytes(bytes.fromhex(h), 'little')
    errors, last, built = [], None, None
    for name, _, _, want_c60, want_t in LIVE_CASES + [('fresh-job', None, 0, None, None)]:
        r = res[name]
        if r['steps'] >= 5000000:
            errors.append(f'{name}: the development function did not return (out.json)')
            continue
        t, c60 = u16s(r['mem'][0]), word(r['mem'][1])
        if want_c60 is not None and c60 != want_c60:
            errors.append(f'{name}: C+60 after the pass is {c60:#x}, want {want_c60:#x} (out.json)')
        if want_t == 'same' and t != last:
            errors.append(f'{name}: the tables changed on a pass that should keep them (out.json)')
        if want_t == 'new' and t == last:
            errors.append(f'{name}: the tables were not rebuilt with the new look (out.json)')
        if name in ('blacks', 'video-blacks') and word(r['mem'][2]) != base + 0x1000 + 3832:
            errors.append(f'{name}: O+3828 is {word(r["mem"][2]):#x}, not O+3832: the LUT was not remapped (out.json)')
        if name == 'fresh-job' and t != built:
            errors.append('fresh-job: a full build of the last look differs from the tables the bit-set pass built '
                          '(out.json)')
        if want_c60 and want_c60 & LIVE_TONE and not name.startswith('video'):
            built = t
        last = t
    return LIVE, errors


# The tone tables over many live view passes (#216): after each pass an output's tables are the model's for the active
# COLOR's look and the job's curve. Equal R, G and B curves were bent again on every pass, a change was missed with more
# than four outputs in turn, and a change of COLOR alone was not seen. A rebuild of a look already built (and only
# that) goes through the camera's copier with no bend of ours. The copier also takes the curve's parameters (O+188, +192,
# +452): they stay the camera's. A curve in RAM can change in place, so its tables are never kept.
LIVETONE = 'live-view-tone-tables-stay-right-over-passes'
COLOR_NOW = 0x62959978                   # setting 63153, the active COLOR 1..4 (a byte in the settings' RAM image)
LT_OUTS = 10                             # outputs in turn: more than lv_tab keeps
LT_NONE, LT_SPLIT = (bytes(4), 0, ((0,) * 6,) * 3), (LIVE_SPLIT_A, 2, ((0,) * 6,) * 3)
LT_EQUAL = (bytes(4), 0, ((0, 0, 2, 4, 2, 0),) * 3)
LT_ALL = (LIVE_SPLIT_B, -3, ((0, 0, 2, 4, 2, 0), (1, 0, -3, 4, 2, 0), (0, 0, -7, 7, -7, 7)))
# R+1568: 0, or a record whose first word is the job's curve (a 16 byte header, 64 + 256 u16 entries)
LT_REC, LT_RAM = 'B+0x340', 'B+0x4800'
LT_NEAR = (LT_ALL[0], -4, LT_ALL[2])       # COLOR 2's look but for one step of Tone Balance: the two must not be taken as one
LT_CURVES = {'normal': None, 'other': '0x6066c4dc', 'ram': LT_RAM, 'ram-2': LT_RAM}
LT_PARAMS = [[188, 8], [452, 4]]          # the copier's other output, from the curve's header


def ram_curve(gain):
    """A curve of our own, its entries up to 4095 at 1 / gain of the range."""
    fine, wide = [min(4095, i * gain) for i in range(64)], [min(4095, i * 16 * gain) for i in range(256)]
    return (bytes(range(gain, gain + 16)) + struct.pack('<320H', *fine, *wide)).hex()


LT_RAM_DATA = {'ram': ram_curve(1), 'ram-2': ram_curve(2)}


def curve_pokes(curve):
    if LT_CURVES[curve] is None:
        return [['B+0x400+1568', '00000000']]
    data = [[LT_RAM, LT_RAM_DATA[curve]]] if curve in LT_RAM_DATA else []
    return data + [[LT_REC, '00' * 32], [LT_REC, f'={LT_CURVES[curve]}'], ['B+0x400+1568', f'={LT_REC}']]


# name: (the passes' output, the look of COLOR 1 or None (kept), other pokes, C+60 before, bends wanted (None: any))
LIVETONE_CASES = [
    ('equal', 0, LT_EQUAL, {}, 0, 1), ('equal-2', 0, None, {}, 0, 0), ('equal-3', 0, None, {}, 0, 0),
    ('equal-rebuild', 0, None, {}, LIVE_TONE, 0), ('equal-kept', 0, None, {}, 0, 0),
    ('all', 0, LT_ALL, {}, 0, 1), ('all-kept', 0, None, {}, 0, 0), ('all-rebuild', 0, None, {}, LIVE_TONE, 0),
    ('other-curve', 0, None, {'curve': 'other'}, 0, 1), ('other-curve-rebuild', 0, None, {}, LIVE_TONE, 0),
    ('first-curve-again', 0, None, {'curve': 'normal'}, 0, 1),
    ('ram-curve', 0, None, {'curve': 'ram'}, 0, 1), ('ram-curve-rebuild', 0, None, {}, LIVE_TONE, 1),
    ('ram-curve-changed', 0, None, {'curve': 'ram-2'}, LIVE_TONE, 1), ('after-ram', 0, None, {'curve': 'normal'}, 0, 0),
    ('none', 0, LT_NONE, {}, 0, 0), ('split', 0, LT_SPLIT, {}, 0, 1),
    ('color-2', 0, None, {'color': 2}, 0, 1), ('color-2-kept', 0, None, {}, 0, 0), ('color-1', 0, None, {'color': 1}, 0, 1),
    ('near', 0, LT_NEAR, {}, 0, 1), ('near-color-2', 0, None, {'color': 2}, 0, 1), ('near-back', 0, None, {'color': 1}, 0, 1),
    ('unseen-change', 0, LT_SPLIT, {'films': False}, LIVE_TONE, 1), ('seen-again', 0, None, {'films': True}, 0, 0),
    ('video', 0, None, {'video': True}, LIVE_TONE, 0), ('photo-again', 0, None, {'video': False}, LIVE_TONE, 0),
    *[(f'turn-1-{i}', i, None, {}, 0, 0) for i in range(1, LT_OUTS)],
    *[(f'turn-2-{i}', i, LT_ALL if i == 0 else None, {}, 0, None) for i in range(LT_OUTS)],
    *[(f'turn-3-{i}', i, LT_EQUAL if i == 0 else None, {}, 0, None) for i in range(LT_OUTS)],
]
LT_COLOR2 = LT_ALL


def look_pokes(look, k, live0):
    slot, balance, curves = look
    cv = bytes(v & 255 for ch in curves for v in ch)
    return [[f'P+{87 + 64 * k}', slot.hex()], [f'P+{65 + 64 * k}', f'{balance & 255:02x}'],
            [hex(int(live0, 16) + k * (CV_SLOTS // 4)), cv.hex()]]


def look_tables(base, look, st_k):
    slot, balance, curves = look
    k = [[st_k[3 * col + ch] * tone_strength(s8(code)) if col < 12 else 0 for ch in range(3)]
         for col, code in (slot[0:2], slot[2:4])]
    return look_model(base, *k, balance, curves)


def run_livetone(emu, build, out, card0):
    d = out / LIVETONE
    d.mkdir(parents=True, exist_ok=True)
    sym = elf_symbols(build / 'p.elf')
    live0, job = live_job(sym)
    # each output and its curve cache (R+1524) in the stack's free space below B
    outs = ['B+0x1000'] + [f'B-{0x3000 * i:#x}' for i in range(1, LT_OUTS)]
    caches = ['B+0x3000'] + [f'{o}+0x1000' for o in outs[1:]]
    job = job + [[a, '00' * 0x2f00] for a in outs[1:]]
    zero = look_pokes(LT_NONE, 0, live0) + look_pokes(LT_NONE, 1, live0) + [[hex(COLOR_NOW), '01'], ['P+79', '0000']]
    def case(name, i, mem, c60):
        mem = mem + [['B+0x20c', f'={outs[i]}'], ['B+0x400+1524', f'={caches[i]}'],
                     ['B+0x23c', c60.to_bytes(4, 'little').hex()]]
        return {'name': name, 'pc': 'B', 'regs': {'a0': 'B+0x200'}, 'max': 5000000, 'mem': mem, 'stop': ['B+7'],
                'count': [hex(sym['st_all'])], 'read': [[outs[i] + '+1252', 3 * TABLE_BYTES], [f'{sym["st_k"]:#x}', 36],
                                                          *[[f'{outs[i]}+{a}', n] for a, n in LT_PARAMS]]}
    spec = [case(f'base-{c}', 0, job + zero + curve_pokes(c), 0) for c in LT_CURVES]
    look, curve, color, video, films, wants = LT_NONE, 'normal', 1, False, True, {}
    for n, (name, i, new, more, c60, bends) in enumerate(LIVETONE_CASES):
        mem = job + look_pokes(LT_COLOR2, 1, live0) if n == 0 else []
        if new:
            look, mem = new, mem + look_pokes(new, 0, live0)
        curve, color, video = more.get('curve', curve), more.get('color', color), more.get('video', video)
        films = more.get('films', films)
        # films False: lv_ref does not run in this pass, and the camera rebuilds the tables on its own
        mem = mem + curve_pokes(curve) + [[hex(COLOR_NOW), f'{color:02x}'], [f'{sym["cv_ok"]:#x}', f'{films:02x}'],
                     ['B+0x300+24', f'{VIDEO_MODE if video else PHOTO_MODE:02x}']]
        spec.append(case(name, i, mem, c60))
        wants[name] = (curve, LT_NONE if video else look if color == 1 else LT_COLOR2, bends)
    spec.append({'name': 'reset', 'pc': 'B', 'stop': ['B'], 'max': 1, 'mem': zero})
    res = run_ncall(emu, build, d, card0, 's1 ncall', spec)
    if isinstance(res, str):
        return LIVETONE, [res]
    errors = []
    base = {c: u16s(res[f'base-{c}']['mem'][0])[:TABLE_ENTRIES] for c in LT_CURVES}
    params = {c: res[f'base-{c}']['mem'][2:] for c in LT_CURVES}
    if len({*map(tuple, base.values())}) < len(base) or params['normal'] == params['other']:
        errors.append('two of the curves are the same: the test shows nothing (out.json)')
    for name, (curve, want_look, bends) in wants.items():
        r = res[name]
        if r['steps'] >= 5000000:
            errors.append(f'{name}: the development function did not return (out.json)')
            continue
        got, want = u16s(r['mem'][0]), look_tables(base[curve], want_look, [s8(b) for b in bytes.fromhex(r['mem'][1])])
        if got != want:
            bad = [k for k in range(len(want)) if got[k] != want[k]]
            errors.append(f'{name}: {len(bad)} table entries differ from the model, the first {bad[0]}: {got[bad[0]]}, '
                          f'want {want[bad[0]]} (out.json)')
        if r['mem'][2:] != params[curve]:
            errors.append(f"{name}: the curve's parameters are {r['mem'][2:]}, want {params[curve]} (out.json)")
        if bends is not None and r['count'][0] != bends:
            errors.append(f'{name}: the tables were bent {r["count"][0]} times, want {bends} (out.json)')
    return LIVETONE, errors


# The photo / movie switch (UI_PSW), the sections-copied bits (SECBITS), a video shooting-mode code: for fnlel below.
UI_PSW, SECBITS = 0xa32d9d0d, 0xa32de590
MC_VIDEO = 10


# crop83-3 / built-in 1: the camera saves M without a callback while it runs too (camera, crop83-2 test 8: two in a
# power-on), from the RAM image. Until built-in 1 our hook patched the live Image Aspect to the crop's base for it and
# put it back after. Now nothing of ours is in that write: boot 1 sets XPan and calls the camera's own save (0x60061183,
# a0 = M, a1 = 0) as its store task would: XPan stays in both copies, no tag is written (M + 0x39ff0 stays 0), the saved
# settings hold XPan, and boot 2 starts in it.
CROPSAVE = 'crop-kept-over-a-save-of-m-while-on'
STORE_WRITE, CR_MH, CR_TG = 0x60061183, 0xa32bb920, 0x6295a6f0


def run_cropsave(emu, build, out, card0):
    d = out / CROPSAVE
    d.mkdir(parents=True, exist_ok=True)
    spec = [{'name': 'save', 'pc': 'B', 'stop': ['B+7'], 'max': 20000000,
             'mem': [['B', 'dd'], ['B+1', f'={STORE_WRITE:#x}-B'], ['B+5', 'f020']],    # call 0x60061183,[d2,d3,a2,a3],32
             'regs': {'a0': f'W({CR_MH:#x})', 'a1': '0', 'd0': '0', 'd1': '0'},
             'read': [['0x629209c2', 1], ['0x62952b58', 1], [f'{CR_TG:#x}', 4]]}]
    (d / 'spec.json').write_text(json.dumps(spec))
    nc = (('NCALL', str(d / 'spec.json')), ('NOUT', str(d / 'out.json')))
    name, errors = run_test(CROPSAVE, [
        Boot(f's1 wait wait {PICK_ASPECT(6)} s1 wait wait {CROP_ASPECT_IS(6)} ncall wait wait {CROP_ASPECT_IS(6)} '
             f's1 wait wait {CROP_ASPECT_IS(6)} poweroff', env=nc, expect=[CROP_NOW(6)], saved=CROP_SAVED(6)),
        Boot(f'wait wait {CROP_ASPECT_IS(6)} s1 wait wait poweroff', expect=[CROP_NOW(6)]),
    ], emu, build, card0, out)
    if (d / 'out.json').exists():
        o = json.loads((d / 'out.json').read_text())['out'][0]
        if o['steps'] >= 20000000:
            errors.append('the store write did not return (out.json)')
        elif o['mem'] != ['06', '06', '00000000']:
            errors.append(f'right after the save: Image Aspect copies and tag {o["mem"]}, want 06, 06, 00000000 (out.json)')
    return CROPSAVE, errors


# #220: stock reads of Image Aspect that only know the camera's own ratios, each run from just before its read to just
# after it (or after its scaling), with the setting's bytes at each ratio. A crop must give what the ratio it sits inside
# gives (5:4 -> 4:3, XPan / 21:9 -> 16:9), a stock ratio what it gives without us. The panels' and the sequential
# screen's reads are inside screens om-emu does not open by itself, so their code is called directly.
CROPREAD = 'crop-in-the-stock-reads-of-image-aspect'
CROPREAD_BYTES = (0x629209c2, 0x62952b58)          # Image Aspect as the getters read it
CROPREAD_BASE = {1: 1, 2: 2, 3: 3, 4: 4, 5: 1, 6: 3, 7: 3, 9: 9, 10: 10}
CROPREAD_AT = 'B+0x400'
# name -> (start, end, registers, where the value goes): `call` for the settings object, `mov 269,d0; calls (a2)`
CROPREAD_VALUE = {
    'panel-guide-1': (0x611e428e, 0x611e42a3, {}, 'SP+28'),
    'panel-guide-2': (0x611eabd5, 0x611eabea, {}, 'SP+28'),
    'panel-guide-3': (0x611d5178, 0x611d518c, {}, 'SP+16'),
    'sequential-af-target-open': (0x6122bc1d, 0x6122bc32, {'d2': f'{CROPREAD_AT}-4'}, CROPREAD_AT),
    'sequential-af-target-update-1': (0x6122c2aa, 0x6122c2bf, {'d2': CROPREAD_AT}, CROPREAD_AT),
    'sequential-af-target-update-2': (0x6122c33a, 0x6122c34d, {'d2': '0'}, CROPREAD_AT)}
# finishedAfUpdate 0x60c0dfa0, the place Magnify opens at after AF: from its read to setModeCoordinates' arguments, on a
# point (50, 40) of a 320 x 240 area; the scaled point for each ratio as the camera's own code gives it.
CROPREAD_POINT = {
    'magnify-place': (0x60c0e207, {1: (71, 57), 2: (79, 56), 3: (79, 47), 4: (53, 57), 9: (40, 57), 10: (79, 45)}),
    'magnify-place-on-a-16-9-output': (0x60c0e18e, {1: (66, 40), 2: (58, 35), 3: (50, 30), 4: (66, 40), 9: (66, 40),
                                                    10: (50, 30)})}
CROPREAD_POINT_END = 0x60c0e2c2


def run_cropread(emu, build, out, card0):
    """Each CROPREAD_VALUE / CROPREAD_POINT stretch at each ratio: the value or the point its base gives."""
    d = out / CROPREAD
    d.mkdir(parents=True, exist_ok=True)
    spec = []
    def add(name, ratio, pc, end, regs, mem, read):
        spec.append({'name': f'{name}:{ratio}', 'pc': f'{pc:#x}', 'stop': [f'{end:#x}'], 'max': 20000, 'regs': regs,
                     'mem': [[f'{a:#x}', f'{ratio:02x}'] for a in CROPREAD_BYTES] + mem, 'read': [read],
                     'restore': [[f'{a:#x}', '01'] for a in CROPREAD_BYTES]})
    for ratio in CROPREAD_BASE:
        for name, (pc, end, regs, at) in CROPREAD_VALUE.items():
            mem = [['SP+28', f'={at}']] if name == 'sequential-af-target-update-2' else []
            add(name, ratio, pc, end, regs, mem, [at, 4])
        for name, (pc, _) in CROPREAD_POINT.items():
            mem = [['SP+28', struct.pack('<2I', 320, 240).hex()], ['SP+44', struct.pack('<2h', 50, 40).hex()]]
            add(name, ratio, pc, CROPREAD_POINT_END, {'d3': '2'}, mem, ['SP+44', 4])
    res = run_ncall(emu, build, d, card0, 's1 wait wait ncall', spec)
    if isinstance(res, str):
        return CROPREAD, [res]
    errors = []
    for ratio, base in CROPREAD_BASE.items():
        for name in [*CROPREAD_VALUE, *CROPREAD_POINT]:
            r = res[f'{name}:{ratio}']
            raw = bytes.fromhex(r['mem'][0])
            got, want = (struct.unpack('<I', raw)[0], base) if name in CROPREAD_VALUE else \
                (struct.unpack('<2h', raw), CROPREAD_POINT[name][1][base])
            if r['steps'] >= 20000:
                errors.append(f'{name} at ratio {ratio}: did not come to its end (out.json)')
            elif got != want:
                errors.append(f'{name} at ratio {ratio}: {got}, want {want} (out.json)')
    return CROPREAD, errors


# glow-shots-2: hl_run gives its CPU back between lock groups (hl_yld) only while the shutter button is half-pressed
# (hl_hp, set by lg_pr through the uncached alias), until the photo's sleeps add up to HL_YUS (r1, 2026-11-20: was 800
# sleeps; a held burst stretched a photo to 4.9 s). Called directly: button up, button held, 799 sleeps taking
# 0.299 s (still sleeps: the count no longer caps), 0.3 s reached (returns, whatever the count); the sleep itself
# (sdl_dly_tsk) is camera-only, so the call stops at it (hl_ydl). Then a boot: a release clears hl_hp (poked to 1
# first). Halation's bytes with the new calls: halation-matches-the-model.
HLYIELD = 'halation-pauses-only-while-half-pressed'
HL_YUS = 300000


def run_hlyield(emu, build, out, card0):
    d = out / HLYIELD
    d.mkdir(parents=True, exist_ok=True)
    sym = elf_symbols(build / 'p.elf')
    hp, yn, yus, ydl = sym['hl_hp'] + 0x40000000, sym['hl_yn'], sym['hl_yus'], sym['hl_ydl']
    def case(name, pressed, sleeps, us=0):
        return {'name': name, 'pc': 'B', 'stop': ['B+7', f'{ydl:#x}'], 'max': 20000,
                'mem': [['B', 'dd'], ['B+1', f"={sym['hl_yld']:#x}-B"], ['B+5', 'f014'],    # call hl_yld,[d2,d3,a2,a3],20
                        [f'{hp:#x}', f'{pressed:02x}'], [f'{yn:#x}', sleeps.to_bytes(4, 'little').hex()],
                        [f'{yus:#x}', us.to_bytes(4, 'little').hex()]],
                'read': [[f'{yn:#x}', 4]],
                'restore': [[f'{hp:#x}', '00'], [f'{yn:#x}', '00000000'], [f'{yus:#x}', '00000000']]}
    spec = [case('button-up', 0, 0), case('half-pressed', 1, 0), case('under-the-time-cap', 1, 799, HL_YUS - 1000),
            case('time-cap-reached', 1, 3, HL_YUS)]
    res = run_ncall(emu, build, d, card0, 's1 wait wait ncall', spec)
    if isinstance(res, str):
        return HLYIELD, [res]
    errors = []
    want = {'button-up': (False, 0), 'half-pressed': (True, 1), 'under-the-time-cap': (True, 800),
            'time-cap-reached': (False, 3)}
    for name, (sleeps, n) in want.items():
        r = res[name]
        pc, got = int(r['regs']['pc'], 16), int.from_bytes(bytes.fromhex(r['mem'][0]), 'little')
        if r['steps'] >= 20000:
            errors.append(f'{name}: hl_yld did not return (out.json)')
        elif (pc == ydl) != sleeps:
            errors.append(f'{name}: ' + ('no sleep' if sleeps else 'slept') + ' (out.json)')
        elif sleeps and int(r['regs']['d0'], 16) != 1:
            errors.append(f"{name}: sleep of {r['regs']['d0']} ticks, not 1 (out.json)")
        if got != n:
            errors.append(f'{name}: {got} sleeps counted, not {n} (out.json)')
    name, more = run_test(HLYIELD, [
        Boot(f'poke:{hp:x}=01 s1 wait wait expect:mem:{hp:x}=00 poweroff'),
    ], emu, build, card0, out)
    return HLYIELD, errors + more


# #93 (v0.40.2): playback labels a photo's picture mode with the shooting screen's "COLOR1".."COLOR4" pictures (15706..),
# which fl_lvp answered with COLOR k's film now, so every COLOR 1 photo read "FILM3" once COLOR 1 was on FILM 3.
# SimplePlayCommon's info build (cr_pbk1) now reads the shown photo's ImageDescription through the camera's Exif tag
# read, 0x6042f92e (group 1, tag 270), and the label shows that photo's own "FILM n" (playfilm.s). om-emu's playback
# reads no photo's Exif, so the tag read is stood in (mov TEXT,a0; ret [d2,d3,a2,a3],80) for the calls of cr_pbk1, and
# the picture getter is then asked in playback (GUI class 5) and on the shooting screen (1). COLOR 1 holds FILM 2.
PBFILM = 'playback-labels-a-photo-by-its-own-film'
PBFILM_TAG, PBFILM_TAG_STOCK = 0x6042f92e, '4318f1d6f89b22f897'   # its first 9 bytes, put back after each stand-in
PBFILM_TEXT = {'FILM 7 Velvia 50': 7, 'FILM 20 Astia 100F': 20, 'FILM 1': 1, 'FILM 12 Ektar 100': 12,
               'OM SYSTEM DIGITAL CAMERA': 0, ' ' * 31: 0, 'FILM 21 X': 0, 'FILM 0 X': 0, 'FILM 12x': 0, 'FILMS 1': 0,
               'FILM  1': 0, None: 0xff}   # None: the tag read finds no text (a0 0)
# The label calls, in order: (name, the note before it: text or '-' for none, GUI class, picture id) -> what the getter
# gives: ('ours', k, N) = our block's picture k drawn as "FILM N" (no star), ('now', k) = COLOR k's film now (FILM 2:
# N 2), 'stock' = the camera's own picture.
PBFILM_LABELS = [
    ('photo-on-film-7-in-playback', 'FILM 7 Velvia 50', 5, 15706, ('ours', 0, 7)),
    ('a-color-2-photo-on-film-7', '-', 5, 15707, ('ours', 1, 7)),
    ('the-same-photo-starred-id', '-', 5, 15710, ('ours', 0, 7)),
    ('shooting-screen-after-playback', '-', 1, 15706, ('now', 0)),
    ('playback-again-nothing-read-yet', '-', 5, 15706, ('now', 0)),
    ('photo-on-film-20', 'FILM 20 Astia 100F', 5, 15706, ('ours', 0, 20)),
    ('photo-with-no-film', 'OM SYSTEM DIGITAL CAMERA', 5, 15706, 'stock'),
    ('photo-with-no-text-read', None, 5, 15706, ('now', 0)),
]


def run_pbfilm(emu, build, out, card0):
    """cr_pbk1 with the tag read stood in for PBFILM_TEXT (pb_fn; the stock registers kept), once with the real tag read
    (om-emu: no photo Exif, so pb_fn 0xff), then the picture getter for PBFILM_LABELS."""
    d = out / PBFILM
    d.mkdir(parents=True, exist_ok=True)
    sym = elf_symbols(build / 'p.elf')
    fn = f"{sym.get('pb_fn', 0):#x}"
    tag = f'{PBFILM_TAG:#x}'
    regs0 = {'d0': '4', 'd1': '0x11', 'd3': '0xd3d3d3d3', 'a1': '0xa1a1a1a1', 'a2': 'B+0x300', 'a3': 'B+0x302'}
    def note(name, text, stand_in=True):
        mem = [['B', 'dc'], ['B+1', f"={sym.get('cr_pbk1', 0):#x}-B"], ['B+0x300', '00140008'],   # 5120 x 2048: no crop
               ['SP+2844', '78563412']]
        restore = []
        if stand_in:
            mem += [[tag, 'fcdc'], [f'{PBFILM_TAG + 2:#x}', '=B+0x400' if text is not None else '00000000'],
                    [f'{PBFILM_TAG + 6:#x}', 'dff050']]
            if text is not None:
                mem.append(['B+0x400', text.encode('ascii').hex() + '00'])
            restore = [[tag, PBFILM_TAG_STOCK]]
        return {'name': name, 'pc': 'B', 'stop': ['0x61113424'], 'max': 200000, 'mem': mem, 'regs': regs0,
                'read': [[fn, 1]], 'restore': restore}
    def label(name, cls, pic):
        return {'name': name, 'pc': 'B', 'stop': ['B+7'], 'max': 2000000,
                'mem': [['B', 'dd'], ['B+1', '=0x610f5611-B'], ['B+5', '0000'], ['W(0x603713a4)', f'{cls:02x}']],
                'regs': {'d0': str(pic)}, 'read': [['P+832', 4], ['W(P+832)+112', 16], ['0x60379740', 4], [fn, 1]],
                'restore': [['W(0x603713a4)', '01']]}
    spec = [{'name': 'stock', 'pc': 'B', 'stop': ['B'], 'read': [['W(0x603713a4)', 2], [tag, 9]]}]
    spec += [note(f'note {t!r}', t) for t in PBFILM_TEXT]
    spec.append(note('note with the real tag read', None, stand_in=False))
    for name, text, cls, pic, _ in PBFILM_LABELS:
        if text != '-':
            spec.append(note(f'before {name}', text))
        spec.append(label(name, cls, pic))
    res = run_ncall(emu, build, d, card0, f's1 wait wait {PICK_FILM_2} s1 wait wait ncall', spec)
    if isinstance(res, str):
        return PBFILM, [res]
    errors = []
    reg = lambda r, k: int(r['regs'][k], 16)
    byte = lambda r, i: int(r['mem'][i][:2], 16) if not r['mem'][i].startswith('ERR') else None
    word = lambda h, i=0: int.from_bytes(bytes.fromhex(h[8 * i:8 * i + 8]), 'little')
    mem = res['stock']['mem']
    if bytes.fromhex(mem[0])[0] != 1:
        errors.append(f'the GUI state at the calls is {mem[0]}, not shooting (class 1): the restore would be wrong')
    if mem[1] != PBFILM_TAG_STOCK:
        errors.append(f'{tag} is {mem[1]}, not the stock {PBFILM_TAG_STOCK}: the stand-in would not put it back')
    want_regs = (4, 0x11, 0x12345678, 0xd3d3d3d3, 78, 0xa1a1a1a1)
    for t, want in [*PBFILM_TEXT.items(), ('real', 0xff)]:
        r = res[f'note {t!r}' if t != 'real' else 'note with the real tag read']
        if r['steps'] >= 200000:
            errors.append(f'cr_pbk1 with text {t!r}: did not reach 0x61113424')
            continue
        got = tuple(reg(r, k) for k in ('d0', 'd1', 'd2', 'd3', 'a0', 'a1'))
        if got != want_regs:
            errors.append(f'cr_pbk1 with text {t!r}: d0 d1 d2 d3 a0 a1 {[hex(x) for x in got]}, not as stock')
        if reg(r, 'a3') != reg(r, 'a2') + 2 or reg(r, 'a2') & 0xff:
            errors.append(f'cr_pbk1 with text {t!r}: a2 / a3 {r["regs"]["a2"]} / {r["regs"]["a3"]}, not B + 0x300 / 0x302')
        if byte(r, 0) != want:
            errors.append(f'the photo text {t!r}: pb_fn {r["mem"][0]}, not {want:#04x}')
    for name, _, cls, pic, want in PBFILM_LABELS:
        r = res[name]
        if r['steps'] >= 2000000:
            errors.append(f'{name}: the picture getter did not return')
            continue
        a0, blk, table = reg(r, 'a0'), word(r['mem'][0]), word(r['mem'][2])
        drawn = [word(r['mem'][1], k) for k in range(4)]
        if want == 'stock':
            if a0 != (table + 4 * pic) & 0xffffffff:
                errors.append(f'{name}: picture {pic} gives {a0:#x}, not the camera\'s own ({table + 4 * pic:#x})')
            continue
        k = want[1]
        if a0 != blk + 4 * k:
            errors.append(f'{name}: picture {pic} gives {a0:#x}, not our picture {k} ({blk + 4 * k:#x})')
        elif want[0] == 'ours' and drawn[k] != want[2]:
            errors.append(f'{name}: our picture {k} is drawn as {drawn[k]:#x}, not the photo\'s FILM {want[2]}')
        elif want[0] == 'now' and drawn[k] & 0xff != 2:
            errors.append(f'{name}: our picture {k} is drawn as {drawn[k]:#x}, not COLOR 1\'s film now (FILM 2)')
    if byte(res['shooting-screen-after-playback'], 3) != 0xff:
        errors.append('the shooting screen\'s label did not forget the photo\'s film (pb_fn '
                      f"{res['shooting-screen-after-playback']['mem'][3]})")
    return PBFILM, errors



# menu-order: these pictures are Channel Swap's left cells now (mkicons swap_cell: IC_RZ0 .. + 3 Off..R-B, IC_RZS / + 1
# GBR / BRG; 21, 22 unused), the Halation Radius row being out of the list. The checks are the same.
# r4 (2026-11-20, owner: "Yes, build them"): the Halation Radius row's pictures. The picture hook's chain (ar_ic: the
# body diagrams, the arrows, crop's labels cr_ic, then ic_get) called for the left cells IC_RZ0 .. + 3 and the strip
# cells IC_RZS .. + 3 must answer ic_ent 15..22, whose descriptors hold mkicons' pictures (82 x 62 left, 100 x 76
# strip, as the camera's Grain Size pictures) byte for byte. (The first r4 build put the strip at 0x7fc8, inside
# crop's labels: the strip showed XPan / 21:9 / 5:4.) The row's own behaviour: halation-radius-row-kept-with-grain.
HLRZPICS = 'halation-radius-pictures-as-drawn'


def run_hlrzpics(emu, build, out, card0):
    sym = elf_symbols(build / 'p.elf')
    ids = [(sym['IC_RZ0'] + k, 15 + k) for k in range(4)] + [(sym['IC_RZS'] + k, 19 + k) for k in range(4)]
    return pics_as_drawn(emu, build, out, card0, HLRZPICS, ids)


# Black and white on the Channel Swap row: its five left cells (mkicons bw_cell: B&W, Yellow, Orange, Red, Green) are
# pictures 5..9, ids IC_V1 and IC_N0 .. + 3 (the Noise Filter row's cells, that row out of the list since menu-order),
# 82 x 62 as swap_cell's; the same lookup chain must answer them byte for byte.
SWBWPICS = 'channel-swap-bw-cell-pictures-as-drawn'


def run_swbwpics(emu, build, out, card0):
    sym = elf_symbols(build / 'p.elf')
    ids = [(sym['IC_V1'], 5)] + [(sym['IC_N0'] + k, 6 + k) for k in range(4)]
    return pics_as_drawn(emu, build, out, card0, SWBWPICS, ids)


def pics_as_drawn(emu, build, out, card0, HLRZPICS, ids):
    """ids [(picture id, PICTURES index)]: ar_ic for each must give ic_ent's entry, its descriptor and mkicons' bytes."""
    d = out / HLRZPICS
    d.mkdir(parents=True, exist_ok=True)
    sym = elf_symbols(build / 'p.elf')
    pics = mkicons.streams()
    spec = []
    for pid, k in ids:
        ent = sym['ic_ent'] + 4 * k
        spec.append({'name': f'id-{pid:#x}', 'pc': 'B', 'stop': ['B+7'], 'max': 2000,
                     'mem': [['B', 'dd'], ['B+1', f"={sym['ar_ic']:#x}-B"], ['B+5', '0000']],     # call ar_ic,[],0
                     'regs': {'d0': hex(pid)},
                     'read': [[f'W({ent:#x})', 24], [f'W(W({ent:#x})+16)', len(pics[k][2])]]})
    res = run_ncall(emu, build, d, card0, 's1 wait wait ncall', spec)
    if isinstance(res, str):
        return HLRZPICS, [res]
    errors = []
    for (pid, k), cs in zip(ids, spec):
        r = res[cs['name']]
        w, h, st = pics[k]
        if r['steps'] >= 2000:
            errors.append(f'{cs["name"]}: the picture lookup did not return (out.json)')
            continue
        if int(r['regs']['a0'], 16) != sym['ic_ent'] + 4 * k:
            errors.append(f"{cs['name']}: the lookup gave {r['regs']['a0']}, not ic_ent entry {k}")
        desc = bytes.fromhex(r['mem'][0])
        fmt, dw, dh = struct.unpack_from('<3H', desc)
        size = struct.unpack_from('<I', desc, 12)[0]
        if (fmt, dw, dh, size) != (14, w, h, len(st)):
            errors.append(f"{cs['name']}: descriptor {fmt} {dw} x {dh}, {size} B, not 14 {w} x {h}, {len(st)} B")
        elif r['mem'][1] != st.hex():
            errors.append(f"{cs['name']}: the picture's bytes differ from mkicons' (out.json)")
    return HLRZPICS, errors

# #91 (fernandezk26; owner's camera, 2026-11-20): a sequential JPEG with Film Grain at ISO 1600 and below shut the
# camera off with Low ISO Processing = Drive Priority, and saved with Detail Priority. The camera's per-photo choice
# 0x6055aa5c (a0 = the request: +20 the capture, +186 its kind; capture+38216 the sequence type, 0 Single;
# capture+38249 Low ISO Processing, 0 Drive / 1 Detail) -> 1 Detail processing, 0 Drive Priority's. fix91-1 (fd_dec,
# behind the section gates fd_g1 / fd_g2) answers 1 for a photo with our grain (fd_g, set by xb_cap) where the camera
# chose 0, at both of its call sites (0x6054fffd, 0x60558041). Run natively from the hook sites on a fake request, so a
# build without the fix (the stock call there) answers 0 for Drive Priority + grain. The crash itself needs a still:
# camera-only (research/TESTING.md, "Past regressions").
FDDRIVE = 'grain-photo-with-drive-priority-takes-detail'
FDDRIVE_SITES = {1: (0x6054fffd, 0x60550004), 2: (0x60558041, 0x60558046)}
FDDRIVE_CASES = [   # name, site, sequence type (capture+38216), Low ISO Processing (+38249), our grain (fd_g), choice
    ('drive-grain', 1, 1, 0, 1, 1), ('drive-no-grain', 1, 1, 0, 0, 0), ('detail-grain', 1, 1, 1, 1, 1),
    ('single-no-grain', 1, 0, 0, 0, 1), ('drive-grain-site-2', 2, 1, 0, 1, 1), ('drive-no-grain-site-2', 2, 1, 0, 0, 0)]


def run_fddrive(emu, build, out, card0):
    """The hook sites of the camera's Detail / Drive Priority choice on FDDRIVE_CASES: the choice in d0, the caller's
    d2 / d3 / a2 / a3 and sp back, fd_n / fd_k counted once per changed / kept choice; last, section 6 not ready (the
    gate): the camera's own choice."""
    d = out / FDDRIVE
    d.mkdir(parents=True, exist_ok=True)
    sym = elf_symbols(build / 'p.elf')
    g = f"{sym['fd_g']:#x}" if 'fd_g' in sym else 'B+0x300'      # a build without the fix: a flag nobody reads
    cap = 'B+0x100-38216'                                      # capture+38216 / +38249 at B+0x100 / B+0x121
    keep = {'d2': '0x11111111', 'd3': '0x22222222', 'a2': '0x33333333', 'a3': '0x44444444'}
    def case(name, site, seq, low, grain, extra=()):
        pc, stop = FDDRIVE_SITES[site]
        mem = [['B+0x200', '00' * 192], ['B+0x214', f'={cap}'], ['B+0x2ba', '0010'],        # request: kind 0x1000
               [f'{cap}+6140', '00000000'], ['B+0x100', f'{seq:02x}'], ['B+0x121', f'{low:02x}'], [g, f'{grain:02x}'],
               *extra]
        read = [[f"{sym[k]:#x}", 4] for k in ('fd_n', 'fd_k') if k in sym]
        return {'name': name, 'pc': f'{pc:#x}', 'stop': [f'{stop:#x}'], 'max': 200000, 'mem': mem,
                'regs': {'a0': 'B+0x200', **keep}, 'read': read}
    spec = [case(n, site, seq, low, grain) for n, site, seq, low, grain, _ in FDDRIVE_CASES]
    spec.append(case('gate-closed', 1, 1, 0, 1, extra=([f'{0xa32de58c:#x}', '1f000000'],)))  # sections 1..5 only
    res = run_ncall(emu, build, d, card0, 's1 wait wait ncall', spec)
    if isinstance(res, str):
        return FDDRIVE, [res]
    sp = json.loads((d / 'out.json').read_text())['SP']
    want = {n: v for n, *_, v in FDDRIVE_CASES}
    want['gate-closed'] = 0
    errors, before = [], (0, 0)                              # a fresh boot: no photo, no choice yet
    for o in spec:
        r = res[o['name']]
        if r['steps'] >= 200000:
            errors.append(f"{o['name']}: the choice did not return (out.json)")
            continue
        got = int(r['regs']['d0'], 16) & 0xffff
        if got != want[o['name']]:
            errors.append(f"{o['name']}: choice {got} (1 Detail, 0 Drive Priority's), not {want[o['name']]}")
        for k, v in keep.items():
            if int(r['regs'][k], 16) != int(v, 16):
                errors.append(f"{o['name']}: {k} {r['regs'][k]}, not {v[2:]}")
        if r['regs']['sp'] != sp:
            errors.append(f"{o['name']}: sp {r['regs']['sp']}, not {sp}")
        if r['mem']:
            counts = tuple(int.from_bytes(bytes.fromhex(m), 'little') for m in r['mem'])
            if before is not None and o['name'] != 'gate-closed':
                n, k = counts[0] - before[0], counts[1] - before[1]
                grain = next(c[4] for c in FDDRIVE_CASES if c[0] == o['name'])
                stock = 1 if o['name'].startswith(('detail', 'single')) else 0
                wn, wk = (1, 0) if grain and not stock else (0, 1) if grain else (0, 0)
                if (n, k) != (wn, wk):
                    errors.append(f"{o['name']}: fd_n / fd_k went up by {n} / {k}, not {wn} / {wk}")
            before = counts
    if 'fd_g' not in sym:
        errors.append('no fd_g in this build (fix91-1 not in it)')
    return FDDRIVE, errors


# #114 (ourparhelion-collab; owner's camera, 2026-11-27): ART BKT on a film with Film Grain restarted the camera and saved
# nothing; Grain off or ART BKT off: fine. ART BKT develops its Art Filters while the picture mode stays the COLOR, and
# xb_gs (code block +56, the Soft Focus blend setup's wrapper) took Grain / Halation / Border / Shading from xb_slot
# (the camera's picture mode), not from the job: an Art Filter's Soft Focus passes got our CPU grain. fix114-1: xb_gs
# acts on COLOR jobs only (S+10276 -> job, job+5352 = 11). Called natively on a fake S with COLOR 1's Grain at 5,
# stopped at the stock setup SF_ENT: our path calls it with xb_gs's frame on the stack (sp - 44), the stock path jumps
# to it with sp as at the call. The restart itself needs a still: camera-only (research/TESTING.md, "Past regressions").
ARTBKT = 'art-filter-job-takes-no-film-grain'
ARTBKT_SF_ENT = 0x604be2aa
ARTBKT_CASES = [('color-job', 11, True), ('art-filter-job', 0x01010065, False), ('no-job', None, False)]


def run_artbkt(emu, build, out, card0):
    sym, xb = elf_symbols(build / 'p.elf'), elf_symbols(build / 'xb10000000.elf')
    target = f"W(P+{sym['XPTR']})+{xb['xb_gs'] - 0x10000000:#x}"
    grain = 'P+32+53'                                        # COLOR 1's Film Grain level
    def case(name, key):
        mem = [['B', 'fcff'], ['B+2', f'=({target})-B'], ['B+0x200+5352', f'={key or 0}'],   # calls xb_gs
               ['B+0x100+10276', '=B+0x200' if key is not None else '=0'], [grain, '05']]
        return {'name': name, 'pc': 'B', 'stop': [f'{ARTBKT_SF_ENT:#x}'], 'max': 20000, 'mem': mem,
                'regs': {'a0': 'B+0x100'}, 'restore': [[grain, '00']]}
    spec = [case(n, k) for n, k, _ in ARTBKT_CASES]
    d = out / ARTBKT
    d.mkdir(parents=True, exist_ok=True)
    res = run_ncall(emu, build, d, card0, 's1 wait wait ncall', spec)
    if isinstance(res, str):
        return ARTBKT, [res]
    sp = int(json.loads((d / 'out.json').read_text())['SP'], 16)
    errors = []
    for name, _, ours in ARTBKT_CASES:
        r = res[name]
        if r['steps'] >= 20000:
            errors.append(f'{name}: xb_gs did not reach the stock setup (out.json)')
            continue
        got = int(r['regs']['sp'], 16)
        want = sp - 44 if ours else sp
        if got != want:
            errors.append(f"{name}: {'our passes' if got == sp - 44 else 'the stock setup'} (sp {got:x}), "
                          f"not {'our passes' if ours else 'the stock setup'} (sp {want:x})")
    return ARTBKT, errors


# #31 fl7: fnl_el (the Fn lever's settings at the GUI's first state change, the end of start-up) called directly as
# gx_map calls it. om-emu sets the photo / movie switch only after its start-up has passed that state change (as for
# crop.s cr_el, #83), so a boot cannot show a start-up in video. It goes on to fnl_go (stopped there, not run) only in
# a photo mode with the switch on photo and all ten sections in; once live it goes to the missed-move check (fnl_mv)
# instead. name, the code at +24 (None: P as the session has it), UI_PSW, SECBITS' low half, fnl_live -> reaches
# (None: neither, else 'fnl_go' / 'fnl_mv'; stopped there, not run)
ARRD = 'arrow-with-a-removed-function-reads-off'
ARRD_WIRE = [(50, 'ar_rd'), (51, 'ar_rd'), (52, 'ar_rd'), (53, 'ar_rd'), (47, 'fl_get'), (49, 'fl_get')]
ARRD_MAP = [(682, 3200), (3428, 3200), (44, 3200), (9, 9), (475, 475), (3200, 3200)]


def run_arrd(emu, build, out, card0):
    """#213: sl_get, and so a press, sends the arrows' ids (50..53) to ar_rd and no other (Fn 47 and 49 go on to fl_get). ar_rd turns a
    stored Keystone Comp. (682), Flicker Scan (3428) or REC (44), which do not work on an arrow, into Off (3200) and
    leaves the other values."""
    d = out / ARRD
    d.mkdir(parents=True, exist_ok=True)
    sym = elf_symbols(build / 'p.elf')
    missing = [n for n in ('sl_get', 'ar_getv', 'ar_rd', 'ar_rdv', 'ar_rdx', 'fl_get') if n not in sym]
    if missing:
        return ARRD, [f'not in this build: {", ".join(missing)}']
    ends = {sym['ar_rd']: 'ar_rd', sym['fl_get']: 'fl_get'}
    # the key dispatcher's getter (ar_getv): a press reads an arrow's function through ar_rd too
    spec = [{'name': f'wire-{sid}', 'pc': f"{sym['sl_get']:#x}", 'stop': [f'{a:#x}' for a in ends], 'max': 20000,
             'regs': {'d0': sid, 'a1': 'B+0x100'}} for sid, _ in ARRD_WIRE]
    spec += [{'name': f'press-{sid}', 'pc': f"{sym['ar_getv']:#x}", 'stop': [f'{a:#x}' for a in ends], 'max': 20000,
              'regs': {'d0': sid}} for sid, _ in ARRD_WIRE]
    spec += [{'name': f'map-{v}', 'pc': f"{sym['ar_rdv']:#x}", 'stop': [f"{sym['ar_rdx']:#x}"], 'max': 20000,
              'regs': {'d0': v, 'a1': 'B+0x100'}, 'read': [['B+0x100', 4]]} for v, _ in ARRD_MAP]
    res = run_ncall(emu, build, d, card0, 's1 wait wait ncall', spec)
    if isinstance(res, str):
        return ARRD, [res]
    errors = []
    for kind in ('wire', 'press'):
        for sid, want in ARRD_WIRE:
            got = ends.get(int(res[f'{kind}-{sid}']['regs']['pc'], 16))
            if got != want:
                errors.append(f'{kind}, id {sid}: goes to {got or "neither"}, want {want}')
    for v, want in ARRD_MAP:
        r = res[f'map-{v}']
        got = struct.unpack('<I', bytes.fromhex(r['mem'][0]))[0] if r['steps'] < 20000 else None
        if got != want:
            errors.append(f'stored {v}: reads {got}, want {want}')
    return ARRD, errors


FNLEL = 'fn-lever-start-up-photo-only'
FNLEL_CASES = [
    ('photo switch, P', None, 2, 0x3ff, 0, 'fnl_go'),
    ('photo switch, P, live', None, 2, 0x3ff, 1, 'fnl_mv'),
    ('movie switch', None, 1, 0x3ff, 0, None),
    ('movie switch, live', None, 1, 0x3ff, 1, None),
    ('S&Q switch', None, 0, 0x3ff, 0, None),
    ('photo switch, a video code', MC_VIDEO, 2, 0x3ff, 0, None),
    ('section 10 not copied', None, 2, 0x1ff, 0, None),
]


def run_fnlel(emu, build, out, card0):
    """fnl_el called as gx_map calls it, for each FNLEL_CASES row: whether it goes on to fnl_go."""
    d = out / FNLEL
    d.mkdir(parents=True, exist_ok=True)
    sym = elf_symbols(build / 'p.elf')
    missing = [n for n in ('fnl_el', 'fnl_go', 'fnl_mv', 'fnl_live', 'rc_in') if n not in sym]
    if missing:
        return FNLEL, [f'not in this build: {", ".join(missing)}']
    half = lambda v: v.to_bytes(2, 'little').hex()
    ends = {sym['fnl_go']: 'fnl_go', sym['fnl_mv']: 'fnl_mv'}
    spec = []
    for name, code, psw, secbits, live, _ in FNLEL_CASES:
        mem = [['B', 'dd'], ['B+1', f"={sym['fnl_el']:#x}-B"], ['B+5', 'f014'],     # call fnl_el,[d2,d3,a2,a3],20
               [f'{UI_PSW:#x}', f'{psw:02x}'], [f'{SECBITS:#x}', half(secbits)], [f"{sym['fnl_live']:#x}", f'{live:02x}']]
        if code is not None:
            mem.append([f"W({sym['rc_in']:#x})+24", f'{code:02x}'])
        spec.append({'name': name, 'pc': 'B', 'stop': ['B+7', *(f'{a:#x}' for a in ends)], 'max': 20000, 'mem': mem,
                     'restore': [[f'{SECBITS:#x}', half(0x3ff)], [f'{UI_PSW:#x}', '02'],
                                 [f"W({sym['rc_in']:#x})+24", '01'], [f"{sym['fnl_live']:#x}", '01']]})
    res = run_ncall(emu, build, d, card0, 's1 wait wait ncall', spec)
    if isinstance(res, str):
        return FNLEL, [res]
    errors = []
    for name, code, psw, secbits, live, want in FNLEL_CASES:
        r = res[name]
        got = ends.get(int(r['regs']['pc'], 16))
        if r['steps'] >= 20000:
            errors.append(f'{name}: fnl_el did not return (out.json)')
        elif got != want:
            errors.append(f'{name}: {got or "stops"}, want {want or "stops"}')
    return FNLEL, errors


# Black and white (feature/color-processing): sw_bw, called directly on a matrix of ours (3 x 3 s16, 256 = 1.0) as mx_go
# leaves it after the mix: every row becomes w x ours (w = sw_bww's weights for 6 B&W / 7 B&W Red, (x + 128) >> 8),
# so the camera's output has R = G = B; each row still sums to about 256, and d2 / d3 / a2 / a3 come back. d0 = the
# filter 0..4 (none, Yellow, Orange, Red, Green). The look of a photo is camera-only (om-emu has no photo pipeline).
LVCODE = 'level-line-for-any-level-display-code'


def run_lvcode(emu, build, out, card0):
    """#167 lv15 (owner, lv14: in the viewfinder "if you switch to vertical or look down, the regular level gauges
    come back"; the camera's log had byte 0 = 12, a code om-emu never sends): hz_upd called on a level display
    variable (60) whose byte 0 is CODE, the camera level (om-emu's getter: landscape, valid), Level Gauge on Caduceus
    (lv17): the line takes every
    level display code (byte 0 becomes 2, the line's, and hz_on 1); no level display (0) and a code past them (255;
    om-emu sends one of 15 or more at power-on with no level shown) stay the camera's."""
    sym = elf_symbols(build / 'p.elf')
    if 'hz_upd' not in sym or 'hz_on' not in sym:
        return LVCODE, ['no level line (hz_upd) in this build']
    stub = [['B', 'dd'], ['B+1', f"={sym['hz_upd']:#x}-B"], ['B+5', 'f028']]      # call hz_upd,[d2,d3,a2,a3],40
    cases = [(c, f'code-{c}') for c in (2, 12, 13, 0, 255)]
    spec = [{'name': n, 'pc': 'B', 'stop': ['B+7'], 'max': 50000000,
             'mem': stub + [['B+0x100', bytes([c] + [0] * 15).hex()]], 'regs': {'a0': 'B+0x100'},
             'read': [['B+0x100', 1], [f"{sym['hz_on']:#x}", 4]]} for c, n in cases]
    d = out / LVCODE
    d.mkdir(parents=True, exist_ok=True)
    res = run_ncall(emu, build, d, card0, f'{LEVEL_ON} ncall', spec)      # lv17: the line on first (Caduceus)
    if isinstance(res, str):
        return LVCODE, [res]
    errors = []
    for c, n in cases:
        r = res[n]
        if r['steps'] >= 50000000:
            errors.append(f'{n}: hz_upd did not return (out.json)')
            continue
        b0, on = int(r['mem'][0], 16), struct.unpack('<I', bytes.fromhex(r['mem'][1]))[0]
        want = (c, 0) if c in (0, 255) else (2, 1)
        if (b0, on) != want:
            errors.append(f'{n}: byte 0 {b0}, line shown {on}; not {want[0]}, {want[1]}')
    return LVCODE, errors


SWBW = 'channel-swap-bw-makes-every-row-the-same'
SWBW_W = [(54, 183, 19), (77, 179, 0), (128, 128, 0), (192, 64, 0), (26, 218, 12)]   # filters 0 none .. 4 Green
SWBW_MIX = [[256 - 8 * 3 - 8 * 5, 8 * 3, 8 * 5], [8 * -2, 256 + 8 * 2 - 8 * 4, 8 * 4], [8 * 1, 8 * -6, 256 + 8 * 5]]
SWBW_FLAT = [[256, 0, 0], [0, 256, 0], [0, 0, 256]]
SWBW_CASES = [*((f'filter-{f}-flat', f, SWBW_FLAT) for f in range(5)), ('none-after-a-mix', 0, SWBW_MIX),
              ('red-after-a-mix', 3, SWBW_MIX)]


def run_swbw(emu, build, out, card0):
    sym = elf_symbols(build / 'p.elf')
    if 'sw_bw' not in sym:
        return SWBW, ['no black and white (sw_bw) in this build']
    keep = {'d2': '0x11111111', 'd3': '0x22222222', 'a2': '0x33333333', 'a3': '0x44444444'}
    stub = [['B', 'dd'], ['B+1', f"={sym['sw_bw']:#x}-B"], ['B+5', 'f020']]      # call sw_bw,[d2,d3,a2,a3],32
    m16 = lambda m: b''.join(struct.pack('<h', x) for r in m for x in r).hex()
    spec = [{'name': n, 'pc': 'B', 'stop': ['B+7'], 'max': 5000, 'mem': stub + [['B+0x100', m16(m)]],
             'regs': {'d0': str(sw), 'a0': 'B+0x100', **keep}, 'read': [['B+0x100', 18]]} for n, sw, m in SWBW_CASES]
    d = out / SWBW
    d.mkdir(parents=True, exist_ok=True)
    res = run_ncall(emu, build, d, card0, 's1 wait wait ncall', spec)
    if isinstance(res, str):
        return SWBW, [res]
    errors = []
    for n, sw, m in SWBW_CASES:
        r = res[n]
        if r['steps'] >= 5000:
            errors.append(f'{n}: sw_bw did not return (out.json)')
            continue
        w = SWBW_W[sw]
        row = [(sum(w[i] * m[i][j] for i in range(3)) + 128) >> 8 for j in range(3)]
        got = list(struct.unpack('<9h', bytes.fromhex(r['mem'][0])))
        if got != row * 3:
            errors.append(f'{n}: the matrix became {got}, not {row} in every row')
        if abs(sum(row) - 256) > 2:
            errors.append(f'{n}: a row sums to {sum(row)}, not about 256 (greys would change brightness)')
        if any(r['regs'][k] != v[2:] for k, v in keep.items()):
            errors.append(f"{n}: d2 / d3 / a2 / a3 not kept ({r['regs']})")
    return SWBW, errors


# Black and white: Halation glows grey. COLOR 1 set to B&W Red on the row, then rz_effx (the code block's RZ_EFF) on
# COLOR 1's slot gives radius 0 | 4 (bit 10 of hl_sel's strength word) and 0 after the row is back to Off; hl_sel with
# that bit points hl_cp at hl_c0 (all zero: no Cb / Cr added), without it at hl_cb (strength 0: hl_run returns at once).
HLBW = 'channel-swap-bw-halation-grey'


def run_hlbw(emu, build, out, card0):
    sym = elf_symbols(build / 'p.elf')
    if 'hl_c0' not in sym:
        return HLBW, ['no grey halation (hl_c0) in this build']
    call = lambda fn, mask, imm: [['B', 'dd'], ['B+1', f'={fn:#x}-B'], ['B+5', f'{mask:02x}{imm:02x}']]
    rz = lambda n: {'name': n, 'pc': 'B', 'stop': ['B+7'], 'max': 20000, 'mem': call(sym['rz_effx'], 0xe0, 16),
                    'regs': {'a0': 'P+32'}}
    sel = lambda n, d0: {'name': n, 'pc': 'B', 'stop': ['B+7'], 'max': 2000, 'mem': call(sym['hl_sel'], 0xf0, 124),
                         'regs': {'d0': str(d0), 'a0': 'B+0x100'}, 'read': [[f"{sym['hl_cp']:#x}", 4]]}
    d = out / HLBW
    d.mkdir(parents=True, exist_ok=True)
    (d / 'bw').mkdir(exist_ok=True)
    res = run_ncall(emu, build, d / 'bw', card0, f's1 wait wait {OPEN_SWAP}' + ' right wait' * 9 + ' menu wait wait s1 wait wait ncall',
                    [rz('rz-bw-red'), sel('sel-grey', 0x400), sel('sel-colour', 0)])
    if isinstance(res, str):
        return HLBW, [res]
    errors = []
    got = lambda r: int(r['regs']['d0'], 16)
    if got(res['rz-bw-red']) != 4:
        errors.append(f"rz_effx on COLOR 1 at B&W Red: {got(res['rz-bw-red'])}, not 4 (radius 0 | black and white)")
    for n, want in (('sel-grey', 'hl_c0'), ('sel-colour', 'hl_cb')):
        cp = int.from_bytes(bytes.fromhex(res[n]['mem'][0]), 'little')
        if cp != sym[want]:
            errors.append(f'{n}: hl_cp {cp:#x}, not {want} {sym[want]:#x}')
    (d / 'off').mkdir(exist_ok=True)
    res = run_ncall(emu, build, d / 'off', card0, 's1 wait wait ncall', [rz('rz-off')])
    if isinstance(res, str):
        return HLBW, errors + [res]
    if got(res['rz-off']) != 0:
        errors.append(f"rz_effx on COLOR 1 with the row Off: {got(res['rz-off'])}, not 0")
    return HLBW, errors


# Tests that call our code directly through run_ncall: name -> runner(emu, build, out, card0).
# The look in the photo (research/NOTES.md "The look in the photo"): the JPEG XMP writer's packet (2301 B at XMP_PACKET) gets the
# settings as `cad:` fields after the Rating, from the code block's formatter. om-emu runs neither the packet builder nor the
# writer's copy (a ROM helper is missing), so both tests put a stock-shaped packet in the buffer and run our code natively.
XMPFMT = 'look-in-photo-formatter-matches-the-contract'
XMPHOOK = 'look-in-photo-hook-writes-the-look'
XMP_PACKET, XMP_LEN = 0x62a982e6, 2301
XMP_RET, XMP_RET_BACK = 0x60455d39, 0x60455d3e     # the writer's hook site (after its packet copy) and the instruction after it
XMP_ENTRY = 0x60455cfa                             # the writer's entry (a0 = the photo-info block, a1 = the output)
XMP_END = b'<?xpacket end="w"?>'
XMP_TAIL = b'/>\n </rdf:RDF>\n</x:xmpmeta>\n'
SEC_READY_ADDR = 0xa32de58c


def xmp_stock(fields=b'', rating=b'0'):
    """A packet as the camera builds it: Rating, (our fields,) the tail, blanks, the end marker; 2301 bytes."""
    head = (b'<?xpacket begin="\xef\xbb\xbf" id="W5M0MpCehiHzreSzNTczkc9d"?>\n<x:xmpmeta xmlns:x="adobe:ns:meta/">\n'
            b' <rdf:RDF xmlns:rdf="http://www.w3.org/1999/02/22-rdf-syntax-ns#">\n  <rdf:Description rdf:about=""\n'
            b'   xmlns:xmp="http://ns.adobe.com/xap/1.0/" xmp:Rating="' + rating + b'"')
    body = head + fields + XMP_TAIL
    return body + b' ' * (XMP_LEN - len(body) - len(XMP_END)) + XMP_END


def xmp_fields(pkt):
    """(text between the Rating's closing quote and '/>', {name: value} of the cad: attributes)."""
    i = pkt.index(b'xmp:Rating="') + 14
    j = pkt.index(b'/>', i)
    text = pkt[i:j].decode('latin1')
    return text, dict(re.findall(r' cad:(\w+)="([^"]*)"', text))


def xmp_intact(pkt):
    """What every result must hold: 2301 bytes, no NUL, the end marker last, the tail and the Rating's digit still there."""
    return len(pkt) == XMP_LEN and b'\0' not in pkt and pkt.endswith(XMP_END) and XMP_TAIL in pkt and b'xmp:Rating="' in pkt


def run_xmpfmt(emu, build, out, card0):
    """The code block's field writer (xb_xfmt) on the contract's golden records (docs/xmp-golden.json): the text after the Rating is
    byte for byte the golden text, the rest of the packet is as it was; no record, an unbuilt packet or an unknown text after the
    Rating leave the packet alone and return 0."""
    d = out / XMPFMT
    d.mkdir(parents=True, exist_ok=True)
    sym, xb = elf_symbols(build / 'p.elf'), elf_symbols(build / 'xb10000000.elf')
    fn = f"W(P+{sym['XPTR']})+{xb['xb_xfmt'] - 0x10000000:#x}"
    PKT, REC, NAME = 'B+0x1000', 'B+0x3000', 'B+0x3100'
    golden = json.loads((REPO / 'docs/xmp-golden.json').read_text())['cases']
    def case(name, pkt, rec, film, nm):
        mem = [['B', 'dd'], ['B+1', f'=({fn})-B'], ['B+5', 'f02c'], ['B+7', 'cbcb'], [PKT, pkt.hex()]]
        if rec is not None:
            mem.append([REC, rec.hex()])
        if nm is not None:
            mem.append([NAME, nm.hex()])
        return {'name': name, 'pc': 'B', 'stop': ['B+7'], 'max': 200000, 'mem': mem,
                'regs': {'a0': PKT, 'a1': REC if rec is not None else '0', 'd0': str(film), 'd1': NAME if nm is not None else '0'},
                'read': [[PKT, XMP_LEN]]}
    stock = xmp_stock()
    cases, want = [], {}
    for i, c in enumerate(golden):
        n = f"golden{i}-{c['name'] or 'own-settings'}"
        cases.append(case(n, stock, bytes.fromhex(c['record']), c['film'], c['name'].encode('latin1')[:15] + b'\0' if c['name'] else None))
        want[n] = (1, c['text'])
    cases.append(case('no-record', stock, None, 0, None)); want['no-record'] = (0, None)
    cases.append(case('unbuilt-packet', bytes(XMP_LEN), bytes.fromhex(golden[0]['record']), 1, None)); want['unbuilt-packet'] = (0, None)
    odd = bytearray(stock); odd[stock.index(b'xmp:Rating="') + 14] = 0x58
    cases.append(case('unknown-text-after-the-rating', bytes(odd), bytes.fromhex(golden[0]['record']), 1, None)); want['unknown-text-after-the-rating'] = (0, None)
    res = run_ncall(emu, build, d, card0, 's1 wait wait ncall', cases)
    if isinstance(res, str):
        return XMPFMT, [res]
    errors = []
    for o in cases:
        r, (d0, text) = res[o['name']], want[o['name']]
        if r['steps'] >= 200000:
            errors.append(f"{o['name']}: xb_xfmt did not return (out.json)")
            continue
        got = bytes.fromhex(r['mem'][0])
        if int(r['regs']['d0'], 16) != d0:
            errors.append(f"{o['name']}: returned {int(r['regs']['d0'], 16)}, not {d0}")
        if text is None:
            if got != bytes.fromhex(o['mem'][4][1]):
                errors.append(f"{o['name']}: the packet changed")
            continue
        if not xmp_intact(got):
            errors.append(f"{o['name']}: the packet is not whole (length, end marker, tail or Rating lost)")
            continue
        have = xmp_fields(got)[0]
        if have != text:
            k = next((i for i, (x, y) in enumerate(zip(have, text)) if x != y), min(len(have), len(text)))
            errors.append(f"{o['name']}: text after the Rating differs from the golden text at {k}: {have[max(0, k - 25):k + 25]!r}, not {text[max(0, k - 25):k + 25]!r}")
        i = got.index(b'xmp:Rating="') + 14
        if got[:i] != stock[:i]:
            errors.append(f"{o['name']}: bytes before the fields changed")
    return XMPFMT, errors


def run_xmphook(emu, build, out, card0):
    """The hook in the JPEG XMP writer after its packet copy (0x60455d39), run as the camera's own code: the copy at d2 (a stock-shaped
    packet) gets the look, the camera's own packet (XMP_PACKET) is left alone. A film on COLOR 1 gives Film, its name and the record's
    fields; own settings give Film 0 and no name; an awkward name is made safe; the film WB comes from the half-press record (ex_rec)
    when it holds this COLOR. a0 = d2 + 2301 as the writer returns it, d2, d3, a2, a3 and sp come back; with section 6 not ready (the
    gate) nothing changes. v2 (Version 2, Body OM-3): COLOR 1's curves slot now (live[0]) gives the curves' 5 points (its spare
    value 1 not read), the colour mix, the Channel Swap (a black and white one with its filter) and the grain byte's strength and
    size (or the level's, with none given; 0 and Medium when the record's Grain level is 0, as in the cases before them)."""
    d = out / XMPHOOK
    d.mkdir(parents=True, exist_ok=True)
    sym = elf_symbols(build / 'p.elf')
    DST = 'B+0x2000'
    keep = {'d2': DST, 'd3': '0x44444444', 'a2': '0x55555555', 'a3': '0x66666666'}
    name_at = lambda r: f'W(P+{sym["LPTR"] if "LPTR" in sym else 708})+1312+{16 * r}'
    word = lambda v: (v & 0xffffffff).to_bytes(4, 'little').hex()
    stock = xmp_stock()
    live0 = sym['cv_ram'] + 16                 # rgbcurves.inc: live[k] at cv_ram + CV_LV (16) + 26 k; 18 curve values, 6 mix, flags, G
    # v2 slots: curves R, G, B (6 values each; value 1 spare), mix, flags (bit 7 set, bits 3..5 the swap 0..5 or 6 B&W), grain byte G
    SLOT_A = bytes(v & 255 for v in [1, 4, 2, 3, -1, -7, 0, 0, 0, 0, 0, 5, -3, 0, 1, 1, 1, 1, 1, -2, 3, -4, 5, -6]) + bytes([0x80 | 4 << 3, 0x80 | 2 << 3 | 4])
    SLOT_B = bytes([0, 3] + [0] * 22) + bytes([0x80 | 6 << 3, 0])
    def case(name, lidx, nm, rk=-1, wb=None, gate=True, slot=bytes(26), lvl=None):
        mem = [] if lvl is None else [['P+85', f'{lvl:02x}']]     # COLOR 1's grain level: its slot entry (P + 32) + 24 + 29 (pf_bt: record +51)
        mem += [[f'{XMP_PACKET:#x}', stock.hex()], [DST, stock.hex()], [f'P+{sym["LIDX"]}', f'{lidx:02x}'], [f"{sym['ex_rk']:#x}", word(rk)],
               [f'{live0:#x}', slot.hex()]]
        if nm is not None:
            mem.append([name_at(2), nm.hex() + '00' * (16 - len(nm))])
        if wb is not None:
            mem.append([f"{sym['ex_rec'] + 59:#x}", bytes(wb).hex()])
        if not gate:
            mem.append([f'{SEC_READY_ADDR:#x}', '1f000000'])
        return {'name': name, 'pc': f'{XMP_RET:#x}', 'stop': [f'{XMP_RET_BACK:#x}'], 'max': 400000, 'mem': mem,
                'regs': {'a0': '0x11111111', **keep}, 'read': [[DST, XMP_LEN], [f'{XMP_PACKET:#x}', XMP_LEN]]}
    cases = [case('film', 3, b'Portra 400'), case('own-settings', 0, None), case('awkward-name', 3, b"A&B<\"x'\xe9"),
             case('film-wb-from-the-half-press-record', 0, None, rk=0, wb=[0xfc, 0xfe, 0x01, 0x01]),
             case('film-wb-from-the-slot-when-no-record', 0, None, rk=-1, wb=[0xfc, 0xfe, 0x01, 0x01]),
             case('curves-mix-swap-grain', 3, b'Portra 400', slot=SLOT_A, lvl=2), case('black-and-white-red', 0, None, slot=SLOT_B, lvl=3),
             case('gate-closed', 3, b'Portra 400', gate=False)]      # last: the gate stays closed in this boot
    res = run_ncall(emu, build, d, card0, 's1 wait wait ncall', cases)
    if isinstance(res, str):
        return XMPHOOK, [res]
    out_j = json.loads((d / 'out.json').read_text())
    sp, b = out_j['SP'], int(out_j['B'], 16)
    errors = []
    for o in cases:
        n, r = o['name'], res[o['name']]
        if r['steps'] >= o['max']:
            errors.append(f'{n}: the hook did not come back (out.json)')
            continue
        pkt, master = bytes.fromhex(r['mem'][0]), bytes.fromhex(r['mem'][1])
        if r['regs']['sp'] != sp:
            errors.append(f"{n}: sp {r['regs']['sp']}, not {sp}")
        if int(r['regs']['a0'], 16) != b + 0x2000 + XMP_LEN:
            errors.append(f"{n}: a0 {r['regs']['a0']}, not d2 + 2301")
        for k, v in keep.items():
            want_v = b + 0x2000 if k == 'd2' else int(v, 16)
            if int(r['regs'][k], 16) != want_v:
                errors.append(f"{n}: {k} {r['regs'][k]}, not {want_v:#x}")
        if master != stock:
            errors.append(f"{n}: the camera's own packet changed (only the JPEG's copy may)")
        if n == 'gate-closed':
            if pkt != stock:
                errors.append(f'{n}: the copy changed with section 6 not ready')
            continue
        if not xmp_intact(pkt):
            errors.append(f'{n}: the packet is not whole')
            continue
        text, f = xmp_fields(pkt)
        flat = {'RgbR': '0,0,0,0,0', 'RgbG': '0,0,0,0,0', 'RgbB': '0,0,0,0,0', 'Mix': '0,0,0,0,0,0', 'ChannelSwap': '0'}
        want = {'film': {'Version': '2', 'Body': 'OM-3', 'Film': '3', 'Look': 'Portra 400', **flat, 'Grain': '0', 'GrainStrength': '0', 'GrainSize': '2'},
                'own-settings': {'Film': '0', 'Version': '2', 'Body': 'OM-3', **flat},
                'awkward-name': {'Film': '3', 'Look': 'A_B__x__'},
                'film-wb-from-the-half-press-record': {'Film': '0', 'FilmWbMode': '12', 'FilmWbKelvin': '5400'},
                'film-wb-from-the-slot-when-no-record': {'Film': '0', 'FilmWbMode': '0'},
                'curves-mix-swap-grain': {'Film': '3', 'RgbR': '1,2,3,-1,-7', 'RgbG': '0,0,0,0,5', 'RgbB': '-3,1,1,1,1', 'Mix': '1,-2,3,-4,5,-6',
                                          'ChannelSwap': '4', 'Grain': '2', 'GrainStrength': '4', 'GrainSize': '3'},
                'black-and-white-red': {'Film': '0', 'RgbR': '0,0,0,0,0', 'ChannelSwap': '9', 'Grain': '3', 'GrainStrength': '5', 'GrainSize': '2'}}[n]
        for k, v in want.items():
            if f.get(k) != v:
                errors.append(f'{n}: cad:{k} is {f.get(k)!r}, not {v!r}')
        if 'xmlns:cad="https://caduceus.om-recipes.com/ns/1/"' not in text:
            errors.append(f'{n}: the namespace is missing')
        if n not in ('film', 'awkward-name', 'curves-mix-swap-grain') and 'Look' in f:
            errors.append(f'{n}: a name with no film')
        if n == 'film-wb-from-the-slot-when-no-record' and 'FilmWbKelvin' in f:
            errors.append(f'{n}: a Kelvin without Custom WB')
    return XMPHOOK, errors


HVVIEW = 'bar-gradients-follow-the-viewfinder'
DISP_DEVS = 0xa32da62c             # the displays the GUI draws for: 1 rear screen, 2 viewfinder


def run_hvview(emu, build, out, card0):
    """hsl-swatches: the gradients' positions (hvbars.s hv_view, run as the camera's own code) follow the display drawn. The
    viewfinder's picture sits 50 px left of the rear screen's, so its rectangles and gradient ends do too; not at Styles
    1 / 2 (hv_style 1), where the rear screen's fit (camera, 2026-12-15)."""
    d = out / HVVIEW
    d.mkdir(parents=True, exist_ok=True)
    sym = elf_symbols(build / 'p.elf')
    xy, grad, view = sym.get('hv_xy'), sym.get('hv_grad'), sym.get('hv_view')
    if view is None:
        return HVVIEW, ['no hv_view: the gradients have one position for both displays']
    style = sym.get('hv_style')
    if style is None:
        return HVVIEW, ['no hv_style: viewfinder Styles 1 / 2 get the Style 3 positions']
    def case(name, disp, sty):
        mem = [[f'{style:#x}', f'{sty:02x}000000'], ['B', 'dd'], ['B+1', f'=({view:#x})-B'], ['B+5', '0000'], ['B+7', 'cbcb'], [f'{DISP_DEVS:#x}', f'{disp:02x}000000']]
        return {'name': name, 'pc': 'B', 'stop': ['B+7'], 'max': 1000, 'mem': mem, 'regs': {'d3': '0', 'a2': '0'},
                'read': [[f'{xy:#x}', 96], [f'{grad:#x}', 96]]}
    res = run_ncall(emu, build, d, card0, 's1 wait wait ncall', [case('rear', 1, 0), case('viewfinder', 2, 2), case('style 1 / 2', 2, 1)])
    if isinstance(res, str):
        return HVVIEW, [res]
    errors = []
    for name, past in (('rear', 0), ('viewfinder', 48), ('style 1 / 2', 0)):
        got = int(res[name]['regs']['d3'], 16), int(res[name]['regs']['a2'], 16)
        if got != (xy + past, grad + past):
            errors.append(f"{name}: tables {got[0]:#x} / {got[1]:#x}, not {xy + past:#x} / {grad + past:#x}")
    q = struct.unpack('<48h', bytes.fromhex(res['rear']['mem'][0]))
    g = struct.unpack('<24f', bytes.fromhex(res['rear']['mem'][1]))
    if [x - 200 if i % 2 == 0 else x for i, x in enumerate(q[:24])] != list(q[24:]):     # quarter pixels
        errors.append(f'the viewfinder rectangles are not the rear ones 50 px left: {q}')
    if [x - 50 if i % 2 == 0 else x for i, x in enumerate(g[:12])] != list(g[12:]):
        errors.append(f'the viewfinder gradient ends are not the rear ones 50 px left: {g}')
    return HVVIEW, errors


# Subject frames in the crop modes (cr_sf, .hook_crf): the camera's own frame hand-over (0x6104274d, a CPU 3 task: om-emu
# has no live view, so it is called here) with one detected subject in the detection's memory. The detection labels its
# frames 4:3 at a ratio it does not know (5 / 6 / 7); before, the hand-over then gave no frame, as the label was not Image
# Aspect's value. Now 5:4 gives 4:3's frame and XPan / 21:9 give 16:9's, at the same place; a label of another ratio than
# the camera's own one set still gives none. Each case: Image Aspect, the detection's w : h pair, whose frame (None: none).
SUBJ = 'crop-subject-frames-drawn'
SUBJ_43, SUBJ_169, SUBJ_32 = (4, 3), (16, 9), (3, 2)
SUBJ_CASES = [('4:3', 1, SUBJ_43, '4:3'), ('3:2', 2, SUBJ_32, '3:2'), ('16:9', 3, SUBJ_169, '16:9'),
              ('5:4', 5, SUBJ_43, '4:3'), ('XPan', 6, SUBJ_43, '16:9'), ('21:9', 7, SUBJ_43, '16:9'),
              ('XPan just set, frames of 16:9', 6, SUBJ_169, '16:9'),
              ('16:9, frames of 4:3', 3, SUBJ_43, None), ('4:3, frames of 16:9', 1, SUBJ_169, None),
              ('XPan, frames of 3:2', 6, SUBJ_32, None)]
SUBJ_SCREENS = {'rear': '01', 'viewfinder': '02'}    # the hand-over's screen byte (+0x31ec)
SUBJ_FN, SUBJ_RET = 0x6104274d, 0x610427e1
SUBJ_FACE = (200, 220, 64, 48)                       # centre x, y, w, h in the detection's 640 x 480 picture
# crop built-in 3 (cr_sfr, .hook_csf): the frames are cut to the crop's strip, not the base ratio's area (camera cb2: at
# XPan / 21:9 they ran over the bands). A face near the top left corner, past the strips' edges: its frame at 16:9 /
# 4:3, and at the crops the same frame cut at the strip's edge. The strips: the base row's clip (stock, {x0, y0, x1, y1}
# at +16 of the screen's rows, 0x612db1e4 rear, 0x612db274 viewfinder) narrowed, centred, to the crop's share of it.
SUBJ_EDGE = (42, 110, 64, 48)
SUBJ_EDGE_CASES = [('4:3', 1), ('16:9', 3), ('5:4', 5), ('XPan', 6), ('21:9', 7)]
SUBJ_CLIP = {'rear': {'16:9': (47, 553), '4:3': (50, 850)}, 'viewfinder': {'16:9': (30, 317), '4:3': (26, 486)}}
SUBJ_SHARE = {'5:4': ('4:3', Fraction(15, 16)), 'XPan': ('16:9', Fraction(24, 65) / Fraction(9, 16)),
              '21:9': ('16:9', Fraction(3, 7) / Fraction(9, 16))}


def subj_strip(scr, crop):
    """The crop's strip (low, high edge) on a screen: x for 5:4, y for XPan / 21:9."""
    base, share = SUBJ_SHARE[crop]
    lo, hi = SUBJ_CLIP[scr][base]
    new = int((hi - lo) * share)
    lo += (hi - lo - new) // 2
    return lo, lo + new


def run_subj(emu, build, out, card0):
    """The subject frame's count and place per SUBJ_CASES, on the rear screen and in the viewfinder."""
    d = out / SUBJ
    d.mkdir(parents=True, exist_ok=True)
    spec = []
    for scr, byte in SUBJ_SCREENS.items():
        cases = [(name, ratio, wh, SUBJ_FACE) for name, ratio, wh, _ in SUBJ_CASES]
        cases += [(f'edge {name}', ratio, SUBJ_43 if ratio != 3 else SUBJ_169, SUBJ_EDGE) for name, ratio in SUBJ_EDGE_CASES]
        for name, ratio, (w, h), face in cases:
            spec.append({'name': f'{scr} {name}', 'pc': str(SUBJ_FN), 'stop': [str(SUBJ_RET)], 'max': 20000,
                         'mem': [['0xa33ac4d8', '01'], ['0xa33a4a01', f'{w:02x}{h:02x}'], ['0xa33a80a3', '01'],
                                 ['0xa33a80bc', '0000'], ['0xa33ac4f4', '00'], ['0xa33ac4ce', '01'],
                                 ['0xa33ac395', '01'], ['0xa33ac3ae', '00'], ['0xa33ac3c8', '00'],
                                 ['0xa33ac396', '00' * 16 + struct.pack('<4H', *face).hex()],
                                 ['B+0x1000', '00' * 0x80], ['B+0x41ec', byte + f'{ratio:02x}' + '0000']],
                         'regs': {'a0': 'B+0x100', 'a1': 'B+0x1000'}, 'read': [['B+0x106c', 2], ['B+0x1000', 8]]})
    res = run_ncall(emu, build, d, card0, 's1 wait wait ncall', spec)
    if isinstance(res, str):
        return SUBJ, [res]
    errors, got = [], {}
    for n, r in res.items():
        if r['steps'] >= 20000:
            return SUBJ, [f'{n}: the hand-over did not return (out.json)']
        got[n] = (int.from_bytes(bytes.fromhex(r['mem'][0]), 'little'), struct.unpack('<4h', bytes.fromhex(r['mem'][1])))
    for scr in SUBJ_SCREENS:
        if len({got[f'{scr} {n}'][1] for n in ('4:3', '3:2', '16:9')}) < 2:
            errors.append(f'{scr}: the same place at 4:3, 3:2 and 16:9: the test shows nothing (out.json)')
        for name, _, _, want in SUBJ_CASES:
            n, place = got[f'{scr} {name}']
            if n != (want is not None):
                errors.append(f'{scr} {name}: {n} frames, want {int(want is not None)}')
            elif want and place != got[f'{scr} {want}'][1]:
                errors.append(f"{scr} {name}: frame at {place}, want {want}'s {got[f'{scr} {want}'][1]}")
        e169, e43 = got[f'{scr} edge 16:9'][1], got[f'{scr} edge 4:3'][1]
        if e169[1] >= subj_strip(scr, 'XPan')[0] or e43[0] >= subj_strip(scr, '5:4')[0]:
            errors.append(f'{scr}: the edge face is inside the strips at 16:9 {e169} / 4:3 {e43}: the test shows nothing')
        for crop in SUBJ_SHARE:
            n, (x, y, w, h) = got[f'{scr} edge {crop}']
            lo, hi = subj_strip(scr, crop)
            if crop == '5:4':
                want = (lo, e43[1], e43[0] + e43[2] - lo, e43[3])
            else:
                want = (e169[0], lo, e169[2], e169[1] + e169[3] - lo)
            if n != 1 or (x, y, w, h) != want:
                errors.append(f'{scr} edge {crop}: {n} frames at {(x, y, w, h)}, want 1 at {want} (cut at the strip {lo}..{hi})')
    return SUBJ, errors


# Crop built-in 5, cb8 (camera cb7: at XPan the green AF box sat at 8/9 of the target's distance from the centre, both
# ways): the screen-row picker of the boxes' frame -> screen tables (0x60046a03, d0 = the ratio -> d0 = the row) gives
# XPan / 21:9 16:9's row (1), as the camera gives 17:9 its own (5); 5:4 keeps 4:3's (0), and the camera's ratios
# theirs. Called directly (its callers draw on a live view om-emu does not have).
BOXROW = 'crop-box-row-as-the-base'
BOXROW_FN, BOXROW_RET = 0x60046a03, 0x60046a32          # the picker, its retf
BOXROW_CASES = {1: 0, 3: 1, 2: 2, 4: 3, 9: 4, 10: 5, 5: 0, 6: 1, 7: 1, 8: 0}


def run_boxrow(emu, build, out, card0):
    d = out / BOXROW
    d.mkdir(parents=True, exist_ok=True)
    spec = [{'name': str(r), 'pc': str(BOXROW_FN), 'stop': [str(BOXROW_RET)], 'max': 200, 'regs': {'d0': r}}
            for r in BOXROW_CASES]
    res = run_ncall(emu, build, d, card0, 's1 wait wait ncall', spec)
    if isinstance(res, str):
        return BOXROW, [res]
    errors = []
    for r, want in BOXROW_CASES.items():
        o = res[str(r)]
        if o['steps'] >= 200:
            errors.append(f'ratio {r}: the picker did not return (out.json)')
        elif int(o['regs']['d0'], 16) != want:
            errors.append(f"ratio {r}: row {int(o['regs']['d0'], 16)}, want {want}")
    return BOXROW, errors


# Crop built-in 6 (#204; owner: RAW Data Edit offers the crops, "yes"): the edit menus' aspect settings 510 / 511 take
# 269's value list (1, 3, 2, 4, 9, 5, 6, 7) and their two picture lists gain 5:4 / XPan / 21:9, the 82 x 62 list with
# our labels CR_IC2 + 0..2 (mkicons crop_raw_edit_streams, cr_ent 9..11), the 100 x 76 one with the strip's CR_IC0 +
# 0..2. om-emu has no RAW photo to edit, so this checks the tables and that the picture lookup answers the labels.
RAWEDIT = 'crop-raw-edit-offers-the-crops'
RAWEDIT_VR = (0x6061c50c, 0x6061c520)                    # validator records of 510, 511: +4 the list, +12 the count
RAWEDIT_PR = (0x61646760, 0x61646808, 0x61647618, 0x616476c0)   # {0x12, sid, list, count}: 82 x 62 twice, 100 x 76 twice


def run_rawedit(emu, build, out, card0):
    d = out / RAWEDIT
    d.mkdir(parents=True, exist_ok=True)
    sym = elf_symbols(build / 'p.elf')
    pics = mkicons.crop_raw_edit_streams()
    reads = [[f'{a:#x}', 16] for a in RAWEDIT_VR] + [[f'W({a + 4:#x})', 8] for a in RAWEDIT_VR]
    reads += [[f'{a:#x}', 16] for a in RAWEDIT_PR] + [[f'W({a + 8:#x})', 64] for a in RAWEDIT_PR]
    spec = [{'name': 'tables', 'pc': 'B', 'stop': ['B+1'], 'max': 10, 'mem': [['B', 'cb']], 'read': reads}]
    for k in range(3):
        ent = sym['cr_ent'] + 4 * (9 + k)
        spec.append({'name': f'pic-{k}', 'pc': 'B', 'stop': ['B+7'], 'max': 2000,
                     'mem': [['B', 'dd'], ['B+1', f"={sym['ar_ic']:#x}-B"], ['B+5', '0000']],     # call ar_ic,[],0
                     'regs': {'d0': hex(sym['CR_IC2'] + k)},
                     'read': [[f'W({ent:#x})', 24], [f'W(W({ent:#x})+16)', len(pics[k][2])]]})
    res = run_ncall(emu, build, d, card0, 's1 wait wait ncall', spec)
    if isinstance(res, str):
        return RAWEDIT, [res]
    errors = []
    mem = [bytes.fromhex(x) for x in res['tables']['mem']]
    for i, (a, sid) in enumerate(zip(RAWEDIT_VR, (510, 511))):
        rec, lst = mem[i], mem[2 + i]
        sd, cnt = struct.unpack_from('<H', rec)[0], struct.unpack_from('<H', rec, 12)[0]
        if (sd, cnt, lst) != (sid, 8, bytes([1, 3, 2, 4, 9, 5, 6, 7])):
            errors.append(f'setting {sid}: validator {sd}, {cnt} values {lst.hex()}, not 8 values 0103020409050607')
    for i, a in enumerate(RAWEDIT_PR):
        rec, lst = mem[4 + i], mem[8 + i]
        kind, sid, _, cnt = struct.unpack_from('<4I', rec)
        ents = [struct.unpack_from('<II', lst, 8 * j) for j in range(8)]
        base = sym['CR_IC2'] if i < 2 else sym['CR_IC0']
        if (kind, sid, cnt) != (0x12, 510 + i % 2, 8) or [e[0] for e in ents] != [1, 3, 2, 9, 4, 5, 6, 7] \
                or [e[1] for e in ents[5:]] != [base, base + 1, base + 2]:
            errors.append(f'picture record {a:#x}: {kind:#x} {sid} {cnt} {ents}')
    for k in range(3):
        r = res[f'pic-{k}']
        w, h, st = pics[k]
        if r['steps'] >= 2000:
            errors.append(f'pic-{k}: the picture lookup did not return (out.json)')
            continue
        if int(r['regs']['a0'], 16) != sym['cr_ent'] + 4 * (9 + k):
            errors.append(f"pic-{k}: the lookup gave {r['regs']['a0']}, not cr_ent entry {9 + k}")
        desc = bytes.fromhex(r['mem'][0])
        fmt, dw, dh = struct.unpack_from('<3H', desc)
        size = struct.unpack_from('<I', desc, 12)[0]
        if (fmt, dw, dh, size) != (14, w, h, len(st)):
            errors.append(f'pic-{k}: descriptor {fmt} {dw} x {dh}, {size} B, not 14 {w} x {h}, {len(st)} B')
        elif r['mem'][1] != st.hex():
            errors.append(f"pic-{k}: the picture's bytes differ from mkicons' (out.json)")
    return RAWEDIT, errors


# Crop built-in 6 (#204; owner: a tag apps can read, "Do it"): with Image Aspect 5:4 / XPan / 21:9 the JPEG's XMP says
# which crop it is, cad:Crop="5:4" / "XPan" / "21:9", after the look fields or, with none, after the namespace
# (crop.s cr_xmp, called from s_xmp after the code block). Direct calls on stock-shaped packets, and one run of the
# writer's hook (XPan, own settings: the look fields, then the crop). A stock ratio, a packet we don't know or too
# little padding leave the packet as it was.
CROPXMP = 'crop-tag-in-the-photo'
CROPXMP_A1 = 0x629209c2                                   # CR_A1: Image Aspect
CROPXMP_NS = ' xmlns:cad="https://caduceus.om-recipes.com/ns/1/"'


def run_cropxmp(emu, build, out, card0):
    d = out / CROPXMP
    d.mkdir(parents=True, exist_ok=True)
    sym = elf_symbols(build / 'p.elf')
    PKT = 'B+0x1000'
    look = (CROPXMP_NS + ' cad:Version="2" cad:Body="OM-3" cad:Film="3"').encode()
    def tight(n):                                                     # look fields leaving n blanks of padding
        base = xmp_stock(look)
        pad = base.index(XMP_END) - (base.index(XMP_TAIL) + len(XMP_TAIL))
        return xmp_stock(look + b' cad:Pad="' + b'x' * (pad - n - 11) + b'"')
    # (name, the photo-info block's AspectRatio bytes (None: no block), Image Aspect, packet, expected text): the crop
    # is the photo's own (cb10: a RAW shot at XPan, developed to 21:9, was tagged XPan), never Image Aspect's
    cases = [('no-look-xpan', '0606', 3, xmp_stock(), CROPXMP_NS + ' cad:Crop="XPan"'),
             ('no-look-5-4', '0505', 3, xmp_stock(), CROPXMP_NS + ' cad:Crop="5:4"'),
             ('look-21-9', '0707', 3, xmp_stock(look), look.decode() + ' cad:Crop="21:9"'),
             ('look-xpan-just-room', '0606', 3, tight(16), None),
             ('developed-21-9-set-to-xpan', '0707', 6, xmp_stock(), CROPXMP_NS + ' cad:Crop="21:9"'),
             ('developed-16-9-set-to-xpan', '0303', 6, xmp_stock(look), ''),
             ('stock-4-3', '0101', 1, xmp_stock(), ''),
             ('bytes-differ', '0607', 6, xmp_stock(), ''),
             ('no-photo-info', None, 6, xmp_stock(), ''),
             ('padding-short', '0606', 6, tight(15), ''),
             ('unbuilt-packet', '0606', 6, bytes(XMP_LEN), '')]
    INFO = 'B+0x3000'
    XSP = f"{sym['cr_xsp']:#x}" if 'cr_xsp' in sym else 'B+0x2ff0'     # (a build before cb10: a spare word)
    spec = []
    for n, ar, a1, pkt, _ in cases:
        spec.append({'name': n, 'pc': 'B', 'stop': ['B+7'], 'max': 200000,
                     'mem': [['B', 'dd'], ['B+1', f"={sym['cr_xmp']:#x}-B"], ['B+5', 'f01c'], [PKT, pkt.hex()],
                             [f'{CROPXMP_A1:#x}', f'{a1:02x}'],
                             [XSP, '00000000' if ar is None else f'={INFO}'],
                             *([[f'{INFO}+0x1dc6', ar]] if ar else [])],
                     'regs': {'d2': PKT, 'd3': '0x44444444', 'a2': '0x55555555', 'a3': '0x66666666'},
                     'read': [[PKT, XMP_LEN]]})
    DST = 'B+0x2000'                                                  # the writer's entry as its callers call it
    live0 = sym['cv_ram'] + 16                                        # (a0 = the photo-info block, a1 = the output):
    spec.append({'name': 'writer-entry-keeps-the-photo-info', 'pc': f'{XMP_ENTRY:#x}',  # cr_xsv keeps a0, then
                 'stop': [f'{XMP_ENTRY + 5:#x}'], 'max': 1000,                       # the stock's own first two
                 'mem': [[DST, '0000'], [f'{INFO}+0x1dc6', '0707'], [XSP, '00000000']],  # (om-emu does not step its
                 'regs': {'a0': INFO, 'a1': DST, 'd2': '0x22222222'},              # ROM copy: the rest is the hook
                 'read': [[XSP, 4], [DST, 1]]})                                    # site's run, which follows)
    spec.append({'name': 'writer-developed-21-9-set-to-xpan', 'pc': f'{XMP_RET:#x}', 'stop': [f'{XMP_RET_BACK:#x}'],
                 'max': 400000,
                 'mem': [[f'{XMP_PACKET:#x}', xmp_stock().hex()], [DST, xmp_stock().hex()], [f'P+{sym["LIDX"]}', '00'],
                         [f"{sym['ex_rk']:#x}", 'ffffffff'], [f'{live0:#x}', bytes(26).hex()], [f'{CROPXMP_A1:#x}', '06']],
                 'regs': {'a0': '0x11111111', 'd2': DST, 'd3': '0x44444444', 'a2': '0x55555555', 'a3': '0x66666666'},
                 'read': [[DST, XMP_LEN], [f'{XMP_PACKET:#x}', XMP_LEN]]})
    res = run_ncall(emu, build, d, card0, 's1 wait wait ncall', spec)
    if isinstance(res, str):
        return CROPXMP, [res]
    b = int(json.loads((d / 'out.json').read_text())['B'], 16)
    errors = []
    for n, _, _, pkt, text in cases:
        r = res[n]
        if r['steps'] >= 200000:
            errors.append(f'{n}: cr_xmp did not return (out.json)')
            continue
        for k, v in (('d2', b + 0x1000), ('d3', 0x44444444), ('a2', 0x55555555), ('a3', 0x66666666)):
            if int(r['regs'][k], 16) != v:
                errors.append(f"{n}: {k} {r['regs'][k]}, not {v:#x}")
        got = bytes.fromhex(r['mem'][0])
        if text == '':
            if got != pkt:
                errors.append(f'{n}: the packet changed')
            continue
        if not xmp_intact(got):
            errors.append(f'{n}: the packet is not whole (length, end marker, tail or Rating lost)')
            continue
        have = xmp_fields(got)[0]
        want = text if text is not None else xmp_fields(pkt)[0] + ' cad:Crop="XPan"'
        if have != want:
            errors.append(f'{n}: text after the Rating {have[-60:]!r}, not {want[-60:]!r}')
        i = got.index(b'xmp:Rating="') + 14
        if got[:i] != pkt[:i]:
            errors.append(f'{n}: bytes before the fields changed')
    n = 'writer-entry-keeps-the-photo-info'
    r = res[n]
    kept = int.from_bytes(bytes.fromhex(r['mem'][0]), 'little')
    if r['steps'] >= 1000 or kept != b + 0x3000 or r['mem'][1] != 'ff' or r['regs']['d0'] != 'ff':
        errors.append(f"{n}: steps {r['steps']}, kept {kept:#x} (not {b + 0x3000:#x}), output {r['mem'][1]}, d0 {r['regs']['d0']}")
    n = 'writer-developed-21-9-set-to-xpan'
    r = res[n]
    if r['steps'] >= 400000:
        errors.append(f'{n}: the hook did not come back (out.json)')
    else:
        got, master = bytes.fromhex(r['mem'][0]), bytes.fromhex(r['mem'][1])
        text, f = xmp_fields(got)
        if master != xmp_stock():
            errors.append(f"{n}: the camera's own packet changed")
        if not xmp_intact(got) or f.get('Crop') != '21:9' or not text.endswith(' cad:Crop="21:9"') or f.get('Film') != '0' \
                or text.count('xmlns:cad=') != 1:
            errors.append(f'{n}: {text[:60]!r} .. {text[-40:]!r}')
    return CROPXMP, errors


# Crop built-in review (crombach, 2026-12-19): with setting 34 on (read at 0x612925c0 into (4,sp)) the AF target
# step's area key (0x612925b1) gives the camera's ratios their half-size areas (4:3 8, 16:9 10); cr_akq gave a crop
# its full strip (18 / 16 / 17), so the target could step out of the half-size area. Then a crop took its base's
# half-size key (5:4 8, XPan / 21:9 10), wider than the target's limits (feffef, 2026-12-21: the target jumped to the far
# side); now its own: 5:4 20, XPan / 21:9 19, and in SH2 (setting 3265 = 41 / 43) 5:4 21. Called at the hook (0x612926ad)
# with the frame the function leaves: d2 = its key (0 for a crop: no case), (4,sp) setting 34 (the Digital
# Tele-converter), (8,sp) Image Aspect, (12,sp) setting 3265; stopped before cr_akq's return.
AKHALF = 'crop-af-target-half-size-area'
AKHALF_SITE = 0x612926ad
AKHALF_CASES = [   # name, setting 34, Image Aspect, setting 3265, the stock's key, the key wanted
    ('5-4-half', 1, 5, 0, 0, 20), ('xpan-half', 1, 6, 0, 0, 19), ('21-9-half', 1, 7, 0, 0, 19),
    ('5-4-half-sh2', 1, 5, 41, 0, 20), ('5-4-sh2', 0, 5, 41, 0, 21), ('5-4-procap-sh2', 0, 5, 43, 0, 21),
    ('xpan-sh2', 0, 6, 41, 0, 16),
    ('5-4-full', 0, 5, 0, 0, 18), ('xpan-full', 0, 6, 0, 0, 16), ('21-9-full', 0, 7, 0, 0, 17),
    ('16-9-half-stock', 1, 3, 0, 10, 10), ('4-3-stock', 0, 1, 0, 1, 1), ('4-3-sh2-stock', 0, 1, 41, 2, 2),
]


def run_akhalf(emu, build, out, card0):
    d = out / AKHALF
    d.mkdir(parents=True, exist_ok=True)
    sym = elf_symbols(build / 'p.elf')
    if 'cr_akq_r' not in sym:
        return AKHALF, ['not in this build: cr_akq_r']
    spec = [{'name': n, 'pc': f'{AKHALF_SITE:#x}', 'stop': [f"{sym['cr_akq_r']:#x}"], 'max': 200,
             'regs': {'d2': str(k), 'sp': 'B+0x300'},
             'mem': [['B+0x304', s34.to_bytes(4, 'little').hex()], ['B+0x308', ar.to_bytes(4, 'little').hex()],
                     ['B+0x30c', drv.to_bytes(4, 'little').hex()]]}
            for n, s34, ar, drv, k, _ in AKHALF_CASES]
    res = run_ncall(emu, build, d, card0, 's1 wait wait ncall', spec)
    if isinstance(res, str):
        return AKHALF, [res]
    errors = []
    for n, s34, ar, drv, k, want in AKHALF_CASES:
        o = res[n]
        if o['steps'] >= 200:
            errors.append(f'{n}: cr_akq did not reach its return (out.json)')
        elif int(o['regs']['d0'], 16) & 0xff != want:
            errors.append(f"{n} (setting 34 {s34}, Image Aspect {ar}, setting 3265 {drv}): key {int(o['regs']['d0'], 16) & 0xff}, want {want}")
    return AKHALF, errors



# crop built-in review (crombach, 2026-12-20, camera): stepping in playback from an XPan photo to a 21:9 one left the
# XPan label: both have 16:9's label choice, and the choice setter (0x6128abe0) does nothing for the choice the widget
# holds, so the label was not drawn again. crop.s cr_lbs (the label's call at 0x611509c2): when the photo's crop shape
# (cr_pbk) differs from the last one set there (cr_lbp), another choice first, then the photo's. Called at the site
# with no widget (a0 0: the setter returns at once), the setter's entries counted: 2 when the shape changed (the
# other choice, then the photo's), 1 when not (as the stock). The redraw itself is camera-only (om-emu has no playback
# screen in these tests).
LBL = 'crop-playback-label-drawn-again'
LBL_SITE, LBL_SET = 0x611509c2, 0x6128abe0
LBL_CASES = [   # name, the label's choice, cr_pbk (the photo's shape), cr_lbp (the last one set), the setter's entries
    ('XPan then 21:9', 3, 8, 7, 2),
    ('21:9 then 21:9', 3, 8, 8, 1),
    ('21:9 then a 16:9 photo', 3, 0, 8, 2),
    ('16:9 then 16:9', 3, 0, 0, 1),
    ('4:3 then 5:4', 0, 6, 0, 2),
]


def run_lbl(emu, build, out, card0):
    d = out / LBL
    d.mkdir(parents=True, exist_ok=True)
    sym = elf_symbols(build / 'p.elf')
    if 'cr_pbk' not in sym:
        return LBL, ['not in this build: cr_pbk']
    at = lambda n: f'{sym[n]:#x}'
    lbp = ['cr_lbp'] if 'cr_lbp' in sym else []     # (a build without the fix: the site is the stock call, counts 1)
    spec = [{'name': n, 'pc': f'{LBL_SITE:#x}', 'stop': [f'{LBL_SITE + 7:#x}'], 'max': 2000,
             'regs': {'d0': str(c), 'a0': '0', 'd2': '0x5a5a1234', 'a2': '0', 'sp': 'B+0x300'},
             'mem': [[at('cr_pbk'), f'{k:02x}']] + [[at(s), f'{last:02x}'] for s in lbp],
             'count': [f'{LBL_SET:#x}'], 'read': [[at(s), 1] for s in lbp] or [[at('cr_pbk'), 1]],
             'restore': [[at('cr_pbk'), '00']] + [[at(s), '00'] for s in lbp]}
            for n, c, k, last, _ in LBL_CASES]
    res = run_ncall(emu, build, d, card0, 's1 wait wait ncall', spec)
    if isinstance(res, str):
        return LBL, [res]
    errors = []
    for n, c, k, last, want in LBL_CASES:
        r = res[n]
        if r['steps'] >= 2000:
            errors.append(f'{n}: the label call did not come back (out.json)')
            continue
        got = r['count'][0]
        lbp = bytes.fromhex(r['mem'][0])[0]       # cr_lbp (cr_pbk itself on a build without it)
        if got != want or lbp != k or int(r['regs']['d2'], 16) != 0x5a5a1234:
            errors.append(f"{n}: the setter entered {got} times (want {want}), cr_lbp {lbp} (want {k}), "
                          f"d2 {r['regs']['d2']}")
    return LBL, errors

# #124 (2026-11-30, camera): switching on at the viewfinder boot-looped when crop code ran at GUI state changes while
# sections 8..10 were still being copied (the viewfinder's start-up reaches the GUI's first state change sooner). The
# start-up rule (el_go, fnl_el): nothing before all ten sections are in. cr_sdr (the SD card build's crop set again)
# runs where the removed cr_el ran (gx_map), so this ports that test to it: om-emu marks every section copied before
# its GUI starts, so cr_sdr is called directly (as gx_map does) with SECBITS' low half set, XPan set, cr_sdl 1 (started
# from the card), and the setter calls counted: before all ten sections none, all in two (the base, then XPan). The
# setter itself is stubbed for the call (`ret [d2,a2],20` at its entry, its bytes put back after): in om-emu's
# direct call it does not come back (the settings task it hands the value to does not run there).
SDEARLY = 'crop-sd-set-again-nothing-before-all-sections'
SDEARLY_SETV = 0x61085d05
SDEARLY_CASES = [('sections 1..7 in', 0x07f, 0), ('section 10 not copied', 0x1ff, 0), ('all ten in', 0x3ff, 2)]


def run_sdearly(emu, build, out, card0):
    d = out / SDEARLY
    d.mkdir(parents=True, exist_ok=True)
    sym = elf_symbols(build / 'p.elf')
    missing = [n for n in ('cr_sdr', 'cr_sdl', 'cr_sdd') if n not in sym]
    if missing:
        return SDEARLY, [f'not in this build: {", ".join(missing)}']
    half = lambda v: v.to_bytes(2, 'little').hex()
    at = lambda n: f'{sym[n]:#x}'
    setv = (build / 'main.bin').read_bytes()[SDEARLY_SETV - 0x60021020:SDEARLY_SETV - 0x60021020 + 3].hex()
    sdt = ['cr_sdt'] if 'cr_sdt' in sym else []      # crombach's review: the check's time after switch-on (debug log)
    spec = [{'name': name, 'pc': 'B', 'stop': ['B+7'], 'max': 200000,
             'mem': [['B', 'dd'], ['B+1', f"={sym['cr_sdr']:#x}-B"], ['B+5', 'f014'],     # call cr_sdr,[d2,d3,a2,a3],20
                     ['0x629209c2', '06'], [at('cr_sdl'), '01000000'], [at('cr_sdd'), '00'],
                     [f'{SECBITS:#x}', half(secbits)], [f'{SDEARLY_SETV:#x}', 'dfa014']],
             'count': [f'{SDEARLY_SETV:#x}'], 'read': [[at(s), 4] for s in sdt],
             'restore': [[f'{SECBITS:#x}', half(0x3ff)], [at('cr_sdl'), '00000000'], [at('cr_sdd'), '00'],
                         [f'{SDEARLY_SETV:#x}', setv]] + [[at(s), '00000000'] for s in sdt]}
            for name, secbits, _ in SDEARLY_CASES]
    res = run_ncall(emu, build, d, card0, 's1 wait wait ncall', spec)
    if isinstance(res, str):
        return SDEARLY, [res]
    errors = []
    for name, secbits, want in SDEARLY_CASES:
        r = res[name]
        if r['steps'] >= 200000:
            errors.append(f'{name}: cr_sdr did not return (out.json)')
        elif r['count'][0] != want:
            errors.append(f"{name} (SECBITS {secbits:#x}): the setter called {r['count'][0]} times, want {want}")
        elif sdt:
            ms = int.from_bytes(bytes.fromhex(r['mem'][0]), 'little')
            if (ms == 0) != (want == 0) or ms > 65000:
                errors.append(f"{name}: the check's time {ms} ms after switch-on (want {'0' if want == 0 else '1..65000'})")
    return SDEARLY, errors


MIXHALF = 'curve-pages-stay-ours-during-the-half-press'


def run_mixhalf(emu, build, out, card0):
    """The Color Mix / curve pages' mark (cv_on) at the GUI state changes (cv_gx, run as the camera's own code): kept at
    the half-press's own state 0x0104, where the page is still on the screen (cleared there, a redraw showed the camera's
    curve page: camera, 2026-12-19); off at the state after it and at any other; kept at no change (0)."""
    d = out / MIXHALF
    d.mkdir(parents=True, exist_ok=True)
    sym = elf_symbols(build / 'p.elf')
    on = f"{sym['cv_on']:#x}"
    want = {'half-press': (0x0104, 2), 'after it': (0x0008, 0), 'shooting screen': (0x0401, 0), 'no change': (0, 2)}
    spec = [{'name': n, 'pc': f"{sym['cv_gx']:#x}", 'stop': [f"{sym['gx_map']:#x}"], 'max': 100,
             'mem': [[on, '02000000']], 'regs': {'d0': f'{st:#x}'}, 'read': [[on, 4]], 'restore': [[on, '00000000']]}
            for n, (st, _) in want.items()]
    res = run_ncall(emu, build, d, card0, 's1 wait wait ncall', spec)
    if isinstance(res, str):
        return MIXHALF, [res]
    errors = [f'{n}: gx_map not reached' for n in want if res[n]['steps'] >= 100]
    for n, (st, v) in want.items():
        got = int.from_bytes(bytes.fromhex(res[n]['mem'][0]), 'little')
        if got != v:
            errors.append(f'{n} (state {st:#06x}): cv_on {got}, not {v}')
    return MIXHALF, errors


DIRECT = {MIXHALF: run_mixhalf, SDEARLY: run_sdearly, AKHALF: run_akhalf, LBL: run_lbl, SUBJ: run_subj, BOXROW: run_boxrow, RAWEDIT: run_rawedit, CROPXMP: run_cropxmp, HVVIEW: run_hvview, WB: run_wb, HL: run_hl, LIVE: run_livelook, LIVETONE: run_livetone, CROPSAVE: run_cropsave, HLYIELD: run_hlyield,
          PBFILM: run_pbfilm, HLRZPICS: run_hlrzpics, FDDRIVE: run_fddrive,
          ARTBKT: run_artbkt, FNLEL: run_fnlel, ARRD: run_arrd, SWBW: run_swbw, LVCODE: run_lvcode, HLBW: run_hlbw, GRAINBW: run_grainbw,
          SWBWPICS: run_swbwpics, XMPFMT: run_xmpfmt, XMPHOOK: run_xmphook,
          CROPREAD: run_cropread}


def main():
    ap = argparse.ArgumentParser(description=__doc__.split('\n')[0])
    ap.add_argument('build', type=pathlib.Path)
    ap.add_argument('--only', nargs='+', choices=sorted([*TESTS, AUDIT, STACKING, HALATION, BORDER, SHADING, SHTAKE, ENGINE, DIAL, VIDEO, GRAINMIX, PHOTOCODE, PHOTOSWAP, CROPHIST, CROPPL, CROPQ, GATES, CLARITY, COST, GRAINTILE, SETTLE, *DIRECT, *STATIC]))
    ap.add_argument('--jobs', type=lambda v: max(1, int(v)), default=DEFAULT_JOBS)
    ap.add_argument('--out', type=pathlib.Path)
    ap.add_argument('--looks', type=pathlib.Path)
    ap.add_argument('--repeat', type=lambda v: max(1, int(v)), default=1, help='runs per test, each in its own subfolder')
    ap.add_argument('--stock', help='official firmware file, for the static:* tests')
    ap.add_argument('--without', type=pathlib.Path, help='build without the fix: the --only tests must FAIL on it')
    a = ap.parse_args()
    if a.without and not a.only:
        sys.exit('--without needs --only: name the tests that must catch the bug')
    emu = os.environ.get('OM3_EMU')
    if not emu or not pathlib.Path(emu, 'bin/card.mjs').exists():
        sys.exit('OM3_EMU is not set to an om-emu emu/ folder: run research/setup.sh, then . $OM3_WORK/env.sh')
    check_emu_pin(emu)
    build = (a.without or a.build).resolve()
    if not (build / 'main.bin').exists():
        sys.exit(f'{build}: no main.bin (a firmware/build.py --out folder)')
    out = (a.out or pathlib.Path(tempfile.mkdtemp(prefix='emu-test-'))).resolve()
    out.mkdir(parents=True, exist_ok=True)
    card0 = out / 'card0.omsd'
    looks = (a.looks or newest_looks()).resolve()
    make_card(emu, build, looks, card0)
    fixtures = make_fixtures(out, looks)
    ib = build / 'CODE.BIN'                                        # Film ISO: the build's code file, one with another
    if ib.exists():                                                   # firmware's tag, FILMISO.BIN with made-up ISOs
        d = out / 'fixtures'
        fixtures['ISOLOCK_BIN'] = ib
        b = bytearray(ib.read_bytes()); b[-16] ^= 1
        fixtures['ISOLOCK_OTHER'] = d / 'ISOLOCK_OTHER.BIN'
        fixtures['ISOLOCK_OTHER'].write_bytes(bytes(b))
        lk = looks.read_bytes()
        for k, isos in (('FILMISO_A', {1: 800, 2: 1600}), ('FILMISO_LOW', {1: 80, 2: 100})):
            fixtures[k] = d / f'{k}.BIN'
            fixtures[k].write_bytes(mkfilmiso.build(lk, isos))
        b = bytearray(mkfilmiso.build(lk, {1: 800}))                  # FILM 2's ISO -> 1195 (not a camera value), CRC
        struct.pack_into('<H', b, 16 + 8 + 4, 1195)                   # fixed: refused for the value alone
        struct.pack_into('<I', b, 8, zlib.crc32(bytes(b[12:])) & 0xffffffff)
        fixtures['FILMISO_OUT'] = d / 'FILMISO_OUT.BIN'
        fixtures['FILMISO_OUT'].write_bytes(bytes(b))
        fixtures['FILMS_ISO_A'] = d / 'FILMS_ISO_A.BIN'               # FILMISO_A inside FILMS.BIN
        fixtures['FILMS_ISO_A'].write_bytes(mkfilms.build({'LOOKS.BIN': lk, 'FILMISO.BIN': fixtures['FILMISO_A'].read_bytes()}))
    names = a.only or sorted([*TESTS, AUDIT, STACKING, HALATION, BORDER, SHADING, SHTAKE, ENGINE, DIAL, VIDEO, GRAINMIX, PHOTOCODE, PHOTOSWAP, CROPHIST, CROPPL, CROPQ, GATES, CLARITY, COST, GRAINTILE, SETTLE, *DIRECT, *STATIC])
    stock = static_check.find_stock(a.stock) if any(n in STATIC for n in names) else None
    runs = [(n, k) for n in names for k in range(1, a.repeat + 1)]
    print(f'{len(names)} tests{f" x {a.repeat}" if a.repeat > 1 else ""} on {build}, results in {out}')
    def run_dir(k):
        return out / f'run{k}' if a.repeat > 1 else out
    # A first boot that two or more tests share runs once per run folder, and each of those tests starts from its result.
    uses = {}
    for n, k in runs:
        if n in TESTS:
            uses.setdefault((k, boot_key(TESTS[n][0])), []).append(n)
    shared_keys = [key for key, ns in uses.items() if len(ns) > 1]
    shared = {}
    def one(run):
        n, k = run
        d = run_dir(k)
        try:
            if n in STATIC:
                return n, static_check.CHECKS[n[len(STATIC_PREFIX):]](build, stock)
            if n == AUDIT:
                return run_audit(emu, build, d)
            if n == STACKING:
                return run_stacking(emu, build, d, card0)
            if n == HALATION:
                return run_halation(emu, build, d, card0)
            if n == BORDER:
                return run_border(emu, build, d, card0)
            if n == SHADING:
                return run_shading(emu, build, d, card0)
            if n == SHTAKE:
                return run_shtake(emu, build, d, card0)
            if n == ENGINE:
                return run_engine(emu, build, d, card0)
            if n == DIAL:
                return run_dial(emu, build, d, card0)
            if n == VIDEO:
                return run_video(emu, build, d, card0)
            if n == PHOTOCODE:
                return run_photocode(emu, build, d, card0)
            if n == PHOTOSWAP:
                return run_photoswap(emu, build, d, card0)
            if n == GRAINMIX:
                return run_grainmix(emu, build, d, card0)
            if n == CROPHIST:
                return run_crophist(emu, build, d, card0)
            if n == CROPPL:
                return run_croppl(emu, build, d, card0)
            if n == CROPQ:
                return run_cropq(emu, build, d, card0)
            if n == GATES:
                return run_gates(emu, build, d, card0)
            if n == CLARITY:
                return run_clarity(emu, build, d, card0)
            if n == COST:
                return run_cost(emu, build, d, card0)
            if n == GRAINTILE:
                return run_graintile(emu, build, d, card0)
            if n == SETTLE:
                return run_settle(emu, build, d, card0)
            if n in DIRECT:
                return DIRECT[n](emu, build, d, card0)
            first = shared.get((k, boot_key(TESTS[n][0])))
            return run_test(n, TESTS[n], emu, build, card0, d, first and first.result(), fixtures)
        except static_check.Skip as e:
            return n, [f'could not run: {e}']
        except RUNNER_ERRORS as e:
            return n, [f'runner error: {e}']
    with concurrent.futures.ThreadPoolExecutor(a.jobs) as pool:
        # Shared boots go in first: the pool starts them before any test that waits on one.
        shared.update((key, pool.submit(run_shared, emu, build, run_dir(key[0]) / 'shared' / str(i),
                                        TESTS[uses[key][0]][0], card0, fixtures)) for i, key in enumerate(shared_keys))
        done = list(pool.map(one, runs))
    results = {n: [] for n in names}
    for (n, k), (_, errors) in zip(runs, done):
        results[n] += [f'run {k}: {e}' if a.repeat > 1 else e for e in errors]
    failed = 0
    for name, errors in results.items():
        if a.without:
            print(f'{"caught" if errors else "MISSED":<7}{name}')
            for e in errors or ['passed on the build without the fix: the test does not catch the bug']:
                print(f'      {e}')
            failed += not errors
            continue
        known = KNOWN_FAILURES.get(name)
        print(f'{"pass" if not errors else "known" if known else "FAIL":<6}{name}')
        for e in errors:
            print(f'      {e}')
        if known:
            print(f'      {known}' if errors else '      listed in KNOWN_FAILURES but passed: remove it')
        failed += bool(errors) and not known
    (out / 'results.json').write_text(json.dumps(results, indent=1))
    if not a.only and not a.without:
        if failed:
            p = pass_path()
            if p:
                p.unlink(missing_ok=True)
        else:
            record_pass(build)
    sys.exit(1 if failed else 0)


if __name__ == '__main__':
    main()
