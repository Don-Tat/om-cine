# Border band preview (#127)

The Border row (+1..+5 white, -1..-5 black) shows the whole band, not only its inner-edge line:

- in live view
- on the COLOR 1-4 / FILM 1-20 editor pages
- as a black / white swatch at the Border slider's two ends

**Status:** camera-tested 2026-12-08 (second round): band at profile open and on row moves, no border on the menu,
no flash on steps or past ±5, black stays black, solid swatches. Camera-tested 2026-12-08 (third round): black 33 and
white 6 both solid. Camera-tested 2026-12-08 (fourth round): no thin line at the band's inner edge. Camera-tested 2026-12-08 (fifth round, fixed): after a power-off and the first half-press the band blinked on, off, on (camera and om-emu). `bl_band` ran once and drew into one of layer 0's two buffers, which the screen alternates. It now draws into both (`bz_lv4`). Camera-tested 2026-12-09 (on v0.41-beta9.1): in the viewfinder the band is see-through at EVF Styles 1-3, and Styles 1 / 2 place it off the picture edges (`research/notes/2026-12-09-border-band-see-through-in-the-viewfinder.md`, `research/notes/2026-12-09-border-band-at-viewfinder-styles-1-and-2.md`). `model.py` and `emu_check.py` here check the photo
border itself (`bd_run`), not this preview.

## How it works

| Where | Mechanism | Code (`firmware/src/editor.s`) |
|---|---|---|
| Live view | `bl_tail` jumps to `bl_binit`, which keeps the picture rect, B and the color. `.hook_band` (`0x610f66d3`, the rect helper's RECT branch) calls `bl_band` once per frame cycle, which draws four rects into GUI layer 0 through the RECT port. | `bl_binit`, `bl_band`, `bz_fill` |
| Screens without the live picture | `bl_band` asks `bz_scr` at each rect: the panel on screen (`0x6037e8cc`), then the GUI state. Where the band may not show, `bz_off` clears a band still drawn from both buffers and the rect runs as stock (#207). | `bz_scr`, `bz_off` |
| Thin line | The shipped frame line (layer 1, index 125) still draws, since `bl_band` triggers on it. While the band shows, `bz_nol` sets the index of every line rect within 2 px of the band's inner edge to 127, clear in layer 1 (no thin line on the band: camera 2026-12-08). The thirds grid keeps its lines, moved by `bl_bret` in the grid's own table from the picture into the band's inner rect (`BZMAP`), so they divide the picture inside the band and end at it. Only the left frame line is still added, as `bl_band`'s trigger, and `bz_nol` draws it as one clear pixel. | `bz_nol` |
| Black band | `bz_ring` adds a 2 px gray line on the band's outer edge, so the band shows on black bars and dark scenes and nothing leaks past it. The black rects stop 2 px inside that line, so no pixel is drawn black and then gray in one draw (the line flickered when it was). `bl_band` sets the color back to black after it: no rebuild runs between two cycles on the camera, which made the band blink. | `bz_ring`, `bz_lv4`, `bz_rin` |
| Editor pages, Border slider | The slider dot site `0x611d10fb` (`.hook_dot`) runs when a slider opens and on every value step. `bz_dot` calls `bz_page` with the slider's value. | `bz_dot`, `bz_page` |
| Editor pages, any row | `bz_prof` reads the profile's Border (slot +50) and calls `bz_page`. It runs from `bz_dot` on every other slider, from `gr_end` (end of the Picture Mode update, once per row move), and from `bz_tr` at page open. | `bz_prof`, `gr_end`, `bz_tr` |
| Page open | Stock's last draw at page open is a full-width clear of layer 0 through the rect helper `0x610f6649`. The clear is queued and runs later, so a CPU fill after it is lost. On GUI state `0x0418` (Picture Mode), `bl_band` puts `bz_tr` in the helper's return word. `bz_tr` draws the band through the RECT port, queued after the clear, then returns to the helper's caller. | `bl_band`, `bz_tr` |
| `bz_page` | Draws with CPU fills into both layer-0 buffers and changes only what differs: a wider band of the same color draws only its new inner strip, a narrower one only clears the strip it left, a new color draws the whole band. Nothing happens when the band is unchanged, such as at a press past ±5. A pixel of the last band, checked in both buffers, tells whether stock cleared layer 0. | `bz_page`, `bz_both`, `bz_cpu` |
| Swatches | `bz_dot` gives the Border row Shading's icon layout (page+150 = 2, parts +21..+26). `bz_ic`, called from `ic_get`, swaps Shading's end pictures (2975, 16249, 3494, 16250) for ours while the Border row is open. The hill uses opaque index 12: index 58 is semi-transparent and let the band show through. | `bz_dot`, `bz_ic`, `firmware/mkicons.py band_swatch` |

- Band width: B = max(1, S·983·L >> 16), S the picture's short side. At B >= `BANDMAX` (56) nothing draws. Border 5 on 4:3 is 44 px on the rear screen and 50 px at viewfinder Styles 1 / 2.
- GUI layer 0: records `load32[0x62b8f704 + 0 / 4]` (front / back), buffer at +0, stride (u16) at +8.
- Layer 0 palette `0x62b784bd` (pid 62, 4 B per entry, alpha in the 4th byte): white 6, gray 4 (0x82), dark gray 32 (0x66, the black band's line), clear 127. Black 33
  (`000000`). A camera probe (2026-12-08: `bl_band` filled a 56 x 60 patch per index at y 250) drew patches of 1, 5, 30, 31, 32, 33,
  36, 45, 84 and 34 in live view: 1 to 33 solid, 36 invisible, 45 faint, 84 and 34 see-through, as their alpha byte
  says. The palette is the same in live view and on the editor page. An earlier report of black 33 showing through
  is unexplained. om-emu's live view and editor page are Y 11, so only the camera tells see-through.
- Code space: live-view band in `.ext13` (128 B left), everything later in `.ext15`.
- GUI state: two bytes at the pointer `0x603713a4`, `{4, 0x18}` on the Picture Mode screen (as `fl_pm`).

## Facts worth keeping

- **Plane order**, bottom to top: `IMG1 IMG2 IMG3 OSD1 OSD2 OSD3`. GUI layer 0 is OSD1 (palette pid 62), layer 1 is
  OSD2 (pid 63, the shipped line), layer 2 is OSD3 (pid 61). The band in layer 0 sits above the image and letterbox
  bars and below the live-view text, grid and line.
- **The shipped line is semi-transparent** (layer-1 index 125, `0x11262626`). Over the image it reads Y 26, over the
  white band 136. Checked against a build of `main`: it draws at the same pixels at every Border value.
- **The RECT port is queued.** On the editor pages its commands run only around a page open, after the routine that
  issued them. Elsewhere on those pages it does nothing in om-emu: CPU byte fills work.
- **GPI ports**: `GPI_DRAW_OSD_RECTANGLE` `0x610f74e6`, `GPI_DRAW_OSD_LINE` `0x610f73db`. Each has exactly 3 direct
  call sites (`research/tools/find_callers.py`). The other GPI entries are reached through the id-space registry.
- **The LINE port cannot draw a thick line**: no width field, and a bigger size byte gives `SIZE_4096` and garbage
  rows. A band has to be filled rects.
- **The layer table `0x62b8f704` is valid only after boot.** `bl_band` reads it once live view runs. A read at boot gave
  `fault=3`.

## Frame rules for hooks

- `call f,[regs],N` and `calls` write the return word at the **caller's** `(0,sp)`, save the regs below it (D2, D3,
  A2, A3), then `sp -= N`. So callee `(j+N,sp)` is caller `(j,sp)`. The RECT port reads h / color / layer at its
  caller's `(4)/(8)/(12,sp)`.
- A routine entered by `call ...,[d2,d3,a2,a3],16` has its saved `a3` at `(0,sp)`: do `add -4,sp` before any call.
- `a0` / `a1` are not in the mask and the port clobbers them. Keep them by hand when a stock caller still needs them.
- A routine reached by `jmp` returns by `jmp`, never `rets`.
- A 7-byte site holds one long `call` with mask and extra. Replay the bytes it overwrote, as `bl_band` does at `9:`.

## Shapes that failed

| Change | Result | Why |
|---|---|---|
| Arguments into the hook's own `(20)/(24,sp)` | `fault=3` | the port reads its caller's `(4)/(8)/(12)`, and our calls overwrote the saved `a3` |
| `bl_binit` returning by `rets` after a `jmp` in | `fault=3` | a `jmp` entry must leave by `jmp` |
| `bl_tail` entry mask `0xfffffc00` | white works, black missing | the mask dropped the black bit: any new `bl_v` bit must clear the mask |
| Band in GUI layer 1 | covers the info bar and overlay glyphs | layer 1 draws after the info bar: use layer 0 |
| Band on the editor page through the RECT port | nothing drawn | the port's commands never run there: CPU fills |
| Band at page open from `gr_end`, or from `ic_get` | wiped | stock's queued layer-0 clear runs after both |
| Passing a record in `a0` to the LINE port | nothing drawn | the port reads the record from its own `(36,sp)` |

## Gaps

- An editor page opened before any live-view band at the current aspect shows no band until a half-press.
- `bz_row` stays set after the page closes. No other screen is known to use the four pictures.
- Camera only: the timing cost, focus points and the histogram over the band. om-emu cannot show the live-view blink
  or the flash at ±5 (`research/TESTING.md`, Past regressions).

## Testing

- Tests: `border-band-*` (live view and editor page) and `border-swatch-*` / `no-swatch-on-other-rows` in
  `tools/test/emu_test.py`.
- Screenshots: `tools/emulator/shoot.py`, see the build-run-test skill. Keep camera screenshots out of the repo.
- Probe verbs in `tools/emulator/session_ed1.mjs`: `px:`, `expect:pxy:`, `bank:`, `draw:`, `count:` / `tally:`,
  `mem:`, `poke:`.
