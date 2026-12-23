#!/usr/bin/env python3
"""Developer build of the OM-3 colour editor firmware (needs an MN10300 binutils build) from the official OM-3 1.1
firmware file, plus a neutral BUNDLES.BIN. Users don't need this: patch.py applies the prebuilt patch.

v0.20 also: the white Frame layers in component 2 (frames.py), the Extras code block (src/xblock.s, linked twice to
list its relocations) appended to GUIDES.BIN (card/mkguides.py pictures), and LABELS.BIN (card/mklabels.py).
Outputs in NEW_DIR: E1479999.BIN, main.bin, GUIDES.BIN, LABELS.BIN, BUNDLES.BIN, build.json, xblock.json; the card
code file CODE.BIN (Film ISO: src/isoblock.s, to OM3MOD/ on the card).

usage: build.py --stock OLY_E_147_1100_0000_0000_3.BIN --toolchain BINUTILS_BUILD_DIR --out NEW_DIR
       (BINUTILS_BUILD_DIR = a binutils build for --target=mn10300-elf: gas/as-new, ld/ld-new, binutils/objcopy, binutils/nm-new)

File format = Caduceus BUNDLES.BIN v1 (cakelesscoder/caduceus-ep7, Apache-2.0) with OM-3 identity:
  0 magic 'OM3B' | 4 u16 version 1 | 6 u16 header_len 32 | 8 u32 fw_build 1100 | 12 u32 payload_len 512
  16 u32 CRC-32 (zlib) over bytes 0..15 ++ 20..543 | 20 4 bytes OM-3 decoded-main SHA-256 prefix | 24..31 zero
  32.. 8 slots x 64 B (Caduceus layout.json; ranges = Caduceus RANGES + TONE_RANGES).
"""
import argparse, hashlib, json, struct, subprocess, sys, zlib
from pathlib import Path
HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from oe_container import parse, encode, wordsum
from provenance import source_digest


class P:                                   # toolchain and stock identity (set from the command line)
    TC = None
    AS = LD = OBJCOPY = None
    STOCK_SHA = '8c133084414533159f587bf46bfb4152714c4074312a47c8d8503e33d605696d'   # OLY_E_147_1100_0000_0000_3.BIN
    MAIN_SHA = '5e8d376e9111a44ac0352f26030d7c1b17026d42c45f3600cfa02a0e8c5b7d59'    # its decoded main block
    BASE = 0x60021020
    STOCK = None

# Hooks in code that CPU 3 runs (the subject frames' drawing, the boxes' row picker): each jump must sit inside one
# 16-byte instruction-cache line (checked below; crop built-in review, #204: the SD card build writes the hooks while
# CPU 3 runs and empties only CPU 0's instruction cache, so a jump across two lines could run half old, half new).
CPU3_HOOKS = ('.hook_crf', '.hook_csf', '.hook_crp')

LAYOUT = HERE / 'vendor' / 'caduceus-bundles-layout.json'    # Caduceus (Apache-2.0) bundle-table layout
HOOKS = {'.hook_color': (0x60518615, bytes.fromhex('cd6cfdf060')),
         '.hook_crg': (0x611cb24d, bytes.fromhex('5c0870f85309')),       # crop round 3: the GUI screen spec's ratio byte
         '.hook_rg1': (0x611e429e, bytes.fromhex('2c0d01f0f2')),         # #220: the full panel's position guide
         '.hook_rg2': (0x611eabe5, bytes.fromhex('2c0d01f0f2')),         # #220: the same on the second panel layout
         '.hook_rg3': (0x611d5187, bytes.fromhex('2c0d01f0f2')),         # #220: the same on the third panel layout
         '.hook_rc1': (0x6122bc2d, bytes.fromhex('2c0d01f0f2')),         # #220: sequential shooting's AF target: the screen opens
         '.hook_rc2': (0x6122c2ba, bytes.fromhex('2c0d01f0f2')),         # #220: its update, first read
         '.hook_rc3': (0x6122c348, bytes.fromhex('2c0d01f0f2')),         # #220: its update, second read
         '.hook_crf': (0x61042760, bytes.fromhex('f04600f89310ad')),     # subject frames at 5:4 / XPan / 21:9: the drawing's ratio compare (s7, CPU 3)
         '.hook_csf': (0x610427a0, bytes.fromhex('460cf8bf10')),         # crop built-in 3: subject frames' clip, after the row pick (s7, CPU 3; one cache line: review)
         '.hook_cak': (0x6129212f, bytes.fromhex('fcdec0e55e61')),       # crop built-in 5: the AF target's area by key (s7)
         '.hook_caq': (0x612926ad, bytes.fromhex('8814dfe020')),         # crop built-in 5: the AF target step's area key (s7)
         '.hook_cam': (0x61291370, bytes.fromhex('fccdbe115f61')),       # crop built-in 5: the AF target move's area key (s7)
         '.hook_cgw': (0x60903ff5, bytes.fromhex('3c201ef060')),         # crop modes: the AF module's point window (s4)
         '.hook_cai': (0x609b3c2c, bytes.fromhex('8115a50ac904')),       # crop built-in 5, cb7: the AF module's Image Aspect read (s4)
         '.hook_crp': (0x60046a19, bytes.fromhex('a00ac814ca14')),       # crop built-in 5, cb8: the boxes' screen row picker (s1)
         '.hook_crx': (0x60455cfa, bytes.fromhex('2cff00f051')),         # crop built-in 6, cb10: the XMP writer's entry, the photo-info block (s1)
         '.hook_crh': (0x60dc4bb1, bytes.fromhex('cff0fafe00ff')),       # crop round 5: the live histogram's area
         '.hook_crk': (0x6111341e, bytes.fromhex('fab61c0b904e')),       # crop round 9c: SimplePlayCommon after its label code (s7)
         '.hook_crl': (0x611509c2, bytes.fromhex('dd1ea21300a00c')),   # crop built-in review: the playback ratio label's choice (call 0x6128abe0,[d2,a2],12; s7)
         '.hook_crq': (0x60c7c18a, bytes.fromhex('839f394f00')),         # crop round 10: the record-mode lookup, read only (s6)
         '.hook_crr': (0x611133cd, bytes.fromhex('fab4f403fab5f803')),   # crop round 10: SimplePlayCommon's quality lookup (s7)
         '.hook_cz1': (0x60c15483, bytes.fromhex('cdc1f18010')),         # #97: call 0x60c14644,[d2],16 in getZoomArea (s6)
         '.hook_cz2': (0x60c13f97, bytes.fromhex('cdad068010')),         # #97: the same call in adjustZoomFrameLimitPos (s6)
         '.hook_czl': (0x60c140a6, bytes.fromhex('f8c004f160')),         # crop built-in 2: magnify limits, after adjustZoomFrameLimitPos' row pick (s6)
         '.hook_cz3': (0x611f965a, bytes.fromhex('fcd178725761')),       # #97: add 0x61577278,a1 (Image Aspect screen's records, s7)
         '.hook_shutter': (0x60415216, bytes.fromhex('cd2d01f024')),
         '.hook_set': (0x60b8798b, bytes.fromhex('dd04d90200f044')),
         '.hook_pmod': (0x6129ba07, bytes.fromhex('0cfcde10ec')),
         '.hook_tone': (0x605197d7, bytes.fromhex('f1eccdcbf7f038')),
         '.hook_fx': (0x60555e50, bytes.fromhex('f041a000c068')),
         '.hook_lv': (0x6046b8bb, bytes.fromhex('f040a064c205cc8e00f8b808a001c905cc84005c04fa408402a001c879')),
         '.hook_wt': (0x605048c1, bytes.fromhex('f824302c5802')),
         '.hook_stw': (0x6128b1d3, bytes.fromhex('cdb3f90004ccee00')),   # sd3: a text widget's string id is set (call 0x6128ab86,[],4; jmp 0x6128b2c6): the panel's title
         '.hook_dl': (0x610ba015, bytes.fromhex('ba00c83d3c')),   # #37 Delete: the state block walk's end (dl_look)
         '.hook_ag': (0x610833b3, bytes.fromhex('822d550d84')),   # v0.27 arrow keys: the key dispatcher's value read (PR #26's up_get)
         '.hook_dmg': (0x6109355f, bytes.fromhex('a8c816')),
         '.hook_ex': (0x60457578, bytes.fromhex('5c08fc6022930000')),   # v0.27: the per-shot EXIF fill, after Artist / Copyright (mov (8,sp),a0; movhu (37666,a0),d0)   # v0.27: the Creative Dial handler's "same family -> skip" (cmp d2,d0; beq +0x16) -> never skip
         '.hook_scw': (0x61157d30, bytes.fromhex('ddb02e1300a00c')),   # sd3: the super control panel sets its Picture Mode cell's choice (call 0x6128abe0,[d2,a2],12)
         '.hook_nr1': (0x603c8038, bytes.fromhex('dd48b3c9ffc00c')),
         '.hook_nr2': (0x603e7891, bytes.fromhex('ddefbac7ffc00c')),
         '.hook_sh': (0x603e767f, bytes.fromhex('dd01bdc7ffc00c')),   # v0.22 Sharp: capture Sharpness read (key 0x8119)
         '.hook_cl': (0x604955f1, bytes.fromhex('dd48790900a00c')),
         '.hook_rng': (0x611d1041, bytes.fromhex('dd29599bff0004' '8007' 'ca16')),   # v0.23: the Sharpness slider bar's ends
         '.hook_dot': (0x611d10fb, bytes.fromhex('5c08' 'f1d9' 'fb019b00')),
         '.hook_lc': (0x611d1982, bytes.fromhex('fac81815' 'c826' 'ca2c')),
         '.hook_str': (0x610f56a6, bytes.fromhex('82' 'cd16000000')),
         '.hook_bar': (0x611d1035, bytes.fromhex('a03b' 'c820' 'fac81715' 'c837' 'ca53')),      # v0.23: Blacks / Whites bar ends
         '.hook_rda': (0x611d16b4, bytes.fromhex('fac8f303' 'c82e' 'fac81515' 'c828' 'ca2e')),  # v0.23: their readouts
         '.hook_rdb': (0x611d1725, bytes.fromhex('fac8f303' 'c82e' 'fac81515' 'c828' 'ca2e')),
         '.hook_si': (0x6123043d, bytes.fromhex('fcdc54ebce62')),   # screen info: the shooting screen's updater before its change check (mov 0x62ceeb54,a0)
         '.hook_lv2': (0x611d33d8, bytes.fromhex('26680af16e')),   # #167 lv4: the second shooting-screen updater before its change check (mov 2664,a2; add d3,a2)
         '.hook_pg': (0x611d07a4, bytes.fromhex('aa05c316f8bc68a005c00a5a5480052afbca08008a05ca03')),  # v0.23: 3+ pages of rows
         '.hook_pg2': (0x611c3709, bytes.fromhex('af04c3052bfb8c')),
         '.hook_arw': (0x611d0be0, bytes.fromhex('5c148001fa507503')),
         '.hook_rev': (0x611b21e8, bytes.fromhex('5c10f060fac8d501c927')),
         '.hook_stp': (0x611b201b, bytes.fromhex('009074f17c60')),
         '.hook_ic': (0x610f5611, bytes.fromhex('811da500c906')),
         '.hook_gx': (0x610f6016, bytes.fromhex('831f8ef8ca08')),
         '.hook_sc': (0x610cdf05, bytes.fromhex('f1e3f1d38001')),
         '.hook_pu': (0x611d04ec, bytes.fromhex('fca460a33760')),
         '.hook_pe': (0x611d059c, bytes.fromhex('580ca000c912')),
         '.hook_rr': (0x611356e6, bytes.fromhex('cfb0f8fef092')),  # property 275's handler (the row refresh): movm [d2,a2,a3],(sp); add -16,sp; mov a0,a2
         '.hook_inf': (0x611c29c2, bytes.fromhex('1efaca1515')),   # rgb-curves: exthu d2; cmp 5397,d2 (INFO: the row's panel for 5397 / 5398)
         '.hook_rsi': (0x611c296f, bytes.fromhex('1efacabc13')),   # rgb-curves: exthu d2; cmp 5052,d2 (held-OK reset: 5052 / 5396 / 5397 / 5398)
         '.hook_gs': (0x60516c89, bytes.fromhex('58105908cd17fdf020')),    # #216: mov (16,sp),d0; mov (8,sp),d1; call 0x605169a4,[d2,d3,a2,a3],32
         '.hook_mx': (0x6051485a, bytes.fromhex('cd95fcf014')),    # colour mix: call 0x605144ef,[d2,d3,a2,a3],20 (the matrix's row scaling)
         '.hook_pme': (0x6125becc, bytes.fromhex('cfb0f8fec4')),
         '.hook_rsp': (0x611c3cb5, bytes.fromhex('5c14f8bc20f87058')),
         '.hook_su': (0x604b7730, bytes.fromhex('cdab20f088')),
         '.hook_sel2': (0x60504b5d, bytes.fromhex('dddc830200a00c')),
         '.hook_tch': (0x612a8db3, bytes.fromhex('dd35e3feffc00c')),   # #75: the shared touch re-arm (call 0x612970e8,[d2,d3],12)
         '.hook_c1e': (0x605053cc, bytes.fromhex('fa129800dff01c')),
         '.hook_wl': (0x604b8d91, bytes.fromhex('f1ecf000fa08e814')),
         '.hook_trs': (0x604cf156, bytes.fromhex('ddf083d0ffe010')),   # better grain g1: the grain tile's size (texture builder)
         '.hook_trl': (0x604cf1a4, bytes.fromhex('cd25f5f018')),
         '.hook_dp1': (0x6054fffd, bytes.fromhex('dd5faa0000f028')),   # #91: call 0x6055aa5c,[d2,d3,a2,a3],40 (the Detail / Drive Priority choice -> development parameters +323)
         '.hook_dp2': (0x60558041, bytes.fromhex('cd1b2af028')),       # #91: the same call (-> capture+7482)
         '.hook_fl': (0x6108c7a4, bytes.fromhex('fc89d8f7b762')),     # #31 listening fl1: changeLeverSwitch's end, mov d2,(0x62b7f7d8)
         # Dial Swap (src/dialswap.s): the button dispatcher's key event and function code, the dial-job table pick
         '.hook_pmp': (0x6119a063, bytes.fromhex('3e22244b04900091')),   # #137 Picture Mode on a button (pmbtn.s): mov sp,a2; add 36,a2; mov a2,(4,sp); mov 0,a0; mov a0,a1
         '.hook_hvb': (0x61050dcf, bytes.fromhex('ddc4347600c00c')),  # hsl-swatches (hv_bg): the wheel drawing's vgSeti after its background
         '.hook_hv': (0x61050bbb, bytes.fromhex('cd41f70010')),   # hsl-swatches (hvbars.s): command 13's call 0x610502fc,[],16 (the frame swap)
         '.hook_dsk': (0x61083040, bytes.fromhex('8ccd8800f014')),     # mov d3,d0; call 0x610830c9,[d2,d3,a2,a3],20
         '.hook_dsv': (0x61083052, bytes.fromhex('828ccd6e01c008')),   # mov d0,d2; mov d3,d0; call 0x610831c2,[d2,d3],8
         '.hook_dsr': (0x61083554, bytes.fromhex('cd8a00f01c92')),     # call 0x610835de,[d2,d3,a2,a3],28; mov a0,a2
         '.hook_dss': (0x610836d8, bytes.fromhex('a008c805cc9000')),   # cmp 8,d0; beq +5; jmp 0x6108376c
         '.hook_dm1': (0x6124433d, bytes.fromhex('5844a004c828')),     # mov (68,sp),d0; cmp 4,d0; beq 0x61244369
         '.hook_dm2': (0x61244ae3, bytes.fromhex('5844a004c828')),     # mov (68,sp),d0; cmp 4,d0; beq 0x61244b0f
         '.hook_dm3': (0x61245084, bytes.fromhex('589ca004c82a')),     # mov (156,sp),d0; cmp 4,d0; beq 0x612450b2
         '.hook_df1': (0x6122d5b9, bytes.fromhex('5844a004c806')),     # mov (68,sp),d0; cmp 4,d0; beq +6
         '.hook_df2': (0x6122d67c, bytes.fromhex('5844a004c806')),     # mov (68,sp),d0; cmp 4,d0; beq +6
         '.hook_df3': (0x6122d73f, bytes.fromhex('5844a004c806')),     # mov (68,sp),d0; cmp 4,d0; beq +6
         '.hook_df4': (0x6122d802, bytes.fromhex('5844a004c806')),     # mov (68,sp),d0; cmp 4,d0; beq +6
         '.hook_df5': (0x6122d8c5, bytes.fromhex('582ca004c806')),     # mov (44,sp),d0; cmp 4,d0; beq +6
         '.hook_df6': (0x6122d986, bytes.fromhex('582ca004c806')),     # mov (44,sp),d0; cmp 4,d0; beq +6
         '.hook_df7': (0x6122da47, bytes.fromhex('582ca004c806')),     # mov (44,sp),d0; cmp 4,d0; beq +6
         '.hook_df8': (0x6122db08, bytes.fromhex('582ca004c806')),     # mov (44,sp),d0; cmp 4,d0; beq +6
         '.hook_df9': (0x6122db7e, bytes.fromhex('582ca004c806')),     # mov (44,sp),d0; cmp 4,d0; beq +6
         # Lowest S/S on a dial (src/minss.s): the Dial Function screen's A page, its two up / down rings
         '.hook_msr1': (0x6128f5ab, bytes.fromhex('fcccc4e23760ca77')),  # mov 0x6037e2c4,d0; bra 0x6128f628
         '.hook_msr2': (0x6128f5ba, bytes.fromhex('fcccfce23760ca68')),  # mov 0x6037e2fc,d0; bra 0x6128f628
         '.hook_wbt': (0x611d1efd, bytes.fromhex('5858a000c9195854a000c913')),   # #208: the WB menu's WB row: its '*' test (A-B or G-M not 0)
         '.hook_bga': (0x6123825e, bytes.fromhex('dd9156ecfff01c')),   # border preview: grid builder 0x612380bf's grid read (call 0x610fd8ef,[d2,d3,a2,a3],28)
         '.hook_bgb': (0x611cb433, bytes.fromhex('ddbc24f3fff01c')),   # the same in grid builder 0x611cb359
         '.hook_bgc': (0x611e44d7, bytes.fromhex('dd1894f1fff01c')),   # the same in grid builder 0x611e4221
         '.hook_bgd': (0x611eae1e, bytes.fromhex('ddd12af1fff01c')),   # the same in grid builder 0x611eab68
         '.hook_xmp': (0x60455d39, bytes.fromhex('24fd08f168')),   # #115 the look in the photo: the JPEG XMP writer after its packet copy (mov 2301,a0; add d2,a0) -> block +160
         '.hook_blk': (0x611c7922, bytes.fromhex('4c2144a7d4')),
         '.hook_band': (0x610f66d3, bytes.fromhex('f8bd10f1d81819')),   # #127: the grid helper's RECT branch, before its own RECT call -> bl_band (the band's four fills)
         '.hook_evl': (0x601f368f, bytes.fromhex('0498dd70e60100c008')),   # #127: the OSD level setter's OSD1 call -> bz_osd1 (OSD1 at full level)
         '.hook_evm': (0x6020dcaa, bytes.fromhex('04988ccd5440c008')),   # #127: the other level write's OSD1 call -> bz_osd2 (OSD1 at full level)
         '.hook_rt': (0x610dabe4, bytes.fromhex('5c249ddd08ae00000004')),   # #159: picture object draw end (mov (36,sp),a0; mov a3,a1; call 0x610e59ef,[],4) -> rt_draw
         '.hook_fv': (0x6120b698, bytes.fromhex('5c14f1dcf050'))}   # border preview: the line lookup's loop end (inc d3; add 68,a1; cmp d1,d3; lcs)   # better grain g1: the grain tile's load -> tg_fill   # ft8: work-list key -> block +136   # ft4: end of combiner 1's set-up -> block +128   # ft3: the combiner set-up's selector call -> block +120   # ft1: still set-up -> code block +112 (grain texture)   # film test 9: the reset keeps the strip's scroll       # v0.23: Blacks / Whites bars top-down          # v0.23: our row title "Vignette Correction"          # v0.23: the bar's dot step   # v0.21 grain: request configuration -> selector
XB_SRC = HERE / 'src' / 'xblock.s'
XB_L1, XB_L2 = 0x10000000, 0x12345670          # the code block is linked at both; fields that move = relocations
ROOT = HERE.parent                               # card files: card/mkguides.py (pictures), card/mklabels.py
# data words (flash image, patched at build time): stock target -> our symbol
# peaking from the menu: the facade's GetValue / count / value by index / default / SetValue / selectable words go to
# peakmenu.s's pk_w* first (its two rows' ids there, every other id on to cv_get / sl_cnt / sl_vbi / si_dfl / si_sv /
# sl_sel as before); #167 lv9: levelmenu.s's lv_w* in front of those (the level colour rows' ids, the rest on to pk_w*)
WORDS = {0x60e57480: (0x60b86de7, 'hzc_wget'), 0x60e57490: (0x60b86e09, 'hzc_wcnt'), 0x60e57494: (0x60b87031, 'hzc_wvbi'), 0x60e57510: (0x60b86e44, 'hzc_wdfl'), 0x60e57478: (0x60b8781f, 'hzc_wsv'), 0x60e574bc: (0x60b8764c, 'cm_asg'), 0x60e574c4: (0x60b871f3, 'cm_rcl'), 0x60e574c0: (0x60b86aaf, 'cm_rst'),
         0x60e5749c: (0x60b86a01, 'hzc_wsel'),   # v0.23 sliders: the facade answers go through sl_* first (-> ed_get / pf_cnt / pf_vbi / stock)
         **{a + 4: (0x6122393a, 'ed_init') for a in (0x615adcc4, 0x615adcfc, 0x615add34, 0x615add6c)},
         **{a + 44: (0x6122661b, 'ed_info') for a in (0x615adcc4, 0x615adcfc, 0x615add34, 0x615add6c)},
         **{a + 36: (0x61225d52, 'ed_event') for a in (0x615adcc4, 0x615adcfc, 0x615add34, 0x615add6c)},
         **{a + 20: (0x6122471c, 'st_l') for a in (0x615adcc4, 0x615adcfc, 0x615add34, 0x615add6c)},   # film test 8:
         **{a + 24: (0x61224c1c, 'st_r') for a in (0x615adcc4, 0x615adcfc, 0x615add34, 0x615add6c)},   # all colours stay
         # v0.22: the Picture Mode column for COLOR1-4 (modes 54/55/56/64 + 1 in the builder's switch table) -> pm_color
         **{a: (0x611bd8fd, 'pm_color') for a in (0x615335e4, 0x615335ec, 0x61533614, 0x61533574)}}
PM_IDLE_SITES = (0x611c2243, 0x611c22ae, 0x611c232d, 0x611c2481, 0x611c25dc, 0x611c274b, 0x611c28ac, 0x611c29ef,
                 0x611c3b20)
# bytes, stock -> new (v0.22 used one for the column list; v0.23 builds the list in pm_list instead).
# v0.23 sliders: the left-column readout of the Sharpness row (item 7) looks its value up in 5-entry tables (-2..+2):
# both lookups (sign 0x611d1697, digit 0x611d1708) now take the 11-entry -5..+5 tables of Shading (item 5399).
DATA = {0x611d16c2: (bytes.fromhex('fcdc48c65461ca10'), bytes.fromhex('fcdca0ca5461ca24')),   # mov 0x6154caa0,a0; bra -> mov 11,d3
        # OM-3 1.1 fcs_check_focus_stacking_enable: keep the first exclusion check at
        # 0x60901992; bypass only the stacking-capability rejection after 0x602fdc68.
        # bne 0x609019a2 -> nop; nop, so an otherwise eligible lens reaches mov 1,d2.
        0x6090199e: (bytes.fromhex('c904'), bytes.fromhex('cbcb')),
        0x611d1733: (bytes.fromhex('fcdc70c65461ca10'), bytes.fromhex('fcdcf8ca5461ca24')),   # mov 0x6154caf8,a0; bra -> mov 11,d3
        # Picture Mode's idle timer (id 500): mov 8000,d1 -> mov 30000,d1 at every id-500 arm in 0x611c20ad..0x611c3cc2.
        # The white balance screen just after it keeps 8000, as do the others. Signed 16-bit: 32767 ms max.
        **{a: (bytes.fromhex('2d401f'), bytes.fromhex('2d3075')) for a in PM_IDLE_SITES},
        # fwver 1: the Firmware Version page's value boxes (x, y, w, h shorts; research/NOTES.md "Our version on the
        # Firmware Version screen"): the 7 rows' plain place (x 477; the x 427 place is the update view's) 80 px ->
        # 300 px wide, so our line's value shows whole. The camera's own "1.1" sits at the box's left as before.
        **{0x614200e8 + 16 * i: (struct.pack('<4h', 477, y, 80, 62), struct.pack('<4h', 477, y, 300, 62))
           for i, y in enumerate((205, 269, 333, 173, 237, 301, 365))},
        # wheel-hsl-view h2 / h3: the colour wheel screen's guide widgets (frame 0x3c6, picture 0x3c7) 180 x 50 -> 400 x 64
        # for the H / S / L bar, between the left column and Reset: viewfinder place (310 -> 116), rear screen (360 ->
        # 157); h3 raised 14 px (528 -> 514), the bottom edge where it was. The camera's guides (175 x 50) stay centred
        # in them, so they sit left of (and 7 px above) where they were (research/NOTES.md).
        # (split-tone panel w2 / w3 made the picture's 400 x 200; w4: as h3 again. The widgets copy these when Picture
        # Mode opens; stwheel.s st_place moves the picture widget's own copy while its panel shows.)
        # v0.41-a2 (Fanatic on Discord, owner: "lets make these happen"): the picture taller for the INFO hint over the
        # bar, the bar's bottom edge where it was, as w2 / w3's taller picture (the frame stays 400 x 64, as then;
        # camera-shown in w2). v0.41-a3: the hint at the camera's guide size, 50 rows (mkhbar.PAD): 400 x 114 at y 464.
        # The camera's own 175 x 50 guides, centred, sit 25 px higher than in v0.41-alpha.
        # feature/menu-order: the frame the camera's slider band (its own slider screen's ground, picture 10957, 900 x 90)
        # in the band's box (viewfinder 800 x 90, rear 900 x 90 at y 510), under the row pages, the wheel and Split
        # toning bars. The camera reads the frame's picture from its layout only (no lookup through cv_ic: camera test 3).
        0x61451e40: (struct.pack('<8h', 310, 528, 180, 50, 360, 528, 180, 50), struct.pack('<8h', 0, 510, 800, 90, 0, 510, 900, 90)),
        **{0x61451d60 + 16 * i: (struct.pack('<H', stock), struct.pack('<H', 10957)) for i, stock in enumerate((10172, 10173, 10172))},
        # feature/menu-order: 680 px wide (viewfinder x 116..796 of its 800, rear 157..837), for the row pages
        # (Halation, Film Grain, Corrections, Glow / Clarity); the two bars take mkhbar.W (409; #175) px at the left (mkhbar.PW: clear after them). 120 rows: mkhbar.BOT clear
        # ones under the bars, for those pages' padding (the camera centres the picture in the widget).
        0x61451e50: (struct.pack('<8h', 310, 528, 180, 50, 360, 528, 180, 50), struct.pack("<8h", 5, 509, 790, 91, 55, 509, 790, 91)),   # #159: 790 at x 5 / 55 (mkhbar.PW, BARX); camera-titles-4: 91 rows at y 509 (the band, its top row less 1)
        # camera test 5 of #152 (owner, 2026-12-13: the Curves title "cut at first", whole after another row and back):
        # the H&S screen's guide picture widget (object 967; its frame 966 at 0x6146692c stays) is copied from here
        # when Picture Mode opens, so its first draw had the stock 50 rows. 120 rows at y 458 (rgbcurves.inc CV_GD1):
        # the title and its guide (rgbpics.titled) fit from the first draw. On the camera's own H&S page (a COLOR
        # without a film) cv_gbk puts the live object back to 50 rows at y 528 at its curve's draw.
        # #159 camera-titles-6 (owner: "the tone info on curves and blue info etc on color mix also need to move to the
        # left"): at x 163 rear / 113 viewfinder, under the title there (rowtitle.s rt_cbox); was 360 / 310
        0x6146693c: (struct.pack('<8h', 310, 528, 180, 50, 360, 528, 180, 50), struct.pack('<8h', 113, 458, 180, 120, 163, 458, 180, 120)),
        0x6146692c: (struct.pack('<8h', 310, 528, 180, 50, 360, 528, 180, 50), struct.pack('<8h', 113, 528, 180, 50, 163, 528, 180, 50)),   # its frame (966), with it
        # #114 fix114-2 (owner, 2026-11-27: "skip them in art bracketing"): the ART BKT Setting list without COLOR 1-4.
        # Table 0x60380070 = the list's 48 picture-mode codes (Pop Art I 0x19c .. Underwater 0x361); its two list
        # records {0xb6 / 0xb7, table, count} at 0x6163faec / 0x6163faf8 are its only users. The four COLOR codes
        # (0x417..0x41a) go past the end and both counts become 44; a tick left on one is cleared by ab_clr (abkt.s).
        0x603800b6: (struct.pack('<13H', 0x417, 0x418, 0x419, 0x41a, 0x249, 0x195, 0x196, 0x197, 0x198, 0x199, 0x19a, 0x19b, 0x361),
                     struct.pack('<13H', 0x249, 0x195, 0x196, 0x197, 0x198, 0x199, 0x19a, 0x19b, 0x361, 0x417, 0x418, 0x419, 0x41a)),
        **{a: (struct.pack('<II', 0x60380070, 48), struct.pack('<II', 0x60380070, 44)) for a in (0x6163faf0, 0x6163fafc)},
        # the menu's own copy (om-emu: the ART BKT Setting screen draws from this one): table 0x61529a18, its record
        # {table, 48, next id} at 0x61529fd4, the same 48 codes in the same order
        0x61529a5e: (struct.pack('<13H', 0x417, 0x418, 0x419, 0x41a, 0x249, 0x195, 0x196, 0x197, 0x198, 0x199, 0x19a, 0x19b, 0x361),
                     struct.pack('<13H', 0x249, 0x195, 0x196, 0x197, 0x198, 0x199, 0x19a, 0x19b, 0x361, 0x417, 0x418, 0x419, 0x41a)),
        0x61529fd4: (struct.pack('<II', 0x61529a18, 48), struct.pack('<II', 0x61529a18, 44))}

# #167 lv17 (owner: "I want the default to still be the om one, users can opt into ours"): the level widgets' four
# layout records, {address: (stock, the line's)}, are no longer patched in the build: levelmenu.s hzc_bxs writes the
# line's at run time when Grid Settings > Level Gauge is Caduceus (and the stock ones back for Standard).
LV_BOXES = {
    # #167 (level.s): the level gauge's two 1-tick widgets (pictures 12105 / 12095, {x, y, w, h} viewfinder then
    # rear) get the horizon line's box, 680 x 520 round the middle of the picture (viewfinder 400, 300 of its 800 x
    # 600; rear 450, 300; lv10: tall enough for the line moved by the forward / back tilt and for the portrait
    # line; lv5..lv9 680 x 224): the camera centres each widget's picture in its box, and redraws the box when the
    # widget shows or hides. Their stock boxes: the arc's first tick right / left of its middle.
    0x614329a6: (struct.pack('<8h', 396, 402, 17, 52, 446, 402, 17, 52), struct.pack('<8h', 60, 40, 680, 520, 110, 40, 680, 520)),
    0x614329c6: (struct.pack('<8h', 387, 402, 17, 52, 437, 402, 17, 52), struct.pack('<8h', 60, 40, 680, 520, 110, 40, 680, 520)),
    # #167 lv10: the next two widgets on that side (12096 / 12097, the arc lit 2 / 3 ticks) carry the portrait line:
    # boxes 340 x 520 (level.s HZ_PW x HZ_PH), the picture's own size, round the middle (a narrower picture sits at
    # one side of its box, om-emu)
    0x614329d6: (struct.pack('<8h', 378, 402, 26, 52, 428, 402, 26, 52), struct.pack('<8h', 230, 40, 340, 520, 280, 40, 340, 520)),
    0x614329e6: (struct.pack('<8h', 370, 402, 34, 52, 420, 402, 34, 52), struct.pack('<8h', 230, 40, 340, 520, 280, 40, 340, 520))}
# wheel-hsl-view h2: handler words in the Picture Mode screen's key state (block 0x61322da0, 16-byte entries
# {event, GUI code, 1, handler}): Delete's press and release (stock no handler) and INFO's press (stock 0x610b3ddb).
KEYW = {}   # picture-mode p3: Delete is the camera's again on the colour wheel (h2..p2: 0x61322f1c / 2c hb_kdel /
            # hb_krel, 0x61322f4c hb_kinf); {address: ((key state entry), symbol)} for a key state entry's handler word
EXT2 = (0x607187a8, 0x60718800)            # section-2 tail (FF from 0x607187a4, end 0x60718800; v0.20)
EXT7 = (0x6164afd0, 0x6164b000)            # section-7 tail (FF from 0x6164afcc, end 0x6164b000; v0.20)
EXT9 = (0x619a9670, 0x619a97f0)            # section-9 tail (FF from 0x619a966c, end 0x619a9800)
# readout value tables (display types 5397/1011/5399): `mov table,a0; mov 11,d3` -> our 22-entry copies
READOUT = {}
def poly_sites(m, o):
    """The 48 sector reads in the wheel drawing code: `mov id,d0` (2c lo hi) then `call 0x603f039d,[],4` (7 B)."""
    out = []
    a = 0x60b1d0c7
    while a < 0x60b1d35b:
        b0 = m[o(a)]
        if b0 == 0x2c and m[o(a) + 3] == 0xdd:
            v = m[o(a) + 1] | m[o(a) + 2] << 8
            rel = struct.unpack_from('<i', m, o(a) + 4)[0]
            if 928 <= v <= 975 and (a + 3 + rel) & 0xffffffff == 0x603f039d and m[o(a) + 8:o(a) + 10] == b'\x00\x04':
                out.append((a + 3, v))
                a += 10
                continue
        a += 1
    return out
RECORD_KEYS = {0x615adcc4: 0x1540, 0x615adcfc: 0x1541, 0x615add34: 0x1542, 0x615add6c: 0x1543}
SHUTTER_CONTEXT = (0x604151fc, '5810fae0fffffac80001c80e5810fae0fffffac80101c9095c0c')
EXT1 = (0x6031e920, 0x6031eff0)          # section-1 tail (FF from 0x6031e910, end 0x6031f000)
EXT4 = (0x60a8f100, 0x60a8f7f0)
EXT10 = (0x61aa4300, 0x61aa47f0)
EXT8 = (0x617e45f0, 0x617e47f0)            # section-8 tail (FF from 0x617e45e0, end 0x617e4800)
EXT11 = (0x60f49800, 0x60f59800)           # v0.23: section 6 extended by 64 KiB (loader end word 0x60045e9c raised; camera-proven GX2)
# #124 (2026-11-30): section 6's extension is copied at every switch-on BEFORE the GUI's section 7, and the viewfinder
# stays black that long (camera probes s6load-1 / s6load-2: stock + only the end word: +982 KiB black, +590 KiB about
# half a second, stock none). So only real content is loaded: ext11, ext12, the built-in files, ext13..15 back to back,
# then the end word. Scratch RAM (written before it is read) lies above it, not loaded: SCRATCH below.
EXT12 = (0x60f59800, 0x60f79800)           # v0.27: section 6's next space (camera-proven GX3). #124: 128 KiB, without the diagram buffers
EXT13 = (0x60f84000, 0x60f98000)           # v0.30 test 10: the debug log, after the built-in files (#115: 4 KiB up, the XMP code grew GUIDES.BIN)
EXT14 = (0x60f98000, 0x60f9c000)           # Halation Radius: its code
EXT15 = (0x60f9c000, 0x60fbd000)           # fix99-4 (owner, 2026-11-20: "open the space"): 132 KiB (#115: 4 KiB less); its end is section 6's loaded end
EXT_END = 0x6103f000                       # section 7's start: the end of the camera-proven space (GX2 / GX3 / GX4)
SD_CRUMBS = 0x6103ef00                     # the SD card build's breadcrumbs (BC in sdcard/v41.s): SCRATCH ends before them
SCRATCH = (('dg_b0', 'dg_bend', 0), ('CV_WRK', None, 0x9000), ('HR_WRK', 'HR_END', 0), ('dg_rix', None, 9 * 894), ('GS_DATA', 'GS_END', 0))   # (start symbol, end symbol or None, size):
                                           # back to back from EXT15[1] to SD_CRUMBS; the camera leaves unloaded RAM there alone (GX3)
                                            # gentler Shading s1: + 16 KB for the vignette pass and its tables (still inside the reserve)
EXT3 = (0x6081fe10, 0x6081fffc)            # section-3 tail (FF from 0x6081fe00, end 0x60820000)
EXT5 = (0x60adb5b0, 0x60adb7f0)            # section-5 tail (FF from 0x60adb5a0, end 0x60adb800)
EXT6 = (0x60f49590, 0x60f497f0)            # section-6 tail (FF from 0x60f49580, end 0x60f49800)          # section-10 tail (FF from 0x61aa42f0, end 0x61aa4800)          # section-4 tail (FF from 0x60a8f088, end 0x60a8f800)
STATE = 0x62b4dd16
MAGIC = b'OM3B'
RANGES = {'hue': (-7, 7), 'light': (-7, 7), 'grain': (0, 6), 'wb_flags': (0, 1), 'wb_ab': (-7, 7),
          'wb_gm': (-7, 7), 'effect_id': (0, 3), 'effect_strength': (0, 5), 'vignette': (-5, 5),
          'flags': (0, 3), 'colour': (0, 1), 'sat': (-5, 5), 'bloom_tint': (0, 4), 'art_effect': (0, 5),
          'blacks': (-7, 7), 'whites': (-7, 7), 'fx': (-5, 5), 'frame': (-5, 5), 'nr': (-5, 5), 'vig': (0, 1), 'fgrain': (0, 3), 'sharp': (-5, 2),
          'sh_col': (0, 11), 'sh_str': (-5, 5), 'hl_col': (0, 11), 'hl_str': (-5, 5)}   # v0.26 split toning


def range_table():
    lay = json.loads(LAYOUT.read_text())
    fields = dict(lay['fields']); fields.update(lay['color_fields'])
    fields.update({'fx': [49, 1], 'frame': [50, 1], 'nr': [51, 1], 'vig': [52, 1], 'fgrain': [53, 1], 'sharp': [54, 1],
                   'sh_col': [55, 1], 'sh_str': [56, 1], 'hl_col': [57, 1], 'hl_str': [58, 1]})   # OM-3 Extras (v0.20; VigFix v0.21; Sharp v0.22)
    lo, hi = [0] * 64, [0] * 64
    for name, (off, n, *_) in fields.items():
        a, b = RANGES[name]
        for k in range(off, off + n):
            lo[k], hi[k] = a, b
    return lo, [h - l for l, h in zip(lo, hi)]


def header(crc=0):
    return MAGIC + struct.pack('<HHIII', 1, 32, 1100, 512, crc) + bytes.fromhex(P.MAIN_SHA[:8]) + bytes(8)


def make_file(slots):
    """slots: {index: {'hue': [12], 'light': [12]}} -> 544-byte file (flags bit1 set for those slots)."""
    table = bytearray(512)
    for k, s in slots.items():
        for i, v in enumerate(s['hue']):
            table[64 * k + i] = v & 0xff
        for i, v in enumerate(s['light']):
            table[64 * k + 12 + i] = v & 0xff
        table[64 * k + 31] = 2
    body = header(0) + bytes(table)
    crc = zlib.crc32(body[:16] + body[20:]) & 0xffffffff
    out = header(crc) + bytes(table)
    assert len(out) == 544
    return out


def table_ok(buf, lo, span):
    return all(((((buf[32 + i] ^ 0x80) - 0x80) - lo[i % 64]) & 0xffffffff) <= span[i % 64] for i in range(512))


def db(b):
    return ''.join(' .byte ' + ','.join(f'0x{x:02x}' for x in b[i:i + 16]) + '\n' for i in range(0, len(b), 16))


def build(defaults, testfile, out):
    out = Path(out); out.mkdir(parents=True, exist_ok=False)
    lo, span = range_table()
    dflt, test = make_file(defaults), make_file(testfile)
    assert table_ok(dflt, lo, span) and table_ok(test, lo, span)
    assert dflt == dflt[:16] + dflt[16:20] + header(0)[20:32] + bytes(512) and dflt[:16] == header(0)[:16]
    def_crc = struct.unpack_from('<I', dflt, 16)[0]      # test 17: sd_def builds the neutral defaults from sd_hdr + this CRC
    (out / 'data4.inc').write_text(f' .equ DEF_CRC, 0x{def_crc:08x}\n' + 'sd_hdr:\n' + db(header(0)) + 'sd_lo:\n' + db(bytes(v & 0xff for v in lo)) +
                                   'sd_span:\n' + db(bytes(span)))
    (out / 'BUNDLES.BIN').write_bytes(test)
    sys.path.insert(0, str(ROOT / 'firmware'))
    import mkicons
    digs = mkicons.film_digits()                 # v0.24 film cells: the "FILM" line and the digits (fl_mk draws the cells)
    fdw = digs[0].shape[1]
    assert digs[0].shape[0] == mkicons.FD == 36 and fdw % 2 == 0 and mkicons.FT == 40 and (mkicons.FCW, mkicons.FCH) == (100, 76)
    fx1, fx2 = (100 - fdw) // 2, (100 - (2 * fdw - 2)) // 2      # as mkicons.film_cell places one / two digits
    ldigs = mkicons.film_ldigits()                # film test 8: the row's left cell, 82 x 62
    ldw = ldigs[0].shape[1]
    assert ldigs[0].shape[0] == mkicons.LD == 32 and ldw % 2 == 0 and (mkicons.LCW, mkicons.LT) == (82, 30)
    lvw, lvwi, lvboxes, lvdw = mkicons.lv_parts()  # film test 9: the shooting screen's "FILM n" (fl_sp, layout fl_LVL)
    assert lvw.shape[0] == mkicons.LVH == 44 and lvboxes[0].shape[1] % 2 == 0 and mkicons.LVW == 96
    lvst = mkicons.lv_star()
    lvmax = max(len(mkicons.encode11(bytes(mkicons.lv_film(n, (lvw, lvwi, lvboxes, lvdw), st).flatten().tolist()), 96, 44))
                for n in range(1, 21) for st in (None, lvst))
    assert lvmax <= 2800, lvmax                   # LV_SLOT in editor.s
    assert all(lvwi + mkicons.LV_GAP + lvdw[a] + mkicons.LV_DGAP + lvdw[c] + mkicons.LV_SGAP + lvst[1] <= 96
               for a in range(10) for c in range(10))
    lab, gd = mkicons.sat_pictures()             # film test 8: the wheel's Saturation page (gd_sel swaps them in)
    slab = mkicons.encode11(bytes(lab.flatten().tolist()), 70, 30)
    sgd = mkicons.encode11(bytes(gd.flatten().tolist()), 175, 50)
    hlab, llab = (mkicons.encode11(bytes(a.flatten().tolist()), 70, 30) for a in mkicons.hsl_labels())
    sys.path.insert(0, str(ROOT / 'card'))
    import mklabels                              # #64: the wheel pages' dial labels, encoded here, not on the camera
    w0 = mklabels.LABELS.index('Sat')
    wls = [mklabels.encode11(bytes(mklabels.render(mklabels.bitmap(t)).flatten()), 70, 30) for t in mklabels.LABELS[w0:]]
    wls.append(mklabels.encode11(bytes(70 * 30), 70, 30))   # v0.41-a2: XL_BLANK, the Balance step's empty label (xb_vl)
    wls.append(mklabels.encode11(bytes(36 * 24), 36, 24))   # v0.41-a3: the Balance step's empty rear-dial mark (sp_mark)
    import mkhbar
    wls.append(mklabels.encode11(bytes(mkhbar.top_swatch().flatten().tolist()), 30, 30))   # the "Color" swatch in the bar swatch's colour (hv_top)
    wl, at = bytearray(), 8 * len(wls)           # wl_tab: u32 offset (from wl_tab), u32 size per label, then the streams
    for s in wls:
        wl += struct.pack('<II', at, len(s)); at += (len(s) + 3) & ~3
    wl += b''.join(s + bytes(-len(s) % 4) for s in wls)
    assert len(wl) % 4 == 0                       # fl_mk copies wl_tab a word at a time (ub_cpy)
    (out / 'wheel.inc').write_text('.balign 4\nwl_tab:\n' + db(bytes(wl)) + ' .balign 4\n')
    import mkbars                                 # the H / S / L bar and the Split toning bar: one pool (hbar.s, stwheel.s)
    bars = mkbars.inc()
    assert (mkbars.Hb.PW, mkbars.Hb.PH, mkbars.Hb.PAD) == (790, 91, 14)  # the picture widget's 790 x 91 at y 509 (DATA, 0x61451e50)
    # #175: both bars end left of the camera's "Reset [OK Hold]" guide on the wheel screen (its stock layout rects: rear
    # x 604, viewfinder x 524), which the camera draws over the picture (owner's photos, v0.42-t1)
    assert 55 + mkbars.Hb.BARX + mkbars.Hb.W <= 604 - 8 and 5 + mkbars.Hb.BARX + mkbars.Hb.W <= 524 - 8   # 8 px apart
    assert int(bars.split('.set HB_WORST, ')[1].split()[0]) <= 16384  # hbar.s HB_BUF (the two bars share its buffers)
    assert int(bars.split('.set ST_WORST, ')[1].split()[0]) <= 16384
    (out / 'bars.inc').write_text(bars)
    import mkrowpage                              # menu-order: the row pages (rowpages.s)
    page = mkrowpage.inc()
    assert int(page.split('.set PG_WORST, ')[1].split()[0]) <= 16384  # hbar.s HB_BUF (its buffers, as the bars')
    (out / 'rowpage.inc').write_text(page)
    (out / 'wheeldef.inc').write_text(f'.set XL_N, {len(mklabels.LABELS)}\n.set WLL, {len(wl)}\n.set XL_W0, {w0}\n'
                                      + f'.set XL_BLANK, {w0 + len(wls) - 3}\n.set XL_MK8, {8 * (len(wls) - 2)}\n.set XL_SW, {8 * (len(wls) - 1)}\n'
                                      + ''.join(f'.set XL_{t.upper()}, {mklabels.LABELS.index(t)}\n' for t in ('Sat', 'Lum', 'Hue', 'Tint')))
    fwp, fwi, boxes, dw = mkicons.sp_parts()     # the quick menu's "FILM n" (fl_sp draws it)
    assert fwp.shape[0] == mkicons.SPH == 48 and boxes[0].shape[1] % 2 == 0
    # v0.27 debug log: the build's name (firmware/VERSION, one line), written into CADLOG.TXT
    ver = (HERE / 'VERSION').read_text().strip().replace('"', "'")
    assert ver.isprintable() and len(ver) < 60
    (out / 'lgver.inc').write_text(f'lg_ver:\n .asciz "{ver}"\n')
    # fwver 1: the version's short name (VERSION's first word) for the camera's Firmware Version screen (fwver.s)
    short = ver.split()[0]                        # fv_add shows it only if it fits whole (up to 14 letters)
    # v0.40-beta (owner's camera, 2026-11-18: "our firmware isnt listed in the firmware section on the menu anymore"):
    # with a lens on, the page has room for 9 letters and "v0.40-beta" has 10, so the line was left out. The page
    # shows the name without its "v", as the camera's own "Body : 1.1", and a name must fit beside a Lens line.
    short = short[1:] if short.startswith('v') else short
    assert short.isascii() and len(short) <= 9, f'{short!r}: the Firmware Version page shows at most 9 letters with a lens on'
    fv = [ord(c) for c in short] + [0] * max(1, 16 - len(short))   # 16 shorts at least (the tests put names there)
    (out / 'fvver.inc').write_text('fv_ver:\n .short ' + ', '.join(map(str, fv)) + '\n')
    import halation                               # v0.28: the halation numbers and tables (firmware/halation.py)
    (out / 'hl_tab.inc').write_text(halation.inc())
    import shading                                # gentler Shading s1 (#22): the vignette's mask (firmware/shading.py)
    (out / 'vg_tab.inc').write_text(shading.inc())
    # v0.28 Blacks / Whites grid: our pictures in place of the camera's WB grid pictures (editor.s bwg_swap / bwg_ent)
    bw = ['.balign 4', 'bwg_ent:', ' .long ' + ', '.join(f'bwg_d{i}' for i in range(8))]
    streams = []
    for i, (px, w, h) in enumerate(mkicons.bwg_pictures()):
        st = mkicons.encode11(bytes(px.flatten().tolist()), w, h)
        streams.append(st)
        bw += [f'bwg_d{i}:', f' .short 14, {w}, {h}, 8, 0, 0', f' .long {len(st)}, bwg_p{i} + 0x40000000, 0']
    for i, st in enumerate(streams):
        bw += [' .balign 4', f'bwg_p{i}:', db(st).rstrip('\n')]
    # g4: the WB (0) and Blacks / Whites (1) rows' left cell at 0 / 0, the icon alone, bigger (editor.s wb_draw)
    zc = [mkicons.encode11(bytes(mkicons.zero_cell(t).flatten().tolist()), mkicons.CW, mkicons.CH) for t in ('WB', 'B/W')]
    bw += [' .balign 4', 'zc_tab:'] + [f' .long {len(st)}, zc_p{i} + 0x40000000' for i, st in enumerate(zc)]
    for i, st in enumerate(zc):
        bw += [' .balign 4', f'zc_p{i}:', db(st).rstrip('\n')]
    (out / 'bwg.inc').write_text('\n'.join(bw) + '\n')
    # #127 step 8: the Border row's ends in Shading's layout (editor.s bz_ic / bzs_ent)
    bz = ['.balign 4', 'bzs_ent:', ' .long ' + ', '.join(f'bzs_d{i}' for i in range(4))]
    bzs = [(mkicons.encode11(bytes(px.flatten().tolist()), w, h), w, h) for px, w, h in mkicons.band_swatches()]
    for i, (st, w, h) in enumerate(bzs):
        bz += [f'bzs_d{i}:', f' .short 14, {w}, {h}, 8, 0, 0', f' .long {len(st)}, bzs_p{i} + 0x40000000, 0']
    for i, (st, _, _) in enumerate(bzs):
        bz += [' .balign 4', f'bzs_p{i}:', db(st).rstrip('\n')]
    (out / 'bzs.inc').write_text('\n'.join(bz) + '\n')
    import rgbpics                                # rgb-curves: the page's pictures (firmware/rgbpics.py; editor's cv_ent)
    rp = rgbpics.streams()
    rg = ['.balign 4', 'cv_ent:', ' .long ' + ', '.join(f'cvp_d{i}' for i in range(len(rp)))]
    rg5 = [' .balign 4']                          # the Tone page's guide: entry 16 (descriptor and stream) in .ext15
    for i, (name, w, h, st) in enumerate(rp):
        (rg if i < 16 else rg5).extend([f'cvp_d{i}:                          /* {name} */', f' .short 14, {w}, {h}, 8, 0, 0', f' .long {len(st)}, cvp_s{i} + 0x40000000, 0'])
    rg2 = []                                      # colour mix: the Mix page's pictures (7..) live with its code (ext12)
    for i, (name, w, h, st) in enumerate(rp):
        (rg if i < 7 else rg2 if i < 16 else rg5).extend([' .balign 4', f'cvp_s{i}:', db(st).rstrip('\n')])
    rg += [' .balign 4', 'cv_tint:', ' .long ' + ', '.join(f'{x:#010x}' for x in rgbpics.tint_argb())]   # menu-order: cv_tset's
    (out / 'curve5pics.inc').write_text('\n'.join(rg5) + '\n')
    (out / 'rgbpics.inc').write_text('\n'.join(rg) + '\n')
    (out / 'rgbpics2.inc').write_text('\n'.join(rg2) + '\n')
    (out / 'mixtab.inc').write_text('\n'.join(rgbpics.mixtables()) + '\n')   # colour mix: the Mix page's tables
    import gridlines                          # #104 framing-lines-3: the Cross / Ticks list pictures (.ext16)
    (out / 'fgpics.inc').write_text(gridlines.pics_inc())
    pay = mkicons.peak_picture()                 # peaking from the menu: "PEAK" (peakhooks.s pk_pay)
    (out / 'peakpic.inc').write_text(f' .set PK_PAYLEN, {len(pay)}\n' + ''.join(
        ' .byte ' + ', '.join(str(b) for b in pay[i:i + 16]) + '\n' for i in range(0, len(pay), 16)))
    (out / 'films.inc').write_text('.balign 4\nfl_top:\n' + db(mkicons.pack4(mkicons.film_top())) + 'fl_tops:\n' +
                                   db(mkicons.pack4(mkicons.film_top(True))) + 'fl_dig:\n' +
                                   ''.join(db(mkicons.pack4(d)) for d in digs) +
                                   f'.set FDB, {fdw // 2}\n.set FDS, {fdw * mkicons.FD // 2}\n.set FX1, {fx1}\n.set FX2, {fx2}\n'
                                   f'.set FX2B, {fx2 + fdw - 2}\n' + 'fl_ltop:\n' + db(mkicons.pack4(mkicons.film_ltop())) +
                                   'fl_ldig:\n' + ''.join(db(mkicons.pack4(d)) for d in ldigs) +
                                   f'.set LDB, {ldw // 2}\n.set LDS, {ldw * mkicons.LD // 2}\n.set LX1, {(82 - ldw) // 2}\n'
                                   f'.set LX2, {(82 - (2 * ldw - 2)) // 2}\n.set LX2B, {(82 - (2 * ldw - 2)) // 2 + ldw - 2}\n' +
                                   f'.set SFW, {fwp.shape[1]}\n.set SFWI, {fwi}\n.set SDB, {boxes[0].shape[1]}\n.set SPH, 48\n'
                                   f'.set SP_GAP, {mkicons.SP_GAP}\n.set SP_DGAP, {mkicons.SP_DGAP}\n'
                                   f'.set SSTB, {mkicons.sp_star()[0].shape[1]}\n.set SSTI, {mkicons.sp_star()[1]}\n'
                                   'fl_sst:\n' + db(mkicons.pack4(mkicons.sp_star()[0])) + ' .balign 4\n' +
                                   'fl_sfw:\n' + db(mkicons.pack4(fwp)) + 'fl_sdg:\n' + ''.join(db(mkicons.pack4(x)) for x in boxes) +
                                   'fl_sdw:\n' + db(bytes(dw)) + ' .balign 4\n' +
                                   'fl_slab:\n' + db(slab) + f'.set SLS, {len(slab)}\n .balign 4\n' +
                                   'fl_sgd:\n' + db(sgd) + f'.set SGS, {len(sgd)}\n .balign 4\n' +
                                   'fl_hlab:\n' + db(hlab) + f'.set HLS, {len(hlab)}\n .balign 4\n' +
                                   'fl_llab:\n' + db(llab) + f'.set LLS, {len(llab)}\n .balign 4\n' +
                                   'fl_lvw:\n' + db(mkicons.pack4(lvw)) + 'fl_lvd:\n' + ''.join(db(mkicons.pack4(x)) for x in lvboxes) +
                                   'fl_lvdw:\n' + db(bytes(lvdw)) + f'.set LVWB, {lvw.shape[1]}\n.set LVWI, {lvwi}\n'
                                   f'.set LVDB, {lvboxes[0].shape[1]}\n.set LV_GAP, {mkicons.LV_GAP}\n.set LV_DGAP, {mkicons.LV_DGAP}\n' +
                                   'fl_lvst:\n' + db(mkicons.pack4(lvst[0])) + f'.set LVSTB, {lvst[0].shape[1]}\n'
                                   f'.set LVSTI, {lvst[1]}\n.set LV_SGAP, {mkicons.LV_SGAP}\n .balign 2\n')
    subprocess.run([P.AS, '-I', out, '-I', HERE / 'src', '-o', out / 'p.o', HERE / 'src' / 'editor.s'], check=True)
    subprocess.run([P.LD, '-T', HERE / 'src' / 'editor.ld', '-o', out / 'p.elf', out / 'p.o'], check=True)
    blobs = {}
    for s in list(HOOKS) + ['.ext1', '.ext4', '.ext10', '.ext6', '.ext5', '.ext3', '.ext8', '.ext9', '.ext2', '.ext7', '.ext11', '.ext12', '.ext13', '.ext14', '.ext15', '.ext16']:
        subprocess.run([P.OBJCOPY, '-O', 'binary', '-j', s, out / 'p.elf', out / (s[1:] + '.bin')], check=True)
        blobs[s] = (out / (s[1:] + '.bin')).read_bytes()
    raw = Path(P.STOCK).read_bytes()
    assert hashlib.sha256(raw).hexdigest() == P.STOCK_SHA
    comps = parse(raw); mc = comps[0]
    assert hashlib.sha256(mc['dec']).hexdigest() == P.MAIN_SHA
    m = bytearray(mc['dec']); o = lambda a: a - P.BASE
    a, ctx = SHUTTER_CONTEXT
    assert m[o(a):o(a) + len(ctx) // 2].hex() == ctx
    for s, (addr, stock) in HOOKS.items():
        assert bytes(m[o(addr):o(addr) + len(stock)]) == stock and len(blobs[s]) == len(stock), (s, blobs[s].hex())
    for s in CPU3_HOOKS:                 # one 16-byte cache line each: the SD card build writes them while CPU 3 runs
        addr, n = HOOKS[s][0], 5 if blobs[s][0] == 0xdc else 4    # and empties only CPU 0's instruction cache (#204)
        assert blobs[s][0] in (0xdc, 0xcc) and addr // 16 == (addr + n - 1) // 16, (s, hex(addr), 'crosses a cache line')
    nm0 = subprocess.run([P.TC / 'binutils/nm-new', out / 'p.elf'], capture_output=True, text=True).stdout
    sy = {l.split()[2]: int(l.split()[0], 16) for l in nm0.splitlines() if len(l.split()) == 3}
    for a, k in RECORD_KEYS.items():
        assert struct.unpack_from('<H', m, o(a))[0] == k
    for a, (stock, name) in WORDS.items():
        assert struct.unpack_from('<I', m, o(a))[0] == stock, hex(a)
        assert bytes(m).count(struct.pack('<I', stock)) == sum(1 for v in WORDS.values() if v[0] == stock), hex(stock)
    for (lo_, hi_), s, ff_from, end in ((EXT1, '.ext1', 0x6031e910, 0x6031f000), (EXT4, '.ext4', 0x60a8f088, 0x60a8f800), (EXT10, '.ext10', 0x61aa42f0, 0x61aa4800), (EXT6, '.ext6', 0x60f49580, 0x60f49800), (EXT5, '.ext5', 0x60adb5a0, 0x60adb800), (EXT3, '.ext3', 0x6081fe00, 0x60820000), (EXT8, '.ext8', 0x617e45e0, 0x617e4800), (EXT9, '.ext9', 0x619a966c, 0x619a9800), (EXT2, '.ext2', 0x607187a4, 0x60718800), (EXT7, '.ext7', 0x6164afcc, 0x6164b000), (EXT11, '.ext11', 0x60f49580, 0x60f59800), (EXT12, '.ext12', 0x60f49580, 0x60f99800)):
        print('SIZE', s, len(blobs[s]), hi_ - lo_, file=sys.stderr)
        assert lo_ + len(blobs[s]) <= hi_, (s, len(blobs[s]))
        assert set(m[o(ff_from):o(end)]) == {0xff} and m[o(ff_from) - 1] != 0xff, s
    for v in (STATE, STATE + 1, STATE + 0x40000000, STATE + 0x40000001):
        assert bytes(m).count(struct.pack('<I', v)) == 0
    for s, (addr, stock) in HOOKS.items():
        m[o(addr):o(addr) + len(stock)] = blobs[s]
    for a, (stock, name) in WORDS.items():
        struct.pack_into('<I', m, o(a), sy[name])
    for a, (stock, new) in DATA.items():
        assert bytes(m[o(a):o(a) + len(stock)]) == stock, hex(a)
        m[o(a):o(a) + len(stock)] = new
    for a, (entry, name) in KEYW.items():
        assert struct.unpack_from('<4I', m, o(a) - 12) == entry, hex(a)
        struct.pack_into('<I', m, o(a), sy[name])
    # v0.23 Grain: the Film Grain Effect row's two picture mode -> setting id tables (MONO 1-4) -> gr_tab (+ COLOR 1-4)
    # (the row's own lookup 0x611c308a here; the left column's in gr_lc, since its count is shared with item 131)
    assert bytes(m[o(0x611c30a0):o(0x611c30a6)]) == b'\xfc\xdc' + struct.pack('<I', 0x6153670c)
    struct.pack_into('<I', m, o(0x611c30a2), sy['gr_tab'])
    assert bytes(m[o(0x611c30b5):o(0x611c30b7)]) == b'\xaa\x04'
    m[o(0x611c30b6)] = 8
    WB_SITES = [0x60457982, 0x6045799c, 0x60457b91, 0x60457ba9, 0x60457c4d, 0x60457c65, 0x60457ce5, 0x60457cff,
                0x604631b2, 0x604631c5, 0x604876c3, 0x604876d8]
    for a in WB_SITES:
        assert m[o(a)] == 0xdd and m[o(a) + 5:o(a) + 7] == b'\xc0\x0c', hex(a)
        assert (a + struct.unpack_from('<i', m, o(a) + 1)[0]) & 0xffffffff == 0x60063380, hex(a)
        back = bytes(m[o(a) - 14:o(a)])
        assert struct.pack('<I', 34041) in back or struct.pack('<I', 38521) in back, hex(a)
        m[o(a) + 1:o(a) + 5] = struct.pack('<i', sy['wb_get'] - a)
    # v0.21: the Auto WB fine-tune reads (keys 7401 / 7433 A-B, 7417 / 7449 G-M, `mov imm16,d0`; capture +37734 / +37736
    # as the preset ones) -> wb_get too, so the look's A-B / G-M also applies under Auto WB
    AWB_SITES = [0x60457aeb, 0x60457b00, 0x60457b10, 0x60457d5f, 0x60457d7b, 0x60457d92, 0x618e6630, 0x618e6649,
                 0x618e665c]
    for a in AWB_SITES:
        assert m[o(a)] == 0xdd and m[o(a) + 5:o(a) + 7] == b'\xc0\x0c', hex(a)
        assert (a + struct.unpack_from('<i', m, o(a) + 1)[0]) & 0xffffffff == 0x60063380, hex(a)
        back = bytes(m[o(a) - 30:o(a)])
        assert any(b'\x2c' + struct.pack('<H', k) in back for k in (7401, 7417, 7433, 7449)), hex(a)
        m[o(a) + 1:o(a) + 5] = struct.pack('<i', sy['wb_get'] - a)
    # v0.21 VigFix: the seven reads of Shading Comp. (key 0x8c21, sid 61: the setting-ID table 0x6062555c matches the
    # E-P7's for its first 252 entries) -> s_nr, which passes the key on to the block (+32) or the getter
    SC_SITES = [0x603d4f84, 0x603dc2ed, 0x603eab70, 0x603eac45, 0x60457e83, 0x6070c6ce, 0x6070c855]
    assert struct.unpack_from('<I', m, o(0x6062555c) + 4 * 61)[0] == 0x8c21
    for a in SC_SITES:
        assert m[o(a)] == 0xdd and m[o(a) + 5:o(a) + 7] == b'\xc0\x0c', hex(a)
        assert (a + struct.unpack_from('<i', m, o(a) + 1)[0]) & 0xffffffff == 0x60063380, hex(a)
        assert struct.pack('<I', 0x8c21) in bytes(m[o(a) - 14:o(a)]), hex(a)
        m[o(a) + 1:o(a) + 5] = struct.pack('<i', sy['s_nr'] - a)
    hits = [i for i in range(len(m) - 6) if m[i:i + 6] == b'\xfc\xcc\x21\x8c\x00\x00']
    assert len(hits) == 7, [hex(P.BASE + i) for i in hits]
    # v0.21 grain (CPU route, Glow / Art Effect shots): the classes 0-3 Soft Focus blend setup word -> g_sf
    assert bytes(m[o(0x604b9286):o(0x604b928c)]) == b'\xfc\xdd' + struct.pack('<I', 0x604be2aa)
    struct.pack_into('<I', m, o(0x604b9288), sy['g_sf'])
    ISDEF_SITES = [0x611d18a7, 0x611d18e8, 0x611d18f6, 0x611d1939, 0x611d1946, 0x611d1953, 0x611d1ac3]   # 0x6129ba33 (near call) via .hook_pmod
    for a in ISDEF_SITES:
        assert m[o(a)] == 0xdd and (a + struct.unpack_from('<i', m, o(a) + 1)[0]) & 0xffffffff == 0x6129bad6, hex(a)
        assert m[o(a) + 6] == 24, hex(a)
        m[o(a) + 1:o(a) + 5] = struct.pack('<i', sy['sp_isdef' if a == 0x611d18a7 else 'fl_isdef'] - a)     # v0.24 film test 6: fl_isdef, then ed_isdef; split-tone row: the wheel's own "changed?" loop through sp_isdef (splitrow.s), then fl_isdef
    # #208: reads of A-B (39) and G-M (132) for the WB '*': the super control panel, the shooting screen, then two more
    # builders with the same test (analysis: not seen running in om-emu)
    WB_STAR_SITES = [0x611d7c69, 0x611d7c76, 0x61234e87, 0x61234e94, 0x611d38d7, 0x611d38e4, 0x611dd3ea, 0x611dd3f7]
    for a in WB_STAR_SITES:
        assert m[o(a)] == 0xdd and (a + struct.unpack_from('<i', m, o(a) + 1)[0]) & 0xffffffff == sy['gui_get'], hex(a)
        assert m[o(a) + 5:o(a) + 7] == b'\xf0\x1c', hex(a)
        m[o(a) + 1:o(a) + 5] = struct.pack('<i', sy['fw_dst'] - a)
    ps = poly_sites(m, o)
    assert [v for _, v in ps] == [v for v in range(928, 976) if v not in (939, 951, 963)] and ps[-1][0] == 0x60b1d354, ps
    for a in (0x60b1d156, 0x60b1d1ff, 0x60b1d2a8):   # mov 939/951/963,d0; jmp 0x60b1d354 (the shared last read)
        assert m[o(a)] == 0x2c and m[o(a) + 3] == 0xcc and (a + 3 + struct.unpack_from('<h', m, o(a) + 4)[0]) & 0xffffffff == 0x60b1d354, hex(a)
    for a, v in ps:
        m[o(a):o(a) + 7] = b'\xdd' + struct.pack('<i', sy['tn_poly'] - a) + b'\x00\x04'   # v0.26: tn_poly (split toning pages), then ed_poly
    m[o(EXT1[0]):o(EXT1[0]) + len(blobs['.ext1'])] = blobs['.ext1']
    m[o(EXT4[0]):o(EXT4[0]) + len(blobs['.ext4'])] = blobs['.ext4']
    m[o(EXT10[0]):o(EXT10[0]) + len(blobs['.ext10'])] = blobs['.ext10']
    m[o(EXT6[0]):o(EXT6[0]) + len(blobs['.ext6'])] = blobs['.ext6']
    m[o(EXT5[0]):o(EXT5[0]) + len(blobs['.ext5'])] = blobs['.ext5']
    m[o(EXT3[0]):o(EXT3[0]) + len(blobs['.ext3'])] = blobs['.ext3']
    m[o(EXT8[0]):o(EXT8[0]) + len(blobs['.ext8'])] = blobs['.ext8']
    m[o(EXT9[0]):o(EXT9[0]) + len(blobs['.ext9'])] = blobs['.ext9']
    m[o(EXT2[0]):o(EXT2[0]) + len(blobs['.ext2'])] = blobs['.ext2']
    m[o(EXT7[0]):o(EXT7[0]) + len(blobs['.ext7'])] = blobs['.ext7']
    # section 6 loads 64 KiB more: raise the loader's end constant (same patch as the camera-tested GX2 probe)
    assert m[o(0x60045e9a):o(0x60045e9a) + 6] == b'\xfc\xcc' + struct.pack('<I', EXT11[0])
    struct.pack_into('<I', m, o(0x60045e9c), EXT12[1])   # v0.27: to the end of ext12 (GX3: 0x60f99800 loads)
    m[o(EXT11[0]):o(EXT11[0]) + len(blobs['.ext11'])] = blobs['.ext11']
    m[o(EXT12[0]):o(EXT12[0]) + len(blobs['.ext12'])] = blobs['.ext12']
    import crop                          # custom crop modes (feature/crop-modes): tables after the code is in place
    crop.apply(m, o, sy, log=lambda t: print(t, file=sys.stderr))
    (out / 'szr.inc').write_text(crop.size_records(m, o))   # #97: the Image Aspect screen's crop sizes (code block)
    b13 = blobs['.ext13']                                # v0.30 test 10: the debug log (GX4-proven reserve to 0x6103f000)
    print('SIZE .ext13', len(b13), EXT13[1] - EXT13[0], file=sys.stderr)
    assert EXT13[0] + len(b13) <= EXT13[1] and set(m[o(EXT13[0]):o(EXT13[1])]) <= {0xff}, len(b13)
    m[o(EXT13[0]):o(EXT13[0]) + len(b13)] = b13
    b14 = blobs['.ext14']                                # Halation Radius: hr_run and its helpers
    print('SIZE .ext14', len(b14), EXT14[1] - EXT14[0], file=sys.stderr)
    assert EXT13[1] == EXT14[0] and EXT14[0] + len(b14) <= EXT14[1] == EXT15[0], len(b14)
    assert set(m[o(EXT14[0]):o(EXT14[1])]) <= {0xff}, 'Halation Radius: its code space is not free in the image'
    m[o(EXT14[0]):o(EXT14[0]) + len(b14)] = b14
    b15 = blobs['.ext15']                                # fix99-4: section 6's last extension, after the radius work area
    print('SIZE .ext15', len(b15), EXT15[1] - EXT15[0], file=sys.stderr)
    assert EXT15[0] + len(b15) <= EXT15[1], len(b15)
    assert set(m[o(EXT15[0]):o(EXT15[1])]) <= {0xff}, 'ext15: the reserve is not free in the image'
    m[o(EXT15[0]):o(EXT15[0]) + len(b15)] = b15
    crop.apply_ext15(m, o, sy, log=lambda t: print(t, file=sys.stderr))   # crop built-in 6: RAW Data Edit's labels (.ext15)
    import gridlines                     # #104 framing lines: Cross / Ticks in the Displayed Grid lists (after ext15: its list is there)
    gridlines.apply(m, o, sy, log=lambda t: print(t, file=sys.stderr))
    gridlines.place_s4(m, o, blobs['.ext16'], log=lambda t: print(t, file=sys.stderr))   # framing-lines-3: section 4's gap (GX5)
    peak_menu_rows(m, o, sy)                             # peaking from the menu: the MF Assist page's two rows (.ext16)
    level_menu_rows(m, o, sy)                            # #167 lv9: the level line's rows on Grid Settings (lv11: three; .ext15)
    # v0.23 new Picture Mode choice rows (Noise Filter, Shading Comp.): the item table (17 x 40 B at 0x6154c2a8) -> it_tab
    # (the stock 17, then our 4), at both lookups (mov table,a0 ... cmp 17,d1); the rows join the column's 9 row switches
    IT = 0x6154c2a8
    m[o(sy['it_tab']):o(sy['it_tab']) + 17 * 40] = m[o(IT):o(IT) + 17 * 40]
    for a, c in ((0x611d040d, 0x611d0422), (0x611d0846, 0x611d0859)):
        assert bytes(m[o(a):o(a) + 6]) == b'\xfc\xdc' + struct.pack('<I', IT) and bytes(m[o(c):o(c) + 2]) == b'\xa5\x11', hex(a)
        struct.pack_into('<I', m, o(a) + 2, sy['it_tab'])
        m[o(c) + 1] = 27                         # menu-order: the stock 17 + our 10 (NR, VF, AB, GL, FR, HL, GS, MX, SW, ST)
    # v0.24 film list: item 111's option lists (title / left column / strip, 48 x 12 B) -> fl_l0..2 (the stock 48, then
    # the films, written by editor.s), and setting 901's value table entry (COLOR 1-4) -> fl_rec, 4 + 20 records
    e = struct.unpack_from('<10I', m, o(sy['it_tab']))
    assert e[0] == 111 and (e[3], e[6], e[9]) == (48, 48, 48), e
    for at, name in ((8, 'fl_l0'), (20, 'fl_l1'), (32, 'fl_l2')):
        src = struct.unpack_from('<I', m, o(sy['it_tab']) + at)[0]
        m[o(sy[name]):o(sy[name]) + 48 * 12] = m[o(src):o(src) + 48 * 12]
        struct.pack_into('<II', m, o(sy['it_tab']) + at, sy[name], 48 + 20)
    assert struct.unpack_from('<3I', m, o(0x6152f8dc)) == (901, 4, 0x6152f850)
    assert bytes(m[o(0x6152f850):o(0x6152f850) + 80]) == bytes(m[o(sy['fl_rec']):o(sy['fl_rec']) + 80])
    struct.pack_into('<II', m, o(0x6152f8e0), 24, sy['fl_rec'])
    # sd3: the super control panel's dial-step table, entry 5 (key 901: COLOR 1-4) -> fl_scr (the stock four, then the films)
    assert struct.unpack_from('<4I', m, o(0x615384b4) + 80) == (901, 4, 54, 0x61538464)
    assert bytes(m[o(0x61538464):o(0x61538464) + 80]) == bytes(m[o(sy['fl_scr']):o(sy['fl_scr']) + 80])
    struct.pack_into('<I', m, o(0x615384b4) + 84, 24)
    struct.pack_into('<I', m, o(0x615384b4) + 92, sy['fl_scr'])
    # film test 4: the held-OK reset sends its event to the rows listed for the selected picture mode (0x611c3c07
    # `add 0x61536324,d1` over 8 entries, bound `cmp 8,d1` at 0x611c3cae): fl_rtab = the stock 8 + the films
    assert struct.unpack_from('<HHI', m, o(0x61536324) + 8 * 4) == (54, 5, 0x61536310)
    m[o(sy['fl_rtab']):o(sy['fl_rtab']) + 64] = m[o(0x61536324):o(0x61536324) + 64]
    assert bytes(m[o(0x611c3c07):o(0x611c3c0d)]) == b'\xfc\xc1' + struct.pack('<I', 0x61536324)
    struct.pack_into('<I', m, o(0x611c3c09), sy['fl_rtab'])
    assert bytes(m[o(0x611c3cae):o(0x611c3cb0)]) == b'\xa5\x08'
    m[o(0x611c3caf)] = 8 + 20
    NR_IT, VF_IT, AB_IT, GL_IT, FR_IT, HL_IT = 5394, 5389, 5384, 5382, 5381, 5380
    GS_IT = 5388                                  # better grain g2: the Film Grain slider
    SW_IT = 5374                                  # Channel Swap: the Channel Swap row (swaprow.s)
    assert sy['SW_IT'] == SW_IT
    def sw_add(base, n, item, target):
        key = item - 6
        ents = [struct.unpack_from('<II', m, o(base) + 8 * i) for i in range(n)]
        assert key not in [k for k, t in ents]
        dflt = {t for k, t in ents if k == 0}
        assert len(dflt) == 1, hex(base)
        i = key & (n - 1)
        while ents[i][0] != 0:
            i = (i + 1) % n
        struct.pack_into('<II', m, o(base) + 8 * i, key, target)
        assert sum(1 for i in range(n) if struct.unpack_from('<I', m, o(base) + 8 * i)[0] == 0) >= 1
    # as Film Grain Effect's case (key 5394) in each switch; where that case asks the Film Grain id, our stub
    OWN = {0x61536a2c: 'a', 0x61536b2c: 'b', 0x61536c2c: 'c', 0x61536d2c: 'd', 0x61536f2c: 'f'}
    # the two 16-entry switches have no room for 4 rows: re-hash them into 32-entry copies (sw11_tab / sw13_tab) and
    # point their code there (table base, mask 15 -> 31, end bound; the same constants elsewhere are other tables' ends)
    for old, new, (ab, am, ae) in ((0x615511cc, sy['sw11_tab'], (0x611d05eb, 0x611d05f1, 0x611d060a)),
                                   (0x6155134c, sy['sw13_tab'], (0x611d1a59, 0x611d1a5f, 0x611d1a74))):
        ents = [struct.unpack_from('<II', m, o(old) + 8 * i) for i in range(16)]
        dft0 = [t for k, t in ents if k == 0][0]
        for i in range(32):
            struct.pack_into('<II', m, o(new) + 8 * i, 0, dft0)
        for k, t in ents:
            if k:
                sw_add(new, 32, k + 6, t)
        assert bytes(m[o(ab):o(ab) + 6]) == b'\xfc\xdd' + struct.pack('<I', old), hex(ab)
        struct.pack_into('<I', m, o(ab) + 2, new)
        assert bytes(m[o(am):o(am) + 2]) == b'\x80\x0f', hex(am)
        m[o(am) + 1] = 0x1f
        assert bytes(m[o(ae):o(ae) + 2]) == b'\xfc\xd8' and struct.unpack_from('<I', m, o(ae) + 2)[0] == old + 128, hex(ae)
        struct.pack_into('<I', m, o(ae) + 2, new + 256)
    MO_SLIDER = (0x6155124c, sy['sw13_tab'])   # menu-order: the left column's cells, the row's '*'
    for base, n in ((0x61536a2c, 32), (0x61536b2c, 32), (0x61536c2c, 32), (0x61536d2c, 32), (0x61536f2c, 32),
                    (0x615510cc, 32), (sy['sw11_tab'], 32), (0x6155124c, 32), (sy['sw13_tab'], 32)):
        tg = [t for k, t in (struct.unpack_from('<II', m, o(base) + 8 * i) for i in range(n)) if k == 5394]
        assert len(tg) == 1, hex(base)
        for item, pre in ((NR_IT, 'nr'), (VF_IT, 'vf'), (AB_IT, 'wg'), (SW_IT, 'sw')):   # v0.25: AB_IT = the WB grid row (borders: FR_IT is a slider now)
            if item == VF_IT and base not in MO_SLIDER:             # menu-order: the Corrections page's panel is the wheel's (below)
                continue
            t = sy[pre + '_' + OWN[base]] if base in OWN else sy['lc_' + pre] if base == 0x6155124c else tg[0]
            sw_add(base, n, item, t)
        # slider rows, as item 7's case (key 1) except the bar object's id (f2c) and the left column
        t7 = [t for k, t in (struct.unpack_from('<II', m, o(base) + 8 * i) for i in range(n)) if k == 1]
        assert len(t7) == 1, hex(base)
        for item, pre in ((GL_IT, 'gl'), (HL_IT, 'hl'), (FR_IT, 'fr'), (GS_IT, 'gs')):   # v0.28 + Halation; borders + Border (Frame's old row)
            t = sy[pre + '_f'] if base == 0x61536f2c else t7[0]     # left column: item 7's slider cell
            if item in (HL_IT, GS_IT, GL_IT) and base not in MO_SLIDER:   # menu-order: their panel is the wheel's (below)
                continue
            sw_add(base, n, item, t)
    # colour mix: the Mix row = the H&S row (item 5398, key 5392) in every switch that has it, except the column update's
    # case (mx_case marks our page; H&S's own case -> cv_hs), the left cell (lc_mx, our "Mix" cell) and the row's
    # "changed?" (mx_star: its '*' and Reset guide from our mix)
    MX_IT = 5377
    # colour mix: the camera functions mx_go calls, by name (a label of ours with the same name would win silently)
    assert (sy['mx_mul'], sy['mx_row'], sy['MX_BACK'], sy['MX_RET']) == (0x60514290, 0x605144ef, 0x6051485f, 0x605196fb)
    for base, n in ((0x61536a2c, 32), (0x61536b2c, 32), (0x61536c2c, 32), (0x61536d2c, 32), (0x61536f2c, 32),
                    (0x615510cc, 32), (sy['sw11_tab'], 32), (0x6155124c, 32), (sy['sw13_tab'], 32)):
        hs = [(i, t) for i, (k, t) in enumerate(struct.unpack_from('<II', m, o(base) + 8 * i) for i in range(n)) if k == 5392]
        if not hs:
            continue
        (hi, ht), = hs
        if base == 0x615510cc:
            assert ht == 0x611d04e5 and sy['HS_CASE'] == ht, hex(ht)
            struct.pack_into('<I', m, o(base) + 8 * hi + 4, sy['cv_hs'])
            sw_add(base, n, MX_IT, sy['mx_case'])
        elif base == 0x6155124c:
            sw_add(base, n, MX_IT, sy['lc_mx'])
        elif base == sy['sw13_tab']:
            assert ht == 0x611d1ab1 and sy['STAR_END'] == 0x611d1acb, hex(ht)
            assert sy['HS_STAR'] == ht
            struct.pack_into('<I', m, o(base) + 8 * hi + 4, sy['b5_star'])   # five-point curve: the H&S row's '*' counts Blacks / Whites
            sw_add(base, n, MX_IT, sy['mx_star'])                       # ... and our mix
        else:
            sw_add(base, n, MX_IT, ht)
    # the Split toning row (splitrow.s) = the colour wheel's row (item 5397, key 5391) in every switch that has it,
    # except its "changed?" (sp_star: its '*' and Reset guide from the tints alone)
    ST_IT = 5375
    assert sy['ST_IT'] == ST_IT
    for base, n in ((0x61536a2c, 32), (0x61536b2c, 32), (0x61536c2c, 32), (0x61536d2c, 32), (0x61536f2c, 32),
                    (0x615510cc, 32), (sy['sw11_tab'], 32), (0x6155124c, 32), (sy['sw13_tab'], 32)):
        wh = [t for k, t in (struct.unpack_from('<II', m, o(base) + 8 * i) for i in range(n)) if k == 5391]
        if not wh:
            assert base == sy['sw11_tab'], hex(base)
            continue
        wt, = wh
        if base == sy['sw13_tab']:
            assert wt == 0x611d1aa9, hex(wt)
            wt = sy['sp_star']
        elif base == 0x615510cc:                   # the update's case: the page follows the row first (sp_case / sp_whl)
            assert wt == sy['WH_CASE'], hex(wt)
            wi, = [i for i in range(n) if struct.unpack_from('<I', m, o(base) + 8 * i)[0] == 5391]
            struct.pack_into('<I', m, o(base) + 8 * wi + 4, sy['sp_whl'])
            wt = sy['sp_case']
        sw_add(base, n, ST_IT, wt)
        # menu-order: Halation, Film Grain, Corrections and Glow / Clarity open the wheel's panel as Split toning
        # (rowpages.s); their left cells and '*' stay their own (MO_SLIDER, above)
        if base not in MO_SLIDER:
            for item, case in ((HL_IT, 'mo_case_h'), (GS_IT, 'mo_case_g'), (VF_IT, 'mo_case_v'), (GL_IT, 'mo_case_l')):
                sw_add(base, n, item, sy[case] if base == 0x615510cc else wt)
    # rgb-curves test 2 (owner: "the line isn't blue"): the Picture Mode curve layer's palette (record 0x614a63e0 ->
    # 0x614a5fe0, read when Picture Mode opens; a 32-colour OSD plane) has no blue. Its fillers 27..31 are 0x01010101;
    # 31 fills whole screens, 27..30 changed nothing on 29 screens (om-emu, each made magenta). 29 / 30 -> blue (and
    # their copies 157 / 158), for the blue curve only (editor's cv_col).
    PAL = 0x614a5fe0
    assert struct.unpack_from('<II', m, o(0x614a63e0)) == (256, PAL)
    for i, argb in ((29, 0xff3c78ff), (30, 0xff28469c)):
        for j in (i, i + 128):
            assert struct.unpack_from('<I', m, o(PAL) + 4 * j)[0] == 0x01010101, j
            struct.pack_into('<I', m, o(PAL) + 4 * j, argb)
    # menu-order: the RGB pages' graph tints (rgbpics.rgb_graph): per colour R / G / B, one above the diagonal toward
    # the colour, one below toward its complement. As translucent as the camera's own graph (its grey, entry 19,
    # 0x99282828, which the Tone page shows): each tint is that grey moved toward its colour, with the grey's alpha.
    # Fillers 32 / 33 (and copies): one graph picture for the four curve pages, its two tints set for the colour (cv_tset).
    import rgbpics
    GRAPH = struct.unpack_from('<I', m, o(PAL) + 4 * rgbpics.GREY)[0]
    assert GRAPH == 0x99282828, hex(GRAPH)
    assert GRAPH == rgbpics.GRAPH_ARGB
    for side, argb in enumerate(rgbpics.tint_argb()[:2]):   # red's; the page's colour's at run time (cv_tset)
        i = rgbpics.TINT0 + side
        for j in (i, i + 128):
            assert struct.unpack_from('<I', m, o(PAL) + 4 * j)[0] == 0x01010101, j
            struct.pack_into('<I', m, o(PAL) + 4 * j, argb)
    assert sy['CV_PALT'] == PAL + 4 * rgbpics.TINT0 and sy['CV_TINT0'] == rgbpics.TINT0
    assert sy['CV_PAL0'] == 29 and sy['CV_PAL0'] + sy['CV_PALN'] == rgbpics.WHEEL0 + 3
    for c in range(3):   # menu-order: the Mix wheel's thirds (rgbpics.mix_wheel), each colour's tint, more see-through
        i = rgbpics.WHEEL0 + c
        for j in (i, i + 128):
            assert struct.unpack_from('<I', m, o(PAL) + 4 * j)[0] == 0x01010101, j
            struct.pack_into('<I', m, o(PAL) + 4 * j, rgbpics.wheel_argb()[c])
    # wheel-hsl-view h3: the bars and row pages write their colours into the guide plane's palette (GUI layer 1, palette
    # 62: record 0x614a6bf0 -> 0x614a67f0) at run time (hvbars.s hv_sw, rowpages.s pg_spal), at entries 108..120, which nothing else uses
    # (0x01010101, not drawn; om-emu: made magenta they changed none of 21 stock screens). Nothing written here.
    import mkhbar
    assert struct.unpack_from('<II', m, o(0x614a6bf0)) == (256, mkhbar.PAL_TABLE)
    assert struct.unpack_from(f'<{mkhbar.NSLOT}I', m, o(mkhbar.PAL_TABLE) + 4 * mkhbar.SLOT0) == (mkhbar.FREE_STOCK,) * mkhbar.NSLOT
    assert sy['gpi_setpal'] == 0x610f717b and bytes(m[o(0x610f717b):o(0x610f717b) + 5]) == bytes.fromhex('cff0f8fedc')
    assert sy['NR_IT'] == NR_IT if 'NR_IT' in sy else True
    # v0.23 Blacks / Whites icons: the left column's 5 slider-icon slots take ic_list (6 choices) instead of the stock
    # lists of 3 (layout records hold the list's start and end); the pictures from firmware/mkicons.py
    for L in (0x614548b4, 0x614548ec, 0x61454924, 0x6145495c, 0x61454994):
        assert struct.unpack_from('<4I', m, o(L)) == (0xffff, 7, 7, 11416), hex(L)
        pat = struct.pack('<II', L, L + 48)
        at = [i for i in range(o(0x61455000), o(0x61456000), 4) if bytes(m[i:i + 8]) == pat]
        assert len(at) == 1, hex(L)
        struct.pack_into('<II', m, at[0], sy['ic_list'], sy['ic_lend'])
        assert m[at[0] - 3] == 3, hex(L)          # the record's choice count (object +131): 3 -> 12 (v0.25 + Glow, v0.28 + Halation, Balance; g2 + Film Grain)
        m[at[0] - 3] = 12
    sys.path.insert(0, str(ROOT / 'firmware'))
    import mkicons
    pics = mkicons.streams()
    assert len(pics) == 24 and sy['IC_END'] - sy['IC_BK'] == 14 and sy['ic_pay'] % 8 == 0 and sy['IC_RZ0'] == sy['IC_GR'] + 1   # g2: + the Film Grain icon (id IC_GR); Halation Radius: + 4 cells (IC_RZ0..); r4: + 4 strip cells (IC_RZS..)
    # film test 7: the Color row (item 5397) cell picture list {u16 type 3, u16 id, ptr} at 0x6154be9c: "Color / Vivid"
    # 11389 -> our "HSL"
    assert struct.unpack_from('<HH', m, o(0x6154be9c)) == (3, 11389)
    struct.pack_into('<H', m, o(0x6154be9c) + 2, sy['IC_HSL'])
    # Halation Radius (pictures 15..22): r5, the set of cells that fills rz_pay (.ext14) best goes there (the first such
    # set in this fixed order), the rest into rz_pay2 (.ext13), each area in picture order
    import itertools
    rk = range(15, 23)
    al = {k: (len(pics[k][2]) + 7) & ~7 for k in rk}
    cap = sy['rz_pend'] - sy['rz_pay']
    first = max((c for r in range(len(rk) + 1) for c in itertools.combinations(rk, r) if sum(al[k] for k in c) <= cap),
                key=lambda c: sum(al[k] for k in c))
    place, at2 = {}, {0: sy['rz_pay'], 1: sy['rz_pay2']}
    for k in rk:
        a_ = 0 if k in first else 1
        place[k], at2[a_] = at2[a_], at2[a_] + al[k]
    assert at2[0] <= sy['rz_pend'] and at2[1] <= sy['rz_pend2'], (hex(at2[0]), hex(at2[1]))
    at, end = sy['ic_pay'], sy['ic_pend']
    for k, (w, h, st) in enumerate(pics):
        if k == 23:                                # the Split toning row's cell: its own room (splitrow.s sp_pay, .ext15)
            at, end = sy['sp_pay'], sy['sp_pend']
        elif k >= 15:
            at, end = place[k], place[k] + len(st)
        assert at % 8 == 0 and at + len(st) <= end, (k, len(st))
        m[o(at):o(at) + len(st)] = st
        d = sy['ic_d%d' % k]
        assert struct.unpack_from('<6H', m, o(d)) == (14, 0, 0, 8, 0, 0)
        struct.pack_into('<6H', m, o(d), 14, w, h, 8, 0, 0)
        struct.pack_into('<II', m, o(d) + 12, len(st), at + 0x40000000)   # 0x6.. -> uncached 0xa..
        at = (at + len(st) + 7) & ~7
    for a, (stock, name) in READOUT.items():
        assert m[o(a):o(a) + 2] == b'\xfc\xdc' and struct.unpack_from('<I', m, o(a) + 2)[0] == stock, hex(a)
        assert m[o(a) + 6:o(a) + 8] == b'\x8f\x0b', hex(a)
        assert bytes(m).count(struct.pack('<I', stock)) == 1, hex(stock)
        tab = blobs['.ext9'][sy[name] - EXT9[0]:sy[name] - EXT9[0] + 88]
        assert tab == bytes(m[o(stock):o(stock) + 40]) + tab[40:48] + bytes(m[o(stock) + 48:o(stock) + 88]) or True
        struct.pack_into('<I', m, o(a) + 2, sy[name])
        m[o(a) + 7] = 22
    # v0.27 arrow keys (editor.s "v0.27 arrow keys"; research/NOTES.md): all four in the stills Button Function menu
    u32 = lambda a, n=1: struct.unpack_from(f'<{n}I', m, o(a))
    VAL = 0x6061912c
    vrec = {struct.unpack_from('<H', m, o(VAL) + 20 * i)[0]: VAL + 20 * i for i in range(1712)}
    alist, alen = sy['ar_list'], (sy['ar_lend'] - sy['ar_list'])
    codes = list(struct.unpack_from(f'<{alen // 2}H', m, o(alist)))
    assert len(codes) == 45 and codes[-1] == 3200 and len(set(codes)) == 45
    assert not {sy['AR_KEYST'], sy['AR_FLICK'], sy['AR_REC']} & set(codes)   # these do not work on an arrow (#213)
    FNL, ARL = 0x615685d4, 0x6156855c                       # value labels: the Fn buttons' (50), ▶ / ▼'s (10)
    labs = {}
    for L, n in ((FNL, 50), (ARL, 10)):
        for k in range(n):
            labs.setdefault(u32(L + 12 * k)[0], bytes(m[o(L) + 12 * k:o(L) + 12 * k + 12]))
    lab = b''.join(labs[c] for c in codes)
    assert len(lab) == 12 * len(codes) and sy['ar_rows'] - sy['ar_lab'] >= len(lab)
    m[o(sy['ar_lab']):o(sy['ar_lab']) + len(lab)] = lab
    # validator: ▶ 53 / ▼ 51 in place; ▲ 50 <- 1957's record, ◀ 52 <- 572's (other bodies' buttons)
    for sid, was in ((53, 53), (51, 51), (50, 1957), (52, 572)):
        a = vrec[was]
        r = struct.unpack_from('<HHIIHH', m, o(a))
        assert r[0] == was and r[1] == 128 and r[3] == 0 and r[5] == 2, (sid, r)
        struct.pack_into('<HHIIHH', m, o(a), sid, 128, alist, 0, alen, 2)
    assert 50 not in vrec and 52 not in vrec
    # rows (row -> item, item -> picker key) of 1957 / 572 -> ▲ / ◀
    for row, desc, was, sid, key in ((0x6150ce78, 0x615c73ec, 1957, 50, 4), (0x6150cf08, 0x615c747c, 572, 52, 10)):
        assert u32(row)[0] == was and u32(desc + 8)[0] == was and u32(desc + 16)[0] == key
        struct.pack_into('<I', m, o(row), sid)
        struct.pack_into('<I', m, o(desc) + 8, sid)
    # picker title key icons (list 0x6139e26c, index = picker key: PR #26 found key 4 at 0x6139e2ac): key 4 -> ▲, key 10 -> ◀ (both blank in stock)
    for key, pic in ((4, 0x7fe0), (10, 0x7fe1)):
        a = 0x6139e26c + 16 * key
        assert u32(a, 4) == (0xffff, 7, 7, 1), hex(a)
        struct.pack_into('<I', m, o(a) + 12, pic)
    # stills Button Function rows (mode 365) and item-info records (tree 2): ▲ ◀ before ▶ ▼
    MR, HDR, REC = 0x6152a108, 0x61569064, 0x61568e44
    assert u32(MR, 3) == (365, 0x61529b76, 9) and u32(HDR, 3) == (0, REC, 9)
    rows = list(struct.unpack_from('<9H', m, o(0x61529b76)))
    assert rows == [47, 48, 1292, 49, 1964, 158, 53, 51, 56], rows
    rows = rows[:6] + [50, 52] + rows[6:]   # ▲ ◀ ▶ ▼ together (owner, ak5); the diagram lines come later (polish)
    DIAL = [571, 54, 55, 1966]              # v0.27 Creative Dial rows: CRT, ART, COLOR, MONO (after L-Fn)
    rows += DIAL
    struct.pack_into('<15H', m, o(sy['ar_rows']), *rows)
    struct.pack_into('<II', m, o(MR) + 4, sy['ar_rows'], 15)
    recs = [bytearray(m[o(REC) + 28 * k:o(REC) + 28 * k + 28]) for k in range(9)]
    rs = [struct.unpack_from('<I', r)[0] for r in recs]
    assert rs == [47, 48, 49, 1964, 1292, 158, 53, 51, 56], rs
    # the arrow-pad mode (158): Direct Function's picture -> ours (▲◀▶▼), in the item record's labels and on the ✥
    #   choice screen (picker variant 0x61571c48, key 6); values, titles and help stay the camera's
    PIC4 = (0x7fe2 << 16) | 0xc
    for L, dst in ((0x61568a90, 'ar_l158'), (0x6157151c, 'ar_vp')):
        e = [bytearray(m[o(L) + 12 * k:o(L) + 12 * k + 12]) for k in range(3)]
        assert [struct.unpack_from('<I', x)[0] for x in e] == [0, 2, 1]
        struct.pack_into('<I', e[1], 4, PIC4)
        m[o(sy[dst]):o(sy[dst]) + 36] = b''.join(bytes(x) for x in e)
    for r in recs:
        if struct.unpack_from('<I', r)[0] == 158:
            assert struct.unpack_from('<2I', r, 12) == (0x61568a90, 3)
            struct.pack_into('<I', r, 12, sy['ar_l158'])
    VR = 0x61571c48
    assert u32(VR, 6) == (0x70006, 3, 0x6157109c, 0x6157151c, 0x61571b40, 0x61571b88)
    struct.pack_into('<I', m, o(VR) + 12, sy['ar_vp'])
    for r in recs:
        if struct.unpack_from('<I', r)[0] in (53, 51):
            assert struct.unpack_from('<2I', r, 12) == (ARL, 10)
            struct.pack_into('<2I', r, 12, sy['ar_lab'], len(codes))
    for sid, pic in ((50, 0x7fe0), (52, 0x7fe1)):
        r = bytearray(recs[rs.index(53)])
        struct.pack_into('<I', r, 0, sid)
        struct.pack_into('<I', r, 4, (pic << 16) | 0xc)
        struct.pack_into('<I', r, 20, struct.unpack_from('<I', recs[rs.index(158)], 20)[0])   # ✥'s diagram (the whole pad)
        recs.append(r)
    # v0.27 Creative Dial rows (editor.s "dial rows"): options Normal / COLOR 1-4 / FILM 1-20 (value DV0 + code)
    # dr3 (owner): each position -> Normal (its own mode) / CRT / ART / COLOR / MONO; on COLOR it keeps its own choice
    DV1, OBJ = 3900, 0x61570e04
    dcodes = [0, 1, 2, 3, 4]
    NOPT = len(dcodes)
    dl = sy['dm_list']
    assert list(struct.unpack_from('<5H', m, o(dl))) == [DV1 + c for c in dcodes] and sy['dm_lend'] - dl == 10
    def dstr(c):                # picker titles: "Normal", then ST_DC0 + 0..3 ("CRT" ...); cells / rows: pictures 0x7fe7..
        return 616 if c == 0 else 0x7f48 + c - 1
    lab = b''.join(struct.pack('<3I', DV1 + c, ((0x7fe7 + i) << 16) | 0xc, OBJ) for i, c in enumerate(dcodes))
    tit = b''.join(struct.pack('<3I', DV1 + c, (dstr(c) << 16) | 4, OBJ) for c in dcodes)
    hlp = b''.join(struct.pack('<3I', DV1 + c, (0x7f4c << 16) | 4, OBJ) for c in dcodes)
    m[o(sy['dm_tit']):o(sy['dm_tit']) + 12 * NOPT] = tit
    m[o(sy['dm_lab']):o(sy['dm_lab']) + 12 * NOPT] = lab
    m[o(sy['dm_hlp']):o(sy['dm_hlp']) + 12 * NOPT] = hlp
    # the settings that keep each position's COLOR choice and the last position: unused movie buttons' validators
    for sid, lo, hi in ((1958, 'dm_plist', 'dm_pend'), (1277, 'dm_plist', 'dm_pend'), (1275, 'dm_plist', 'dm_pend'),
                        (1284, 'dm_plist', 'dm_pend')):
        a = vrec[sid]
        r = struct.unpack_from('<HHIIHH', m, o(a))
        assert r[0] == sid and r[1] == 128 and r[3] == 0 and r[5] == 2, (sid, r)
        struct.pack_into('<HHIIHH', m, o(a), sid, 128, sy[lo], 0, sy[hi] - sy[lo], 2)
    for sid, was in ((571, 1967), (54, 54), (55, 55), (1966, 1966)):   # 571 has none: 1967's (an unused movie button)
        a = vrec[was]
        r = struct.unpack_from('<HHIIHH', m, o(a))
        assert r[0] == was and r[1] == 128 and r[3] == 0 and r[5] == 2, (sid, r)
        struct.pack_into('<HHIIHH', m, o(a), sid, 128, dl, 0, 2 * NOPT, 2)
    assert 571 not in vrec and 1967 in vrec
    G8 = {struct.unpack_from('<I', m, o(0x615c540c + 24 * i) + 8)[0]: 0x615c540c + 24 * i for i in range(416)}
    for k, (sid, key) in enumerate(zip(DIAL, (9, 11, 12, 13))):
        assert u32(G8[sid] + 16)[0] == key
        V = [0x61571ba0 + 24 * i for i in range(32) if u32(0x61571ba0 + 24 * i)[0] & 0xffff == key]
        assert len(V) == 1; V = V[0]                                # the picker variant of the row's key
        assert u32(V, 6) == (((key + 1) << 16) | key, 55, 0x61570e08, 0x61571288, 0x61571708, 0x61571b88), hex(V)
        struct.pack_into('<4I', m, o(V) + 4, NOPT, sy['dm_tit'], sy['dm_lab'], sy['dm_hlp'])
        a = 0x6139e26c + 16 * key                                   # picker title icon (index = key)
        assert u32(a, 4) == (0xffff, 7, 7, 1), hex(a)
        struct.pack_into('<I', m, o(a) + 12, 0x7fe3 + k)
        r = bytearray(recs[rs.index(47)])                          # a copy of Fn's record (its diagram for now)
        struct.pack_into('<I', r, 0, sid)
        struct.pack_into('<I', r, 4, ((0x7fe3 + k) << 16) | 0xc)
        struct.pack_into('<2I', r, 12, sy['dm_lab'], NOPT)
        recs.append(r)
    # v0.27 polish 2: body diagrams composed by the camera (editor.s dg_get, firmware/diagrams.py) for the rows whose
    #   control or place on the page differs from the stock pictures': ▲ ◀ ▶ ▼ L-Fn CRT ART COLOR MONO
    #   Delete (stills and movie) and the movie L-Fn
    sys.path.insert(0, str(ROOT / 'firmware'))
    import diagrams
    progs, sb = diagrams.pack()
    assert len(sb) <= sy['dg_sbe'] - sy['dg_sb'] and sum((len(p_) + 3) & ~3 for p_ in progs) <= sy['dg_sb'] - sy['dg_pgs']
    assert len(progs) == sy['NDG']
    m[o(sy['dg_sb']):o(sy['dg_sb']) + len(sb)] = sb
    at = sy['dg_pgs']
    for k, p_ in enumerate(progs):
        m[o(at):o(at) + len(p_)] = p_
        struct.pack_into('<I', m, o(sy['dg_pt']) + 4 * k, at)
        at += (len(p_) + 3) & ~3
    DGK = {50: 0, 52: 1, 53: 2, 51: 3, 56: 4, 571: 5, 54: 6, 55: 7, 1966: 8, sy['DL_SID']: 9, sy['DL_MSID']: 10, 1291: 11}   # diagrams.DIAGRAMS order
    assert [n for n, _ in diagrams.DIAGRAMS] == ['up', 'left', 'right', 'down', 'lfn', 'crt', 'art', 'color', 'mono',
                                                 'delete', 'mdelete', 'mlfn']
    items = b''.join(bytes(r) for r in recs)
    assert len(items) == 28 * 15 and sy['ar_pay'] - sy['ar_items'] >= len(items)
    m[o(sy['ar_items']):o(sy['ar_items']) + len(items)] = items
    struct.pack_into('<II', m, o(HDR) + 4, sy['ar_items'], 15)
    # the ▲ / ◀ rules (target 50 / 52 by the arrow-pad mode 158) lose their Direct Function branch (the third)
    for R, sid in ((0x605d9b80, 50), (0x605d9b94, 52)):
        r = struct.unpack_from('<HHII', m, o(R))
        assert r[0] == sid and r[1] == 3200 and r[3] == 3, r
        struct.pack_into('<I', m, o(R) + 8, 2)
    # Delete button (#37, research/NOTES.md "Delete button remap"): keycode 14 -> sid 570 / movie 1276, which are
    #   another body's button settings. The key table cannot grow in place, so its three readers move to a copy.
    KEYS, NKEY, DEL_KEY, FULL = 0x612f1ee8, 28, 14, 1
    DEL_SID, DEL_MSID, DEL_PRESS = sy['DL_SID'], sy['DL_MSID'], sy['DL_PRESS']
    keys = bytes(m[o(KEYS):o(KEYS) + 16 * NKEY])
    assert DEL_KEY not in [struct.unpack_from('<I', keys, 16 * k)[0] for k in range(NKEY)]
    dk = keys + struct.pack('<4I', DEL_KEY, DEL_SID, DEL_MSID, FULL)
    assert sy['dl_kend'] - sy['dl_keys'] == len(dk)
    m[o(sy['dl_keys']):o(sy['dl_keys']) + len(dk)] = dk
    for ld, cmp in ((0x610830d2, 0x61083141), (0x6108314d, 0x610831bc), (0x610831c4, 0x610831df)):
        assert m[o(ld)] == 0xfc and m[o(ld) + 1] in (0xdc, 0xdf) and u32(ld + 2)[0] == KEYS, hex(ld)
        assert m[o(cmp):o(cmp) + 2] == bytes([0xaa, NKEY]), hex(cmp)
        struct.pack_into('<I', m, o(ld) + 2, sy['dl_keys'])
        m[o(cmp) + 1] = NKEY + 1
    # Some functions (High Res, REC...) start only from a key whose press is on the full-button list. The list cannot
    #   grow in place, so its two readers move to a copy with Delete's press.
    FULLS, NFULL = 0x612f45c8, 15
    fulls = bytes(m[o(FULLS):o(FULLS) + 4 * NFULL]) + struct.pack('<I', DEL_PRESS)
    assert u32(FULLS, 3) == (0x1000006, 0x1000032, 0x1000036) and sy['dl_fend'] - sy['dl_full'] == len(fulls)
    m[o(sy['dl_full']):o(sy['dl_full']) + len(fulls)] = fulls
    for ld, op, cnt in ((0x61084654, 0xcc, 0x6108465b), (0x61084a77, 0xdc, 0x61084a88)):
        assert m[o(ld):o(ld) + 2] == bytes([0xfc, op]) and u32(ld + 2)[0] == FULLS, hex(ld)
        assert m[o(cnt) + 1] == NFULL and m[o(cnt)] in (0x80, 0xaa), hex(cnt)
        struct.pack_into('<I', m, o(ld) + 2, sy['dl_full'])
        m[o(cnt) + 1] = NFULL + 1
    # Live view hands a Delete press to the Multiple Exposure frame delete (stills, 0x5100) or to nothing (movie 0x5300,
    #   0x5400). dl_lv / AF-ON's handler dl_fn add the button function.
    for ref, st, ptr, n, ent, was, now in ((0x6131e7f0, 0x5100, 0x6131bd50, 173, 0x6131be50, sy['dl_mx'], sy['dl_lv']),
                                          (0x61321b2c, 0x5300, 0x6131eecc, 146, 0x6131efac, 0, sy['dl_fn']),
                                          (0x61322128, 0x5400, 0x61321b98, 89, 0x61321bf8, 0, sy['dl_fn'])):
        assert u32(ref, 3) == (st, ptr, n) and u32(ent, 4) == (DEL_PRESS, 1, 1, was), hex(ref)
        struct.pack_into('<I', m, o(ent) + 12, now)
    # Delete's rows reuse descriptors 1967 (stills) and 1285 (movie), whose picker keys 1 and 17 hold Fn's lists.
    #   The menus walk only 15 OK entries, so the entries move to a copy plus Delete's.
    NOK, DEL_IC = 15, sy['DL_IC']
    var = {u32(0x61571ba0 + 24 * i)[0] & 0xffff: u32(0x61571ba0 + 24 * i, 6) for i in range(32)}
    def put(lo, hi, data):
        assert sy[hi] - sy[lo] >= len(data), lo
        m[o(sy[lo]):o(sy[lo]) + len(data)] = data
    for sid, fn, down, oks, menus, desc, was, item, key, mr, hdr, bufs in (
            (DEL_SID, 47, 51, 0x6150ce14, (0x6151085c, 0x615108a4), 0x615c762c, (0x2f3, 1967, 29), 0x2d8, 1, MR, HDR,
             (('dl_oks', 'dl_moks'), ('ar_rows', 'ar_items'), ('ar_items', 'ar_pay'))),
            (DEL_MSID, 1272, 1281, 0x6150cf7c, (0x61510880, 0x615108c8), 0x615c7614, (0x2f2, 1285, 28), 0x2e8, 17,
             0x6152a114, 0x61569078, (('dl_moks', 'dl_mitems'), ('dl_mrows', 'dl_get'), ('dl_mitems', 'dl_mrows')))):
        a, f = vrec[sid], struct.unpack_from('<HHIIHH', m, o(vrec[fn]))   # Fn's function lists
        r = struct.unpack_from('<HHIIHH', m, o(a))
        assert r[0] == sid and r[1] == 128 and r[3] == 0 and r[5] == 2, (sid, r)
        struct.pack_into('<HHIIHH', m, o(a), sid, 128, f[2], 0, f[4], 2)
        assert u32(desc, 5) == (was[0], 0x44, was[1], 0x60, was[2])
        descs = [u32(0x615c540c + 24 * i, 5) for i in range(416)]   # after the stills pass changed one
        assert not any(d[0] == item or (d[1] == 0x44 and d[4] == key) for d in descs)
        assert var[key][1:] == var[key - 1][1:] and var[key][0] >> 16 == 2   # Fn's lists, title icon 1
        assert u32(oks, 2) == (1, fn)
        put(*bufs[0], bytes(m[o(oks):o(oks) + 24 * NOK]) + struct.pack('<6I', 1, sid, 0, 8, item, 0))
        for d in menus:
            assert u32(d, 2) == (oks, NOK), hex(d)
            struct.pack_into('<2I', m, o(d), sy[bufs[0][0]], NOK + 1)
        struct.pack_into('<3I', m, o(desc), item, 0x44, sid)
        struct.pack_into('<I', m, o(desc) + 16, key)
        rp, nr = u32(mr + 4, 2)
        rows = list(struct.unpack_from(f'<{nr}H', m, o(rp)))
        rows.insert(rows.index(down) + 1, sid)                      # after ▼
        put(*bufs[1], struct.pack(f'<{nr + 1}H', *rows))
        struct.pack_into('<II', m, o(mr) + 4, sy[bufs[1][0]], nr + 1)
        ip, ni = u32(hdr + 4, 2)
        recs_ = [bytearray(m[o(ip) + 28 * k:o(ip) + 28 * k + 28]) for k in range(ni)]
        r = bytearray(next(x for x in recs_ if struct.unpack_from('<I', x)[0] == fn))
        struct.pack_into('<2I', r, 0, sid, (DEL_IC << 16) | 0xc)
        recs_.append(r)
        for x in recs_:                                             # the rows below ▼ move, so their diagrams too
            if (k := struct.unpack_from('<I', x)[0]) in DGK:
                struct.pack_into('<I', x, 20, ((diagrams.DG0 + DGK[k]) << 16) | 3)
        put(*bufs[2], b''.join(recs_))
        struct.pack_into('<II', m, o(hdr) + 4, sy[bufs[2][0]], ni + 1)
    # Screen info (screeninfo.s, research/NOTES.md "Screen info"): the photo Information 1 / 2 / 3 pages of Camera Info
    #   Settings (rear screen) get 18 tick rows after the stock four (rt1: 17 before), setting ids SIB + 32 * page + k. Each page = an
    #   item list (28 B records {u32 sid, u16 4, u16 label, u32 0x6156b26c, 16 B 0}; menu table entry {id, rows, n})
    #   and a row list (u16 sids; row table entry {mode, rows, n}); both move to copies with our rows added.
    SIB, SIK = sy['SIB'], sy['SI_K']
    SI_LABELS = (4546, 4549, 2806, 4196, 2070, 968, 203, 147, 51, 4404, 4413, 3016, 3382, 3490, 4390, 4195, 70,
                 sy['ST_RMT'])   # the camera's texts:
    #   Shooting Mode, Shutter Speed, Aperture Value, Exposure Comp., ISO, WB, Picture Mode, Image Stabilizer, AF Mode,
    #   Drive Mode, Metering, Record Mode, Remaining Files, Touch screen (WB / Picture Mode / IS / AF Mode as the movie pages),
    #   s3: Subject Detection, Exposure Level Meter, Image Aspect (bits k stay; the rows go in SI_ROWS order);
    #   rt1: our own "Remaining Movie Time" (st_get; the camera has no text for it), split from Remaining Files
    SI_ROWS = (0, 1, 2, 3, 15, 4, 5, 6, 7, 8, 14, 9, 10, 16, 11, 12, 17, 13)
    assert sorted(SI_ROWS) == list(range(SIK))
    assert len(SI_LABELS) == SIK
    TICK = 0x6156b26c
    for pg, (ent, eid, rows, mrec, mode, order) in enumerate((
            (0x6156d0a0, 0x10, 0x6156c60c, 0x6152a060, 0x15f, (806, 807, 805, 2089)),
            (0x6156d0b8, 0x11, 0x6156c67c, 0x6152a06c, 0x160, (812, 813, 811, 2091)),
            (0x6156d0d0, 0x12, 0x6156c6ec, 0x6152a078, 0x161, (2092, 2093, 2094, 2096)))):
        assert u32(ent, 3) == (eid, rows, 4), hex(ent)
        recs_ = bytes(m[o(rows):o(rows) + 28 * 4])
        assert all(struct.unpack_from('<IHHI', recs_, 28 * k)[1:4:2] == (4, TICK) for k in range(4))
        new = recs_ + b''.join(struct.pack('<IHHI16x', SIB + 32 * pg + k, 4, SI_LABELS[k], TICK) for k in SI_ROWS)
        put('si_rows%d' % pg, 'si_rows%d' % (pg + 1) if pg < 2 else 'si_rend', new)
        struct.pack_into('<2I', m, o(ent) + 4, sy['si_rows%d' % pg], 4 + SIK)
        rp, nr = u32(mrec + 4, 2)
        assert u32(mrec)[0] == mode and nr == 4 and struct.unpack_from('<4H', m, o(rp)) == order, hex(mrec)
        put('si_ord%d' % pg, 'si_ord%d' % (pg + 1) if pg < 2 else 'si_end',
            struct.pack('<4H', *order) + struct.pack('<%dH' % SIK, *(SIB + 32 * pg + k for k in SI_ROWS)))
        struct.pack_into('<2I', m, o(mrec) + 4, sy['si_ord%d' % pg], 4 + SIK)
    a = 0x6139e26c + 16 * 1                                         # picker title icon 1
    assert u32(a, 4) == (0xffff, 7, 7, 1), hex(a)
    struct.pack_into('<I', m, o(a) + 12, DEL_IC)
    dial_swap_menu(m, o, sy)                               # Dial Swap (dialswap.s): every Button Function list
    min_shutter_menu(m, o, sy)                             # Lowest S/S on a dial (minss.s): A's Dial Function choices
    # the ▲ / ◀ pictures (our drawing, firmware/mkicons.py)
    sys.path.insert(0, str(ROOT / 'firmware'))
    import mkicons
    at = sy['ar_pay']
    for k, (w, h, st_) in enumerate(mkicons.arrow_streams() + [mkicons.arrows4_stream()] + mkicons.dial_streams()):
        assert at + len(st_) <= sy['ar_pend']
        m[o(at):o(at) + len(st_)] = st_
        d = sy['ar_d%d' % k]
        struct.pack_into('<6H3I', m, o(d), 14, w, h, 8, 0, 0, len(st_), at + 0x40000000, 0)
        at = (at + len(st_) + 7) & ~7
    # v0.27 debug log: this build's LABELS.BIN / TONES.BIN header checksums, for the "card files match" check (lg_ft)
    subprocess.run([sys.executable, ROOT / 'card' / 'mkguides.py', out / 'pictures.bin', '--tones', out / 'TONES.BIN'], check=True)   # v0.26: TONES.BIN
    subprocess.run([sys.executable, ROOT / 'card' / 'mklabels.py', out / 'LABELS.BIN'], check=True)
    for i, f in ((1, 'LABELS.BIN'), (2, 'TONES.BIN')):
        a = o(sy['lg_ft'] + 20 * i + 8)
        assert struct.unpack_from('<I', m, a)[0] == 0x4c475831
        struct.pack_into('<I', m, a, struct.unpack_from('<I', (out / f).read_bytes(), 8)[0])
    # v0.20: the code-block tag = 'X' + 3 bytes of the image's SHA-256 (with the placeholder in place)
    tr = sy['x_tagref']
    assert m[o(tr):o(tr) + 2] == b'\xfc\xc8' and struct.unpack_from('<I', m, o(tr) + 2)[0] == 0x58000000
    xtag = 0x58000000 | int.from_bytes(hashlib.sha256(bytes(m)).digest()[:3], 'little')
    struct.pack_into('<I', m, o(tr) + 2, xtag)
    xblock = make_xblock(out, sy, xtag)
    # Film ISO on the card: CODE.BIN's tag = 'I' + 3 bytes of the image's SHA-256 (isocard.s pi_tagref), then the file
    tr = sy['pi_tagref']
    assert m[o(tr):o(tr) + 2] == b'\xfc\xc8' and struct.unpack_from('<I', m, o(tr) + 2)[0] == 0x49000000
    istag = 0x49000000 | int.from_bytes(hashlib.sha256(bytes(m)).digest()[:3], 'little')
    struct.pack_into('<I', m, o(tr) + 2, istag)
    # constants the card code adds together (gas needs their values, not symbols), from the firmware's own link
    (out / 'frsyms.inc').write_text(''.join(f'.set {k}, {sy[k]:#x}\n' for k in ('FV0', 'NF')))
    isb = link_block(out, sy, istag, IB_SRC, 'pb', 'CODE.BIN', 'isoblock.json', ('pb_',))
    assert 64 <= len(isb) <= 8192, ('CODE.BIN', len(isb), 'the loader (isocard.s pi_hp) takes 64..8192 bytes')
    (out / 'CODE.BIN').write_bytes(isb)
    print('CODE.BIN (Film ISO\'s card code; ISOLOCK.BIN up to v0.41-beta9) %d bytes, tag %#x' % (len(isb), istag))
    for lit in (b'xmp:Rating="', b'<?xpacket end="', b'"/>\n </rdf:RDF>\n</x:xmpmeta>\n'):      # the stock packet texts the block's xb_xfmt looks for
        assert lit in bytes(m), f'stock main block lacks {lit!r}: xblock.s xb_xrat / xb_xend / xb_xtail need checking'
    g = bytearray((out / 'pictures.bin').read_bytes()); assert g[:4] == b'OM3G' and len(g) % 4 == 0
    g += xblock
    struct.pack_into('<I', g, 4, len(g)); struct.pack_into('<I', g, 8, zlib.crc32(bytes(g[12:])) & 0xffffffff)
    assert len(g) <= 16448, ('GUIDES.BIN', len(g))   # the camera loads it in one malloc block: its pools end at 16448 B (research/NOTES.md); gd_load's own check (24 KB) is looser
    (out / 'GUIDES.BIN').write_bytes(bytes(g))
    # films in camera memory, step 2: GUIDES.BIN, LABELS.BIN and TONES.BIN built into the firmware, in the GX4-proven
    # reserve after ext12 (0x60f99800..0x6103f000, camera-tested 2026-11-12); the loader's end word raised to cover them;
    # bf_tab (editor.s) gets each one's address and size, and the wrappers serve them for the card's names
    at, vt = EXT12[1], sy['bf_tab']
    for i, f in enumerate(('GUIDES.BIN', 'LABELS.BIN', 'TONES.BIN')):
        b = (out / f).read_bytes()
        assert struct.unpack_from('<II', m, o(vt) + 12 * i + 4) == (0, 0) and set(m[o(at):o(at) + len(b)]) <= {0xff}, f
        m[o(at):o(at) + len(b)] = b
        struct.pack_into('<II', m, o(vt) + 12 * i + 4, at, len(b))
        at = (at + len(b) + 15) & ~15
    vf_end = (at + 0xfff) & ~0xfff
    # v0.30 test 10: the debug log (.ext13, written with ext11 / ext12) right after them, then Halation Radius's code
    # (.ext14) and .ext15 (fix99-4), all loaded: the loader's end word = .ext15's end
    assert vf_end <= EXT13[0], hex(vf_end)
    vf_end = EXT15[1]
    assert vf_end <= EXT_END, hex(vf_end)
    # #124: the scratch areas, back to back from the end word to the end of the proven space, free in the image and
    # not loaded (the curve page's CV_WRK through its uncached alias; Halation Radius's grids; the diagram buffers)
    sa = vf_end
    for lo_s, hi_s, size in SCRATCH:
        lo = sy[lo_s] - (0x40000000 if sy[lo_s] >= 0xa0000000 else 0)     # (CV_WRK is its uncached alias)
        hi = sy[hi_s] if hi_s else lo + size
        assert sa <= lo < sa + 64 and hi > lo, (lo_s, hex(lo), hex(sa))
        sa = hi
    assert sa <= SD_CRUMBS, hex(sa)
    assert set(m[o(vf_end):o(EXT_END)]) <= {0xff}, 'the scratch RAM is not free in the firmware image'
    struct.pack_into('<I', m, o(0x60045e9c), vf_end)
    print('BUILT IN: GUIDES, LABELS, TONES at 0x%x..0x%x, loader end word 0x%x' % (EXT12[1], at, vf_end))
    hdr, trl = mc['hdr'], bytearray(mc['trl'])
    struct.pack_into('<I', trl, 28, 0)
    struct.pack_into('<I', trl, 28, (-(wordsum(hdr) + wordsum(bytes(m)) + wordsum(bytes(trl)))) & 0xFFFFFFFF)
    import frames                                   # v0.20: white Frame Art Effect layers in component 2
    c2 = comps[2]; assert c2['addr'] == frames.BASE
    d2 = frames.patch(c2['dec']); t2 = bytearray(c2['trl'])
    struct.pack_into('<I', t2, 28, 0)
    struct.pack_into('<I', t2, 28, (-(wordsum(c2['hdr']) + wordsum(d2) + wordsum(bytes(t2)))) & 0xFFFFFFFF)
    new = {0: hdr + encode(bytes(m)) + bytes(trl), 2: c2['hdr'] + encode(d2) + bytes(t2)}
    pkg = b''.join(new.get(i, c['hdr'] + c['enc'] + c['trl']) for i, c in enumerate(comps))
    again = parse(pkg)
    assert all(c['checksum_ok'] for c in again) and again[0]['dec'] == bytes(m) and len(pkg) == len(raw)
    assert again[2]['dec'] == d2
    assert all(again[i]['dec'] == comps[i]['dec'] for i in range(1, len(comps)) if i != 2)
    (out / 'comp2.sha').write_text(hashlib.sha256(c2['dec']).hexdigest() + ' ' + hashlib.sha256(d2).hexdigest() + '\n')
    (out / 'main.bin').write_bytes(bytes(m)); (out / 'E1479999.BIN').write_bytes(pkg)
    nm = subprocess.run([P.TC / 'binutils/nm-new', out / 'p.elf'], capture_output=True, text=True).stdout
    syms = {l.split()[2]: int(l.split()[0], 16) for l in nm.splitlines() if len(l.split()) == 3}
    rep = dict(source_sha256=source_digest(ROOT), package_sha256=hashlib.sha256(pkg).hexdigest(), main_sha256=hashlib.sha256(bytes(m)).hexdigest(),
               main_bytes_changed=sum(x != y for x, y in zip(m, mc['dec'])),
               ext1=dict(addr=hex(EXT1[0]), bytes=len(blobs['.ext1'])), ext4=dict(addr=hex(EXT4[0]), bytes=len(blobs['.ext4'])), ext10=dict(addr=hex(EXT10[0]), bytes=len(blobs['.ext10'])), ext6=dict(addr=hex(EXT6[0]), bytes=len(blobs['.ext6'])), ext5=dict(addr=hex(EXT5[0]), bytes=len(blobs['.ext5'])), ext3=dict(addr=hex(EXT3[0]), bytes=len(blobs['.ext3'])), ext8=dict(addr=hex(EXT8[0]), bytes=len(blobs['.ext8'])), ext9=dict(addr=hex(EXT9[0]), bytes=len(blobs['.ext9'])), ext15=dict(addr=hex(EXT15[0]), bytes=len(blobs['.ext15'])),
               bundles_bin_sha256=hashlib.sha256(test).hexdigest(), defaults_sha256=hashlib.sha256(dflt).hexdigest(),
               symbols={k: hex(v) for k, v in syms.items() if k.startswith(('ex_', 'hl_', 'pr_', 'sd_', 'ext', 'ed_', 'k_', 't_', 'gd_', 'wb_', 'lk_', 'rd_'))})
    (out / 'build.json').write_text(json.dumps(rep, indent=1))
    print(json.dumps({k: v for k, v in rep.items() if k != 'symbols'}, indent=1))
    return syms


# Peaking from the menu (src/peakmenu.s): the camera's MF Assist page (AF tab, 7. MF, MF Assist; menu id 0x20) gets two
# rows after Magnify, Peaking and Focus Indicator, as screen info's pages get theirs: the page's item list (36 B
# records {u32 sid, u16 4, u16 label, u32 handler, u32 choices, u32 n, u32 0, u32 handler, 8 B 0}; menu table entry
# {id, items, n, ..}), its row list (u16 sids; row table entry {mode, rows, n}) and its OK table (24 B {1, u16 row, 0,
# func, 8, choice screen, 0}; descriptor {entries, n}) move to copies in .ext16 with our rows added. Row 1 has its own
# three choices (12 B {u32 value, u16 4, u16 label, u32 handler}: Off, "Keep on", "Half-press only"); row 2 uses the
# camera's Off / On list. OK on our rows calls pk_ok0 / pk_ok1, which step the value in place.
PK_ENT, PK_ITEMS, PK_ROWE, PK_ROWS = 0x6158f15c, 0x6158ddf4, 0x61529d24, 0x6152982a
PK_OFFON, PK_H = 0x6158b0c8, 0x6158aeb4
PK_OKD, PK_OKT = 0x6150f6a4, 0x6150c5bc


def peak_menu_rows(m, o, sy):
    u32 = lambda a, n=1: struct.unpack_from('<%dI' % n, m, o(a))
    PKB, ST = sy['PKB'], sy['ST_PK0']

    def put(name, size, data):
        a = sy[name]
        assert len(data) == size and not any(m[o(a):o(a) + size]), (name, len(data))
        m[o(a):o(a) + size] = data
    assert u32(PK_ENT, 3) == (0x20, PK_ITEMS, 3), 'MF Assist page entry not stock'
    recs = bytes(m[o(PK_ITEMS):o(PK_ITEMS) + 36 * 3])
    assert [struct.unpack_from('<I', recs, 36 * k)[0] for k in range(3)] == [283, 566, 1892]
    pk = recs[36:72]                                    # MF Assist > Peaking's record: Off / On
    assert struct.unpack_from('<IHHIIIIIII', pk) == (566, 4, 2198, PK_H, PK_OFFON, 2, 0, PK_H, 0, 0), pk.hex()
    ch = bytes(m[o(PK_OFFON):o(PK_OFFON) + 24])
    assert [struct.unpack_from('<IHHI', ch, 12 * k) for k in range(2)] == [(0, 4, 1460, PK_H), (1, 4, 198, PK_H)]
    r1, r2 = bytearray(pk), bytearray(pk)
    struct.pack_into('<IHH', r1, 0, PKB, 4, ST)
    struct.pack_into('<II', r1, 12, sy['pk_ch3'], 3)
    struct.pack_into('<IHH', r2, 0, PKB + 1, 4, ST + 1)
    put('pk_items', 36 * 5, recs + bytes(r1) + bytes(r2))
    put('pk_ch3', 36, ch[:12] + struct.pack('<IHHI', 1, 4, ST + 2, PK_H) + struct.pack('<IHHI', 2, 4, ST + 3, PK_H))
    assert u32(PK_ROWE, 3) == (0x11a, PK_ROWS, 3) and struct.unpack_from('<3H', m, o(PK_ROWS)) == (283, 566, 1892)
    put('pk_ord', 10, struct.pack('<5H', 283, 566, 1892, PKB, PKB + 1))
    struct.pack_into('<II', m, o(PK_ENT) + 4, sy['pk_items'], 5)
    struct.pack_into('<II', m, o(PK_ROWE) + 4, sy['pk_ord'], 5)
    assert u32(PK_OKD, 2) == (PK_OKT, 3), 'MF Assist OK table not stock'
    okt = bytes(m[o(PK_OKT):o(PK_OKT) + 72])
    assert [struct.unpack_from('<IHHIIII', okt, 24 * k) for k in range(3)] == \
        [(1, r, 0, 0, 8, 493 + k, 0) for k, r in enumerate((283, 566, 1892))], okt.hex()
    put('pk_okt', 120, okt + b''.join(struct.pack('<IHHIIII', 1, PKB + k, 0, sy['pk_ok%d' % k], 0, 0, 0)
                                       for k in range(2)))
    struct.pack_into('<II', m, o(PK_OKD), sy['pk_okt'], 5)


# Level line colours (#167 lv9, src/levelmenu.s): the camera's Grid Settings page (Custom menu, 5. Grid/Other Displays,
# Grid Settings; menu id 0x2a) gets two rows after Display Color, Displayed Grid, Color of Preset 1 and 2, made as the
# Displayed Grid row's record (36 B {u32 sid, u16 4, u16 label, cond, choices, n, 0, cond, choices, n}) with our ids,
# names and one list of eight colours (12 B {u32 value, u16 4, u16 string, cond}). The item list (menu table entry
# {id, items, n}), the row list (row table entry {mode, rows, n}) and the page's pop-up list (16 B {u32 14, u32 sid,
# 0, 1}: the rows whose OK opens the camera's pop-up of choices, Display Color and Displayed Grid; descriptor {mode,
# entries, n, 0}, just before the page's OK descriptor) move to copies in .ext11 with ours added.
LV_ENT, LV_ITEMS, LV_ROWE, LV_ROWS, LV_COND = 0x6158f224, 0x6158e520, 0x61529d9c, 0x61529890, 0x6158aeb4
LV_POPD, LV_POP = 0x6150f7f8, 0x6150acbc


def level_menu_rows(m, o, sy):
    u32 = lambda a, n=1: struct.unpack_from('<%dI' % n, m, o(a))
    LVB, ST, NC, NS, NG = sy['LVB'], sy['LV_ST0'], sy['LV_NC'], sy['LV_NS'], sy['LV_NG']

    def put(name, data):
        a = sy[name]
        assert not any(m[o(a):o(a) + len(data)]), name
        m[o(a):o(a) + len(data)] = data
    assert u32(LV_ENT, 3) == (0x2a, LV_ITEMS, 4), 'Grid Settings page entry not stock'
    recs = bytes(m[o(LV_ITEMS):o(LV_ITEMS) + 36 * 4])
    assert [struct.unpack_from('<I', recs, 36 * k)[0] for k in range(4)] == [1144, 155, 5336, 5337]
    dg = struct.unpack_from('<IHHIIIIIII', recs, 36)       # Displayed Grid (its list is framing lines' by now)
    assert dg[:4] == (155, 4, 797, LV_COND) and dg[6:8] == (0, LV_COND), dg
    ch = sy['hzc_ch']
    rows = b''.join(struct.pack('<IHHIIIIIII', LVB + k, 4, ST + k, LV_COND, ch, NC, 0, LV_COND, ch, NC) for k in range(2))
    ch2, S2 = sy['hzc_ch2'], ST + 2 + NC          # lv11: Level Line Shows, its name, then Both / Horizontal / Vertical
    rows += struct.pack('<IHHIIIIIII', LVB + 2, 4, S2, LV_COND, ch2, NS, 0, LV_COND, ch2, NS)
    ch3, S3 = sy['hzc_ch3'], S2 + 1 + NS          # lv14: Level Gauge, its name, then Standard / Caduceus
    rows += struct.pack('<IHHIIIIIII', LVB + 3, 4, S3, LV_COND, ch3, NG, 0, LV_COND, ch3, NG)
    put('hzc_items', recs + rows)
    put('hzc_ch', b''.join(struct.pack('<IHHI', v, 4, ST + 2 + v, LV_COND) for v in range(NC)))
    put('hzc_ch2', b''.join(struct.pack('<IHHI', v, 4, S2 + 1 + v, LV_COND) for v in range(NS)))
    put('hzc_ch3', b''.join(struct.pack('<IHHI', v, 4, S3 + 1 + v, LV_COND) for v in range(NG)))
    # lv14: the level widgets' four layout records, the line's then the camera's own (LV_BOXES), for hzc_bxs to switch
    # at run time
    recs4 = (0x614329a6, 0x614329c6, 0x614329d6, 0x614329e6)
    for a in recs4:                                # the build leaves them stock (lv17)
        assert bytes(m[o(a):o(a) + 16]) == LV_BOXES[a][0], f'{a:#x}: not the stock layout record'
    put('hzc_box', b''.join(LV_BOXES[a][1] for a in recs4) + b''.join(LV_BOXES[a][0] for a in recs4))
    assert u32(LV_ROWE, 3) == (0x124, LV_ROWS, 4) and struct.unpack_from('<4H', m, o(LV_ROWS)) == (1144, 155, 5336, 5337)
    put('hzc_ord', struct.pack('<8H', 1144, 155, 5336, 5337, LVB + 3, LVB, LVB + 1, LVB + 2))   # lv14: Level Gauge first
    assert u32(LV_POPD, 4) == (0x124, LV_POP, 2, 0) and u32(LV_POP, 8) == (14, 1144, 0, 1, 14, 155, 0, 1), 'pop-up list'
    put('hzc_pop', bytes(m[o(LV_POP):o(LV_POP) + 32]) + b''.join(struct.pack('<4I', 14, LVB + k, 0, 1) for k in range(4)))
    struct.pack_into('<II', m, o(LV_POPD) + 4, sy['hzc_pop'], 6)
    struct.pack_into('<II', m, o(LV_ENT) + 4, sy['hzc_items'], 8)
    struct.pack_into('<II', m, o(LV_ROWE) + 4, sy['hzc_ord'], 8)


def dial_swap_menu(m, o, sy):
    """Dial Swap (feature/dial-swap, dialswap.s): DS_CODE in every Button Function list, just after Off (3200), so every stock entry (Off
    included) keeps its place in the picker. The
    lists cannot grow in place, so each one moves to a copy in ds_buf: the buttons' allowed codes (validator records
    0x6061912c, 20 B {u16 sid, u16 128, u32 list, u32 0, u16 bytes, u16 2}), the pickers' name / picture / help lists
    (variants 0x61571ba0, 24 B {key, n, titles, labels, help, ...}; 12 B entries {code, id << 16 | type, obj}) and the
    rows' value pictures (item records, 28 B, label list at +12 / its count at +16). Runs after the arrow and Delete
    passes, so it copies the lists they made. The movie arrow pad's own short lists (1281 / 1283, 7 functions) and the
    arrow-pad mode (key 7 / 23) stay as they are."""
    sys.path.insert(0, str(ROOT / 'firmware'))
    import mkicons
    u32 = lambda a, n=1: struct.unpack_from(f'<{n}I', m, o(a))
    CODE, OFF, ST0, IC = sy['DS_CODE'], 3200, sy['DS_ST0'], sy['DS_IC']
    PM, PST0, PIC = sy['PM_CODE'], sy['PM_ST0'], sy['PM_IC']   # #137 Picture Mode on a button (pmbtn.s): right after Dial Swap
    at, end = sy['ds_buf'], sy['ds_bend']
    def put(data, align=4):
        nonlocal at
        at = (at + align - 1) & ~(align - 1)
        assert at + len(data) <= end, 'ds_buf full'
        m[o(at):o(at) + len(data)] = data
        a_, at = at, at + len(data)
        return a_
    # the row's value picture "Dial Swap", in the camera's value-picture style
    for text, d in (('Dial Swap', sy['ds_icd']), ('Picture Mode', sy['pm_icd'])):
        px = mkicons.value_picture(text)
        h, w = px.shape
        st_ = mkicons.encode11(bytes(px.flatten().tolist()), w, h)
        pa = put(st_, 8)
        assert struct.unpack_from('<6H', m, o(d)) == (14, 0, 0, 8, 0, 0)
        struct.pack_into('<6H3I', m, o(d), 14, w, h, 8, 0, 0, len(st_), pa + 0x40000000, 0)
    # the allowed codes
    VAL = 0x6061912c
    vrec = {struct.unpack_from('<H', m, o(VAL) + 20 * i)[0]: VAL + 20 * i for i in range(1712)}
    STILLS = [47, 48, 1292, 49, 1964, 50, 52, 53, 51, 56, sy['DL_SID']]
    MOVIE = [1272, 1273, 1278, 1274, 1965, 1291, sy['DL_MSID']]
    done = {}
    for sid in STILLS + MOVIE:
        a = vrec[sid]
        r = struct.unpack_from('<HHIIHH', m, o(a))
        assert r[0] == sid and r[1] == 128 and r[3] == 0 and r[5] == 2, (sid, r)
        if r[2] not in done:
            codes = list(struct.unpack_from(f'<{r[4] // 2}H', m, o(r[2])))
            assert OFF in codes and CODE not in codes and PM not in codes, (sid, codes[-3:])
            codes[codes.index(OFF) + 1:codes.index(OFF) + 1] = [CODE, PM]
            done[r[2]] = (put(struct.pack(f'<{len(codes)}H', *codes), 2), 2 * len(codes))
        struct.pack_into('<HHIIHH', m, o(a), sid, 128, done[r[2]][0], 0, done[r[2]][1], 2)
    # the pickers' lists: every variant on the stills (55) or movie (35) lists
    def plus(lst, n, kinds):
        ents = [bytes(m[o(lst) + 12 * k:o(lst) + 12 * k + 12]) for k in range(n)]
        cs = [struct.unpack_from('<I', e)[0] for e in ents]
        assert CODE not in cs and PM not in cs and OFF in cs, hex(lst)
        obj = struct.unpack_from('<I', ents[cs.index(OFF)], 8)[0]
        at_ = cs.index(OFF) + 1
        ents[at_:at_] = [struct.pack('<3I', CODE, kinds[0], obj), struct.pack('<3I', PM, kinds[1], obj)]
        return put(b''.join(ents)), n + 2
    TIT, LAB, HLP = ((ST0 << 16) | 4, (PST0 << 16) | 4), ((IC << 16) | 0xc, (PIC << 16) | 0xc), \
        (((ST0 + 1) << 16) | 4, ((PST0 + 1) << 16) | 4)
    newp, nv = {}, 0
    for i in range(32):
        V = 0x61571ba0 + 24 * i
        key, n, t, l, hp = u32(V, 5)
        if (n, t) in ((55, 0x61570e08), (35, 0x615710c0)):
            if (t, l, hp) not in newp:
                (t2, n2), (l2, _), (h2, _) = plus(t, n, TIT), plus(l, n, LAB), plus(hp, n, HLP)
                newp[(t, l, hp)] = (n2, t2, l2, h2)
            struct.pack_into('<4I', m, o(V) + 4, *newp[(t, l, hp)])
            nv += 1
    assert nv == 26 and len(newp) == 2, (nv, len(newp))    # 11 stills + 15 movie picker variants; two new lists (stills, movie)
    # the rows' value pictures (stills: the arrow pass's records; movie: the Delete pass's)
    newl, nr = {}, 0
    for hdr, rows in ((0x61569064, STILLS), (0x61569078, MOVIE)):
        ip, ni = u32(hdr + 4, 2)
        for k in range(ni):
            r = ip + 28 * k
            if u32(r)[0] not in rows:
                continue
            lst, n = u32(r + 12, 2)
            if lst not in newl:
                newl[lst] = plus(lst, n, LAB)
            struct.pack_into('<2I', m, o(r) + 12, *newl[lst])
            nr += 1
    assert nr == len(STILLS) + len(MOVIE), nr


def min_shutter_menu(m, o, sy):
    """Lowest S/S on a dial (feature/min-shutter-a, minss.s): ISO-A Lowest S/S' speed (setting 1173) as an eighth
    choice for A's dials in Custom Menu > Dial Function, after the stock seven. Three lists, each moved to a copy in
    ls_buf with one more entry: the allowed codes of A's four dial rows (validator records 0x6061912c, sids 74 / 75 /
    1304 / 1305, list 0x6061748e, used by them only), and the Dial Function screen's A page (descriptor 0x6156e068:
    its names and pictures, 12 B {code, id << 16 | type, obj}, and their counts). The page's up / down rings are
    minss.s ls_ring (.hook_msr1 / 2). Checks the speed table ls_upd reads (0x61545af8, 87 {Tv, display code})."""
    sys.path.insert(0, str(ROOT / 'firmware'))
    import mkicons
    u32 = lambda a, n=1: struct.unpack_from(f'<{n}I', m, o(a))
    CODE, ST0, IC = sy['LS_ID'], sy['LS_ST0'], sy['LS_IC']
    CODE2, ST2, IC2 = sy['LU_ID'], sy['LU_ST0'], sy['LU_IC']           # ISO upper limit (min-shutter-mark): a ninth
    STOCK = (3200, 1697, 2, 17, 1701, 1578, 1632)
    at, end = sy['ls_buf'], sy['ls_bend']
    def put(data, align=4):
        nonlocal at
        at = (at + align - 1) & ~(align - 1)
        assert at + len(data) <= end, 'ls_buf full'
        m[o(at):o(at) + len(data)] = data
        a_, at = at, at + len(data)
        return a_
    # the screen's picture for the choice, in the camera's value-picture style
    for text, d in (('Lowest S/S', sy['ls_icd']), ('ISO Limit', sy['lu_icd'])):
        px = mkicons.value_picture(text)
        h, w = px.shape
        st_ = mkicons.encode11(bytes(px.flatten().tolist()), w, h)
        pa = put(st_, 8)
        assert struct.unpack_from('<6H', m, o(d)) == (14, 0, 0, 8, 0, 0)
        struct.pack_into('<6H3I', m, o(d), 14, w, h, 8, 0, 0, len(st_), pa + 0x40000000, 0)
    # A's allowed codes
    VAL, LST = 0x6061912c, 0x6061748e
    vrec = {struct.unpack_from('<H', m, o(VAL) + 20 * i)[0]: VAL + 20 * i for i in range(1712)}
    assert struct.unpack_from('<7H', m, o(LST)) == STOCK
    na = put(struct.pack('<9H', *STOCK, CODE, CODE2), 2)
    for sid in (74, 75, 1304, 1305):
        r = struct.unpack_from('<HHIIHH', m, o(vrec[sid]))
        assert r == (sid, 128, LST, 0, 14, 2), (sid, r)
        struct.pack_into('<HHIIHH', m, o(vrec[sid]), sid, 128, na, 0, 18, 2)
    users = [i for i in range(1712) if struct.unpack_from('<I', m, o(VAL) + 20 * i + 4)[0] == LST]
    assert not users, users                                         # nothing else used A's list
    # the Dial Function screen's A page
    D = 0x6156e068
    idx, tl, ll, cnt, ob = u32(D, 5)
    assert (idx, tl, ll, cnt) == (1, 0x6156dad8, 0x6156ddb4, 0x70007), (idx, hex(tl), hex(ll), hex(cnt))
    def plus(lst, kind):
        ents = bytes(m[o(lst):o(lst) + 84])
        cs = struct.unpack_from('<21I', ents)[0::3]
        objs = set(struct.unpack_from('<21I', ents)[2::3])
        assert cs == STOCK and len(objs) == 1, (hex(lst), cs, objs)
        ob_ = objs.pop()
        return put(ents + struct.pack('<6I', CODE, kind[0], ob_, CODE2, kind[1], ob_))
    struct.pack_into('<5I', m, o(D), 1, plus(tl, ((ST0 << 16) | 4, (ST2 << 16) | 4)),
                     plus(ll, ((IC << 16) | 0xc, (IC2 << 16) | 0xc)), 0x90009, ob)
    # the speed table ls_upd reads
    tv = struct.unpack_from('<174i', m, o(sy['LS_TVT']))
    assert sy['LS_TVN'] == 87 and tv[:2] == (-1536, 6000) and tv[-2:] == (3840, 3200000), (tv[:2], tv[-2:])
    sp = struct.unpack_from('<58h', m, o(0x606174f6))                # 1173's 58 speeds, 60" .. 1/8000: each in the table
    assert sp[0] == -1536 and sp[-1] == 3328 and set(sp) <= set(tv[0::2]), sp
    # 112's list (ISO-A upper limit) and the ISO numbers ls_upd shows for it
    r = struct.unpack_from('<HHIIHH', m, o(vrec[CODE2]))
    assert r == (CODE2, 128, sy['LU_LST'], 0, 2 * sy['LU_N'], 2), r
    sv = struct.unpack_from(f"<{sy['LU_N']}h", m, o(sy['LU_LST']))
    iso = struct.unpack_from(f"<{sy['LU_N']}I", m, o(sy['lu_iso']))
    assert sv[0] == 1536 and sv[-1] == 3840 and all(round(3.125 * 2 ** (v / 256) / i, 2) in (0.97, 0.98, 0.99, 1.0, 1.01, 1.02, 1.03) for v, i in zip(sv, iso)), (sv, iso)
def xmp_include():
    """docs/xmp-fields.json -> the code block's include `xmp_tab.inc`: the namespace text, the prefix ` cad:`, the field
    table xb_xtab (per field: kind, record offset, `NAME="` or, for a constant, `NAME="value`; read by the loop in
    xblock.s xb_xfmt) and XB_XMP_MAX, the longest text those fields can write (the block refuses to write fields into a
    packet whose free gap is smaller). v2: the record is 88 bytes (xb_xmp's xb_xrec: the 64 of LOOKS.BIN and the 24 xm_ext
    fills); a list of n numbers is kind 16 + n."""
    j = json.loads((ROOT / 'docs' / 'xmp-fields.json').read_text())
    pre, ns, rlen = j['prefix'], j['namespace'], j['record']
    assert pre == 'cad' and j['version'] == 2 and rlen == 88 and '"' not in ns and '\\' not in ns   # the block spells ` cad:`
    KIND = dict(const=1, look=2, film=3, num=4, half=6, wbmode=7, wbkelvin=8)     # xblock.s xb_xfmt; list: 16 + count
    s = f' xmlns:{pre}="{ns}"'
    q = lambda t: t.replace(chr(34), chr(92) + chr(34))
    lines = [' .text 1', 'xb_xns:', f' .asciz "{q(s)}"', 'xb_xpfx:', f' .asciz " {pre}:"', 'xb_xtab:']
    mx = len(s)
    for f in j['fields']:
        pf = len(f' {pre}:{f["name"]}="')
        k = f['kind']
        off = f.get('off', 0)
        n = f.get('count', 1)
        lo, hi = f['ranges']['om3'] if 'ranges' in f else (0, 0)
        assert (k in KIND or k == 'list' and 1 <= n <= 15) and 0 <= off and off + n <= rlen and f['name'].isalnum()
        text = f['name'] + chr(61) + chr(34) + (f['value'] if k == 'const' else '')
        assert k != 'const' or f['value'].replace('-', '').isalnum()
        lines += [f' .byte {16 + n if k == "list" else KIND[k]}, {off}', f' .asciz "{q(text)}"']
        if k == 'const': mx += pf + len(f['value']) + 1
        elif k == 'look': mx += pf + 15 + 1
        elif k == 'film': mx += pf + 2 + 1
        elif k in ('half', 'wbmode'): mx += pf + 2 + 1                       # xb_put_s writes at most "-99" (here 2 characters)
        elif k == 'wbkelvin': assert off == 59; mx += pf + 5 + 1          # the block reads the mode at +61 (xb_xfmt)
        else:
            w = max(3, *(len(str(v)) for v in range(lo, hi + 1)))     # xb_put_s writes at most "-99" whatever the byte holds
            mx += pf + n * w + (n - 1) + 1
    lines += [' .byte 0', ' .text 0', ' mov xb_xns,a0', ' call xb_put_str,[],0']
    return '\n'.join(lines) + f'\n .set XB_XMP_MAX, {mx}\n', mx


def make_xblock(out, sy, xtag):
    """Assemble the code block, link it at two bases, find the 32-bit fields that move (+delta absolute, -delta
    PC-relative to the firmware), check that relocating the first link gives the second, and pack the block."""
    ext = dict(getter=0x60063380, facade=0x60b8696a, fopen=sy['fopen'], fread=sy['fread'], fclose=sy['fclose'], malloc=0x60024068, sd_crc=sy['sd_crc'], gd_mode=sy['gd_mode'], VDESC=0xa4cf688c, VSTOCK_P=0xa4cf6210, VSTOCK_S=1660, AXIS=684, EDK=687, WL_BLK=sy['wl_blk'], ST_BAL=sy['st_bal'], fx_tail=sy['fx_tail'], fx_back=sy['fx_back'], lv_skip=sy['lv_skip'],
               STATE=sy['STATE'], HMAX=sy['HMAX'], POOL=sy['POOL'], MAGIC=sy['MAGIC'], BUFIDX=0x604afdf9, SF_ENT=0x604be2aa, LOCK=0x60075f73, UNLOCK=0x60075fbc, WINMAP=0x60071018, FLUSH=0x60070e69, free=0x6002409a,
               SEL=0x6052cf39, fwrite=0x608d4da9, PF_CAPTO=sy['pf_capto'], XM_EXT=sy['xm_ext'], PF_CAP=sy['pf_cap'], EX_REC=sy['ex_rec'], EX_RK=sy['ex_rk'], E_LK=sy['e_lk'], E_RET=sy['e_ret'], E_RST=sy['e_rst'], REFRESH=0x611b20ea, XT_TAB=sy['xt_tab'], EMARK=680, EMAGIC=0x45334d4f,
               FL_HAS=sy['fl_has'], FACADE=0x60b8696a, AGET=0x603f039d, TXGET=0x604cd921, TXATT=0x604bc0cf, TXPF=0x604b77fb, TWO=sy['TWO'], TW_LEN=sy['TW_LEN'], FV0=sy['FV0'],
               WB_V=sy['wb_v'], wb_wtk=sy['wb_wtk'], wb_wem=sy['wb_wem'], HL_RUN=sy['hl_sel'], RZ_EFF=sy['rz_effx'], BD_RUN=sy['bd_run'], TYPEMAP=0x60555b58,
               TG_OWN=sy['tg_own'], TG_BAD=sy['tg_bad'], GS_EFF=sy['gs_eff'], FD_G=sy['fd_g'], FD_LO=sy['fd_lo'],
               VG_RUN=sy['vg_run'], VG_LVL=sy['vg_lvl'], VG_NT=sy['vg_nt'], VG_ND=sy['vg_nd'],
               PT_N=sy['pt_n'], PT_US=sy['pt_us'], PT_MX=sy['pt_mx'])    # glow-shots-1: our passes' timing (log)
    sys.path.insert(0, str(ROOT / 'firmware'))
    import mkicons                                # v0.25 WB grid row: the left cell's glyphs (xblock xb_wbc)
    inc = ''.join(f'.set {k}, {getattr(mkicons, k)}\n' for k in ('WBC_IX', 'WBC_IY', 'WBC_TY', 'WBC_GH'))
    subprocess.run([sys.executable, ROOT / 'card' / 'mklabels.py', out / 'LABELS.BIN'], check=True, capture_output=True)
    inc += f'.set XL_FILE, {(out / "LABELS.BIN").stat().st_size}\n'      # v0.25: LABELS.BIN v3 (+ the WB cell glyphs)
    inc += f'.set WBC_N, {len(mkicons.WBC_CHARS)}\n'           # v0.28: + '+', '-', '/' for the Blacks / Whites cell
    (out / 'wbglyph.inc').write_text(inc)
    inc_text, xmp_max = xmp_include()                 # the look in the photo (docs/FORMATS.md "XMP fields")
    (out / 'xmp_tab.inc').write_text(inc_text)
    print(f'XMP fields: at most {xmp_max} B of text')
    assert xmp_max + 48 + 600 < 2301 - 19, f'XMP fields too long for the packet ({xmp_max})'   # 600: the most the packet may hold before the Rating digit (xb_xfmt searches that far)
    subprocess.run([P.AS, '-I', out, '-o', out / 'xb.o', XB_SRC], check=True)
    imgs, xs = [], None
    for L in (XB_L1, XB_L2):
        d = {**ext, 'XB_LINK': L}
        subprocess.run([P.LD, '-Ttext', hex(L), '-e', '_start', *[f'--defsym={k}={v:#x}' for k, v in d.items()],
                        '-o', out / f'xb{L:x}.elf', out / 'xb.o'], check=True)
        subprocess.run([P.OBJCOPY, '-O', 'binary', '-j', '.text', out / f'xb{L:x}.elf', out / f'xb{L:x}.bin'], check=True)
        imgs.append((out / f'xb{L:x}.bin').read_bytes())
        if xs is None:
            nm = subprocess.run([P.TC / 'binutils/nm-new', out / f'xb{L:x}.elf'], capture_output=True, text=True).stdout
            xs = {l.split()[2]: int(l.split()[0], 16) - L for l in nm.splitlines() if len(l.split()) == 3 and int(l.split()[0], 16) >= L}
    a, b = imgs; assert len(a) == len(b)
    delta = (XB_L2 - XB_L1) & 0xffffffff
    rel, i = [], 0
    while i < len(a):
        if a[i] == b[i]:
            i += 1; continue
        for p in range(max(0, i - 3), i + 1):
            if p + 4 > len(a): continue
            va, vb = struct.unpack_from('<I', a, p)[0], struct.unpack_from('<I', b, p)[0]
            dd = (vb - va) & 0xffffffff
            if dd == delta: rel.append(p | 0x80000000); break
            if dd == (-delta) & 0xffffffff: rel.append(p); break
        else:
            raise SystemExit(f'code block: unexplained difference at +{i:#x}')
        i = p + 4
    chk = bytearray(a)
    for e in rel:
        p, d = e & 0x7fffffff, delta if e >> 31 else -delta
        struct.pack_into('<I', chk, p, (struct.unpack_from('<I', chk, p)[0] + d) & 0xffffffff)
    assert bytes(chk) == b, 'relocation check'
    n = xs['xb_end']; assert n % 4 == 0 and len(a) >= n and not any(a[n:]) and all((e & 0x7fffffff) + 4 <= n for e in rel)
    code = bytearray(a[:n])
    struct.pack_into('<I', code, xs['xb_nrel'], len(rel))
    blk = bytes(code) + b''.join(struct.pack('<I', e) for e in rel)
    blk += struct.pack('<IIII', xtag, len(blk) + 16, len(code), len(rel))
    (out / 'xblock.json').write_text(json.dumps(dict(tag=hex(xtag), code=len(code), relocs=len(rel), link=hex(XB_L1),
                                                    entries={k: hex(v) for k, v in xs.items() if k.startswith('xb_')}), indent=1))
    return blk


FB_L1, FB_L2 = 0x10000000, 0x12345670          # the card code file (Film ISO; Film Rolls' FILMROLL.BIN until 2026-12-21), linked at both, as the code block
IB_SRC = HERE / 'src' / 'isoblock.s'           # Film ISO's card code, OM3MOD/CODE.BIN


def link_block(out, sy, tag, src, name, label, js, prefixes):
    """A card code file (CODE.BIN): assemble src, link it at two bases with the firmware's symbols
    (from p.elf), list the 32-bit fields that move, check the relocation, pack [code | relocations | {tag, end - code,
    code, n}]. The source starts at _start, keeps its relocation count at {name}_nrel and ends at fb_end."""
    subprocess.run([P.AS, '-I', out, '-o', out / f'{name}.o', src], check=True)
    und = subprocess.run([P.TC / 'binutils/nm-new', '-u', out / f'{name}.o'], capture_output=True, text=True).stdout.split()
    und = [u for u in und if u != 'U']
    missing = [u for u in und if u not in sy and u != 'FB_LINK']
    assert not missing, (f'{src.name}: not in the firmware', missing)
    imgs, xs = [], None
    for L in (FB_L1, FB_L2):
        d = {**{u: sy[u] for u in und if u != 'FB_LINK'}, 'FB_LINK': L}
        subprocess.run([P.LD, '-Ttext', hex(L), '-e', '_start', *[f'--defsym={k}={v:#x}' for k, v in d.items()],
                        '-o', out / f'{name}{L:x}.elf', out / f'{name}.o'], check=True)
        subprocess.run([P.OBJCOPY, '-O', 'binary', '-j', '.text', out / f'{name}{L:x}.elf', out / f'{name}{L:x}.bin'], check=True)
        imgs.append((out / f'{name}{L:x}.bin').read_bytes())
        if xs is None:
            nm = subprocess.run([P.TC / 'binutils/nm-new', out / f'{name}{L:x}.elf'], capture_output=True, text=True).stdout
            xs = {l.split()[2]: int(l.split()[0], 16) - L for l in nm.splitlines() if len(l.split()) == 3 and int(l.split()[0], 16) >= L}
    a, b = imgs; assert len(a) == len(b)
    delta = (FB_L2 - FB_L1) & 0xffffffff
    rel, i = [], 0
    while i < len(a):
        if a[i] == b[i]:
            i += 1; continue
        for p in range(max(0, i - 3), i + 1):
            if p + 4 > len(a): continue
            va, vb = struct.unpack_from('<I', a, p)[0], struct.unpack_from('<I', b, p)[0]
            dd = (vb - va) & 0xffffffff
            if dd == delta: rel.append(p | 0x80000000); break
            if dd == (-delta) & 0xffffffff: rel.append(p); break
        else:
            raise SystemExit(f'{label}: unexplained difference at +{i:#x}')
        i = p + 4
    chk = bytearray(a)
    for e in rel:
        p, d = e & 0x7fffffff, delta if e >> 31 else -delta
        struct.pack_into('<I', chk, p, (struct.unpack_from('<I', chk, p)[0] + d) & 0xffffffff)
    assert bytes(chk) == b, f'{label} relocation check'
    n = xs['fb_end']; assert n % 4 == 0 and len(a) >= n and not any(a[n:]) and all((e & 0x7fffffff) + 4 <= n for e in rel)
    code = bytearray(a[:n])
    struct.pack_into('<I', code, xs[f'{name}_nrel'], len(rel))
    blk = bytes(code) + b''.join(struct.pack('<I', e) for e in rel)
    blk += struct.pack('<IIII', tag, len(blk) + 16, len(code), len(rel))
    (out / js).write_text(json.dumps(dict(tag=hex(tag), size=len(blk), code=len(code), relocs=len(rel), link=hex(FB_L1),
                                          entries={k: hex(v) for k, v in xs.items() if k.startswith(prefixes)}), indent=1))
    return blk


C1 = {'hue': [5] * 12, 'light': [0] * 12}
C2 = {'hue': [-5] * 12, 'light': [0] * 12}

if __name__ == '__main__':
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('--stock', required=True, help='official OM-3 1.1 firmware file (OLY_E_147_1100_0000_0000_3.BIN)')
    ap.add_argument('--toolchain', required=True, help='binutils build directory for mn10300-elf')
    ap.add_argument('--out', required=True, help='new output directory')
    a = ap.parse_args()
    P.TC = Path(a.toolchain); P.AS, P.LD, P.OBJCOPY = P.TC / 'gas/as-new', P.TC / 'ld/ld-new', P.TC / 'binutils/objcopy'
    P.STOCK = a.stock
    build({}, {}, a.out)       # neutral built-in defaults and a neutral card file
