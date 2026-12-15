/* ================================================================== our pages' text in the camera's font (#159)
 * Owner (2026-12-13): "lets fix the titles now but lets see if we can do it via issue #159"; camera-titles-1 ("the
 * titles work"), -2 ("update all the custom titles", the slider pages "screen edge to screen edge"), -3 (titles cut at
 * the top; the note "match camera theme"), -4 (owner's photos: our titles bolder and bigger than the camera's own
 * "Channel Swap"; the rows' text "doesnt seem to match the rest of the camera's theme"; the Channel Swap words; the
 * sliders as Contrast's; the rows even in the band).
 * The camera draws its own titles as text: its text object (0x610e1d3c..) sets the object's font (+128; 1 for the
 * slider titles) with GcSetFontById 0x610f459d (a0 gc, d0 id -> a0 the font before), then 0x610f4647 (a0 gc, d0 2),
 * DrawText 0x610e7818 (a0 gc, d0 a 24-byte style, d1 a UTF-16 string, a1 a box {x1, y1, x2, y2}; entered `call
 * ..,[d2,d3,a2,a3],16`), then 0x610f50d1 (a0 the font before) puts the font back. Style: colour 13, edge 7, centred.
 * camera-titles-1..3 drew without setting the font: om-emu's gc had font 1 already, the camera's another (bigger,
 * bolder), owner's photos. rt_text now does as the camera.
 * The screens our pictures are on have no text object of ours, so the text is drawn here: at the end of the camera's
 * picture-object draw (0x610dabe4, reached after every picture it draws; (28,sp) the gc, its origin the object's
 * corner negated (gc + 12), its clip the object's box on the screen (gc + 24: x1, y1, x2, y2); (64,sp), (66,sp) the
 * picture's corner in the object, (68,sp), (70,sp) the object's width and height less 1; (32,sp) / (20,sp) the
 * object's picture table and state: the picture id at (12, table + 16 state)).
 * The wheel screen's guide (HB_W x HB_PH at y 509: the band, GDESC holding our buffer hb_cur):
 *   - a row page (pg_key): its title (pg_tptr) centred on the screen's middle (rear 450 of 900, viewfinder 400 of 800,
 *     + pg_tdx) and its note right-aligned, both in the camera's title box (y 446..506) with the clip's top lifted;
 *     its text items (card/mkrowpage.py text_items: the bars' names, values (by pg_key), words, legend); then the
 *     band (card/mkrowpage.py GROUND) out to the screen's edges (the camera does not draw the wheel screen's frame
 *     there, owner's camera 2026-12-13): the tile rt_bandd drawn by the camera's picture draw 0x610eaf3d (a0 gc, d0 /
 *     d1 x / y in the object, a1 -> -> the picture's descriptor, (4,sp) / (8,sp) w / h, (12,sp) 0) with the clip set
 *     to each part in turn, then put back;
 *   - the H / S / L bar (hb_key) and the Split toning bar (st_key): the INFO hint's word ("H/S/L", "Split Tone"),
 *     right-aligned to the INFO key, and the key (rt_keyd), on the titles' line; then the camera's "Reset [OK Hold]"
 *     again (rt_reset).
 * The H&S screen's guide (object 180 x 120) on our curve pages (cv_on 1..3, the picture 16247 / 16248): "Curves" (Tone,
 * RGB) or "Color Mix" (Mix), where rgbpics.titled had it (its title rows left clear).
 * Every page redraw starts with a whole-screen clear (om-emu's draw log), so nothing drawn here outlives its page.
 * DrawText's iterator skip count is never set by DrawText itself (om-emu docs/om1-text-spec.md section 9, H-STACK):
 * the stack below is zeroed first, as om-emu's harness does. d2, d3, a2, a3 kept (static words: the GUI task only).
 * A `call f,[d2,d3,a2,a3],N` frame has N - 16 bytes free at (0,sp) (the registers above them).
 * Elsewhere (every other picture of every screen): a few compares and the stock instructions. */
/* RT_DT, RT_PD, RT_PE, RT_BACK, RT_FONT, RT_FMODE, RT_FREST: editor.ld */
.set RT_SCRH, 600                  /* the screen's height (rear and viewfinder) */
/* The camera's own pictures we draw (its picture table: the word at (RT_PICTAB) + 4 id -> the descriptor; read at run
 * time, never copied; docs/DESIGN.md B16), as on its slider pages (Contrast, om-emu draw log): */
.set RT_PICTAB, 0x60379740         /* the camera's picture table (pointer) */
.set RT_ID_DIAL, 10321             /* the rear dial's sign, 50 x 36 */
.set RT_ID_FDIAL, 10320            /* the front dial's */
.set RT_ID_D0, 12960               /* the value's digits 0..9, 22 x 38 */
.set RT_ID_PM, 12970               /* its signs: "±", "+", "−", 16 x 38 */
.set RT_ID_PLUS, 12971
.set RT_ID_MINUS, 12972
.set RT_ID_FRAME, 10172            /* the guides' frame, 180 x 50 ("Reset [OK Hold]"'s too) */
.set RT_RX_R, 604                  /* the wheel screen's Reset guide: its x on the rear screen, in the viewfinder, its y */
.set RT_RX_V, 524
.set RT_RY, 528
.set RT_REC, 4756                  /* the screen's wheel record: +9 the Reset guide's word is on, +10 its frame */
.set RT_LIFT, 72                   /* rows the clip's top is lifted for what is drawn over the object (titles at 446) */
.set RT_EVF_DX, 50                 /* the rear screen's object x less the viewfinder's (55 - 5, build.py) */
.set RT_XSPLIT, 30                 /* the page object's x: the viewfinder's 5 below this, the rear's 55 above (build.py) */
.set RT_FONTID, 1                  /* the camera's slider titles' font (their text object's +128) */

.section .hook_rt,"ax"
 jmp rt_draw                       /* stock 0x610dabe4: mov (36,sp),a0; mov a3,a1; call 0x610e59ef,[],4 */
 nop
 nop
 nop
 nop
 nop

.section .ext16,"ax"
 .balign 4
rt_sv:                            /* d2, d3, a2, a3 as they came */
 .long 0, 0, 0, 0
rt_clip:                          /* the gc's clip, while the band is drawn */
 .long 0, 0
rt_box:
 .short 0, 0, 0, 0
rt_ctop:                          /* the clip's top, while rt_text / rt_pic draw */
 .long 0
rt_font:                          /* the gc's font before rt_text's */
 .long 0
rt_cxy:                           /* the clip's x1, y1 (one word), while rt_text / rt_pic draw */
 .long 0
rt_cx2:                           /* the clip's x2, y2 (one word), while rt_pic draws with rt_edge */
 .long 0
rt_edge:                          /* rt_pic: 0, or the clip's x2 for its next draw (the screen's right edge) */
 .long 0
rt_v:                             /* rt_items: the value (-5..+5) while its pictures are drawn */
 .long 0
rt_mode:                          /* the gc's +52 (draw mode) before rt_text's 2 */
 .long 0
rt_page:                          /* the row page's pg_key, while its items are drawn */
 .long 0
rt_scr:                           /* the Picture Mode screen on the wheel's rows (splitrow.s sp_case1, sp_whl), or 0 */
 .long 0
rt_rid:                           /* the Reset guide's word as the camera drew it last: its picture's id (0 none), its x */
 .short 0, 0
rt_rg:                            /* the band's three parts: x1, y1, x2, y2 each */
 .short 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0
rt_sty:                           /* colour 13, 15, 15, align (left, centred, right) / centred, no margins, edge 7: the
                                   * slider titles' (24 B each) */
 .long 13, 15, 15
 .byte 0, 1
 .short 0, 0, 0, 0
 .byte 7, 0
rt_style:
 .long 13, 15, 15
 .byte 1, 1
 .short 0, 0, 0, 0
 .byte 7, 0
rt_styler:
 .long 13, 15, 15
 .byte 2, 1
 .short 0, 0, 0, 0
 .byte 7, 0
rt_cbox:                          /* the curve pages' title: the camera's title box (y 446) over the object (x 360 / 310, y 458);
                                   * camera-titles-5 (owner: "if it has something to the left (curves map, color circle,
                                   * etc.) the title should be ... An example would be H/S/L"; asked: "Like H/S/L: left
                                   * side"): left-aligned at screen x 163 (rear), where "H/S/L" starts */
 .short 33, -12, 367, 49          /* camera-titles-9 (owner on camera-titles-7 / -8, centred: the C "still gets cut off
                                   * slightly", 6 px further left or not): left-aligned again, as camera-titles-6 (box from
                                   * the object's x, nothing cut on the camera), from where the centred title began over
                                   * the key (x 163..343) in camera-titles-7: "Curves" (ink from x 198) 33 px in */
rt_cboxm:
 .short 7, -12, 393, 49           /* "Color Mix" (ink from x 172): 7 px in */
rt_s_curves:
 .short 'C', 'u', 'r', 'v', 'e', 's', 0
rt_s_mix:
 .short 'C', 'o', 'l', 'o', 'r', ' ', 'M', 'i', 'x', 0
rt_s_hsl:
 .short 'H', '/', 'S', '/', 'L', 0
rt_s_st:
 .short 'S', 'p', 'l', 'i', 't', ' ', 'T', 'o', 'n', 'e', 0
 .balign 2

rt_draw:
 mov d2,(rt_sv)
 mov d3,(rt_sv + 4)
 mov a2,(rt_sv + 8)
 mov a3,(rt_sv + 12)
 mov PG_CAMT,d0
 cmp 0,d0
 beq 99f
 mov (28,sp),a2                   /* the gc */
 movhu (68,sp),d0
 movhu (70,sp),d1
 cmp HB_W - 1,d0                  /* the wheel screen's guide */
 bne 50f
 cmp HB_PH - 1,d1
 bne 99f
 mov GDESC,a0
 mov (16,a0),d0
 mov (hb_cur),d1
 cmp d0,d1
 bne 99f
 movhu (12,a2),d2                 /* d2 = the object's x on the screen, d3 its y */
 exth d2
 not d2
 inc d2
 movhu (14,a2),d3
 exth d3
 not d3
 inc d3
 mov (pg_key),d0
 cmp -1,d0
 bne 10f
 mov (hb_key),d0
 cmp -1,d0
 bne 20f
 mov (st_key),d0
 cmp -1,d0
 bne 30f
 bra 99f
10:                               /* a row page: the band first (after a text draw the camera's picture draw left it
                                   * out, om-emu), then its title, note and text items */
 mov d0,(rt_page)
 call rt_band,[d2,d3,a2,a3],48
 movbu (pg_key + 1),d0
 cmp PG_NP,d0
 bcc 99f
 asl2 d0
 mov pg_tptr,a0
 add d0,a0
 mov (a0),a3
 mov 400,d0                       /* the screen's middle: the viewfinder's 800 or the rear's 900 */
 cmp RT_XSPLIT,d2
 blt 11f
 mov 450,d0
11:
 sub d2,d0
 movbu (pg_key + 1),d1            /* + the page's shift */
 add d1,d1
 mov pg_tdx,a0
 add d1,a0
 movhu (a0),d1
 exth d1
 add d1,d0
 add -205,d0
 movhu d0,(rt_box)
 add 409,d0
 movhu d0,(rt_box + 4)
 mov pg_tbox,a0                   /* its rows */
 movhu (2,a0),d0
 movhu d0,(rt_box + 2)
 movhu (6,a0),d0
 movhu d0,(rt_box + 6)
 mov rt_style,d0
 mov rt_box,d1
 call rt_text,[d2,d3,a2,a3],20
 movbu (pg_key + 1),d0            /* its note ("not shown live"): a small picture at the page's right edge over the
                                   * title line (camera-titles-5: the camera's font, its only one, was too big); d2 / d3
                                   * (the object's place) are not needed after it */
 mov 12,d1
 mul d1,d0
 mov pg_nq,a0
 add d0,a0
 mov (a0),a1
 cmp 0,a1
 beq 13f
 movhu (4,a0),d0                  /* its x; below 0: from the screen's right edge (a one-slider page's dial sign, at
                                   * the camera's place: rear x 840, 59 from the edge; the viewfinder 740; camera-tested),
                                   * the clip's right then out to that edge as rt_band's */
 exth d0
 cmp 0,d0
 bge 12f
 mov 799,d1
 cmp RT_XSPLIT,d2
 blt 11f
 mov 899,d1
11:
 mov d1,(rt_edge)
 add d1,d0
 sub d2,d0
12:
 movhu (6,a0),d1
 exth d1
 mov a1,d2                        /* below 0x10000: a camera picture's id (the dial sign) */
 cmp 0x10000,d2
 bcc 14f
 call rt_cpic,[d2,d3,a2,a3],32
 bra 13f
14:
 movhu (8,a0),d2
 movhu (10,a0),d3
 call rt_pic,[d2,d3,a2,a3],32
13:
 call rt_items,[d2,d3,a2,a3],32
 bra 99f
20:                               /* the H / S / L bar's hint */
 mov rt_s_hsl,a3
 mov RT_HSL_R,d0
 mov RT_HSL_K,d1
 bra 31f
30:                               /* the Split toning bar's hint */
 mov rt_s_st,a3
 mov RT_ST_R,d0
 mov RT_ST_K,d1
31:
 cmp RT_XSPLIT,d2                 /* the viewfinder: its object is 50 px further left, where "Split Tone" reaches the */
 bge 32f                          /* menu; the hint keeps the rear screen's place */
 add RT_EVF_DX,d0
 add RT_EVF_DX,d1
32:
 mov d1,d2                        /* the key's x (d2 / d3 free here) */
 movhu d0,(rt_box + 4)
 add -400,d0
 movhu d0,(rt_box)
 mov RT_HY1,d0                    /* the titles' rows (card/mkrowpage.py HINT_ROWS) */
 movhu d0,(rt_box + 2)
 mov RT_HY2,d0
 movhu d0,(rt_box + 6)
 mov rt_styler,d0
 mov rt_box,d1
 call rt_text,[d2,d3,a2,a3],20
 mov d2,d0                        /* the key's top rows, over the picture */
 mov RT_KY,d1                     /* its top row (card/mkrowpage.py KEY_DY) */
 mov rt_keyp,a1
 mov RT_KW,d2
 mov RT_KH,d3
 call rt_pic,[d2,d3,a2,a3],32
 call rt_reset,[d2,d3,a2,a3],32
 bra 99f
50:                               /* the H&S screen's guide on our curve pages */
 cmp 179,d0
 bne 99f
 cmp 49,d1
 beq 60f
 cmp 119,d1
 bne 99f
 mov (cv_on),d2
 cmp 0,d2
 beq 99f
 mov (32,sp),a0                   /* the picture: 16247 / 16248 (our titled guides, cv_ic) */
 mov (a0),a0
 mov (20,sp),a1
 movbu (a1),d1
 asl 4,d1
 add d1,a0
 movhu (12,a0),d1
 cmp 16247,d1
 beq 51f
 cmp 16248,d1
 bne 99f
51:
 mov rt_s_curves,a3
 cmp 2,d2
 bne 52f
 mov rt_s_mix,a3
52:
 mov rt_sty,d0                    /* left-aligned (camera-titles-9) */
 mov rt_cbox,d1
 cmp 2,d2
 bne 53f
 mov rt_cboxm,d1
53:
 call rt_text,[d2,d3,a2,a3],20
 bra 99f
60:                               /* a guide, 180 x 50: the wheel screen's Reset word is noted for rt_reset */
 movhu (14,a2),d0
 exth d0
 cmp -RT_RY,d0
 bne 99f
 movhu (12,a2),d0
 exth d0
 not d0
 inc d0
 cmp RT_RX_R,d0
 beq 61f
 cmp RT_RX_V,d0
 bne 99f
61:
 mov (32,sp),a0                   /* the picture, as above */
 mov (a0),a0
 mov (20,sp),a1
 movbu (a1),d1
 asl 4,d1
 add d1,a0
 movhu (12,a0),d1
 cmp RT_ID_FRAME,d1
 beq 99f
 movhu d1,(rt_rid)
 movhu d0,(rt_rid + 2)
99:
 mov (rt_sv),d2
 mov (rt_sv + 4),d3
 mov (rt_sv + 8),a2
 mov (rt_sv + 12),a3
 mov (36,sp),a0                   /* the stock instructions */
 mov a3,a1
 call RT_PE,[],4
 jmp RT_BACK

/* rt_text: `call rt_text,[d2,d3,a2,a3],20`: a2 the gc, a3 the string, d0 the style, d1 the box: as the camera's text
 * object, the font RT_FONTID set (and draw mode 2), DrawText, the font put back; the stack below zeroed first
 * (H-STACK); the clip's top lifted RT_LIFT rows for it (the camera's title box is over our objects), then put back.
 * What is drawn over the object is drawn again the same at its next draw, and a page change clears the whole screen. */
rt_text:
 mov d0,d2
 mov d1,d3
 call rt_lift,[],0
 movhu (52,a2),d0                 /* the draw mode, put back after (camera-titles-5: left at 2, om-emu drew no picture
                                   * after it on that gc) */
 mov d0,(rt_mode)
 mov a2,a0
 mov RT_FONTID,d0
 call RT_FONT,[a2],8              /* -> a0 the font before */
 mov a0,(rt_font)
 mov a2,a0
 mov 2,d0
 call RT_FMODE,[],0
 mov sp,a1
 mov a1,a0
 add -1024,a0
 clr d1
1:
 mov d1,(a0)
 add 4,a0
 cmp a1,a0
 bcs 1b
 mov d2,d0
 mov d3,a1
 mov a3,d1
 mov a2,a0
 call RT_DT,[d2,d3,a2,a3],16
 mov (rt_font),a0
 call RT_FREST,[],4
 mov (rt_mode),d0
 movhu d0,(52,a2)
 mov (rt_cxy),d0
 mov d0,(24,a2)
 ret [d2,d3,a2,a3],20

/* rt_reset: `call rt_reset,[d2,d3,a2,a3],32`, a2 the gc: "Reset [OK Hold]" again, over the bars' picture. The camera draws
 * it before the wheel screen's frame, which is the band (build.py, 0x61451e40), so the band hid it (camera, 2026-12-15).
 * Shown as the camera's wheel record says (rt_scr + RT_REC); the frame, then the word, at the camera's own place. */
rt_reset:
 mov (rt_scr),a3
 cmp 0,a3
 beq 9f
 add RT_REC,a3
 movbu (9,a3),d0
 cmp 0,d0
 beq 9f
 movhu (rt_rid),d0
 cmp 0,d0
 beq 9f
 movbu (10,a3),d0
 cmp 0,d0
 beq 1f
 mov RT_ID_FRAME,d2
 call rt_rpic,[d2,d3,a2,a3],32
1:
 movhu (rt_rid),d2
 call rt_rpic,[d2,d3,a2,a3],32
9:
 ret [d2,d3,a2,a3],32

/* rt_rpic: `call rt_rpic,[d2,d3,a2,a3],32`: a2 the gc, d2 a camera picture's id: it at the Reset guide's place */
rt_rpic:
 movhu (rt_rid + 2),d0            /* the place in the object: the screen's + the gc's origin */
 movhu (12,a2),d1
 exth d1
 add d1,d0
 movhu (14,a2),d1
 exth d1
 add RT_RY,d1
 call rt_cpic,[d2,d3,a2,a3],32
 ret [d2,d3,a2,a3],32

/* rt_lift: `call rt_lift,[],0`, a2 the gc: its clip's x1 to 0 and its y1 RT_LIFT rows up (what is drawn over and left of
 * the object: the titles at y 446, the curve pages' title from x 163), the old x1, y1 kept in rt_cxy; d0 changed. */
rt_lift:
 mov (24,a2),d0
 mov d0,(rt_cxy)
 movhu (26,a2),d0
 add -RT_LIFT,d0
 movhu d0,(26,a2)
 clr d0
 movhu d0,(24,a2)
 retf [],0

/* rt_pic: `call rt_pic,[d2,d3,a2,a3],32`: a2 the gc, a1 -> -> a picture's descriptor, d0 / d1 its corner in the object,
 * d2 / d3 its width / height: the camera's picture draw, the clip's top lifted RT_LIFT rows for it (and its right to
 * rt_edge when set; rt_edge cleared after), then put back. */
rt_pic:
 mov d0,(rt_box)                  /* the corner, while the clip is lifted */
 mov d1,(rt_box + 4)
 call rt_lift,[],0
 mov (rt_edge),d0                 /* rt_edge: the clip's right out to it, for this draw only */
 cmp 0,d0
 beq 1f
 mov (28,a2),d1
 mov d1,(rt_cx2)
 movhu d0,(28,a2)
1:
 mov (rt_box),d0
 mov (rt_box + 4),d1
 mov d2,(4,sp)
 mov d3,(8,sp)
 clr d2
 mov d2,(12,sp)
 mov a2,a0
 call RT_PD,[d2,d3,a2,a3],40
 mov (rt_cxy),d0
 mov d0,(24,a2)
 mov (rt_edge),d0
 cmp 0,d0
 beq 2f
 mov (rt_cx2),d0
 mov d0,(28,a2)
 clr d0
 mov d0,(rt_edge)
2:
 ret [d2,d3,a2,a3],32

/* rt_cpic: `call rt_cpic,[d2,d3,a2,a3],32`: a2 the gc, d0 / d1 the corner in the object, d2 a camera picture's id:
 * rt_pic with the camera's own descriptor (its width and height from it). A missing table or entry: nothing drawn
 * (rt_edge cleared as rt_pic would). */
rt_cpic:
 mov (RT_PICTAB),a1
 cmp 0,a1
 beq 9f
 asl2 d2
 add d2,a1
 mov (a1),a0
 cmp 0,a0
 beq 9f
 movhu (2,a0),d2
 movhu (4,a0),d3
 call rt_pic,[d2,d3,a2,a3],32
 ret [d2,d3,a2,a3],32
9:
 clr d0
 mov d0,(rt_edge)
 ret [d2,d3,a2,a3],32

/* rt_items: `call rt_items,[d2,d3,a2,a3],32`: a2 the gc; (rt_page) the row page's pg_key: its text items (mkrowpage.py
 * text_items): each string (or the bar's value, DIGITS[dg + its step]) in its box, its alignment. Frame: (16) the
 * item, (20) items left. */
rt_items:
 movbu (rt_page + 1),d0
 mov pg_txn,a0
 add d0,a0
 movbu (a0),d1
 mov d1,(20,sp)
 asl2 d0
 mov pg_txp,a0
 add d0,a0
 mov (a0),a0
 mov a0,(16,sp)
1:
 mov (20,sp),d0
 cmp 0,d0
 beq 9f
 mov (16,sp),a1
 mov (a1),a3                      /* the string, or 0: the value */
 cmp 0,a3
 bne 6f
 mov (rt_page),d0                 /* the value: its dial's step (pg_key: rear << 4 | front), at most steps - 1 */
 movbu (13,a1),d1
 cmp 0,d1
 bne 2f
 lsr 4,d0
2:
 and 15,d0
 movbu (15,a1),d1
 cmp d1,d0
 bcs 21f
 mov d1,d0
 add -1,d0
21:
 movbu (14,a1),d1
 add d1,d0
 mov d0,d1                        /* -5..+5: the camera's own value pictures, as its slider pages (its font */
 add 5 - PG_DZ,d1                 /* has no "±"; text would not line up with them) */
 cmp 11,d1
 bcs 5f
 asl2 d0
 mov pg_dgs,a0
 add d0,a0
 mov (a0),a3
3:
 mov (4,a1),d0                    /* the box */
 mov d0,(rt_box)
 mov (8,a1),d0
 mov d0,(rt_box + 4)
 movbu (12,a1),d0                 /* its alignment's style */
 mov 24,d1
 mul d1,d0
 add rt_sty,d0
 mov rt_box,d1
 call rt_text,[d2,d3,a2,a3],20
4:
 mov (16,sp),d0
 add 16,d0
 mov d0,(16,sp)
 mov (20,sp),d0
 add -1,d0
 mov d0,(20,sp)
 bra 1b
5:                                /* the value v = d0 - PG_DZ: its sign's picture, then its digit's, at the camera's */
 add -PG_DZ,d0                    /* places (mkrowpage CAM_VAL_X) */
 mov d0,(rt_v)
 mov RT_ID_PM,d2
 cmp 0,d0
 beq 51f
 mov RT_ID_PLUS,d2
 cmp 0,d0
 bgt 51f
 mov RT_ID_MINUS,d2
51:
 mov PG_SX,d0
 mov PG_VY,d1
 call rt_cpic,[d2,d3,a2,a3],32
 mov (rt_v),d0
 cmp 0,d0
 bge 52f
 not d0
 inc d0
52:
 mov RT_ID_D0,d2
 add d0,d2
 mov PG_DX,d0
 mov PG_VY,d1
 call rt_cpic,[d2,d3,a2,a3],32
 bra 4b
6:                                /* a string, or below 0x10000 a camera picture's id (a row's dial sign) */
 mov a3,d2
 cmp 0x10000,d2
 bcc 3b
 movhu (4,a1),d0
 movhu (6,a1),d1
 call rt_cpic,[d2,d3,a2,a3],32
 bra 4b
9:
 ret [d2,d3,a2,a3],32

/* rt_band: `call rt_band,[d2,d3,a2,a3],48`: a2 the gc, d2 / d3 the page object's x / y on the screen. The band (from
 * the page's row RT_BTOP to the screen's bottom) left of the page, right of it to the screen's edge, and under it:
 * each part as the clip, the tile drawn over it in rows and columns (in object coordinates), then the clip put back.
 * Frame: (4..12) the draw's arguments, (16) x, (20) y, (28) the part. */
rt_band:
 mov (24,a2),d0
 mov d0,(rt_clip)
 mov (28,a2),d0
 mov d0,(rt_clip + 4)
 mov rt_rg,a3
 mov d3,d1                        /* the band's top */
 add RT_BTOP,d1
 clr d0                           /* left: 0 .. x - 1 */
 movhu d0,(a3)
 movhu d1,(2,a3)
 mov d2,d0
 add -1,d0
 movhu d0,(4,a3)
 mov RT_SCRH - 1,d0
 movhu d0,(6,a3)
 mov d2,d0                        /* right: x + HB_W .. the screen's edge */
 add HB_W,d0
 movhu d0,(8,a3)
 movhu d1,(10,a3)
 mov 799,d0
 cmp RT_XSPLIT,d2
 blt 1f
 mov 899,d0
1:
 movhu d0,(12,a3)
 mov RT_SCRH - 1,d0
 movhu d0,(14,a3)
 movhu d2,(16,a3)                 /* under: x .. x + HB_W - 1, from the page's bottom */
 mov d3,d0
 add HB_PH,d0
 movhu d0,(18,a3)
 mov d2,d0
 add HB_W - 1,d0
 movhu d0,(20,a3)
 mov RT_SCRH - 1,d0
 movhu d0,(22,a3)
 clr d0
 mov d0,(28,sp)                   /* the part */
2:
 mov (28,sp),d0
 asl 3,d0
 mov rt_rg,a3
 add d0,a3
 movhu (a3),d0                    /* x1 > x2 or y1 > y2: nothing */
 movhu (4,a3),d1
 exth d0
 exth d1
 cmp d0,d1
 blt 7f
 movhu (2,a3),d0
 movhu (6,a3),d1
 exth d0
 exth d1
 cmp d0,d1
 blt 7f
 mov (a3),d0                      /* the clip */
 mov d0,(24,a2)
 mov (4,a3),d0
 mov d0,(28,a2)
 movhu (2,a3),d0
 exth d0
 mov d0,(20,sp)                   /* y */
3:
 movhu (a3),d0
 exth d0
 mov d0,(16,sp)                   /* x */
4:
 mov RT_TW,d0
 mov d0,(4,sp)
 mov RT_TH,d0
 mov d0,(8,sp)
 clr d0
 mov d0,(12,sp)
 mov (20,sp),d1
 sub d3,d1
 mov (16,sp),d0
 sub d2,d0
 mov rt_bandp,a1
 mov a2,a0
 call RT_PD,[d2,d3,a2,a3],40      /* a3 (the part) kept */
 mov (16,sp),d0
 add RT_TW,d0
 mov d0,(16,sp)
 movhu (4,a3),d1
 exth d1
 cmp d1,d0
 ble 4b
 mov (20,sp),d0
 add RT_TH,d0
 mov d0,(20,sp)
 movhu (6,a3),d1
 exth d1
 cmp d1,d0
 ble 3b
7:
 mov (28,sp),d0
 inc d0
 mov d0,(28,sp)
 cmp 3,d0
 bne 2b
 mov (rt_clip),d0
 mov d0,(24,a2)
 mov (rt_clip + 4),d0
 mov d0,(28,a2)
 ret [d2,d3,a2,a3],48
