/* Level line colours (#167 lv9; owner, 2026-12-14, after lv8: "could we be able to adjust the colors? ... like how
 * the gridline colors are set in the menu", then "Two menu rows"): two rows added to the camera's own Grid Settings page
 * (Custom menu > 5. Grid/Other Displays > Grid Settings), after Display Color, Displayed Grid, Color of Preset 1 / 2:
 *   "Level Color (Tilted)"  the line's colour while not level (default White, the colour of lv1..lv8)
 *   "Level Color (Level)"   its colour within 0.2 degree of level (default Green)
 * Each offers the same eight: White, Red, Yellow, Orange, Green, Light Blue, Blue, Magenta (hzc_pal: the shooting
 * screen palette's entries, om-emu probe 2026-12-14: 10 white, 122 red, 123 yellow, 16 orange, 22 green, 107 light
 * blue (63,173,252), 87 blue (49,52,253), 89 magenta). The end marks follow the line (lv8).
 *
 * The rows: build.py level_menu_rows copies the page's item list (36 B records, as the Displayed Grid row's) and row
 * list into hzc_items / hzc_ord with ours added, and the page's pop-up list (the rows whose OK opens the camera's own
 * list of choices, as Displayed Grid's does) into hzc_pop. Their values: our setting ids LVB, LVB + 1, answered here for the camera's
 * settings facade (lv_w*: build.py WORDS, in front of peakmenu.s's pk_w*), kept in the unused tail of the camera's
 * settings store M at + 0x3FF20 (16 B 'OMLV', after peaking's 'OMPM' at + 0x3FF00): +0 magic, +4 u16 1, +6 u16 16,
 * +8 CRC-32 of +12..+15, +12 tilted, +13 level, +14 0, +15 0. No record or a bad one: the defaults. A change writes the
 * record into M (both views, under LOCK, only while the camera is not saving M; else hzc_pend and again at the next
 * change) and sets M's changed byte: the camera saves M itself at the return to shooting and at power-off. We never
 * write flash. Nothing here runs at start-up: hzc_ld is called from the menu answers and from hz_upd when it draws. */
 .set LVB, 0x7d90                 /* our setting ids (clear of screen info's 0x7d00..0x7d5f and peaking's 0x7d80..) */
 .set LV_NROW, 4                  /* lv11: + Level Line Shows (Both / Horizontal / Vertical); lv14: + Level Gauge */
 .set LV_NC, 8                    /* colours per row */
 .set LV_NG, 2                    /* lv14: Level Gauge; lv17: 0 Standard (the camera's own gauges, the default; lv18 name), 1 Caduceus (the line) */
 .set LV_NS, 3                    /* lv11: Level Line Shows: 0 Both, 1 Horizontal (the line turns, stays in the middle),
                                   * 2 Vertical (the line stays flat, moves up / down); lv12 names */
 .set LV_ST0, 0x7d10              /* our strings (st_get): the two row names, then the eight colours (after Dial Swap /
                                   * Lowest S/S / Picture Mode's 0x7d00..0x7d04); lv11: then Level Line Shows and its
                                   * three choices */
 .set LV_NST, 2 + LV_NC + 1 + LV_NS + 1 + LV_NG   /* lv14: then Level Gauge and its two */
 .set LV_C, 0x62960620            /* M image 0x62920700 + 0x3FF20 */
 .set LV_U, 0xa2960620
 .set LV_MGC, 0x564c4d4f          /* "OMLV" */
 .set LV_RLEN, 16
 .set LV_DT, 0                    /* defaults: White */
 .set LV_DL, 4                    /*           Green */

 .macro LVCHK to                  /* d0 one of our ids -> jmp \to (uses the flags only) */
 cmp LVB,d0
 bcs 79f
 cmp LVB + LV_NROW,d0
 bcc 79f
 jmp \to
79:
 .endm

.section .ext15,"ax"               /* lv11: .ext11 is full (the line's 28 KB buffer) */
 .balign 4
hzc_rec:                          /* the record (hzc_ld / hzc_wr); +12 tilted, +13 level, +14 shows (lv11; 0 in older
                                   * records = Both), +15 the gauge (lv14; lv17: 0 Standard, also in older records, 1 Caduceus) */
 .long 0, 0, 0
 .byte LV_DT, LV_DL, 0, 0
hzc_ok:                           /* 1 once the record was read this power-on */
 .byte 0
hzc_pend:                         /* 1: a write waits (the camera was saving M) */
 .byte 0
hzc_pal:                          /* choice -> palette index */
 .byte 10, 122, 123, 16, 22, 107, 87, 89
 .balign 4

/* hzc_ld: `call hzc_ld,[d2,d3,a2,a3],20`: the record from M into hzc_rec, once a power-on (no record or a bad one: the
 * defaults). Reads only. */
hzc_ld:
 movbu (hzc_ok),d0
 cmp 0,d0
 bne 9f
 mov 1,d0
 movbu d0,(hzc_ok)
 mov LV_C,a3
 mov (a3),d0
 cmp LV_MGC,d0
 bne 9f
 mov (4,a3),d0
 cmp 0x00100001,d0                /* u16 1 | u16 16 */
 bne 9f
 mov -1,d0
 mov a3,a0
 add 12,a0
 mov 4,d1
 call sd_crc,[d2,d3],12
 not d0
 mov (8,a3),d1
 cmp d1,d0
 bne 9f
 movbu (12,a3),d0
 cmp LV_NC,d0
 bcc 9f
 movbu (13,a3),d1
 cmp LV_NC,d1
 bcc 9f
 movbu (14,a3),d2
 cmp LV_NS,d2
 bcc 9f
 movbu (15,a3),d3
 cmp LV_NG,d3
 bcc 9f
 movbu d0,(hzc_rec + 12)
 movbu d1,(hzc_rec + 13)
 movbu d2,(hzc_rec + 14)
 movbu d3,(hzc_rec + 15)
9:
 ret [d2,d3,a2,a3],20

/* hzc_wr: `call hzc_wr,[d2,d3,a2,a3],20`: hzc_rec sealed and into M (both views) when the camera is not saving M;
 * else hzc_pend. */
hzc_wr:
 mov LV_MGC,d0
 mov d0,(hzc_rec)
 mov 0x00100001,d0
 mov d0,(hzc_rec + 4)
 mov -1,d0
 mov hzc_rec + 12,a0
 mov 4,d1
 call sd_crc,[d2,d3],12
 not d0
 mov d0,(hzc_rec + 8)
 clr d0
 call LOCK,[d2],8
 mov d0,(4,sp)
 mov 1,d0
 movbu (UB_BUSY),d1
 cmp 0,d1
 bne 8f                           /* the camera is saving M: again at the next change */
 mov LV_C,a0
 mov hzc_rec,a1
 mov LV_RLEN,d1
 call ub_cpy,[],0
 mov LV_U,a0
 mov hzc_rec,a1
 mov LV_RLEN,d1
 call ub_cpy,[],0
 mov 1,d0
 movbu d0,(UB_DIRTY)              /* M changed: the camera saves it at the next return to shooting or power-off */
 clr d0
8:
 movbu d0,(hzc_pend)
 mov (4,sp),d0
 call UNLOCK,[d2],8
 ret [d2,d3,a2,a3],20

/* hzc_put: `call hzc_put,[d2,d3,a2,a3],20`: d0 one of our ids, d1 its value (-1: the next one): into hzc_rec, then the
 * record into M when it changed; the line is drawn again at the next update (hz_q: none yet). */
hzc_put:
 mov d1,d3
 mov d0,d2
 call hzc_ld,[d2,d3,a2,a3],20
 mov d2,d0
 add -LVB,d0
 mov hzc_rec + 12,a2
 add d0,a2
 mov LV_NC,a3                     /* the row's number of values (lv11) */
 cmp LVB + 2,d2
 bne 2f
 mov LV_NS,a3
2:
 cmp LVB + 3,d2                   /* lv14 */
 bne 3f
 mov LV_NG,a3
3:
 movbu (a2),d0                    /* the value now */
 cmp -1,d3
 bne 1f
 mov d0,d3                        /* step: the next, after the last the first */
 inc d3
 cmp a3,d3
 bcs 1f
 clr d3
1:
 cmp a3,d3
 bcc 9f                           /* not one of the row's values: nothing */
 cmp d3,d0
 beq 8f
 movbu d3,(a2)
 mov 0x10000,d0
 mov d0,(hz_q)                    /* the line again, in the new colour / what it shows */
 call hzc_bxs,[d2,d3,a2,a3],20    /* lv14: the gauge's boxes for the new choice (the camera reads them leaving the menu) */
 call hzc_wr,[d2,d3,a2,a3],20
 bra 9f
8:
 movbu (hzc_pend),d0               /* unchanged, but a write may still wait */
 cmp 0,d0
 beq 9f
 call hzc_wr,[d2,d3,a2,a3],20
9:
 ret [d2,d3,a2,a3],20

/* hzc_get <- hzc_wget (CALLS: d0 one of our ids, a0 facade, a1 out != 0, MDR the return) -> (a1) the row's value, d0 0 */
hzc_get:
 add -16,sp                       /* (0) call slot, (4) a1, (8) MDR, (12) d0 */
 mov a1,(4,sp)
 mov d0,(12,sp)
 mov mdr,d0
 mov d0,(8,sp)
 call hzc_ld,[d2,d3,a2,a3],20
 mov (12,sp),d0
 add -LVB,d0
 mov hzc_rec + 12,a0
 add d0,a0
 movbu (a0),d0
 mov (4,sp),a1
 mov d0,(a1)
 mov (8,sp),d0
 mov d0,mdr
 add 16,sp
 clr d0
 rets

/* hzc_sv <- hzc_wsv (the facade's SetValue, CALLS: d0 one of our ids, d1 mode, a1 the value, a0 the facade) -> d0 0.
 * Mode 0 sets a1 (the pop-up's choice), other modes step. */
hzc_sv:
 add -16,sp                       /* (0) call slot, (4) MDR, (8) d0 */
 mov d0,(8,sp)
 mov mdr,d0
 mov d0,(4,sp)
 mov a1,d0
 cmp 0,d1
 beq 1f
 mov -1,d0                        /* step */
1:
 mov d0,d1
 mov (8,sp),d0
 call hzc_put,[d2,d3,a2,a3],20
 mov (4,sp),d0
 mov d0,mdr
 add 16,sp
 clr d0
 rets

/* hzc_cnt (d0 id -> d0 the number of values), hzc_vbi (d1 index, a1 out or 0 -> d0 the value or -1), hzc_sel (d1 value ->
 * d0 1 when one of ours), hzc_def (a1 out -> (a1) the row's default, d0 0): CALLS, as pk_cnt .. pk_def. */
 .macro LVNV                      /* d0 one of our ids -> d0 its number of values (lv11, lv14) */
 cmp LVB + 2,d0
 beq 71f
 cmp LVB + 3,d0
 beq 73f
 mov LV_NC,d0
 bra 72f
73:
 mov LV_NG,d0
 bra 72f
71:
 mov LV_NS,d0
72:
 .endm
hzc_cnt:
 LVNV
 rets
hzc_vbi:
 LVNV
 cmp d0,d1
 bcs 3f
 mov -1,d1                        /* not one of the row's: -1 */
3:
 mov d1,d0
1:
 cmp 0,a1
 beq 2f
 mov d0,(a1)
2:
 rets
hzc_sel:
 LVNV
 cmp d0,d1
 bcc 1f
 mov 1,d0
 rets
1:
 clr d0
 rets
hzc_def:
 cmp 0,a1
 beq 1f
 mov LV_DL,d1                     /* d1 is free here (the value's index is not asked) */
 cmp LVB + 1,d0
 beq 2f
 mov LV_DT,d1                     /* tilted White; lv11: shows Both (0 too) */
2:
 mov d1,(a1)
 clr d0
 rets
1:
 mov -268435434,d0                /* as the stock GetValue answers without an out pointer */
 rets

/* The camera's settings facade words (build.py WORDS) point here; ours are answered, the rest go on to peakmenu.s's
 * wrappers as before. */
hzc_wget:
 cmp 0,a1
 beq 1f                           /* no out pointer: as before */
 LVCHK hzc_get
1:
 jmp pk_wget
hzc_wsv:
 LVCHK hzc_sv
 jmp pk_wsv
hzc_wcnt:
 LVCHK hzc_cnt
 jmp pk_wcnt
hzc_wvbi:
 LVCHK hzc_vbi
 jmp pk_wvbi
hzc_wsel:
 LVCHK hzc_sel
 jmp pk_wsel
hzc_wdfl:
 LVCHK hzc_def
 jmp pk_wdfl

/* hzc_str <- st_stk's jmp (editor.s: the string getter's chain, its frame, ret [d2],8; d0 the id): our ten strings,
 * else on to minss.s ls_str as before */
/* hzc_bxs: `call hzc_bxs,[d2,d3,a2,a3],20` (lv14): the four level widgets' layout records (12105, 12095, 12096,
 * 12097; build.py LV_BOXES) for the gauge chosen: the line's boxes (Caduceus) or the camera's own (Standard; the build
 * leaves them stock, lv17), when they are
 * not so already. The camera reads them each time it makes the shooting screen's panel: after power-on (once the
 * shooting-screen updater has run, hz_upd's first call), leaving the menu or playback, the eye sensor's switch
 * (om-emu, a read watch on 0x614329ae). A write after that changes nothing until the next one. */
hzc_bxs:
 movbu (hzc_rec + 15),d0
 movbu (hzc_bap),d1
 cmp d0,d1
 beq 9f
 movbu d0,(hzc_bap)
 mov hzc_box,a0                   /* Caduceus (1): hzc_box; Standard (0): hzc_box + 64 */
 cmp 0,d0
 bne 1f
 add 64,a0
1:
 mov hzc_bat,a2                   /* the four records' addresses */
 mov 4,d3
2:
 mov (a2),a1
 mov 4,d2
3:
 mov (a0),d0                      /* 16 B a record, word by word (the records are 2-aligned: halfwords) */
 movhu d0,(a1)
 lsr 16,d0
 movhu d0,(2,a1)
 add 4,a0
 add 4,a1
 add -1,d2
 bne 3b
 add 4,a2
 add -1,d3
 bne 2b
9:
 ret [d2,d3,a2,a3],20

hzc_str:
 cmp LV_ST0,d0
 bcs 1f
 cmp LV_ST0 + LV_NST,d0
 bcc 1f
 add -LV_ST0,d0
 asl2 d0
 mov hzc_strs,a0
 add d0,a0
 mov (a0),a0
 ret [d2],8
1:
 jmp ls_str

 .balign 4
hzc_strs:
 .long hzc_sr0, hzc_sr1, hzc_sc0, hzc_sc1, hzc_sc2, hzc_sc3, hzc_sc4, hzc_sc5, hzc_sc6, hzc_sc7
 .long hzc_sr2, hzc_ss0, hzc_ss1, hzc_ss2
 .long hzc_sr3, hzc_sg0, hzc_sg1
 .balign 2
hzc_sr2:                          /* lv11: "Level Line Shows", "Both", lv12: "Horizontal", "Vertical" (owner) */
 .short 76, 101, 118, 101, 108, 32, 76, 105, 110, 101, 32, 83, 104, 111, 119, 115, 0
hzc_ss0:
 .short 66, 111, 116, 104, 0
hzc_ss1:
 .short 72, 111, 114, 105, 122, 111, 110, 116, 97, 108, 0
hzc_ss2:
 .short 86, 101, 114, 116, 105, 99, 97, 108, 0
hzc_sr3:                          /* lv14 (owner: "allow me to choose default level gauges or cadiceus level gauges"):
                                   * "Level Gauge", lv17 (owner: "I want the default to still be the om one, users
                                   * can opt into ours"): the camera's own first (0, the default), then "Caduceus"; lv18 (owner): named
                                   * "Standard" (lv14..lv17 "Camera") */
 .short 76, 101, 118, 101, 108, 32, 71, 97, 117, 103, 101, 0
hzc_sg0:
 .short 83, 116, 97, 110, 100, 97, 114, 100, 0
hzc_sg1:
 .short 67, 97, 100, 117, 99, 101, 117, 115, 0
hzc_sr0:                          /* "Level Color (Tilted)" */
 .short 76, 101, 118, 101, 108, 32, 67, 111, 108, 111, 114, 32, 40, 84, 105, 108, 116, 101, 100, 41, 0
hzc_sr1:                          /* "Level Color (Level)" */
 .short 76, 101, 118, 101, 108, 32, 67, 111, 108, 111, 114, 32, 40, 76, 101, 118, 101, 108, 41, 0
hzc_sc0:                          /* "White" */
 .short 87, 104, 105, 116, 101, 0
hzc_sc1:                          /* "Red" */
 .short 82, 101, 100, 0
hzc_sc2:                          /* "Yellow" */
 .short 89, 101, 108, 108, 111, 119, 0
hzc_sc3:                          /* "Orange" */
 .short 79, 114, 97, 110, 103, 101, 0
hzc_sc4:                          /* "Green" */
 .short 71, 114, 101, 101, 110, 0
hzc_sc5:                          /* "Light Blue" */
 .short 76, 105, 103, 104, 116, 32, 66, 108, 117, 101, 0
hzc_sc6:                          /* "Blue" */
 .short 66, 108, 117, 101, 0
hzc_sc7:                          /* "Magenta" */
 .short 77, 97, 103, 101, 110, 116, 97, 0
 .balign 4
hzc_bap:                          /* lv14: the gauge whose boxes are in the records (0xff: none set yet) */
 .byte 0xff
 .balign 4
hzc_bat:                          /* lv14: the records hzc_bxs writes */
 .long 0x614329a6, 0x614329c6, 0x614329d6, 0x614329e6
hzc_box:                          /* lv14: build.py: the line's four records, then the camera's own (16 B each:
                                   * {x, y, w, h} viewfinder, then rear) */
 .space 128
hzc_items:                        /* build.py: Grid Settings' item records (36 B: the stock four, then ours) */
 .space 36 * (4 + LV_NROW)
hzc_ch:                           /* build.py: the colour choices (12 B {u32 value, u16 4, u16 string, u32 cond}) */
 .space 12 * LV_NC
hzc_ch2:                          /* build.py: lv11 Level Line Shows' three */
 .space 12 * LV_NS
hzc_ch3:                          /* build.py: lv14 Level Gauge's two */
 .space 12 * LV_NG
hzc_ord:                          /* build.py: the page's row list (u16 setting ids) */
 .space 2 * (4 + LV_NROW)
 .balign 4
hzc_pop:                          /* build.py: the page's pop-up list (16 B {14, sid, 0, 1}: Display Color, Displayed
                                   * Grid, then ours) */
 .space 16 * (2 + LV_NROW)
