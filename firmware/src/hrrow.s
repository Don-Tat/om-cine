/* Halation Radius row (owner, 2026-11-19: "Radius setting, 4 values"; the look approved on the camera's test builds
 * 0.40-hrT / hrM / hrW): a choice row under Halation on COLOR 1-4, Bloom (v0.40's pass, the default) / Tight /
 * Medium / Wide, per COLOR and so per film, independent of the Halation strength (hradius.s).
 *
 * Storage: G, the curves record's spare byte (live[k] +25 in cv_ram, better grain g2's byte; it goes wherever COLOR
 * k's curves go: EDITS records, the per-mode sets, the record in M), bits 5..6 = the radius. G's bit 7 says G is
 * set: G = 0 stays "nothing of its own" (a film as built: Bloom, the grain from its level, Medium); a radius on a COLOR
 * whose grain has nothing of its own is G = 0x88 | r << 5 (strength 0 = from the level, size Medium: gs_eff reads the
 * grain as before), and G goes back to 0 when the radius goes back to Bloom. gs_wr keeps the radius bits (rz_gk).
 * v0.40 and older read G's bits 0..4 only, so they keep the grain and ignore the radius (Bloom). The film's '*' and
 * the row's own count G != 0 (ck_kset / ck_jset, rz_def); the whole-profile reset clears G (gs_zk).
 * The capture (xblock xb_gs) passes the radius to hl_sel with the strength. Debug log: NOW's "Halation Radius on
 * COLOR 1-4". Photo code: byte 63 bits 2..3 (ex_rz).
 * Its helpers are here in .ext14 (the GX4-proven reserve after the debug log), with the item table and the two
 * re-hashed row switches moved here from the full .ext11. The choice row itself was retired in menu-order: the
 * Halation page sets the radius. */
 .section .ext14,"ax"
 .balign 4
/* rz_eff: `call rz_eff,[d2,d3,a2],16`, a0 = COLOR k's slot (P + 32 + 64k) -> d0 its radius 0 Bloom, 1 Tight, 2 Medium,
 * 3 Wide (0 also when there is no settings block). Uses d0, d1, a0, a1 (keeps a3). Also the block's xb_gs (RZ_EFF). */
rz_eff:
 mov a0,a1
 call gs_ga,[d2,d3,a2],16
 clr d0
 cmp 0,a0
 beq 9f
 movbu (a0),d1
 btst 0x80,d1
 beq 9f
 mov d1,d0
 lsr 5,d0
 and 3,d0
9:
 ret [d2,d3,a2],16

/* rz_wr: `call rz_wr,[d2,d3,a2],16`, a0 = COLOR k's slot, d0 = radius 0..3 (the caller checks it): G's bits 5..6 <- it,
 * the grain's bits kept (G 0: 0x88, the grain from the level, Medium); G back to 0 when nothing of its own is left.
 * Uses d0, d1, a0, a1. */
rz_wr:
 mov d0,d3
 mov a0,a1
 call gs_ga,[d2,d3,a2],16
 cmp 0,a0
 beq 9f
 movbu (a0),d1
 btst 0x80,d1
 bne 1f
 mov 0x88,d1
1:
 and 0x9f,d1
 mov d3,d0
 asl 5,d0
 or d0,d1
 cmp 0x88,d1
 bne 2f
 clr d1
2:
 call ck_gst,[a2],8               /* card grain: G <- d1, the user's own */
9:
 ret [d2,d3,a2],16

/* rz_gk: `call rz_gk,[],4` (card grain: 4, a slot for its call of ck_gst) from gs_wr in place of its store: a0 = &G, d3 = the grain's new G (0, or 0x80 | size << 3 |
 * strength) -> G = that with the Halation Radius bits G had (a radius over a grain G of 0: 0x88 | r << 5). Uses d0, d1. */
rz_gk:
 movbu (a0),d1
 clr d0
 btst 0x80,d1
 beq 1f
 mov d1,d0
 and 0x60,d0
1:
 mov d3,d1
 cmp 0,d0
 beq 3f
 cmp 0,d1
 bne 2f
 mov 0x88,d1
2:
 or d0,d1
3:
 call ck_gst,[a2],8               /* card grain: G <- d1, the user's own */
 ret [],4

/* rz_row: `call rz_row,[d2,d3,a2,a3],40` from sl_set0 (class 17), d1 the new value, d2 = P + 64k -> d1 0 stored, 1 out
 * of range. Keeps d0, a0, a1 (s_dirty reads them) and a2. Locals (4) d0, (8) a0, (12) a1. */
rz_row:
 mov d0,(4,sp)
 mov a0,(8,sp)
 mov a1,(12,sp)
 cmp 4,d1
 bcc 8f
 mov d1,d0
 mov d2,a0
 add 32,a0
 call rz_wr,[d2,d3,a2],16
 clr d1
 bra 9f
8:
 mov 1,d1
9:
 mov (4,sp),d0
 mov (8,sp),a0
 mov (12,sp),a1
 ret [d2,d3,a2,a3],40

/* rz_def: `call rz_def,[d2,d3,a2],16` (fl_isdef: the row's '*' and Reset guide), d0 = RZB + k, a2 = P -> d0 1 when
 * the row is as built (Bloom; card grain: the radius in its film's G from CURVES.BIN), else 0. In .ext11 (card grain:
 * .ext14 is full). */
.section .ext11,"ax"
rz_def:
 exthu d0
 add -RZB,d0
 mov d0,d3                        /* k */
 asl 6,d0
 add 32,d0
 mov a2,a0
 add d0,a0
 call rz_eff,[d2,d3,a2],16
 mov d0,d2                        /* now */
 mov d3,d0
 call ck_bik,[],4
 movbu (24,a0),d1                 /* the film's G */
 clr d0
 btst 0x80,d1
 beq 1f
 mov d1,d0
 lsr 5,d0
 and 3,d0
1:
 cmp d2,d0
 bne 8f
 mov 1,d0
 ret [d2,d3,a2],16
8:
 clr d0
 ret [d2,d3,a2],16
.section .ext14,"ax"

/* ex_rz: `call ex_rz,[],0` from ex_cd1 in place of its byte-63 store: a0 = the code's record, d1 = byte 63's half steps
 * -> byte 63 = d1 | the radius << 2 of the G in the code (ex_nb + 44: COLOR k's when the code is COLOR k as set, ex_rk;
 * card grain: else its film's from CURVES.BIN, Bloom before). Older readers read bits 0..1 only. Uses d0. */
ex_rz:
 movbu (ex_nb + 44),d0            /* card grain: the G ex_cd1 put in the code (COLOR k's as set, else its film's) */
 btst 0x80,d0
 beq 8f
 lsr 3,d0
 and 12,d0
 or d0,d1
8:
 movbu d1,(63,a0)
 ret [],0

/* lg_rzn: `call lg_rzn,[d2,d3,a2,a3],24`: NOW's "Halation Radius on COLOR 1-4: Bloom, Tight, ..." (rz_eff). */
lg_rzn:
 LGS lg_rz0
 PVAL 9f
 clr d3
1:
 cmp 0,d3
 beq 2f
 LGS lg_cm
2:
 mov d3,d0
 asl 6,d0
 add 32,d0
 mov a2,a0
 add d0,a0
 call rz_eff,[d2,d3,a2],16
 mov lg_rzw,a0
 call lg_nth,[],0
 call lg_s,[],0
 inc d3
 cmp 4,d3
 bcs 1b
9:
 ret [d2,d3,a2,a3],24
lg_rz0:
 .asciz "\r\nHalation Radius on COLOR 1-4: "
lg_rzw:                           /* menu-order: 0 (as built) is Medium, Bloom retired */
 .ascii "Medium\000Tight\000Medium\000Wide\000"
 .balign 4

 .balign 8
rz_pay:                           /* the row's left and strip cells (mkicons PICTURES[15..22]; build.py picks the set that fills
                                     this best, the rest go to rz_pay2 in .ext13: ic_pay had no room for them) */
 .space 11264
rz_pend:
