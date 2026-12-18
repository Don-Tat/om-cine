---
area: borders
through: 2026-12-18
---

# Borders

The Border row paints a band of the same width on all four sides of a JPEG: white at +1..+5, black at -1..-5, 0 off. Live view and the COLOR / FILM pages preview the whole band (#127). The grid's frame lines (#104 framing lines, the crops' aspect lines) share the grid code and are filed here too. The newest release, v0.41-beta9 (b9.1), has the photo border and the thin frame-line preview. The band preview is on `feature/border-127` (PR #136).

## Now
- The Border byte is slot +50 (LOOKS / EDITS record +48), Frame's old byte, -5..+5. Older builds read a black border as none (camera-tested, [black borders](../2026-11-18-black-borders-one-border-row-5-5.md)).
- `bd_run` paints the border on the finished picture through the Soft Focus route (flag 0x80). B = max(1, S 983 L >> 16), S the photo's short side (camera-tested, [b1](../2026-11-16-photo-borders-b1-a-white-border-row.md)).
- The border follows the camera's own ratios and the crops: `cr_bdc` cuts the painted area to the photo's ratio (camera-tested, [own ratios](../2026-11-18-the-border-at-the-camera-s-own-ratios.md)).
- The border reaches past a crop's cut sides by up to 32 px, so the JPEG's 1600 px preview is bordered to its edges too (camera-tested, [test 5](../2026-11-18-v0-41-dev-test-4-on-the-camera-test-5-the.md)).
- Black borders go through the Soft Focus route like white ones (`xb_cap` checks Border != 0) (camera-tested, [test 4](../2026-11-18-v0-41-dev-test-3-on-the-camera-test-4-black.md)).
- The dials step the Border bar as they step Contrast (`rv_chk` sets the control's +152 = 1) (camera-tested, [dial direction](../2026-11-18-border-row-the-dials-step-it-the-wrong-way.md)).
- Live view shows the whole band in GUI layer 0, solid white or black with a 2 px dark gray outer line on black (palette 32), drawn into both layer-0 buffers. It waits for the first half-press (camera-tested, [band preview](../2026-12-08-border-band-preview-issue-127.md)).
- The COLOR / FILM pages show the band at page open, on row moves and on each Border step. The slider has a black and a white swatch at its ends (camera-tested, [band preview](../2026-12-08-border-band-preview-issue-127.md)).
- The band is solid in the viewfinder: OSD1 gets level 128 where the camera sets 89 (camera-tested, [see-through](../2026-12-09-border-band-see-through-in-the-viewfinder.md)).
- At viewfinder Styles 1 / 2 the band sits at the picture edges, at Border ±5 too, and also after the eye moves. It reaches the picture's last row, 691 at 4:3 (emulator, [flicker gone](../2026-12-10-border-band-flicker-gone-no-gray-line-grid-cut.md)). The rear screen keeps its band after the viewfinder (camera-tested, [build 4927520](../2026-12-10-border-band-still-flickers-at-style-3-diagnostic.md)).
- The band stays solid at a press past ±5 on the COLOR / FILM page in every viewfinder style: `bz_spl` goes round the 900-wide clear too (camera-tested, [flicker gone](../2026-12-10-border-band-flicker-gone-no-gray-line-grid-cut.md)).
- A black band's rects stop 2 px inside its gray line, so the line is never drawn black first (emulator, [flicker gone](../2026-12-10-border-band-flicker-gone-no-gray-line-grid-cut.md)).
- The grid's lines are scaled into the picture inside the band: the thirds divide that picture, and the lines end at the band, on the rear screen and at Styles 1 / 2 (emulator, [flicker gone](../2026-12-10-border-band-flicker-gone-no-gray-line-grid-cut.md)).
- The band is drawn only on screens that show the live picture. Any other screen's first rect clears a band still there (camera-tested, [#207](../2026-12-18-border-band-only-where-the-live-picture-shows.md)).

## Code and addresses
| What | Where | Status | Entry |
|---|---|---|---|
| `bd_run`, the photo border | editor.s `.ext12`, run by the block's `xb_gs` | camera-tested | [b1](../2026-11-16-photo-borders-b1-a-white-border-row.md) |
| `cr_bdc`, `cr_bdt`, the ratio and crop cut | editor.s | camera-tested | [own ratios](../2026-11-18-the-border-at-the-camera-s-own-ratios.md) |
| Border row: FR_IT 5381, FRB 0x7eb0, class 10 | editor.s | camera-tested | [black borders](../2026-11-18-black-borders-one-border-row-5-5.md) |
| `bl_gv` (grid read hooks `hook_bga`..`hook_bgd`), `bl_tail` (`hook_blk` 0x611c7922) | editor.s | camera-tested | [preview](../2026-11-17-border-preview-in-live-view-a-frame-line-on.md) |
| `bl_binit`, `bl_band` (`.hook_band` 0x610f66d3, 7 B), `bz_lv4`, `bz_nol`, `bz_ring` | editor.s | camera-tested | [band preview](../2026-12-08-border-band-preview-issue-127.md) |
| `bz_page`, `bz_prof`, `bz_tr`, `bz_dot` (`.hook_dot` 0x611d10fb), swatches `bz_ic` | editor.s | camera-tested | [band preview](../2026-12-08-border-band-preview-issue-127.md) |
| `bz_osd1` (`.hook_evl` 0x601f368f, 9 B), in `.ext1` | editor.s | camera-tested | [see-through](../2026-12-09-border-band-see-through-in-the-viewfinder.md) |
| `bz_osd2` (`.hook_evm` 0x6020dcaa, 8 B), in `.ext1`: the other level write's OSD1 call (power-on, after playback) | editor.s | emulator only | [flicker gone](../2026-12-10-border-band-flicker-gone-no-gray-line-grid-cut.md) |
| `bz_evi` / `bz_evo` (Styles 1 / 2 inset), display word 0xa32da62c, EVF Style setting 453 | editor.s | camera-tested | [Styles 1 / 2](../2026-12-09-border-band-at-viewfinder-styles-1-and-2.md) |
| `bz_old` (clear the last band at another rect), `BANDMAX` 56 | editor.s | camera-tested | [Styles 1 / 2](../2026-12-09-border-band-at-viewfinder-styles-1-and-2.md) |
| `bz_spl` (the page's whole-screen clear goes round the band), `CLR_MINW` 800 | editor.s | camera-tested | [flicker gone](../2026-12-10-border-band-flicker-gone-no-gray-line-grid-cut.md) |
| Grid lines moved into the band's inner rect in the grid's table: `bl_bret`, `BZMAP`, `bz_evq` (the display when the table is built) | editor.s | emulator | [flicker gone](../2026-12-10-border-band-flicker-gone-no-gray-line-grid-cut.md) |
| `bz_scr` (may this screen have the band), `bz_off` (clear it), the panel on screen 0x6037e8cc | editor.s `.ext15` | camera-tested | [#207](../2026-12-18-border-band-only-where-the-live-picture-shows.md) |
| Model and om-emu check of the photo border | `research/border/model.py`, `emu_check.py` | emulator | [b1](../2026-11-16-photo-borders-b1-a-white-border-row.md) |
| How the band preview works, layer 0 palette, call frames | `research/border/README.md` | camera-tested | [band preview](../2026-12-08-border-band-preview-issue-127.md) |

## Rules and dead ends
- Not the camera's Frame Art Effect: it restarted the camera with the fast grain and gave "picture error" with Glow + Frame + Grain. Removed in v0.25 ([b1](../2026-11-16-photo-borders-b1-a-white-border-row.md)).
- No camera graphic in the Border row: the camera's Frame icon 832 did not fit the slot, and shrinking it would put a camera graphic in patch.json ([b1](../2026-11-16-photo-borders-b1-a-white-border-row.md)).
- The grid draws each rect as a 2 px line segment, never filled, so the first preview was a frame line on the grid ([preview](../2026-11-17-border-preview-in-live-view-a-frame-line-on.md)).
- No hook in sections 1..5 may jump into `.ext11`..`.ext15`: the OSD level setter runs while the camera starts, and a jump into `.ext12` boot-looped the camera ([boot loop](../2026-12-09-boot-loop-from-a-section-1-hook-into-ext12.md)).
- Not the viewfinder channel's DMAEN to tell the viewfinder: the band redraws before it turns on when the eye moves. Not OSD1's RSZ1: the band draws before the new style's registers are written ([Styles 1 / 2](../2026-12-09-border-band-at-viewfinder-styles-1-and-2.md)).
- om-emu cannot show the photo itself, the live-view blink, the flicker past ±5 or the leftover band after the eye moves. It redraws nothing on a press past the end of a slider and clears layer 0 itself at an eye switch ([flicker](../2026-12-09-border-band-flicker-past-5-at-viewfinder-style-3.md)).
- om-emu cannot open the COLOR / FILM page in a viewfinder boot ([Styles 1 / 2](../2026-12-09-border-band-at-viewfinder-styles-1-and-2.md)).
- Not the GUI state alone to tell the screen: the rear super control panel and Device Connection open at live view's own 0x0108. The first #207 build allowed the state's parent 1 and kept a band on Device Connection, pink in the menu color (camera, [#207](../2026-12-18-border-band-only-where-the-live-picture-shows.md)).

## Open
- Grid lines scaled into the band, and the black band without its gray line: camera check pending ([flicker gone](../2026-12-10-border-band-flicker-gone-no-gray-line-grid-cut.md)).
- The band on the COLOR / FILM page at viewfinder Styles 1 / 2: camera check pending ([Styles 1 / 2](../2026-12-09-border-band-at-viewfinder-styles-1-and-2.md)).
- The band on v0.41-beta9 moved `dg_rix` to scratch RAM: the Picture Mode diagrams and Halation Radius need a camera check ([code space](../2026-12-09-border-band-on-v0-41-beta9-code-space.md)).
- The four slider swatches could share two stored pictures, saving about 1.5 KB (analysis, [code space](../2026-12-09-border-band-on-v0-41-beta9-code-space.md)).
- Whether playback shows the border, and whether an old "Frame On" value reads as Border 5, were never reported one by one ([b1](../2026-11-16-photo-borders-b1-a-white-border-row.md)).

## History
- `2026-11-16` b1: a white Border row 0..5 and `bd_run`. Camera-tested on test 1c ([b1](../2026-11-16-photo-borders-b1-a-white-border-row.md)).
- `2026-11-17` Live view preview as a frame line on the grid, and the border inside a crop ([preview](../2026-11-17-border-preview-in-live-view-a-frame-line-on.md), [crop round 7](../2026-11-17-crop-round-7-the-border-inside-the-crop-the.md)).
- `2026-11-18` The border at the camera's own ratios, black borders on one -5..+5 row, past a crop's cut sides, and the dials' direction ([own ratios](../2026-11-18-the-border-at-the-camera-s-own-ratios.md), [black borders](../2026-11-18-black-borders-one-border-row-5-5.md), [test 5](../2026-11-18-v0-41-dev-test-4-on-the-camera-test-5-the.md), [dial direction](../2026-11-18-border-row-the-dials-step-it-the-wrong-way.md)).
- `2026-11-18` The camera's aspect frame lines follow the crop modes ([framelines-1](../2026-11-18-framelines-1-the-camera-s-aspect-frame-lines.md)).
- `2026-11-27` Framing lines #104, Cross and Ticks, released in v0.41-beta4 ([#104](../2026-11-27-framing-lines-104-cross-and-ticks-in-the.md), [beta4](../2026-11-27-v0-41-beta4-framing-lines-104-and-the-114.md)).
- `2026-12-08` #127: the whole band in live view and on the COLOR / FILM pages, camera-tested ([band preview](../2026-12-08-border-band-preview-issue-127.md)).
- `2026-12-09` The band fitted into v0.41-beta9, made solid in the viewfinder, and placed at the picture edges at Styles 1 / 2 ([code space](../2026-12-09-border-band-on-v0-41-beta9-code-space.md), [see-through](../2026-12-09-border-band-see-through-in-the-viewfinder.md), [Styles 1 / 2](../2026-12-09-border-band-at-viewfinder-styles-1-and-2.md)).
- `2026-12-10` The Style 3 flicker gone on the camera. The gray line removed and the grid lines scaled into the picture inside the band ([flicker gone](../2026-12-10-border-band-flicker-gone-no-gray-line-grid-cut.md)).
- `2026-12-18` The band kept off screens without the live picture, #207 ([#207](../2026-12-18-border-band-only-where-the-live-picture-shows.md)).
