/* ------------------------------------------------------------------ the Tone Curve (five-point curve, 2026-11-22;
 * menu-order 2026-12-12): on a film (COLOR 1-4) the Highlight & Shadow row opens on our Tone page (cv_on 3), one
 * curve through Blacks (P slot +47), Sh, Mid, Hi (the camera's settings 978 / 977 / 976 + 3k) and Whites (+48), each
 * -7..+7; the dials as on the RGB pages (t5_ev). INFO: Tone -> Red -> Green -> Blue (b5_pg 1, cv_on 1) -> Tone.
 * The picture: cv_draw's curve code on a made-up record (b5_dr), Blacks / Whites through the tone step's own remap
 * (b5_map). b5_pg (0 / 1 / 3) is the page while the row stays open: cv_hs (the row's update case) copies it to
 * cv_on; another row (cv_pu) or any GUI state change (cv_gx) clears it. The H&S row's '*' counts all five and the RGB
 * curves (b5_star). Not a film: the camera's own pages. */
.section .ext15,"ax"
 .macro B5P miss, r=d1            /* a0 = P when valid (as PVAL, with \r / a0) */
 movhu (STATE),\r
 add -1,\r
 cmp HMAX,\r
 bcc \miss
 btst 3,\r
 bne \miss
 mov \r,a0
 add POOL,a0
 mov (a0),\r
 cmp MAGIC,\r
 bne \miss
 .endm

/* b5_hs <- cv_hs (the column's update case for the H&S row; d0 free): cv_on = the row's page (0 the camera's, 3 ours) */
b5_hs:
 movbu (b5_pg),d0
 mov d0,(cv_on)
 mov (cv_gen),d0                  /* drawn again on every update */
 inc d0
 mov d0,(cv_gen)
 call b5_rd,[d2,d3,a2,a3],36
 call t5_in,[],4                  /* menu-order: a film's row opens on the Tone page */
 jmp HS_CASE

/* b5_rd (`call b5_rd,[d2,d3,a2,a3],36`; keeps d1, a0, a1, mdr; d0 free): b5_fk = the film k (-1: not a film) and,
 * on a film, its Sh / Mid / Hi in b5_sh / b5_md / b5_hi (the camera's own settings) */
b5_rd:
 mov d1,(4,sp)
 mov a0,(8,sp)
 mov a1,(12,sp)
 mov mdr,d1
 mov d1,(16,sp)
 mov 111,d0
 call sget,[],4
 call fl_k,[],0
 mov d0,(b5_fk)
 cmp 0,d0
 blt 9f
 mov d0,d3
 add d0,d0
 add d0,d3                        /* 3k */
 mov d3,d0
 add 976,d0
 call sget,[],4
 movbu d0,(b5_hi)
 mov d3,d0
 add 977,d0
 call sget,[],4
 movbu d0,(b5_md)
 mov d3,d0
 add 978,d0
 call sget,[],4
 movbu d0,(b5_sh)
9:
 mov (16,sp),d1
 mov d1,mdr
 mov (4,sp),d1
 mov (8,sp),a0
 mov (12,sp),a1
 ret [d2,d3,a2,a3],36

/* cv_pu <- .hook_pu (the screen update's end, (4,sp) -> the current item): the RGB / Mix rows keep cv_on, the H&S row
 * has its page's, any other row -> off; off the H&S row our page ends. Then pu_hook. Uses d0, a0. */
cv_pu:
 movbu (gx_one),d0                /* the page opened again (cv_gx): its panel too */
 cmp 2,d0
 bne 2f
 mov 1,d0
 movbu d0,(gx_one)
 clr d0
 mov d0,(PNL_ASK)
2:
 mov (4,sp),a0
 movhu (a0),d0
 cmp 5398,d0
 beq 2f
 mov d0,a0
 clr d0
 movbu d0,(b5_pg)
 mov a0,d0
 cmp MX_IT,d0
 beq 1f
 mov 0,a0
 mov a0,(cv_on)
 bra 1f
2:
 movbu (b5_pg),d0
 mov d0,(cv_on)
1:
 jmp pu_hook

/* cv_gx <- .hook_gx (d0 = the next GUI state; a0, a1, d1 free): any state change -> off; then gx_map. Not at the
 * half-press's own state (GX_HALF): the page is still on the screen there, and drawn again without cv_on it showed the
 * camera's curve page. The next state change, which closes the page, turns it off. */
 .set GX_HALF, 0x0104
 .set GX_PM, 0x0418                /* Picture Mode; GX_PM_BYTES as the dispatcher keeps it, {parent, child} */
 .set GX_PM_BYTES, 0x1804
 .set PNL_ASK, 0x6037a360          /* the panel the GUI asked for last; Picture Mode's update (0x611d04ec) shows its own */
/* SD card build: Picture Mode opened before our code went in is the camera's own page (no films, none of our rows). It is
 * opened again, once, at the next event (the loader sends one). The camera would keep the screen's objects, in the stock
 * places and sizes, as its panel is up already: cv_pu clears PNL_ASK (set anew when the page is made) just before the
 * page's update looks at it, so that shows the panel anew (ShowPanelEx 0x61296e8e). The flashed build has had a state
 * change by then. */
cv_gx:
 movbu (gx_one),d1
 cmp 0,d1
 bne 3f
 mov d0,d1
 exthu d1
 cmp 0,d1
 bne 2f                           /* a state change of the camera's own */
 mov (8,sp),a0
 movhu (a0),d1
 cmp GX_PM_BYTES,d1
 bne 3f
 mov GX_PM,d0
 mov 2,d1
 bra 4f
2:
 mov 1,d1
4:
 movbu d1,(gx_one)
3:
 mov d0,d1
 exthu d1
 cmp 0,d1
 beq 1f
 cmp GX_HALF,d1
 beq 1f
 mov 0,a1
 mov a1,(cv_on)
 clr d1
 movbu d1,(b5_pg)
1:
 jmp gx_map

/* cv_inf <- .hook_inf (0x611c29c2 in the column's row event function, d2 = the current item): INFO goes to the row's
 * panel for 5397 / 5398 (stock) and MX_IT (its panel kept in its outer look, mix test 6).
 * 5398 on a film (b5_fk, b5_rd): Tone -> Red -> Green -> Blue (cv_c) -> Tone, the panel kept in its outer look (the
 * selector put on entry 1 first, so INFO's "up" lands on it; its 2191 write is refused by cv_sv). Not a film: stock.
 * Uses d0, a0. */
cv_inf:
 exthu d2
 cmp 5397,d2
 beq 1f
 cmp ST_IT,d2                     /* the Split toning row: as the wheel's (splitrow.s) */
 beq 1f
 cmp 5398,d2
 beq 5f
 cmp MX_IT,d2
 beq 2f
 jmp INF_NO
2:
 mov (8,sp),a0
 mov (4,a0),a0
 cmp 0,a0
 beq 1f
 mov (HS_PSEL,a0),a0
 cmp 0,a0
 beq 1f
 movhu (SEL_N,a0),d0
 cmp 2,d0
 bne 1f
 mov 1,d0
 movhu d0,(SEL_I,a0)
1:
 jmp INF_GO
5:
 mov (8,sp),a0
 mov (4,a0),a0
 cmp 0,a0
 beq 1b
 mov (HS_PSEL,a0),a0
 cmp 0,a0
 beq 1b
 movhu (SEL_N,a0),d0
 cmp 2,d0
 bne 1b
 mov (b5_fk),d0                   /* not a film: stock */
 cmp 0,d0
 blt 1b
 movbu (b5_pg),d0
 cmp 3,d0
 beq 76f
 cmp 0,d0
 beq 75f                          /* (the camera's page, before the row's update put ours on: to ours) */
 movbu (cv_c),d0                  /* RGB, Red -> Green -> Blue, then Tone */
 cmp 2,d0
 bcs 77f
75:
 mov 3,d0                         /* Blue -> the Tone page */
 movbu d0,(b5_pg)
 mov d0,(cv_on)
 mov (b5_fk),d0
 mov d0,(cv_k)
 bra 78f
76:
 mov 1,d0                         /* Tone -> Red (the panel stays in its outer look) */
 movbu d0,(b5_pg)
 mov d0,(cv_on)
 clr d0
 movbu d0,(cv_c)
 bra 78f
77:
 inc d0
 movbu d0,(cv_c)
78:
 mov 1,d0
 movhu d0,(SEL_I,a0)
 mov (cv_gen),d0
 inc d0
 mov d0,(cv_gen)
 jmp INF_GO

/* b5_ev (jumped to from cv_ev on the Mix or the Tone page, its frame; d0 the event, d2 = cv_on, d3 the dials'
 * clicks): Mix -> mx_ev, Tone -> t5_ev. b5_bw: Blacks / Whites (d2 79 / 80) + d3, -7..+7; then cv_dty -> cv_ev80. */
b5_ev:
 cmp 2,d2
 bne 1f
 jmp mx_ev
1:
 jmp t5_ev                        /* menu-order: the Tone page's dials (t5_ev; Blacks / Whites back at b5_bw) */
b5_bw:                            /* d2 = 79 Blacks / 80 Whites, d3 = the change */
 B5P 9f
 mov (cv_k),d1
 and 3,d1
 asl 6,d1
 add d1,a0
 add d2,a0
 movbu (a0),d2
 extb d2
 cmp -7,d2                        /* a value out of range counts as 0 (as tone reads it) */
 blt 41f
 cmp 7,d2
 ble 42f
41:
 clr d2
42:
 add d3,d2
 cmp -7,d2
 bge 5f
 mov -7,d2
5:
 cmp 7,d2
 ble 6f
 mov 7,d2
6:
 movbu d2,(a0)
 call cv_dty,[d2,d3,a2,a3],20
 jmp cv_ev80
9:
 jmp cv_ev90

/* b5_val (jumped to from cv_val, its frame `ret [d2,d3],12`): d0 = cv_on, d1 = the slot (0 Hi, 1 Mid, 2 Sh), d2 = k.
 * Mix -> mx_val, Tone -> t5_val. b5_vbw: d1 0 Whites, 2 Blacks. */
b5_val:
 cmp 2,d0
 bne 1f
 jmp mx_val
1:
 jmp t5_val                       /* menu-order: the Tone page's header (t5_val; Blacks / Whites back at b5_vbw) */
b5_vbw:                           /* d1 = 2 Blacks, 0 Whites */
 mov d1,d3
 clr d0
 B5P 9f
 and 3,d2
 asl 6,d2
 add d2,a0
 movbu (79,a0),d0
 cmp 0,d3
 bne 3f
 movbu (80,a0),d0
3:
 extb d0
 cmp -7,d0
 blt 8f
 cmp 7,d0
 ble 9f
8:
 clr d0
9:
 ret [d2,d3],12

/* ---- test 7 (owner, 2026-11-22: "reset should go back to the film's values"): on a film, the row's held-OK reset
 * and its "Reset [OK Hold]" guide are against the film as built, not 0.
 * The camera's own two pages (om-emu, c6): the reset reads GetDefault for Hi, Sh, Mid (return HS_RSD) and writes each
 * back, on either page; the guide shows when a value differs from the page's GetDefault read (HS_DHI / HS_DSH /
 * HS_DMD). b5_df gives those four callers the film's value (record +46 / +44 / +45) while the COLOR holds a film
 * that is there; everyone else, and a COLOR without a film, the stock default as before.
 * The Tone page: b5_zk writes the film's Blacks / Whites (record +39 / +40; 0 without a film), b5_chg (the
 * guide) asks fl_isdef as the '*' does. */
 .set HS_RSD, 0x611b88b6          /* the held-OK reset's GetDefault read (om-emu) */

/* b5_chg: `call b5_chg,[d2,d3,a2],20` (t5_chg: the Tone page's Reset guide) -> d0 1 when COLOR cv_k's Blacks or
 * Whites differ from the film's (no film: from 0), else 0. Uses d0, d1, a0. */
.section .ext13,"ax"
b5_chg:
 mov a1,(4,sp)                    /* cv_dflt's out pointer (fl_isdef uses a1) */
 mov (cv_k),d0
 and 3,d0
 add BWB,d0
 call fl_isdef,[d2,d3,a2],24
 xor 1,d0
 mov (4,sp),a1
 ret [d2,d3,a2],20

/* b5_frec: `call b5_frec,[d2,d3,a2],16`, d0 = k -> a0 = the record of the film COLOR k holds (LOOKS.BIN copy), 0 when
 * it holds none or the film is not there. Uses d0, d1, a1. */
b5_frec:
 mov d0,d2
 PVAL 9f
 call fl_film,[],0
 cmp 0,d0
 blt 9f
 mov d0,d3
 mov (LPTR,a2),a0
 call fl_has,[],0
 cmp 0,d0
 beq 9f
 mov (LPTR,a2),a0
 asl 6,d3
 add d3,a0
 add 32,a0
 ret [d2,d3,a2],16
9:
 mov 0,a0
 ret [d2,d3,a2],16

/* b5_zk (jumped to from cv_zx on the Tone and RGB pages, its frame `ret [d2],8`; d0 = k): Blacks and Whites to the
 * film's as built, 0 without a film */
b5_zk:
 mov d0,d2
 call b5_frec,[d2,d3,a2],16
 mov a0,a1
 B5P 9f
 and 3,d2
 asl 6,d2
 add d2,a0
 clr d0
 clr d1
 cmp 0,a1
 beq 1f
 movbu (39,a1),d0
 movbu (40,a1),d1
1:
 movbu d0,(79,a0)
 movbu d1,(80,a0)
9:
 ret [d2],8

/* b5_df <- cv_dflt's way out to ed_default (the facade GetDefault, CALLS: d0 id, a0 facade, a1 out, MDR return; all
 * kept for ed_default): on the camera's own pages (cv_on 0), COLOR k's Hi / Mid / Sh (976 + 3k ..) for the reset and
 * the page's guide -> the film's value, `rets` as cv_dflt. Frame: (0) call slot, (4) id, (8) a0, (12) a1; a3 MDR. */
b5_df:
 cmp 0,a1
 beq 9f
 mov (cv_on),d1                   /* the Tone and RGB pages, whose reset writes Sh / Mid / Hi */
 cmp 2,d1
 beq 9f
 cmp 0,d1
 beq 9f
 mov d0,d1
 exthu d1
 add -976,d1
 cmp 12,d1
 bcc 9f
 mov mdr,d1
 cmp HS_RSD,d1
 beq 1f
 cmp HS_DSH,d1
 beq 1f
 cmp HS_DHI,d1
 beq 1f
 cmp HS_DMD,d1
 bne 9f
1:
 movm [d2,d3,a2,a3],(sp)
 add -16,sp
 mov d1,a3
 mov d0,(4,sp)
 mov a0,(8,sp)
 mov a1,(12,sp)
 exthu d0
 add -976,d0
 clr d2                           /* k */
2:
 cmp 3,d0
 bcs 3f
 add -3,d0
 inc d2
 bra 2b
3:
 mov 46,d3                        /* record +46 Hi, +45 Mid, +44 Sh */
 sub d0,d3
 mov d2,d0
 call b5_frec,[d2,d3,a2],16
 cmp 0,a0
 beq 8f
 movbu (d3,a0),d0
 extb d0
 mov (12,sp),a1
 mov d0,(a1)
 mov a3,d0
 mov d0,mdr
 add 16,sp
 movm (sp),[d2,d3,a2,a3]
 clr d0
 rets
8:
 mov a3,d0
 mov d0,mdr
 mov (4,sp),d0
 mov (8,sp),a0
 mov (12,sp),a1
 add 16,sp
 movm (sp),[d2,d3,a2,a3]
9:
 jmp ed_default
.section .ext15,"ax"

/* b5_star: the column's "row changed?" switch (sw13) for the H&S row, in that function's frame ((12,sp) = setting
 * 903, the COLOR 1..4). Test 6 (owner, camera c5: "star only when its changed from the film"): Blacks / Whites are
 * asked as the Blacks / Whites grid row asked them, fl_isdef with the row's id BWB + k (the call of the switch's own
 * default case, 0x611d1ac3): on a film, both against the film as built; without one, either not 0 (ed_isdef).
 * Changed -> d2 0, STAR_END; else the camera's own check (HS_STAR), whose three "is at default" calls for Sh / Mid /
 * Hi already go through fl_isdef (build.py ISDEF_SITES), so they too are against the film. */
b5_star:
 mov (12,sp),d0
 add -1,d0
 cmp 4,d0
 bcc 9f
 add BWB,d0
 call fl_isdef,[d2,d3,a2],24
 cmp 0,d0
 bne 8f
 clr d2
 jmp STAR_END
8:
 mov d2,(b5_sd2)                  /* menu-order: the RGB curves too (ck_star) */
 mov (12,sp),d0
 add -1,d0
 clr d1
 call ck_star,[d3,a2,a3],16
 cmp 0,d2
 bne 7f
 jmp STAR_END
7:
 mov (b5_sd2),d2
9:
 jmp HS_STAR

/* b5_dr (jumped to from cv_draw on the Tone page, its frame): the made-up record at b5_rec, channel 0 = the
 * five points as RGB-curve offsets: [0] 0, [2] Sh, [3] Mid, [4] Hi, [5] 0 ([1] is not a point); channels 1, 2 flat.
 * Blacks / Whites go to b5_bk / b5_wh for b5_map (menu-order: drawn as the camera applies them, not as end points). cv_draw doubles the step for this page (2 CV_STEP: +-7 = +-16 %, about the camera's own curve's bend).
 * Then cv_draw's locals: (4) k, (44) the record, (8) colour 0, (12) no selected point -> cvd_go. */
b5_dr:
 mov (b5_fk),d0                   /* the film of the row */
 and 3,d0
 mov d0,(4,sp)
 mov b5_rec,a1
 clr d1
 mov d1,(a1)
 mov d1,(4,a1)
 mov d1,(8,a1)
 mov d1,(12,a1)
 mov d1,(16,a1)
 movbu d1,(b5_bk)                 /* menu-order: Blacks / Whites are not record points; b5_map bends the curve */
 movbu d1,(b5_wh)                 /* by them as the camera's tone step does */
 B5P 3f
 asl 6,d0
 add d0,a0
 movbu (79,a0),d0
 extb d0
 cmp -7,d0
 blt 1f
 cmp 7,d0
 bgt 1f
 movbu d0,(b5_bk)
1:
 movbu (80,a0),d0
 extb d0
 cmp -7,d0
 blt 3f
 cmp 7,d0
 bgt 3f
 movbu d0,(b5_wh)
3:
 movbu (b5_sh),d0
 extb d0
 movbu d0,(2,a1)
 movbu (b5_md),d0
 extb d0
 movbu d0,(3,a1)
 movbu (b5_hi),d0
 extb d0
 movbu d0,(4,a1)
 mov a1,(44,sp)
 clr d0
 mov d0,(8,sp)
 mov 5,d0
 mov d0,(12,sp)
 jmp cvd_go

/* b5_map: `call b5_map,[d2,d3],20`, d0 = a curve value 0..4095 -> d0 = it after the film's Blacks / Whites, as the
 * camera's tone step (editor.s tone, on its 10-bit luminance table) remaps it: toe crush (Blacks < 0), lift (> 0),
 * shoulder push (Whites > 0), top lowered (< 0). Both 0: d0 as it was. Locals (4) cW, (8) W. Uses d1, MDR. */
b5_map:
 movbu (b5_bk),d2
 extb d2
 movbu (b5_wh),d3
 extb d3
 mov d2,d1
 or d3,d1
 beq 9f
 mov d3,(8,sp)
 lsr 2,d0                         /* y, 10-bit */
 clr d3                           /* lo */
 cmp 0,d2
 beq 3f
 blt 1f
 mov d2,d3                        /* Blacks > 0: lo = 8 B */
 asl 3,d3
 bra 3f
1:
 mov -12,d1                       /* Blacks < 0: y -= cB ((t t >> 10) t >> 10) >> 10, t = 1023 - y, cB = -12 B */
 mul d2,d1
 mov 1023,d2
 sub d0,d2
 mov d2,d3
 mul d2,d2
 lsr 10,d2
 mul d3,d2
 lsr 10,d2
 mul d1,d2
 lsr 10,d2
 clr d3
 sub d2,d0
 bge 3f
 clr d0
3:
 mov (8,sp),d1
 cmp 0,d1
 beq 6f
 blt 5f
 mov 12,d2                        /* Whites > 0: y += cW ((y y >> 10) y >> 10) >> 10, cW = 12 W */
 mul d1,d2
 mov d2,(4,sp)
 mov d0,d1
 mul d0,d1
 lsr 10,d1
 mul d0,d1
 lsr 10,d1
 mov (4,sp),d2
 mul d2,d1
 lsr 10,d1
 add d1,d0
 cmp 1023,d0
 bls 6f
 mov 1023,d0
6:
 mov 1023,d1
 bra 7f
5:
 mov 10,d2                        /* Whites < 0: hi = 1023 + 10 W */
 mul d2,d1
 add 1023,d1
7:
 sub d3,d1                        /* y = lo + (y (hi - lo) 1025 + 0xFFFFF) >> 20 */
 mov 1025,d2
 mul d2,d1
 mul d1,d0
 add 1048575,d0
 lsr 20,d0
 add d3,d0
 mov d0,d1                        /* back to 12-bit, 1023 -> 4095 */
 lsr 8,d1
 asl2 d0
 add d1,d0
9:
 ret [d2,d3],20

.section .ext13,"ax"
/* b5_cd (`call b5_cd,[d2,d3,a2,a3],20`, from cv_pic in place of cv_draw): on the Tone page b5_mk (bit = point
 * 0..4, drawn big) = the selected point, then cv_draw */
b5_cd:
 mov (cv_on),d2
 cmp 3,d2
 bne 2f
 movbu (b5_pm),d0
 movbu d0,(b5_mk)
2:
 call cv_draw,[d2,d3,a2,a3],128
 ret [d2,d3,a2,a3],20
b5_mk:
 .byte 0
.section .ext15,"ax"
 .balign 4
b5_fk:                            /* the film k at the last INFO off our pages, -1 not a film */
 .long -1
b5_sd2:                           /* b5_star's d2 around ck_star */
 .long 0
b5_rec:
 .space 20
gx_one:                           /* 1: a GUI state change was seen since our code went in; 2: and Picture Mode's panel is to be made anew */
 .byte 0
b5_pg:
 .byte 0
b5_sh:
 .byte 0
b5_md:
 .byte 0
b5_hi:
 .byte 0
b5_bk:                            /* the drawn film's Blacks / Whites (b5_dr, b5_map) */
 .byte 0
b5_wh:
 .byte 0
 .balign 4
 .include "curve5pics.inc"        /* "Blk", "Wht", the two guides (rgbpics.py entries 16..19; build.py) */
.section .ext12,"ax"

/* ------------------------------------------------------------------ menu-order: the Tone page as the RGB pages
 * On a film the H&S row opens on our Tone page (cv_on 3, t5_in); INFO goes Tone -> Red -> Green -> Blue -> Tone
 * (cv_inf). The front dial picks the point (b5_p: 0 Blacks, 1 Sh, 2 Mid, 3 Hi, 4 Whites), the rear dial moves it:
 * Blacks / Whites in the film's slot (b5_bw), Sh / Mid / Hi through the camera's own settings 978 / 977 / 976 + 3k
 * (t5_set: SetValue, let through cv_sv by b5_own). The header reads "Level v ... Pt n" as on the RGB pages (t5_val),
 * the selected point drawn big (b5_pm). */
.section .ext11,"ax"
/* t5_in: `call t5_in,[],4` (b5_hs, after b5_rd): on a film, from the camera's page to ours. Uses d0. */
t5_in:
 movbu (b5_pg),d0
 cmp 0,d0
 bne 9f
 mov (b5_fk),d0
 cmp 0,d0
 blt 9f
 mov d0,(cv_k)
 mov 3,d0
 movbu d0,(b5_pg)
 mov d0,(cv_on)
9:
 ret [],4

/* t5_ev (jumped to from b5_ev on the Tone page, cv_ev's frame; d0 the event, d3 the clicks) */
t5_ev:
 cmp 0x9031,d0                    /* front dial: the point */
 bne 2f
 movbu (b5_p),d2
 add d3,d2
 cmp 0,d2
 bge 11f
 clr d2
11:
 cmp 4,d2
 ble 12f
 mov 4,d2
12:
 movbu d2,(b5_p)
 mov 1,d0
 asl d2,d0
 movbu d0,(b5_pm)
 jmp cv_ev80
2:
 cmp 0x9032,d0                    /* rear dial: the selected point, as the RGB pages' offset */
 beq 3f
 cmp 0x9014,d0
 bne 21f
 jmp cv_ev90
21:
 jmp cv_ev5
3:
 movbu (b5_p),d2
 cmp 0,d2
 bne 4f
 mov 79,d2
 bra 5f
4:
 cmp 4,d2
 bne 6f
 mov 80,d2
5:
 not d3
 inc d3
 jmp b5_bw
6:
 mov b5_sh - 1,a0                 /* Sh / Mid / Hi: b5_sh, b5_md, b5_hi */
 add d2,a0
 movbu (a0),d1
 extb d1
 sub d3,d1
 cmp -7,d1
 bge 61f
 mov -7,d1
61:
 cmp 7,d1
 ble 62f
 mov 7,d1
62:
 movbu d1,(a0)
 mov (cv_k),d0                    /* id 976 + 3k + 3 - point: 978 Sh, 977 Mid, 976 Hi */
 and 3,d0
 mov d0,a0
 add d0,d0
 add a0,d0
 add 979,d0
 sub d2,d0
 call t5_set,[d2,d3,a2,a3],24
 jmp cv_ev80

/* t5_set: `call t5_set,[d2,d3,a2,a3],24`, d0 = id, d1 = value: SetValue(id, mode 0, value), past cv_sv. Uses d0, d1,
 * a0, a1. */
t5_set:
 mov d0,(4,sp)
 mov d1,(8,sp)
 mov 1,d0
 movbu d0,(b5_own)
 call facade,[],4
 mov (a0),a2
 mov (4,a2),a2                    /* SetValue(id, mode 0, value) */
 mov (8,sp),a1
 clr d1
 mov (4,sp),d0
 calls (a2)
 clr d0
 movbu d0,(b5_own)
 ret [d2,d3,a2,a3],24

/* t5_val (jumped to from b5_val on the Tone page, its frame `ret [d2,d3],12`; d1 the slot: 0 right, 1 middle, 2 left,
 * d2 = k): left the selected point's value, right its number 1..5 */
t5_val:
 cmp 1,d1
 bne 1f
 mov CV_MIDV,d0
 ret [d2,d3],12
1:
 movbu (b5_p),d0
 cmp 0,d1
 bne 2f
 inc d0
 ret [d2,d3],12
2:
 cmp 0,d0
 bne 3f
 mov 2,d1
 jmp b5_vbw
3:
 cmp 4,d0
 bne 4f
 clr d1
 jmp b5_vbw
4:
 mov b5_sh - 1,a0
 add d0,a0
 movbu (a0),d0
 extb d0
 ret [d2,d3],12

/* t5_chg: `call t5_chg,[d2,d3,a2],20` (cv_dflt: the Tone page's Reset guide) -> d0 1 when any of the five differs
 * from the film's (no film: from 0). Keeps a1. */
t5_chg:
 mov a1,(4,sp)
 call b5_chg,[d2,d3,a2],20
 cmp 0,d0
 bne 9f
 mov (cv_k),d0
 and 3,d0
 call b5_frec,[d2,d3,a2],16
 clr d2                           /* 0..2: Sh, Mid, Hi against record +44.. */
1:
 mov b5_sh,a1
 movbu (d2,a1),d1
 extb d1
 clr d3
 cmp 0,a0
 beq 2f
 mov a0,a1
 add 44,a1
 movbu (d2,a1),d3
 extb d3
2:
 cmp d3,d1
 bne 8f
 inc d2
 cmp 3,d2
 bcs 1b
 clr d0
 bra 9f
8:
 mov 1,d0
9:
 mov (4,sp),a1
 ret [d2,d3,a2],20

b5_p:                             /* the Tone page's point, 0 Blacks .. 4 Whites */
 .byte 0
b5_pm:                            /* 1 << b5_p */
 .byte 1
b5_own:                           /* 1 while t5_set writes */
 .byte 0
 .balign 4
