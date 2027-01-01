---
area: stock-reuse
through: 2026-12-31
---

# Stock routines and assets we can reuse

The index for the "Reuse the stock firmware" rule in `AGENTS.md`. Check here before you write a routine, picture or font. Add a line when you find or call a stock routine: address, arguments, return value, what it clobbers, status, and the entry that shows it. Addresses are firmware 1.1 only. "unknown" means the notes do not say. No entry states what a routine clobbers beyond the calling convention (`call` overwrites MDR), so read the call sites before you rely on a register. This list came from one sweep of the notes, not all of them, and its addresses were spot-checked against the cited entries (12 of about 60). The areas menus, screen-info and start-up would add more.

## Geometry and color

- [Movie color records](../2026-12-28-movie-color-records.md), emulator. 0x60518573 prepares 12 color records from a0 context. 0x60518381 consumes a0 seed table, a1 steps, d0 seed value and d1 output, frame 96. 0x6046fd08 maps COLOR slot in recorder context. See note for ABI and table addresses.

- [Movie luminance replay](../2026-12-28-movie-native-luminance.md), emulator. 0x60518db2 a0 context, [d2,d3,a2,a3],176. Mask at context +60, table pointer at output +3828. No register result used.

- [Movie encoder size](../2026-12-28-movie-encoder-size.md), emulator. 0x604761a3 converts recorder settings before 0x6053c36d. 0x6053e5a7 a0 context a1 parameters reads +36 size code. 0x6053ea69 a0 context a1 track d0 attributes copies dimensions and calls that builder. See note for ABI.

- [Movie output buffer](../2026-12-28-movie-output-buffer.md), emulator. 0x6046cb9e a0 job a1 auxiliary d0 destination returns d0 status. Calls 0x60461533 for half sizes and 0x6046cc55 for output sizes. 0x6046a18e maps size table column. 0x6045a91a registers address and length. See note for ABI and table addresses.

- [Movie pools](../2026-12-27-movie-pools.md), emulator. Startup table 0x60718770 initializes pools before 0x6054244a. 0x60471cc9 a0 mode output via 0x60471bc3 d0, 0x6045cd8d d0 state setter, 0x60541de6 d0 handle a0 null returns release status. See note for ABI, globals and stops.

- [Movie admission](../2026-12-27-movie-admission.md), emulator. 0x607025ed event caller passes primary +804 to 0x60702f9c. 0x603cf88e d0 kind predicate, 0x6070b65e a0 controls and 0x60458a43 a0 job lead to 0x60465479 mapping +718 via 0x60657290 to +706. Separate copy at 0x604639da. See note for ABI and stops.

- [Full-height request](../2026-12-27-movie-height.md), emulator. 0x604595d0 d0 kind d1 selector and 0x6047196e a0 record return gate in d0. 0x6070d283 a0 request a1 temporary d0 ID builds gated geometry. See note for ABI.

- [Movie cadence](../2026-12-27-movie-cadence.md), emulator. 0x603cf7ef compares kind and settings to 0x62a6a240, returns d0 changed. 0x60701f0a a0 controls d0 source field writes phase, 0x60704128 rounds d0 rate, 0x607073dd resets slots. Stop after callback at 0x6070657d. See note for ABI.

- [Movie dispatch](../2026-12-27-movie-dispatch.md), emulator. 0x607017e3 builds the callback table for 0x60705f7f. 0x60706408 a0 start d1 event 1 passes a1 primary +804 through 0x6070606b and 0x60701c9e. Stop at 0x60701caa and resume at 0x60701cb1 with a0 controls. Partial blocks, all registers volatile. See note for globals.

- [Movie control globals](../2026-12-27-movie-control-globals.md), emulator. 0x60701cbc partial control builder, 0x60701b6b d0 selects d1 or a0 into d0, 0x603cf8ef d0 setter for 0x62a6a0f6, 0x60705e97 d0/d1 setter for 0x62a6a230 and 0x62a6a232 (static). 0x603cf8f8 uses dispatch 0x605b2894. See note for registers.

- [Movie rate controls](../2026-12-27-movie-rate-controls.md), emulator. 0x60701dcc through just before 0x60701df3 writes controls. 0x60703817 maps d0 code to d0 kind. 0x607037dd maps d0 code and d1 rate via 0x607166fc to d0 rate. Assume d0/d1/a0/a1/MDR volatile.

- [Format preparation](../2026-12-27-movie-codec-geometry.md), emulator. 0x60702f9c a0 controls, a1 primary request, d0 zero, d1 formatted record. 0x604594b2 a0 descriptor returns d0 format, stored at 0x60703241. Treat d0/d1/a0/a1/MDR as volatile.

- [Format caller](../2026-12-27-movie-format-caller.md), emulator. 0x60702964 a0 request pointers, a1 controls, output in memory. Route byte 0x62a6a0f5. Treat d0/d1/a0/a1/MDR as volatile.

- [Format probes](../2026-12-27-movie-format-flag.md), emulator. 0x6070c981 d0 ID → a0 row. 0x60702d2f a0 request, a1 controls, d0 temporary. 0x6070c652 and 0x603eaaf2 a0 request, a1 temporary, d0 flagged ID, d1 zero. Observe +58 store at 0x6070c74e. Treat d0/d1/a0/a1/MDR as volatile.

- [Range records](../2026-12-27-movie-range-records.md), emulator. 0x605a9019 d0 selector, a0 output (observe 0x605a98ab). 0x6059ac07 a0 scratch, a1 output (observe 0x6059acc9). 0x6057f9ed a0 record, a1 auxiliary, destination on stack. 0x603cf8f8 a0/a1 controls, d0 record → d0 boolean. 0x60458784 a0 job observation only. Treat d0/d1/a0/a1/MDR as volatile.

- [Range setup](../2026-12-27-movie-range-writer.md), emulator. 0x604847ec caches a0/a1 blocks, 0x60484821 restores to a0. 0x60488a23 writes job a0 +914 at 0x60488a92, observed at 0x60488a95. 0x60465601 and 0x6046ee51 take d0 enable and d1 member, return d0 index. Treat d0/d1/a0/a1/MDR as volatile.

- [Range path](../2026-12-27-movie-range-key.md), emulator. 0x6046b5e0 a0 input calls 0x6046bce0 a0 destination, a1 input. 0x6046c084 a0 input, a1 key buffer, d0 force. Observe a2+8 at 0x6046bd2f. Treat d0/d1/a0/a1/MDR as volatile.

- [Gamma probes](../2026-12-27-movie-gamma-selector.md), emulator. 0x604a6787 a1 descriptor → a0 key buffer, return site 0x605597f3. 0x605163f8 a0 request → pointers at a1/d0/d1, return site 0x605176fb. 0x60516ad9 a0 context → RGB tables via context +12. Treat d0/d1/a0/a1/MDR as volatile.

- [Matrix calls](../2026-12-27-movie-matrix-order.md), emulator only. Lookup 0x60514687 d0 → a0. Builder 0x605147a2 a1 input, d0 key, d1 selector → a0 destination. Multiply 0x60514290 a1 × d0 → a0 destination. Scale 0x605144ef a1 → a0 destination. Treat d0/d1/a0/a1/MDR as volatile.

- [Scale test](../2026-12-27-movie-geometry-scale.md), emulator only. 0x604ad64b takes d0 low byte, returns a0 pointing to a 24-byte row in 0x60663674, overwrites d0/d1. 0x60501d7c takes a0 context and writes two words at +164 and +168. Treat d0/d1/a0/a1/MDR as volatile.
- Descriptor stores 0x604b0b75, 0x604b7217, 0x604b76a4, 0x604c6ff8 and 0x604c81c6 write d0 low byte to a descriptor, no register result. Observation sites only (same entry).

## Text and fonts
- DrawText 0x610e7818: a0 gc, d0 24-byte style {colour, 2 words, h-align, v-align, 4 margins, edge}, d1 UTF-16 string, a1 box {x1,y1,x2,y2}, `call ..,[d2,d3,a2,a3],16`. Camera-tested ([row page titles](../2026-12-13-row-page-titles-in-camera-font.md)).
- DrawTextById 0x610eaf25: d0 string id, calls the string getter then DrawText. Analysis (same entry).
- Slider title gc 0x62bb6cd8: colour 13/15/15, centered, edge 7, box 409 x 61 at (245,446). Camera-tested (same entry).
- GcSetFontById 0x610f459d (id 1), font lookup 0x610f55f8: table[language] at 0x603794ec, + 74 x id. Only id 1 is filled. Camera-tested ([font table over USB](../2026-12-14-camera-font-table-read-over-usb.md)).
- String getter 0x610f56a6: `call ..,[d2],8`, d0 id returns a0 UTF-16 string. Camera-tested via the version screen ([version screen](../2026-11-18-our-version-on-the-firmware-version-screen.md)).
- Wide sprintf 0x610fc42c, wide copy 0x610fce25: arguments unknown. Analysis.

## Pictures and icons
- Picture table `*(0x60379740) + 4 x id` gives the descriptor (WB± 12545 is type 11, 82 x 30). Camera-tested ([design language](../../../docs/DESIGN.md)).
- Picture lookup 0x610f5611: d0 picture id returns the descriptor ([HS curve](../2026-11-13-the-highlight-shadow-curve-on-the-camera-s.md)).
- Picture draw 0x610eb153: d0 id, d1 / a1 x / y, (4,sp) / (8,sp) w / h. Analysis. GUI bitmap draw 0x610f784f: arguments unknown. Analysis.
- Guide picture widget place 0x61451e50 / 0x61451e58. Camera-tested ([Lightroom-order rows](../2026-12-12-picture-mode-rows-in-lightroom-order.md)).

## Menus and row pages
- Wheel screen constructor 0x61176e92, vtable 0x61452398, pointer list 0x60377954 + 4k (12 slots, none free). Analysis ([row page titles](../2026-12-13-row-page-titles-in-camera-font.md)).
- Label widget 0x6128b0fd (record type 4 uses the string getter). Analysis.
- GUI variable setter 0x610cd5c4. Camera-tested ([film rolls](../2026-11-21-film-rolls-v2-round-2-the-viewfinder-s-count.md); its hook went with Film Rolls, [2026-12-21](../2026-12-21-film-rolls-taken-out-of-main.md)).
- WB menu, WB row on the left 0x611d1efd: 12 stock bytes hooked to `fw_ttl` (the '*' follows our film shift). Camera-tested ([WB '*'](../2026-12-18-wb-star-on-a-film-means-changed.md)).
- Colour-profile descriptor table 0x615ae61c, router 0x61223ca6, child refresh 0x611b20ea. Emulator only ([emulator traces](../2026-11-04-colour-profile-editor-emulator-traces-om-emu.md)).

## Files and card
- fopen 0x608d4d22, fclose 0x608d4d2b, fseek 0x608d4fb1 (2 SET, 0 CUR, 1 END), ftell 0x608d4f47, fread 0x608d4eb7, fwrite 0x608d4da9. Camera-tested ([proven on the camera](../2026-11-04-proven-on-the-camera.md)). The camera's fopen "w" does not truncate ([curves build](../2026-11-15-per-film-r-g-b-tone-curves-build.md)).
- malloc 0x60024068 (pools up to 192 / 2112 / 16448 B, larger returns 0), free 0x6002409a. Camera-tested (same entry).
- Card gate: media word 0x603692f8 == 0xF000, get_tid 0x6003193e. Camera-tested (same entry).

## Settings storage
- Settings getter 0x60063380: d0 id, d1 0, a0 0, `[d2,d3],12`, returns the value. Camera-tested. Not safe during the capture (v0.24 reboot) (same entry).
- Setters 0x603f1b24 and the facade setter 0x61085d05. The facade is camera-tested ([Fn lever](../2026-12-04-31-fn-lever-keeps-drive-and-subject.md)).
- Validator table 0x6061912c: 1712 records of 20 B. Analysis ([arrow keys](../2026-11-09-arrow-keys-and-button-function.md)).

## Other
- Colour builder 0x60518381 (records at output + 836, stride 24). Camera-tested (proven on the camera).
- Stock 12 colour areas, table 0x606ba608. Camera-tested ([colour areas](../2026-12-17-stock-colour-areas-found.md)).
- The firmware's clock 0x60023c0d: 0x7fffffff minus the microsecond down-counter at 0x98900284 = time since power-on. Camera-tested ([films at start-up](../2026-11-14-films-at-start-up-from-the-camera-s-memory.md)); `cr_sdr` reads the counter the same way ([review 2](../2026-12-20-crop-built-in-review-2-playback-label-and-start-up-log.md)).
- Section loader 0x60045ed5, loaded-end word 0x60045e9c. Camera-tested (proven on the camera).
- OpenVG calls (vgCreatePath 0x617b4958, vgDrawPath 0x617b4b80, vgSetPaint 0x617b4beb, eglSwapBuffers 0x617997b3): arguments unknown. Analysis, not opened in the sweep.
- Gamma curve copier 0x605169a4: `call ..,[d2,d3,a2,a3],32`, a0 the output block (tables go to +1252, 640 bytes apart), a1 / d0 / d1 the R / G / B curve objects (256 entries at +144). Called from the RGB gamma stage 0x60516ad9, which skips it when the curves are the last pass's. Emulator ([live tone](../2026-12-19-live-view-keeps-its-tone-tables.md)).
- GPISetPalette 0x610f717b: d0 the first entry, d1 how many, a0 a layer object ((72) gives the layer number), a1 the ARGB words, `calls`. The curve pages' 256 entries are at 0x614a5fe0, their record at 0x614a63e0. Emulator ([menu before the hooks](../2026-12-19-half-press-restart-from-the-color-mix-page.md)).
- GUI message builder 0x610f48c3: `call ..,[d2,d3,a2,a3],44`, d0 the event, d1 its parameter, a0 = a1 = 0, (4,sp) where the 7 words go. Sender 0x610f48ef: `call ..,[d2,d3,a2,a3],24`, d0 0, the 7 words at (4,sp). Emulator (same entry).
- GUI state dispatcher 0x610f5f88: the next state in d0 at 0x610f6016 (0x0403 the control panel, 0x0418 Picture Mode). It frees and makes the screens. Emulator (same entry).
- Panel asked for last, u16 0x6037a360: cleared at 0x611d04ec, Picture Mode's update shows its panel (500) anew through ShowPanelEx 0x61296e8e (d0 the panel, d1 1; we do not call it). The screen's constructor 0x611c76db sets the number to the panel on the screen. Emulator (same entry).
- Data cache write back and empty 0x60070e69: `call ..,[d2,d3],16`, no arguments, this CPU only. It leaves the instruction cache alone, and no stock routine empties that after start-up. Emulator (same entry).
- LOCK 0x60075f73 / UNLOCK 0x60075fbc: `call ..,[d2],8`. Emulator (same entry).

## Crop modes (Image Aspect 5:4, XPan, 21:9)
Image Aspect is setting 269 (1 4:3, 2 3:2, 3 16:9, 4 1:1, 5 5:4, 6 XPan, 7 21:9; ids 6 / 7 are the stock's hidden 7:6 / 6:5, which the stock menus cannot pick). `firmware/crop.py` asserts the stock bytes at each site before it changes them. Camera-tested on the crop built-in builds ([crop built-in review fixes](../2026-12-19-crop-built-in-review-fixes-cb13.md), [the crop at the first frame](../2026-12-20-sd-card-build-the-crop-at-the-first-frame.md)).
- Settings: the facade setter 0x61085d05 (`ar_setv`) sets 269 after an SD card start (`cr_sdr`, `sl_crx`). 269's validator 0x6061b670 (list 0x60616696), the stills rule 0x605d1134 (map 0x605d100c): the crops added.
- Size tables, rows 5 / 6 / 7: photo sizes W 0x606e60c0 / H 0x606e6270 (ids 1..9 x 24 classes), the recorded-size lists 0x60f15360, {w, h, code} 0x60663af4, {id, 0, w, h} 0x60e97f28, the rec-view arrays 0x606e6420 / 0x606e6444, the Image Aspect screen's size records 0x61577278 and its names 0x61577208, the size text table 0x61600c10.
- Ratio switches: the live view / histogram ratio 0x60bf2cc8 (jump table 0x60e81df0; id 6 / 7 cases 0x60bf2d01 / 0x60bf2d09, the 16:9 tail 0x60bf2d1f), ratioToConvertSize 0x60c0d30b (table 0x60e905b8; cases 0x60c0d338 / 0x60c0d33f, tail 0x60c0d32a), getOutputAspect 0x60c14b28 (table 0x60e90efc; cases 0x60c14b6b / 0x60c14b73, tail 0x60c14b89), the wide / tall split 0x60c0e135 (table 0x60e90610, wide case 0x60c0e163), RAW AspectFrame 0x605580b1 (table 0x606e5fbc, width-limited case 0x605580c8). The SD card build changes the three cases' immediates in place (65 : 24, 21 : 9) and flashes the rows and the two jump table entries (`crop.sd_start_runs`, 800 B).
- Live view and focus: the display set-up's areas 0x602ed11e / 0x602ed152 / 0x602ed186 (rows at 0x602ed132 / 166 / 19a), the AF point grids 0x60a3cd1e / 0x60a3cd4a (rows at 0x60a3cd32 / 0x60a3cd5e; a 0 x 0 row logs 0x0f804001 at 0x60903f0f), the window made from them 0xa33ca38e (0x60903e88; columns / rows by 0x60913aad; emulator, [focus points](../2026-12-22-crop-built-in-focus-points-and-area.md)), the AF target limits x 0x6035f79c / y 0x6035f7c8, the target screens' area table 0x615ee5c0 (lookups 0x6129212b, 0x61291330, 0x612926b2; a fourth, 0x61290b62, compares on an 11-column grid and stays on the stock table), getAspectRatio 0x60c14644 (Magnify), the viewfinder Style 1 / 2 box table 0x60378140 (read at 0x6117d036), the frame-line styles 0x60377760.
- AF result to the display (read only, not called): On1 / On2's boxes from 0x60907645 (the in-focus points, area numbers row x 39 + column) through 0x60046885 (d0 kind, a0 boxes of 8 B, d1 count; count at 0xa320e766). Analysis ([focus points](../2026-12-22-crop-built-in-focus-points-and-area.md)).
- Labels and menus: the GUI value read 0x610fd8ef (16 call sites, `cr_gvl`), the picture lookup 0x610f5611 (`cr_ic`), the playback label's choice setter 0x6128abe0 (`cr_lbs`, read at 0x611509bc), the SCP strip 0x61560388 and its list 0x615491c0, the panel cell list 0x615582b4, RAW Data Edit / JPEG Edit validators 0x6061c50c / 0x6061c520 and picture lists 0x616462e8 / 0x61647330.
- Frames and places by ratio: focus stacking's frame style 0x61238902 and its rectangle lookup 0x6117df23 (table 0x603781d4, 10 x {u16 style, i16 x0, y0, x1, y1}, count at 0x6117df60), Magnify's place after AF 0x60c0dfa0 (jump table 0x60e905e4, cases 0x60c0e22a / 0x60c0e283; its read at 0x60c0e18e, call 0x60c0e191; hands over to 0x60c16495). Emulator ([reads fixed](../2026-12-23-image-aspect-reads-fixed-at-the-crops.md)).
- Subject detection hands its frames over with its ratio (mdet_laf_dl_get_subject_detect_frame 0x6087256d; knows 1, 2, 3, 4, 9, 10 only).
- Tried and dropped: holding the SD card build's start at the start-up task's live view call 0x60215b60 until the card code is in (`feature/sd-load-wait`): it reorders the camera's own start-up.

## Patch sites

Each row is a place in stock code where we overwrite a few bytes to jump into ours (`tools/test/hooks.json`, 112 sites). A patch site is not a stock routine we call: it is where our code takes over a stock one. `research/tools/check_stock_hooks.py` fails when `hooks.json` has a site this table lacks. Add a row with the hook. The text is taken from the comments in `firmware/src/`, not read from the stock code. The "our use" of the sites marked * is thin: it comes from the target function's name and nearby comment.

| Address | Hook | Stock code there | Our use | Source |
|---|---|---|---|---|
| 0x60046a19 | hook_crp | The boxes' screen row picker: cmp 10,d0; beq 0x60046a2f; bra 0x60046a31 (d0 the ratio). | cr_rowp gives XPan / 21:9 16:9's row, 5:4 keeps 4:3's, so the green AF box sits on the target. | crop.s |
| 0x601ba35d | sensor_site (experiment) | Store the selected profile in the companion record and return with the 20-byte frame. | Store the same profile and copy the request fields to the diagnostic ring before returning. | [Sensor logging probe](../2026-12-31-package-sensor-profile-logging-probe.md) |
| 0x601f368f | hook_evl | The OSD level setter 0x601f3639 makes its OSD1 call: clr d1, mov a2,a0, call 0x60211d01. | bz_osd1 sets OSD1 to full level 128 so the black band is not see-through. | editor.s |
| 0x6020dcaa | hook_evm | The camera's other OSD level write 0x6020dc80 makes its OSD1 call: clr d1, mov a2,a0, mov d3,d0, call 0x60211d01. | bz_osd2 sets OSD1 to full level 128, as bz_osd1 does. | editor.s |
| 0x603c8038 | hook_nr1 | Calls the stills Noise Filter getter (0x9719): call getter, 12 byte frame. | s_nr lets the code block answer the value, else stock getter. | editor.s |
| 0x603e767f | hook_sh | Calls the Sharpness getter (0x8119, capture +37648). | s_nr lets the code block answer the value, else stock getter. | editor.s |
| 0x603e7891 | hook_nr2 | Calls the noise filter getter at capture +37674. | s_nr lets the code block answer the value, else stock getter. | editor.s |
| 0x60415216 | hook_shutter | The half-press path calls 0x60415343,[d2,d3,a2,a3],36 inside the frame of 0x60415111. | pr_hook runs the displaced call, then loads the code block and card files on the first event per power-on. | 2026-11-04-proven-on-the-camera.md |
| 0x60455cfa | hook_crx | The JPEG XMP writer's entry: mov 255,d0; movbu d0,(a1). | cr_xsv keeps the photo-info block so the crop tag (`cad:Crop`) can name the photo's own crop. | crop.s |
| 0x60455d39 | hook_xmp | The EXIF APP1 writer copies the 2301-byte packet 0x62a982e6, then does mov 2301,a0, add d2,a0 and returns d2+2301. | xm_g jumps to s_xmp, which writes the look into the copy, else the stock instructions. | editor.s |
| 0x60457578 | hook_ex | The per-shot EXIF fill after Artist and Copyright: mov (8,sp),a0, movhu (37666,a0),d0. | ex_hook writes the film name into ImageDescription and UserComment when COLOR k holds a film. | 2026-11-10-v0-27-buttons-release-plan-and-first-research.md |
| 0x6046b8bb | hook_lv | Record to development request, Art Effect gate: checks record+234 and record+644, then the picture mode (record+250). | Same checks in fewer bytes, plus COLOR (mode 11) goes to s_lv. | editor.s |
| 0x604955f1 | hook_cl | Request configuration at 0x604955f1 calls a getter (12 byte frame, a0 = context). | s_cl asks the code block to mark a plain COLOR still for the camera grain. | editor.s |
| 0x604b7730 | hook_su | The still set-up thunk calls 0x604b97db,[d2,d3,a2,a3],136. | xs_su runs the stock set-up, then the code block adds a grain texture for COLOR stills with Grain. | editor.s |
| 0x604b8d91 | hook_wl | The work-list builder reads the job key: mov d3,a0, mov (a0),a0, mov (5352,a0),d2. | s_wl lets the code block give Grainy Film II's key for the list pick only. | editor.s |
| 0x604cf156 | hook_trs | The texture builder 0x604cf0b9 calls 0x601d7546,[d2,d3,a2],16 for the grain tile size. | tr_sz returns our 1536 x 1536 tile size and format while our texture is asked for. | editor.s |
| 0x604cf1a4 | hook_trl | The texture builder calls 0x604ce6c9,[d2,d3,a2,a3],24 to load the grain tile. | tr_ld writes our own grain tile into the buffer instead, while our texture is asked for. | editor.s |
| 0x605048c1 | hook_wt | mov (48,a0),a1, mov 600,d0 in the combiner context (job key at +48). | s_wt handles job key 11 (COLOR) through the code block, else the stock path. | editor.s |
| 0x60504b5d | hook_sel2 | The combiner set-up calls the selector 0x6052cf39,[d2,a2],12. | s_sel2 asks the code block to answer combiner 1 for textured COLOR development. | editor.s |
| 0x605053cc | hook_c1e | End of the combiner set-up tail: mov d0,(152,a2), ret [d2,d3,a2,a3],28. | s_c1e runs the stock store, then the code block restores COLOR's chroma when flagged. | editor.s |
| 0x6051485a | hook_mx | The matrix function calls 0x605144ef,[d2,d3,a2,a3],20 (row scaling). | mx_g runs the colour mix for a COLOR job once section 6 is in, else the stock call. | colourmix.inc |
| 0x60516c89 | hook_gs | The RGB gamma stage calls its curve copier 0x605169a4,[d2,d3,a2,a3],32. | gs_g hands the copier our finished curves for a COLOR job once section 6 is in, else the stock call. | livetone.s |
| 0x60518615 | hook_color | The Hue/lightness builder 0x60518381 makes a single call 0x60518615,[d2,d3,a2,a3],96 (color_builder). | hl_pp runs the stock call, then applies Hue and Light into the output records. | 2026-11-04-proven-on-the-camera.md |
| 0x605197d7 | hook_tone | mov d3,a0, call 0x60518fa4,[d2,d3,a2,a3],56. | tn_g runs the tone change once section 5 and 6 are in. | editor.s |
| 0x6054fffd | hook_dp1 | Development parameters +323 calls 0x6055aa5c,[d2,d3,a2,a3],40 (Low ISO Processing choice). | fd_g1 answers Detail Priority for a photo that takes our grain texture. | editor.s |
| 0x60555e50 | hook_fx | movbu (a1),d0, cmp 0,d0, blt 0x60555ebc (capture flags read). | s_cap lets the code block set capture flags for the Extras effects. | editor.s |
| 0x60558041 | hook_dp2 | Capture +7482 calls 0x6055aa5c,[d2,d3,a2,a3],40 (Low ISO Processing choice). | fd_g2 answers Detail Priority for a photo that takes our grain texture. | editor.s |
| 0x60903ff5 | hook_cgw | The AF module's point window 0x60903e88, after the photo branch's table read: mov sp,a0; add 30,a0; movhu (a0),d0 ((28,sp) rows, (30,sp) columns, d2 the settings block). | cr_afw gives the crops their strip's rows / columns, so AF picks no point in the bars. | crop.s |
| 0x609b3c2c | hook_cai | The AF module's Image Aspect read 0x609b3c1f: mov d0,d1; extbu d1; cmp 10,d1; bne +4 (17:9 already goes as 16:9). | cr_afi gives XPan / 21:9 to the AF module as 16:9, 5:4 as 4:3. | crop.s |
| 0x60b8798b | hook_set | The facade SetValue calls the settings manager 0x60bb528f,[d2,d3,a2,a3],68. | cv_sv keeps the camera's H&S values while our rgb-curves page is on, else sl_set. | editor.s |
| 0x60c13f97 | hook_cz2 | adjustZoomFrameLimitPos calls 0x60c14644,[d2],16. | cr_za2 makes Magnify work inside a crop. | crop.s |
| 0x60c140a6 | hook_czl | adjustZoomFrameLimitPos after its row pick: asl 4,d0; add d0,a0. | cr_zl takes Magnify's movement limits from the crop's strip. | crop.s |
| 0x60c15483 | hook_cz1 | getZoomArea calls 0x60c14644,[d2],16. | cr_za1 makes Magnify work inside a crop. | crop.s |
| 0x60c7c18a | hook_crq* | mov d0,d3, mov 57,a3, mov a3,(sp) in a [d2,d3,a2,a3],20 frame. | cr_pqo handles crop picture records for the playback label. | crop.s |
| 0x60dc4bb1 | hook_crh* | movm [d2,d3,a2,a3],(sp), add -256,sp at the function start. | cr_dhm draws the live histogram for a crop. | crop.s |
| 0x61042760 | hook_crf | The subject frame drawing's ratio compare (CPU 3). | cr_sf hands XPan / 21:9 16:9's row and 5:4 4:3's, so the face / eye frames draw at the crops (#197). | crop.s |
| 0x610427a0 | hook_csf | The frame hand-over after its row pick (CPU 3): mov d1,(12,sp); movhu (16,sp),d3. | cr_sfr cuts the subject frames to the crop's strip. | crop.s |
| 0x61050bbb | hook_hv | The command 13 renderer calls 0x610502fc,[],16 just before its frame swap, then ret [a2,a3],28. | hv_c13 draws the sliders' gradients when the guide shows the published buffer. | hvbars.s |
| 0x61050dcf | hook_hvb | Command 13's wheel drawing calls vg_seti,[d2,d3],12 after the background picture (sprite 350). | hv_bg dims the wheel background for Split toning's Balance step. | hvbars.s |
| 0x61083040 | hook_dsk | The key dispatcher: mov d3,d0, call 0x610830c9,[d2,d3,a2,a3],20. | ds_k1 records the key event and the key handler's questions, then the stock code. | dialswap.s |
| 0x61083052 | hook_dsv | mov d0,d2, mov d3,d0, call 0x610831c2,[d2,d3],8. | ds_val logs the button's function code and setting, then goes on. | dialswap.s |
| 0x610833b3 | hook_ag | The key dispatcher's value read: mov d0,d2, mov 3413,d1, mov d1,d0. | ar_get adds the up and left arrow keys as buttons. | editor.s |
| 0x61083554 | hook_dsr | call 0x610835de,[d2,d3,a2,a3],28, mov a0,a2 in the dial event handler 0x610834f4. | ds_res swaps the dial event for the chosen Dial Swap position. | dialswap.s |
| 0x610836d8 | hook_dss | cmp 8,d0, beq +5, jmp 0x6108376c in the Fn Lever Function selector. | ds_sel picks the position 1 or position 2 tables for the lever. | dialswap.s |
| 0x6108c7a4 | hook_fl* | changeLeverSwitch: mov d2,(0x62b7f7d8). | fnl_g runs our Fn Lever handling. | fnlever.s |
| 0x6109355f | hook_dmg | The Creative Dial handler compares current family in d0 and requested family in d2. Stock equality goes to 0x61093576. Otherwise it calls the dial check at 0x61090175 with `[d2,d3,a2],40`, tests d0 at 0x61093567 and writes setting 897 if the check returns 1. | Caduceus forces the write path so a mapped dial position can act on an unchanged family. The Movie emulator trial skips redundant standard and COLOR writes. | editor.s |
| 0x610ba015 | hook_dl | The state block walk's end: cmp 0,a2, beq, mov sp,a0. | pm_look handles Picture Mode on a button, then dl_look. | editor.s |
| 0x610cdf05 | hook_sc | A holder element gets its scene: mov d0,a3, mov a0,d3, mov 1,d0. | sc_cap remembers the start-up holder of scene 485 (WB fine-tune grid) for our row. | editor.s |
| 0x610dabe4 | hook_rt | mov (36,sp),a0, mov a3,a1, call 0x610e59ef,[],4. | rt_draw draws the title of our row pages. | rowtitle.s |
| 0x610f5611 | hook_ic | Picture id to its slot in the picture table: mov d0,d1, exthu d1, cmp 0,d1, bne 0x610f561b. | cv_ic gives pictures for the rgb-curves rows and the arrow pictures, then ic_get. | editor.s |
| 0x610f56a6 | hook_str | The string getter: mov d0,d2, call 0x610f56bd,[],0 (language index). | st_get returns our own strings, else the stock lookup. | editor.s |
| 0x610f6016 | hook_gx | After a screen handler (d0 = next state): mov d0,d3, exthu d3, mov d3,d2, asr 8,d2. | cv_gx turns the curves page off on any state change, then gx_map. | editor.s |
| 0x610f66d3 | hook_band | The grid helper's RECT branch: movhu (16,sp),d1, mov a2,d0, exth d0, exth d1, before its own RECT call. | bl_band fills the band's four rects. | editor.s |
| 0x611133cd | hook_crr* | SimplePlayCommon: mov (1012,sp),d0, mov (1016,sp),d1 (file type, record mode). | cr_pqg handles the crop record for playback. | crop.s |
| 0x6111341e | hook_crk* | mov (2844,sp),d2, mov 78,a0 in the playback code. | cr_pbk1 updates the playback ratio label for crops. | crop.s |
| 0x611356e6 | hook_rr | Property 275's handler, the row refresh: movm [d2,a2,a3],(sp), add -16,sp, mov a0,a2. | rr_g runs the row refresh for our rows once section 6 is in. | editor.s |
| 0x611509c2 | hook_crl | The playback ratio label's update: call 0x6128abe0,[d2,a2],12 (the choice setter, which skips a choice the widget already holds). | cr_lbs sets another choice first when the photo's crop shape changed, so XPan / 21:9 / 5:4 labels draw again. | crop.s |
| 0x61157d30 | hook_scw | The super control panel update calls 0x6128abe0,[d2,a2],12 (a0 the Picture Mode cell widget, d0 its choice). | fl_scw redraws the cell after a film change by setting the neighbouring choice first. | editor.s |
| 0x6119a063 | hook_pmp | The application table post: mov sp,a2, add 36,a2, mov a2,(4,sp), mov 0,a0, mov a0,a1. | pm_post requests Picture Mode after our button's release. | pmbtn.s |
| 0x611b201b | hook_stp | A bar stops at its ends if its id is in table 0x6152d520: clr d0, mov 116,a0, add a3,a0, mov d0,(a0). | st_chk makes Blacks and Whites stop at their ends. | editor.s |
| 0x611b21e8 | hook_rev | A bar's value list is top-down if its id is in table 0x6152d6fe. | rv_chk builds our slider bars top-down too. | editor.s |
| 0x611c296f | hook_rsi | The held-OK reset in the column's row event function (5052, 5396 to 5398). | cv_rsi also resets the Mix row and our own rows. | rgbcurves.inc |
| 0x611c29c2 | hook_inf | The row event function sends INFO to the row's panel for 5397 and 5398. | cv_inf also sends INFO to the Mix panel and cycles the film curve pages. | rgbcurves.inc |
| 0x611c3709 | hook_pg2 | Cursor to slot: cursor > 4 ? cursor - 5. | pg_mod uses cursor mod 5 so pages of 5 work for 11 rows. | editor.s |
| 0x611c3cb5 | hook_rsp | The held-OK reset's end: mov (20,sp),a0, movhu (32,sp),d0, movhu d0,(88,a0) (cursor place on screen). | rs_pos keeps the cursor's place when it still fits the index. | editor.s |
| 0x611c7922 | hook_blk | inc d3, add 68,a1, cmp d1,d3, lcs (grid line loop tail). | bl_tail computes the band's rects and colors in the first empty slots. | editor.s |
| 0x611cb24d | hook_crg | mov (8,sp),a0, mov (a0),d0, movbu d0,(9,a3) (store the ratio into the spec). | cr_spec maps a crop ratio to its base ratio so layouts and AF target draw. | crop.s |
| 0x611cb433 | hook_bgb | The grid builder 0x611cb359 calls 0x610fd8ef,[d2,d3,a2,a3],28 (line color read). | bl_gv returns our band colors. | editor.s |
| 0x611d04ec | hook_pu | Picture Mode update: mov (0x6037a360),d0. | cv_pu keeps the rgb-curves and mix rows on, shows the panel anew after cv_gx opened the page again, then pu_hook. | editor.s |
| 0x611d059c | hook_pe | The Picture Mode update's end: mov (12,sp),d0, cmp 0,d0, bne 0x611d05b2. | gr_end gives the holder its bottom bar back after the new row's values publish. | editor.s |
| 0x611d07a4 | hook_pg | Left column window: 2 pages of 5 rows max. | pg_fix pages of 5 rows, as many as needed. | editor.s |
| 0x611d0be0 | hook_arw | Scroll arrows: up on page 2, down on page 1. | pg_arw shows the arrows for more than two pages. | editor.s |
| 0x611d1035 | hook_bar | Bar setup: cmp 59,d0, beq, cmp 5399,d0, beq, bra 0x611d1092 (no value). | rw_bar sets Blacks and Whites bar value and the -5..+5 ends. | editor.s |
| 0x611d1041 | hook_rng | The Sharpness slider bar setup: call facade, mov 7,d0, bra (range -2..+2). | sl_rng gives -5..+2 on COLOR 1 to 4, else stock. | editor.s |
| 0x611d10fb | hook_dot | The slider dot: mov (8,sp),a0, mov a2,d1, mul 155,d1. | bz_dot runs bz_page on the Border row, then sl_dot. | editor.s |
| 0x611d16b4 | hook_rda | Readout sign glyph lookup: cmp 1011, beq, cmp 5397, beq, bra. | rd_a adds Blacks and Whites to the -5..+5 table. | editor.s |
| 0x611d1725 | hook_rdb | Readout digit glyph lookup, as the sign lookup. | rd_b adds Blacks and Whites to the -5..+5 table. | editor.s |
| 0x611d1982 | hook_lc | Left-column id lookup: cmp 5400,d0, beq 0x611d19ac, bra 0x611d19b4. | gr_lc searches our grain table gr_tab for Film Grain Effect. | editor.s |
| 0x611d33d8 | hook_lv2 | mov 2664,a2, add d3,a2 in the viewfinder level updater (shutter speed and ISO buffers). | hz_h2 puts the dial's mark on shutter speed and ISO after the level. | level.s |
| 0x611d5187 | hook_rg3 | mov 269,d0, calls (a2): Image Aspect read for the area choice in a third shooting screen. | cr_rb hands 5:4 on as 4:3, XPan and 21:9 as 16:9. | crop.s |
| 0x611e429e | hook_rg1 | mov 269,d0, calls (a2): Image Aspect read for the area choice in the position guide 0x611e4221. | cr_rb hands 5:4 on as 4:3, XPan and 21:9 as 16:9. | crop.s |
| 0x611e44d7 | hook_bgc | The grid builder 0x611e4221 makes the same line color read. | bl_gv returns our band colors. | editor.s |
| 0x611eabe5 | hook_rg2 | mov 269,d0, calls (a2): Image Aspect read for the area choice in the second panel layout's guide 0x611eab68. | cr_rb hands 5:4 on as 4:3, XPan and 21:9 as 16:9. | crop.s |
| 0x611eae1e | hook_bgd | The grid builder 0x611eab68 makes the same line color read. | bl_gv returns our band colors. | editor.s |
| 0x611f965a | hook_cz3 | add 0x61577278,a1 (size record in the Image Aspect screen builder 0x611f9572). | cr_szr uses our size records for 5:4, XPan and 21:9. | crop.s |
| 0x6120b698 | hook_fv | mov (20,sp),a0, mov a3,d0, movbu d0,(a0) when the version page opens. | fv_add adds our own line to the firmware version page. | fwver.s |
| 0x6122bc2d | hook_rc1 | mov 269,d0, calls (a2): Image Aspect read for the area choice in sequential shooting. | cr_rb hands 5:4 on as 4:3, XPan and 21:9 as 16:9. | crop.s |
| 0x6122c2ba | hook_rc2 | mov 269,d0, calls (a2): Image Aspect read for the area choice in sequential shooting. | cr_rb hands 5:4 on as 4:3, XPan and 21:9 as 16:9. | crop.s |
| 0x6122c348 | hook_rc3 | mov 269,d0, calls (a2): Image Aspect read for the area choice in sequential shooting. | cr_rb hands 5:4 on as 4:3, XPan and 21:9 as 16:9. | crop.s |
| 0x6122d5b9 | hook_df1 | Screen state filler 0x6122d04b: mov (68,sp),d0, cmp 4,d0, beq +6. | ds_f1 picks the position 1 or 2 Dial Function settings for the dial jobs. | dialswap.s |
| 0x6122d67c | hook_df2 | Screen state filler 0x6122d04b: mov (68,sp),d0, cmp 4,d0, beq +6. | ds_f2 picks the position 1 or 2 Dial Function settings for the dial jobs. | dialswap.s |
| 0x6122d73f | hook_df3 | Screen state filler 0x6122d04b: mov (68,sp),d0, cmp 4,d0, beq +6. | ds_f3 picks the position 1 or 2 Dial Function settings for the dial jobs. | dialswap.s |
| 0x6122d802 | hook_df4 | Screen state filler 0x6122d04b: mov (68,sp),d0, cmp 4,d0, beq +6. | ds_f4 picks the position 1 or 2 Dial Function settings for the dial jobs. | dialswap.s |
| 0x6122d8c5 | hook_df5 | Screen state filler 0x6122d04b: mov (44,sp),d0, cmp 4,d0, beq +6. | ds_f5 picks the position 1 or 2 Dial Function settings for the dial jobs. | dialswap.s |
| 0x6122d986 | hook_df6 | Screen state filler 0x6122d04b: mov (44,sp),d0, cmp 4,d0, beq +6. | ds_f6 picks the position 1 or 2 Dial Function settings for the dial jobs. | dialswap.s |
| 0x6122da47 | hook_df7 | Screen state filler 0x6122d04b: mov (44,sp),d0, cmp 4,d0, beq +6. | ds_f7 picks the position 1 or 2 Dial Function settings for the dial jobs. | dialswap.s |
| 0x6122db08 | hook_df8 | Screen state filler 0x6122d04b: mov (44,sp),d0, cmp 4,d0, beq +6. | ds_f8 picks the position 1 or 2 Dial Function settings for the dial jobs. | dialswap.s |
| 0x6122db7e | hook_df9 | Screen state filler 0x6122d04b: mov (44,sp),d0, cmp 4,d0, beq +6. | ds_f9 picks the position 1 or 2 Dial Function settings for the dial jobs. | dialswap.s |
| 0x6123043d | hook_si | mov 0x62ceeb54,a0 in the screen info updater. | si_upd clears items the screen should not show. | screeninfo.s |
| 0x6123825e | hook_bga | The grid builder 0x612380bf calls 0x610fd8ef,[d2,d3,a2,a3],28 (line color read). | bl_gv returns our band colors. | editor.s |
| 0x6124433d | hook_dm1 | mov (68,sp),d0, cmp 4,d0, beq 0x61244369 in the Dial Function builder. | ds_m1 picks position 1 or 2 tables. | dialswap.s |
| 0x61244ae3 | hook_dm2 | mov (68,sp),d0, cmp 4,d0, beq 0x61244b0f in the Dial Function builder. | ds_m2 picks position 1 or 2 tables. | dialswap.s |
| 0x61245084 | hook_dm3 | mov (156,sp),d0, cmp 4,d0, beq 0x612450b2 in the Dial Function builder. | ds_m3 picks position 1 or 2 tables. | dialswap.s |
| 0x6125becc | hook_pme | Picture Mode's event handler start: movm [d2,a2,a3],(sp), add -60,sp. | cv_ev handles the rgb-curves rows' events, then pm_ev. | editor.s |
| 0x6128b1d3 | hook_stw | A text widget's string id from d0: call 0x6128ab86,[],4, jmp 0x6128b2c6. | fl_stw draws the film's name for the Color Profile panel title. | editor.s |
| 0x6128f5ab | hook_msr1* | mov 0x6037e2c4,d0, bra 0x6128f628 (Dial Function screen A page, exposure comp.). | ls_rg handles the register read for our dial function. | minss.s |
| 0x6128f5ba | hook_msr2* | mov 0x6037e2fc,d0, bra 0x6128f628 (Dial Function screen A page, flash comp.). | ls_rg handles the register read for our dial function. | minss.s |
| 0x61291370 | hook_cam | The AF target move 0x61291330's area key: mov 0x615f11be,d1. | cr_akm gives the move the crop's key. | crop.s |
| 0x6129212f | hook_cak | The AF target screens' area lookup 0x6129212b: mov 0x615ee5c0,a2 (the area table). | cr_akr looks the area up in a copy with rows for XPan, 21:9 and 5:4. | crop.s |
| 0x612926ad | hook_caq | The AF target step 0x612926b2's key: mov d2,d0; extbu d0; ret [d2,d3,a2],32. | cr_akq gives the step the crop's key (also at the half-size area, setting 34). | crop.s |
| 0x6129ba07 | hook_pmod | COLOR profile changed?: clr d3, mov 0x6037ec10,a2. | fl_pmod makes a COLOR holding a film follow its own settings flag, else ed_pmod. | editor.s |
| 0x612a8db3 | hook_tch | A touch re-arms the idle timer: call 0x612970e8,[d2,d3],12 (d0 timer id, d1 ms). | s_tch extends Picture Mode's touch timer from 8000 to 30000 ms. | editor.s |


E147 movie dispatch (analysis and emulator observations only). Property getter 0x607187cf, d0 key 0x9719, return at 0x603c803f, signed value in d0 at 0x603c8044, range at 0x603c8050. Call at 0x603c808f to 0x60700fb4 with d0 destination, d1 command, a0 block. At 0x603c8096 d0 low half is status, MDR 0x60700ff7. Inner 0x60318f36 takes the same arguments plus a1 reply queue and routes to 0x6004f58e for cross-core sends. Inner returns and clobbers unknown. [Trace](../2026-12-25-movie-noise-filter-command-trace.md)

E147 edge gain (isolated emulator). Dispatcher 0x60513115 takes a0 context, `[a2],8`. The type 0 or 15 and class 1 route calls 0x60519e3c and its gain builder 0x60513dbd with a0 context and `[d2,d3,a2,a3],32`. Class 2 reaches 0x60519e63 and leaves the edge word alone. Both use development 0x605196b4. Treat d0/d1/a0/a1, flags and MDR as volatile. The pre-record gamma lookup at 0x60517647 supplies its own test descriptor. [Trace and gains](../2026-12-29-movie-sharpness-path.md)

E147 development admission (isolated emulator). The fragments at 0x60495013 and 0x60495368 hold the context in d2 and a3 respectively. 0x60495440 takes a0 context and returns a predicate in d0. 0x604fe622 takes a0 context, with register return unused. 0x60495030 and 0x60495382 are the return sites of the dispatcher; 0x60495038 and 0x6049538a skip it. Treat all registers as volatile at the stops. [Formats, frames and output fields](../2026-12-29-movie-development-gates-and-gain.md)

E147 movie cadence (stock emulator and originals). Packer 0x604664f6 takes a0 request and a1 packet output, `[d2,d3,a2,a3],36`. It packs nominal playback at +6 and the S&Q capture override at +8. Recorder block +446 and OMDS +521 hold the latter in hundredths of fps. Treat d0/d1/a0/a1, flags and MDR as volatile. [Capture cadence](../2026-12-29-original-movie-capture-cadence.md)

E147 CPU 2 MVR_MAIN 0x60483bfe, queue 0x60043622, receiver 0x6047ddc6, table 0x6065a784, wrapper 0x604841d9 and dispatch 0x60484211 (analysis only). Decoder 0x60483f46 (emulator) takes d0 queue, d1 command, a0 output word, returns low d0 status. Assume d0,d1,a0,a1,MDR clobbered. [Movie command experiment](../2026-12-25-movie-command-reply-and-decoder.md)

E147 isolated emulator calls 0x604841de and 0x6048981e take a0 envelope and stop early, returns unknown, assume all registers clobbered. Cache 0x60486c8c at 0x62f57a78, stop 0x604843b7. Handler 0x60486fef packs via 0x60487516 (a0 input, a1 output), write 0x6004d171. Receiver 0x60489a89 copies to 0xa32e9178, stop 0x60489ac7 before 0x6046f94a. [Movie packet test](../2026-12-25-movie-filter-packet-second-task.md)

E147 observed start replay pauses at 0x6048702d to initialize packet padding and at 0x60487034 to supply the result of the booted packer. 0x60470661 takes d0 selector and sets addresses at 0x62f57928. 0x604706a5 sets the count at 0x62f579dc, base setup clears 0x62f579de. 0x604706bd takes d0 input and returns a slot pointer at static caller 0x6046d12a. Treat volatile registers as clobbered. [Movie start queue replay](../2026-12-28-movie-start-queue-replay.md)

E147 emulator 0x6046d13d uses d3 base address, a3 row index pointer, record at SP+24. Partial frame descriptor builder stops at 0x6046d39e with d0 pitch field times height. Assume all registers volatile. [Movie start queue replay](../2026-12-28-movie-start-queue-replay.md)

E147 emulator 0x60488dd0 builds an a1 key from a0 job, 0x6045d8e5 and 0x6045daaa take a0 key and return a0 descriptor via bank table 0x606553c4, and 0x6046d0e3 takes a0 job a1 auxiliary d0 record and returns low d0 status. 0x6047079f and 0x604707e2 mark and clear a d1 mask on the d0 ring address. Treat d0/d1/a0/a1/MDR as volatile. See the [movie descriptor replay](../2026-12-28-movie-job-frame-descriptors.md) for frames, call sites and secondary size latch.

E147 open-gate sizing (isolated emulator). 0x6046c1f8 takes a0 job, a1 auxiliary and d0 record with `[d2,d3,a2,a3],16`; stop at 0x6046c3ed to read low d0 status after native processing and frame record setup. The UHD size check is at 0x60488fc9 and 0x60488fd2; the frame writes use 0x6046d280 and 0x6046d30a. Treat all registers as volatile at the stop. [Isolated resize and allocation](../2026-12-29-open-gate-recorder-sizing.md)

E147 frame handoff (isolated emulator). 0x6046dd87 takes a0 job, a1 output and uses 0x6047d58d, 0x603efa5b and 0x607118c9 to read the fallback rectangle at state 0xa33f3640. 0x6048254f takes a0 envelope and d0 route, allocates with 0x60023fe6, and sends via 0x60473650 and 0x6004d171. Receive table 0x6065a784 routes to 0x60481ad1. Fragment 0x60481ad6 takes a0 receive record, runs 0x60481d33, and stops at 0x604820cd before 0x6047a023. Worker state is at 0x62f5624c. See [argument layouts, frames and clobbers](../2026-12-30-open-gate-frame-worker-handoff.md).

E147 development context (isolated emulator). 0x6046bce0 fills a startup packet, and 0x604b374b allocates and initializes its context. Worker call 0x604820cd enters 0x6047a023 and resumes at 0x604820d4. 0x6047a1b7 calls 0x604b3e06, returns its raw result at 0x6047a1c9, and returns to the worker at 0x6048212e. The engine invokes region conversion 0x6052d50e. Descriptor converter 0x6047b594 gets its alignment from 0x6047d054 and writes the rounded pitch at 0x6047b5f5. See [argument layouts, frames and clobbers](../2026-12-30-open-gate-development-context.md).

E147 alternate development route (isolated emulator). 0x6046c251 writes the route into the frame, 0x6047c8ac copies it into the context, and 0x604c991a reads it. 0x6046de7e calls 0x6046ad0c, which calls 0x60465a73 and 0x604765ab for pool 5 workspace via 0x605434a9. 0x6047373e and 0x60473754 are its semaphore wrappers. 0x6047ca26 copies its pointer into the development context. The worker calls 0x60481cc4 at 0x6048213d, then 0x6046b00d, 0x6047a226 and 0x604b4a00. The callbacks are 0x604cb324, 0x604cb341 and 0x604cb3b4. 0x604c9efb prepares commands 18 and 19 at 0x604ca12f and 0x604ca178 for 0x604af7d8. Stop at 0x604a1ab6 before a write to 0x98800344. [Argument layouts, frames and workspace spans](../2026-12-30-open-gate-route-two-workspace.md).

E147 development workspace sizing (isolated emulator). The tables at 0x60659d78 and 0x60659f10 feed 0x6047aa53 and 0x6047aae7. Pool 5 setup 0x60543162 calls 0x6053fe94 and ends before 0x60543181, with control at 0xa31f95e8. 0x60465a89 supplies the requested size and 0x6046ad1c supplies the recorded size. 0x60465ad2 frees a workspace. The harness models bookkeeping at 0x60024068 and 0x6002409a and synchronization at 0x605438a5, 0x605438c6 and 0x6004d705. [Argument layouts, frames and pool bounds](../2026-12-30-open-gate-workspace-pool.md).

E147 auxiliary imaging transfer (isolated emulator). 0x6048ed7d uses 0x604a256e and 0x6052fb83 before calling 0x60530188. 0x604a1aa3 writes 0x98800344. The driver writes 0x98800364 and calls 0x605302d5 to copy the register image to the device at 0x9c500000. 0x605301fa starts the request. The replay observes 0x605303c6 calling 0x60530240 and stops at 0x6053024a. [Argument layouts, frames and register ranges](../2026-12-30-open-gate-imaging-register-transfer.md).

E147 auxiliary imaging completion (isolated emulator). 0x604ae1d8 registers handler 0x604ada01. Fragment 0x604ada06 checks 0x9c500020 and 0x9c50002c without register arguments. The handler's kernel post uses 0x6004cd97 with d0 event and d1 mask. Call 0x604b018b invokes 0x60038ea5 to wait and returns d0 status at 0x604b0192. Auxiliary status is visible in d2 at 0x604ca1ed. Callback 0x604cb3b4 takes a0 context and reaches 0x604b5d3e via call 0x604cac2f, then dispatches command 23 at 0x604b5e26. Stop at 0x604a2b97 with d0 pending for 0x9c20000c. Treat d0/d1/a0/a1, flags and MDR as volatile. [Argument layouts, modeled interrupt and control case](../2026-12-30-open-gate-auxiliary-imaging-completion.md).

E147 full-frame movie pipeline (isolated emulator). 0x604a2b97 writes the initial mask for the device at 0x9c200000. 0x604a440e writes addresses at 0x9c20c150, 0x9c20c160 and 0x9c20c174 and frame size at 0x9c20c1a0 using d2 and a1. 0x604a43f6 writes the pitch to 0x9c2090ac using d2 and a3. 0x604a326e and 0x604a32da write d0 to 0x9c2001b4 and 0x9c2000e8. The second wait's status is visible in d0 at 0x604b0192 and 0x604b01e8, and the outer request returns at 0x604cac36. [Register layouts and waits](../2026-12-30-open-gate-full-frame-registers.md).

E147 movie completion handoff (isolated emulator). 0x604ae0f6 registers interrupt 291 handler 0x604ad7c5, whose body is at 0x604ad7ca. It checks 0x9c200128 against 0x9c2001b4 and 0x9c20c07c against 0x9c20c078 before posting the completion event. Sender 0x60481bec takes a0 job and d0 route and sends at 0x60481c78. Receiver 0x604810a8 takes a0 envelope and dispatches through 0x6065a948 to 0x604816b9. Eligibility is visible in d0 at 0x604817d5. Buffer reservation 0x6045d2ec takes a0 request and d0 selector, with the caller result at 0x604814d3. 0x60024018 frees the completion copy in a0. [Call frames, queue and release checks](../2026-12-30-open-gate-movie-completion-handoff.md).

E147 recorder output pool (isolated emulator). Pool map 0x606e26e0 points to control 0xa31f9d74. Fragment 0x60543427 in startup 0x6054336a calls 0x6053fe94 to set up pool 41, pausing at 0x60543446. Recorder requests at 0x604814f4 and 0x6048156c allocate message records, then send at 0x60481604 and 0x6048167a. Task 0x6048b2b0 uses initializer 0x6048b578 and handler 0x6048b2f7, with receiver body 0x6048b2fc. The missing work buffer is visible in d2 at 0x6047469c. 0x60474579 reserves and 0x60474622 releases from the pool. Task 0x604806ca selects a different queue through 0x6004363c for argument 3. [Pool layout and message checks](../2026-12-31-open-gate-recorder-output-pool.md).

E147 video frame submission (isolated emulator). Static pacing worker 0x6047e655 calls the submit path from 0x6047e8fb. Frame preparation 0x6046f323 takes a0 report, a1 controls and d0 output. It reads the codec using 0x6045da2a and marks the slot through 0x60470862. Submit fragment 0x6046f60c takes a0 frame and calls 0x60475dec with a0 envelope and a1 request inputs. Selector-8 packet operands are at 0x60475e48, 0x60475e4b, 0x60475e57 and 0x60475e5a. Sender 0x6047582f passes the 16-byte envelope to 0x605392aa. The transport path through 0x6053923b reaches 0x60033c7b and 0x60035ee7. [Call frames, packet fields and layout controls](../2026-12-31-open-gate-video-submission-layout.md).

E147 video mailbox receiver (isolated emulator). Task 0x6053ad55 waits through 0x6053fe29, reads through 0x6053fdf5 and stores at 0xa32ed59c and 0xa32ed5f0 using locks 0x6053fe5a and 0x6053fe77. Handler 0x60539917 passes a triplet to 0x60534ffe. Its allocation is at 0x600240ea and its readiness check at 0x6053cd47. Dispatch 0x6053573c uses 0x60537bce and 0x60535ccc and stops at the driver send 0x6053fc5b in the replay. Setup 0x6053a083 allocates settings at 0xa32ee780 for 0x6053ea69 and 0x6053e5a7. Encoder size operands are at 0x6053e7bd and 0x6053e7c3. Static movie-sequence dispatcher 0x601c6309 uses table 0x602c9118. Kind 1 calls 0x601c64cf and copies configuration into the pointer at 0x62a4d708. [Receiver and configuration layouts](../2026-12-31-open-gate-video-mailbox-receiver.md).

E147 sensor profile selection (isolated emulator). EXP builders 0x6057ebbb and 0x6057eee1 produce the companion record. Sender 0x60182184 calls dispatcher 0x601c6309. Kind 1 handler 0x601c64cf posts through 0x6017e0dc and saves three copies at pointers 0x62a4d708, 0x62a4d70c and 0x62a4d710. Profile lookup 0x601ba26e uses 0x601b9fb2 with table 0x602c7cb4, or 0x601ba208 for the alternate rate path. Remap 0x601ad917 takes d0 profile and returns the index. Accessor 0x601addbb indexes 0x602c3228 and returns the timing row in a0. Timing use is at 0x601ab901. Static device builders 0x601b6edc and 0x601b6f2d read the profile. Mode-34 field clamp 0x601ba3af feeds 0x601ac0bb. [Request fields, profiles and call frames](../2026-12-31-trace-movie-sensor-mode-profiles.md).

E147 sensor device configurations (isolated emulator). Builders 0x601b6edc and 0x601b6f2d take a0 execution record and return low d0 status. They index 0x602c61b0 and 0x602c6384. Their copy stops are 0x601b6f06 and 0x601b6f57. Profile source pairs are 0x6028d618 and 0x602a23b8, 0x6028d690 and 0x602a2488, 0x6028d780 and 0x602a2628, 0x6028d870 and 0x602a27c8, 0x6028d9d8 and 0x602a2a38. Overlay helpers 0x601ac23e and 0x601ac093 also take a0 execution record and return low d0 status. The second uses indexed property read 0x60063380. EXP 0x6057f7bb takes a0 input, a1 context and d0 prepared-record destination. EXP 0x6057f85d takes a0 prepared record, a1 primary output and d0 auxiliary pointer. Both write memory. The flag helper 0x60581667 returns low d0 and calls the fallback 0x60181fff. The initial store is at 0x6057f8c9. Treat d0, d1, a0, a1, flags and MDR as volatile. Separate phase-1 copy 0x6057f987, EXP entry 0x6057b477, diagnostic 0x60565f65 and capture builder 0x6056e4a5 are static leads. The capture record at 0x62ab90d0 supplies the transfer from 0x605647ad to 0x605647cf. [Device templates and EXP inputs](../2026-12-31-dump-movie-sensor-device-configurations.md).

E147 sensor log trial (emulator). Sequence builder 0x6019c40b enters 0x601b7b61, which calls the stock profile lookup at 0x601b7bed. The probe hooks 0x601ba35d and uses the section-ready word 0xa32de58c before publishing. Entry 0x6031ef44, ring 0x60f59580 (alias 0xa0f59580), formatter 0x60f78d40, baseline CADLOG allocation operand 0x60f8906a and baseline writer call 0x60f891b9 belong to the local trial. The existing writer still calls stock fwrite 0x608d4da9 with a0 buffer, a1 file, d0 element size and d1 count. It returns d0 and treats d1, a0, a1, flags and MDR as volatile. [Stock bytes, frames and test coverage](../2026-12-31-package-sensor-profile-logging-probe.md).

E147 full-ring cleanup (isolated emulator). At 0x6046d12f the picker returns d0 address before the record write. The harness can take the error path at 0x6046d3cc with d3 status. The caller fragment starts at 0x604829be, status is visible at 0x604829ce, and 0x6047e519 takes a0 job and returns cleanup status. The ring release call is at 0x60482af6, and stop is 0x60482afd. 0x600213f3 takes a diagnostic byte in d0. [Guard, frames and clobbers](../2026-12-29-open-gate-full-ring-cleanup.md)

E147 processing pool sizing (isolated emulator). Count 0x60540fc0 and bytes 0x60540fdf feed 0x60543a54 at 0x60540fe8. 0x6046163c takes a0 handle output and d0 shifted pool ID, returns status. Its stock caller is 0x60460a34. 0x60458f3c takes d0 handle and returns d0 address. 0x6046cb9e takes a0 job, a1 auxiliary settings and d0 record, returns low d0 status. 0x6046cbfa supplies the debug range byte count. Treat d0/d1/a0/a1/MDR and flags as volatile. [Pool layouts, frames and allocation tests](../2026-12-29-open-gate-processing-pool-bounds.md)

E147 emulator selector 0x6046f94a takes a0 packet and returns low d0 status at 0x60489adc. Separate stop at 0x608be278 checks d0,d1,a0,a1. Assume all registers clobbered at early stop. [Movie selector replay](../2026-12-25-movie-selector-replay-after-packet-copy.md)

E147 emulator 0x60487516 takes a0 input and a1 output. Clock signature helper 0x60070b4c takes d0 42. Returns unused, assume volatile registers clobbered. Wrapper 0x6048981e returned low d0 zero with the observed header. [Movie header](../2026-12-25-movie-mode-and-codec-header.md)

E147 recorder 0x6047009f (a0 destination, a1 packet, d0 auxiliary), helper 0x6046fc06 (a0 packet, a1 scratch), returns unused. Setup 0x6046efba (a0 scratch, a1 packet) stopped at 0x6053c36d, lookup observed at 0x6053c378. Arithmetic 0x6053c1bd (a0 request) stopped at 0x6053c32d. Assume volatile registers clobbered and all at stops. [Recorder fields](../2026-12-25-movie-recorder-fields-and-rate-input.md)

E147 0x6053f05d serializes MOV parameters, a0 recorder block, a1 scratch, d0 zero. Stop at 0x6053f53e, pointer at sp+24, no return, assume all registers clobbered. [MOV tags](../2026-12-25-movie-recorder-fields-in-original-tags.md)

E147 movie range converter 0x6046ee51 takes d0 enable and d1 selection, returns header byte in d0. Assume volatile registers clobbered. [Grouped selection](../2026-12-25-movie-group-selection-and-look-names.md)

E147 Movie range table 0x605d2450 is six pairs of little-endian halfwords. At 0x605d2452 key 0 maps to 254 in the baseline. The [test package](../2026-12-29-movie-standard-test-package.md) changes the first output to 0. [Movie menu test](../2026-12-28-hevc-standard-via-movie-menu.md)
