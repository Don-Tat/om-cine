---
area: tone-colour
through: 2026-12-28
---

# Tone and color

The film's tone and color settings on COLOR 1-4: the Tone Curve row (five points, then red, green and blue curves), the color wheel (Hue, Saturation, Luminance), Split toning, Color Mix, Channel Swap with black and white, and WB Compensation. CURVES.BIN carries each film's curves, mix, swap and grain. Split toning's own history is in the `split-tone` entries.

## Now
- [Movie color records](../2026-12-28-movie-color-records.md), emulator. The isolated film color stage wrote correct per-sector saturation amounts at record +20 and picked up hue and lightness from both booted COLOR slots.

- [Movie luminance replay](../2026-12-28-movie-native-luminance.md), emulator. Stock Natural and Muted differ in the luminance stage even when the three gamma curves match (emulator, standard movie replay).

- The Tone Curve row is one curve through Blacks (slot +47), Shadows, Midtones, Highlights (the camera's 978 / 977 / 976 + 3k) and Whites (+48), each -7..+7 (camera-tested, [c7](../2026-11-22-five-point-curve-tests-5-to-7-camera-result.md)). INFO steps Tone, Red, Green, Blue (plan, [row order](../2026-12-12-picture-mode-rows-in-lightroom-order.md), code in curve5.inc).
- OK held on Tone, Red, Green or Blue resets all four together, to the film's values or to 0 without a film. The guide shows on all four (camera-tested, [#201](../2026-12-17-201-color-star-and-reset-count-the-curves-record.md)).
- The COLOR's own '*' and reset cover the whole curves record: curves, Color Mix, Channel Swap, filter, grain and Halation Radius (camera-tested, [#201](../2026-12-17-201-color-star-and-reset-count-the-curves-record.md)).
- The RGB curves run in `st_run` with split toning's delta: five even points, step 48, photos only. Live view takes a change at the next half-press (camera-tested, [RGB curves](../2026-11-15-per-film-r-g-b-tone-curves-build.md)).
- Live view keeps the finished tone tables and the stock gamma stage copies them, so only a change costs a rebuild (emulator, [#216](../2026-12-19-live-view-keeps-its-tone-tables.md)).
- Color Mix is a 3 x 3 matrix put in front of the camera's color matrix, after white balance and before the gamma stage, photos only (camera-tested, [RGB curves and mix](../2026-11-15-per-film-r-g-b-tone-curves-build.md)).
- Channel Swap swaps the channels before the mix (emulator, [Channel Swap](../2026-12-11-channel-swap-row-and-per-film-swap.md)). Its black and white choices work with five filters, gray Halation and gray grain (camera-tested, [test 3](../2026-12-13-black-and-white-grey-grain-camera-result.md), [test 4](../2026-12-14-black-and-white-test-4-camera-result.md)).
- CURVES.BIN gives each film its built-in curves and mix (v1), and grain, Halation Radius and swap (v2). A part the user edits stops following the film until its reset (emulator, [v1](../2026-11-15-v0-30-test-9-curves-bin-each-film-s-built-in.md), [v2](../2026-12-01-card-grain-cg1-film-grain-grain-size-and.md)).
- A CURVES.BIN that matches none of the films is not taken (camera-tested, [#125](../2026-11-30-125-a-card-s-curves-bin-for-other-films.md)).
- The color wheel opens on Hue, and INFO steps Hue, Saturation, Luminance (camera-tested, [opens on Hue](../2026-12-15-hsl-row-opens-on-hue.md)).
- Hue turns all 12 colors about 6 degrees a step, 30 at ±5, through `hue_tab` (camera-tested, [test 4](../2026-12-15-172-even-hue-steps-test-4-camera-result.md)). The bar's gradients use the same 6 degrees (camera-tested, [gradients](../2026-12-16-172-hue-gradients-camera-result.md)).
- The bars' sliders are OpenVG gradients drawn by the second CPU. The Hue and Luminance sliders show their steps at Saturation -1 or more (camera-tested, [gradient bars](../2026-12-14-hsl-gradient-bars-camera-result.md)).
- A film's WB shift lives in its slot (+25 flag, +26 A-B, +27 G-M). Our code never writes the camera's own fine-tunes. The panel, the WB screen and live view show the film's shift (camera-tested, [separate shifts](../2026-11-21-separate-wb-shifts-for-films-and-the-camera.md)).
- On a COLOR the WB '*' means changed: on the WB mode in use only, while its shift differs from the film's own, or from 0 without a film (camera-tested, [#208](../2026-12-18-wb-star-on-a-film-means-changed.md)).
- A film keeps its WB mode and Kelvin (camera-tested, [film WB](../2026-11-12-film-wb-a-film-sets-the-camera-s-wb.md)). Custom WB writes setting 1632 and then 107, so OK in the WB screen keeps the Kelvin (camera-tested, [Custom WB](../2026-11-14-film-wb-custom-wb-kelvin-lost-on-ok-in-the.md)).

## Code and addresses
| What | Where | Status | Entry |
|---|---|---|---|
| Curves record: COLOR k's live slot at `cv_ram` + 0x10 + 26k. Curves +0..17, mix +18..23, flags +24, G +25 | rgbcurves.inc, curvesfile.inc | camera-tested | [RGB curves](../2026-11-15-per-film-r-g-b-tone-curves-build.md), [card grain](../2026-12-01-card-grain-cg1-film-grain-grain-size-and.md) |
| Flags +24: bit 0 curves, bit 1 mix, bit 2 G follow the film. Bits 3..5 Channel Swap, 6 = black and white with the filter at +1. Bits 6 and 7: flags known | curvesfile.inc `ck_fl`, `ck_fix`, `ck_own` | emulator | [card grain](../2026-12-01-card-grain-cg1-film-grain-grain-size-and.md), [filters](../2026-12-13-black-and-white-filters-and-grey-halation.md) |
| Compare and reset: `ck_kset` (film), `ck_k0` (zero), `ck_star` (a row), `ck_zp` (a part's reset) | curvesfile.inc | camera-tested | [#201](../2026-12-17-201-color-star-and-reset-count-the-curves-record.md) |
| `ed_pmod`, the COLOR's own "changed?" (from `fl_pmod`, `fl_sw`) | editor.s | camera-tested | [#201](../2026-12-17-201-color-star-and-reset-count-the-curves-record.md) |
| Curve pages: `cv_on` 0 the camera's, 1 RGB, 2 Mix, 3 Tone. `cv_ev` events, `cv_sv` writes, `cv_dflt` defaults, `cv_zx` reset, `cv_rst` reset state | rgbcurves.inc, colourmix.inc, curve5.inc | camera-tested | [#201](../2026-12-17-201-color-star-and-reset-count-the-curves-record.md) |
| `mx_go` (`.hook_mx` 0x6051485a), the matrix | `.ext16` | camera-tested | [RGB curves and mix](../2026-11-15-per-film-r-g-b-tone-curves-build.md) |
| `gs_c` (`.hook_gs` 0x60516c89), kept curves for the stock gamma stage. `tw_go`, the kept Blacks / Whites table. `lv_ref`, the change check | livetone.s, colourmix.inc | emulator | [#216](../2026-12-19-live-view-keeps-its-tone-tables.md) |
| Cost table and old / new sweep | `research/perf/emu_perf.py`, `research/perf/sweep.py` | emulator | [#216](../2026-12-19-live-view-keeps-its-tone-tables.md) |
| `sw_bw`, `sw_bww`, `sw_eff`, Channel Swap and the filters' weights | swaprow.s | camera-tested | [filters](../2026-12-13-black-and-white-filters-and-grey-halation.md) |
| `hue_tab`, made by `research/hue-steps/hue_table.py` | editor.s | camera-tested | [test 4](../2026-12-15-172-even-hue-steps-test-4-camera-result.md) |
| H/S/L bar: `hb_rd`, palette 62 entries 108..120. Gradients: `hv_pub` (CPU 0), `hv_view` (CPU 1) | hbar.s, hvbars.s, `card/mkhbar.py` | camera-tested | [bar round 3](../2026-11-22-the-h-s-l-bar-round-3-h3-solid-colours-400-x.md), [gradients](../2026-12-14-openvg-function-table-and-gradient-bars.md) |
| WB shift: `fw_wbg` (photo reads), `fw_get` / `fw_ued` (the camera's screens) | editor.s | camera-tested | [separate shifts](../2026-11-21-separate-wb-shifts-for-films-and-the-camera.md) |
| WB '*': `fw_dif`, `fw_star`, `fw_ttl` (WB menu, left), `fw_dst` (panel, shooting screen) | editor.s | camera-tested | [#208](../2026-12-18-wb-star-on-a-film-means-changed.md) |
| Exact models of the curves and the mix | `research/rgbcurves/model.py`, `research/colourmix/model.py` | emulator | [RGB curves](../2026-11-15-per-film-r-g-b-tone-curves-build.md) |

## Rules and dead ends
- `call` writes the return address at (0,sp). A function that calls another needs a frame of at least 4 for it. This slip broke the strips, the save and the first CURVES.BIN build ([WB grid](../2026-11-08-wb-grid-again-and-a-blacks-whites-grid.md), [v1](../2026-11-15-v0-30-test-9-curves-bin-each-film-s-built-in.md)).
- Pack and checksum the curves record before LOCK, and only copy inside it. Packing inside held interrupts off for 212,851 instructions ([RGB curves](../2026-11-15-per-film-r-g-b-tone-curves-build.md)).
- No curve step of 96: the camera froze on that build, cause not proven ([RGB curves](../2026-11-15-per-film-r-g-b-tone-curves-build.md)).
- Do not swap a film's WB shift into the camera's fine-tunes. The reads and writes at a dial turn or a film pick restarted the camera ([fix99-5](../2026-11-21-fix99-5-camera-tested.md), [separate shifts](../2026-11-21-separate-wb-shifts-for-films-and-the-camera.md)).
- Our own header on the Mix page and a Blacks / Whites grid were built and turned down ([RGB curves and mix](../2026-11-15-per-film-r-g-b-tone-curves-build.md), [grid](../2026-11-08-wb-grid-again-and-a-blacks-whites-grid.md)). The later black and white grid worked, then the five-point curve replaced it ([grid again](../2026-11-12-blacks-whites-grid-again.md), [five points](../2026-11-22-five-point-curve-blacks-whites-as-the.md)).
- The guide plane shows palette entries 0..127 only. Do not read the VSC registers over USB: the camera dropped off ([palette](../2026-12-14-guide-palette-128-and-up-not-shown.md)).
- A page redraw needs only the cursor (2197 + k) or the panel mode (2191) written with its own value. Writing the sector or H&S id costs a third more ([wheel](../2026-11-17-the-color-wheel-s-dial-click-cost-and-a.md), [Mix](../2026-11-18-the-mix-page-s-dial-click-cost-and-a-cheaper.md)).
- The wheel editor keeps its own copies of the cursor. A cursor write alone does not move the dials ([dials after INFO](../2026-12-14-split-tone-dials-after-info-and-the-color-swatch.md)).
- om-emu does not run CPU 1's renderer or the photo pipeline. Disassemble a changed renderer hook before it goes on a card: one bad build froze the camera ([Reset hint](../2026-12-15-reset-hint-hidden-by-the-band-and-viewfinder-styles-1-and-2.md)).
- Measure hue on RAW copies developed in the camera, not on separate photos of a screen: the screen drifts by up to 10 degrees ([RAW check](../2026-12-15-172-even-hue-steps-raw-check.md)).
- A kept curve needs the header of the camera curve it came from: the stock copier reads parameters from it ([#216](../2026-12-19-live-view-keeps-its-tone-tables.md)).

## Open
- The drawn tone curve has the wrong place and size for Shadows, Midtones and Highlights. The camera's shapes are measured, its rule for mixing them is not known ([measured](../2026-12-12-highlight-shadow-measured-over-usb.md)).
- The Color Mix page's Reset guide compares with zero, not with the film's built-in mix ([#201](../2026-12-17-201-color-star-and-reset-count-the-curves-record.md)).
- A photo taken on a film with a WB shift was not checked on the camera ([separate shifts](../2026-11-21-separate-wb-shifts-for-films-and-the-camera.md)).
- The fine-tune screen's title shows the '*' for any shift that is not 0, also on an unchanged film. The code that draws it is not found ([#208](../2026-12-18-wb-star-on-a-film-means-changed.md)).
- The filters' weights are guesses, not measured from the camera's Monochrome mode ([filters](../2026-12-13-black-and-white-filters-and-grey-halation.md)).
- A color's dark and bright shades turn by different amounts at the same Hue step ([RAW check](../2026-12-15-172-even-hue-steps-raw-check.md)).

## History
- `2026-11-07` Picture Mode slider rows on COLOR 1-4, camera-tested ([sliders](../2026-11-07-picture-mode-sliders-tests-2-4.md)).
- `2026-11-08` The WB grid row ([WB grid](../2026-11-08-wb-grid-again-and-a-blacks-whites-grid.md)).
- `2026-11-12` Each film keeps its WB ([film WB](../2026-11-12-film-wb-a-film-sets-the-camera-s-wb.md)).
- `2026-11-15` RGB curves, Color Mix and CURVES.BIN, the v0.30 candidate ([RGB curves](../2026-11-15-per-film-r-g-b-tone-curves-build.md), [test 11](../2026-11-15-v0-30-test-11-the-header-s-r-g-b-centred.md)).
- `2026-11-21` Films and the camera's modes get separate WB shifts ([separate shifts](../2026-11-21-separate-wb-shifts-for-films-and-the-camera.md)).
- `2026-11-22` The five-point curve and the H/S/L bar ([c7](../2026-11-22-five-point-curve-tests-5-to-7-camera-result.md), [bar round 3](../2026-11-22-the-h-s-l-bar-round-3-h3-solid-colours-400-x.md)).
- `2026-12-11` Channel Swap, then black and white by `2026-12-14` ([Channel Swap](../2026-12-11-channel-swap-row-and-per-film-swap.md), [test 4](../2026-12-14-black-and-white-test-4-camera-result.md)).
- `2026-12-14` Gradient bars ([gradient bars](../2026-12-14-hsl-gradient-bars-camera-result.md)).
- `2026-12-15` #172: even Hue steps ([test 4](../2026-12-15-172-even-hue-steps-test-4-camera-result.md)).
- `2026-12-17` #201: the '*', the COLOR's reset and the curve pages' shared reset ([#201](../2026-12-17-201-color-star-and-reset-count-the-curves-record.md)).
- `2026-12-18` #208: the WB '*' on a film means changed ([#208](../2026-12-18-wb-star-on-a-film-means-changed.md)).
- `2026-12-19` #216: kept tone tables in live view, four live view bugs fixed ([#216](../2026-12-19-live-view-keeps-its-tone-tables.md)).
