/* Level gauge (#167, owner 2026-12-14: "something simpler. Maybe something similar to how fuji film camera do the
 * level"): a horizon line across the middle of the picture in place of the camera's arc and bar, white, green when
 * level (lv9: both colours chosen in the camera's Grid Settings page, levelmenu.s), on the Information display that shows the level (the stock Level Gauge tick), rear screen and viewfinder
 * alike. Notes: research/notes/2026-12-14-level-gauge-how-the-stock-level-works.md and
 * 2026-12-14-level-gauge-lv1-the-horizon-line.md.
 *
 * How the camera draws its level (om-emu, stock 1.1): GUI variable 60 (11 bytes, the shooting screen's updater
 * 0x6122fb93) = {0 shown and how (2 landscape, 0 off), 1 / 2 past the range left / right, 3 / 4 the same for the
 * pitch, 5 roll state (2 level, 3 not), 6 pitch state, 7 roll index (9 - roll in whole degrees, 0..18), 8 pitch
 * index, 9, 10}. Its sub-panel shows one picture widget per state: the dim arc (picture 1417), the green arc (1424),
 * one widget per lit length on each side (12095 .. 12114), the bar (1418, 12115 ..), the portrait ones (1419 ..
 * 1423, 12145 .. 12198). Each widget draws its picture centred in its own box, and the boxes come from layout records
 * in flash (build.py DATA: 0x614329a6 .. for the two 1-tick widgets, viewfinder then rear).
 *
 * This file:
 * - hz_upd (from si_upd, the updater's hook, every update, before any of si_upd's gates): while variable 60 shows
 *   the landscape gauge, reads the angle from the camera's own getter (LV_GET, 0.1 degree), and when it has moved by
 *   0.2 degree or more draws the line at that angle into the buffer not shown (hz_bld) and publishes it (hz_slot).
 *   Then it writes variable 60's buffer so that only one of the two 1-tick widgets shows: 12095 (index 8) or 12105
 *   (index 10), swapped at each new picture. The camera's own compare then sends the variable, the sub-panel hides one
 *   widget and shows the other, and both boxes (build.py: the line's box, the middle of the picture) are drawn again
 *   with the new picture. Nothing new on screen when the angle is still.
 * - hz_ic (in the picture lookup, before bz_ic): while hz_on, pictures 12095 / 12105 -> the line; the gauge's other
 *   pictures (1417 .. 1424, 12094 .. 12198) -> an empty 2 x 2 picture. Portrait, no level or not valid: hz_on = 0,
 *   the camera's own gauge.
 * The buffer: HZ_MAX, static (hz_buf, lv7; lv1..6 from the heap), shared by the two descriptors, written only through their uncached alias (the
 * OSD engine reads memory), as Film Rolls' drawing pages (frblock.s fb_init / fb_unc). */

 .set HZ_W, 680                   /* the picture: the line x 40..289 and 390..639 (a 100 px gap in the middle), */
 .set HZ_MAX, 28672               /* short marks at x 0..27 and 652..679; height 4 .. 212 (lv5: to 19 degrees, model
                                   * 15.4 KB); lv10: + 2 |P| (to 392 rows, model 27,748 B at 19 degrees and P 90;
                                   * portrait at most 22,236 B), static in .ext11 (lv7: 16 KB) */
 .set HZ_PPX, 8                   /* lv10 (owner, after mock-ups: "A: line moves"): the line moves 8 px a degree of */
 .set HZ_PMAX, 90                 /* forward / back tilt toward the world's up when pointing down, at most 90 px */
 .set HZ_PSIGN, 1                 /* +1: a positive pitch reading moves it up (guess: camera test) */
 .set HZ_PH, 520                  /* lv10 portrait: the picture's height, the line to HZ_PE from the middle with a gap */
 .set HZ_PE, 220                  /* of HZ_PG each side, the marks from HZ_PM to the end (28 rows) */
 .set HZ_PG, 50
 .set HZ_PM, 232
 .set HZ_PW, 340                  /* lv10 portrait: the picture's width = its widgets' box (2 (220 tan 19 + 90 + 3)) */
 .set HZ_RMAX, 190                /* lv5: the line turns to 19 degrees (owner, lv4: "doesnt get steep enough"; lv1..4:
                                   * 10 degrees in two 8 KB buffers) */
 .set HZ_GRN, 2                   /* lv5: green within 0.2 degree (owner, lv4: "too much angle still"; lv1..4: 0.4) */
 .set HZ_SIGN, 1                  /* +1: a positive roll (the camera turned anticlockwise, seen from behind: om-emu,
                                   * the photo's Exif 8 at roll +52) draws the line's right end lower. Camera test. */

.section .ext11,"ax"

/* hz_ic <- jmp from ic_get (d0 the id, d1 = exthu d0; a0 / a1 free; returns with retf through MDR, untouched) */
hz_ic:
 mov (hz_on),a1
 cmp 0,a1
 beq 9f
 cmp 12095,d1
 beq 1f
 cmp 12105,d1
 beq 1f
 cmp 12096,d1                     /* lv10: portrait */
 beq 1f
 cmp 12097,d1
 beq 1f
 cmp 1417,d1
 bcs 9f
 cmp 1425,d1
 bcs 2f
 cmp 12094,d1
 bcs 9f
 cmp 12199,d1
 bcs 2f
9:
 jmp bz_ic
1:
 jmp hzc_rep                      /* lv19: the widget's box checked (levelmenu.s), then hz_slot or hz_eslot */
2:
 mov hz_eslot,a0
 retf [],0

/* hz_upd0 (lv19; hz_upd up to lv18): `call hz_upd0,[d2,d3,a2,a3],40` from hz_upd (levelmenu.s) <- si_upd, a0 = variable 60's buffer ((76,sp) in the updater's frame).
 * Locals: (0) call slot, (4) the getter's record (12 B: +2 roll x 10, +4 valid, +6 pitch x 10, +8 valid, +10 the
 * camera's orientation), (16) the buffer. */
hz_upd0:
 mov a0,(16,sp)
 call hzc_ld,[d2,d3,a2,a3],20     /* lv14: the record (once a power-on), then the gauge's boxes for the choice, before */
 call hzc_bxs,[d2,d3,a2,a3],20    /* the camera first makes the panel (om-emu: after the updater's first runs) */
 mov (hz_nu),d0                   /* lv3: the debug log's LEVEL line (hz_txt): updates, byte 0 seen, last changes */
 inc d0
 mov d0,(hz_nu)
 movbu (a0),d2                    /* d2 = byte 0 */
 mov d2,d0
 cmp 15,d0                        /* lv15: 0 .. 14, 15 = more (lv3..lv14: 0 .. 7, 8 = more) */
 bcs 7f
 mov 15,d0
7:
 asl2 d0
 mov hz_hist,a0
 add d0,a0
 mov (a0),d1
 inc d1
 mov d1,(a0)
 clr d0
 mov d0,(4,sp)
 mov d0,(8,sp)
 mov d0,(12,sp)
 cmp 0,d2
 beq 8f                           /* no level display: no reading */
 mov (USCLK),d0                   /* lv6: the time since the last update with the level shown -> hz_iv / hz_ivs */
 mov (hz_tl),d1
 mov d0,(hz_tl)
 cmp 0,d1
 beq 31f
 sub d0,d1                        /* USCLK counts down, 31 bits */
 and 0x7fffffff,d1
 lsr 4,d1
 mov 1049,d0
 mul d0,d1
 lsr 16,d1                        /* ms */
 mov (hz_ivs),d0
 add d1,d0
 mov d0,(hz_ivs)
 mov hz_iv,a0
 cmp 50,d1
 bcs 30f
 add 4,a0
 cmp 100,d1
 bcs 30f
 add 4,a0
 cmp 200,d1
 bcs 30f
 add 4,a0
 cmp 400,d1
 bcs 30f
 add 4,a0
30:
 mov (a0),d0
 inc d0
 mov d0,(a0)
31:
 mov sp,a0
 add 4,a0
 call LV_GET,[d2,d3,a2,a3],20     /* as the camera's own callers (0x6045092a) */
8:
 movhu (6,sp),d0                  /* lv10: the last reading, for the LEVEL line */
 exth d0
 mov d0,(hz_lr)
 movhu (10,sp),d0
 exth d0
 mov d0,(hz_lp)
 movbu (14,sp),d0
 mov d0,(hz_lor)
 movbu (14,sp),d0                 /* the change key: byte 0 | orientation << 8 | valid << 16 (| line on << 24) */
 asl 8,d0
 or d2,d0
 movhu (8,sp),d1
 cmp 0,d1
 beq 9f
 or 0x10000,d0
9:
 mov d0,(20,sp)
 movbu (hzc_rec + 15),d0          /* lv14: Level Gauge > Camera: the camera's own gauges (lv17: 0, the default) */
 cmp 0,d0
 beq 80f
 cmp 2,d2                         /* lv15: no level display (0): the camera's (nothing to do); nor a code past the */
 bcs 80f                          /* level display's (2 .. 13 seen; om-emu sends one of 15 or more at power-on, with no */
 cmp 15,d2                        /* level shown: the SD-card test caught the line drawn on it) */
 bcc 80f
 movhu (8,sp),d0                  /* lv4: not valid: the line shown stays, else the camera's own */
 cmp 0,d0
 bne 11f
 mov (hz_on),d0
 cmp 0,d0
 beq 80f
 bra 5f
11:
 movbu (14,sp),d0                 /* lv15 (owner, lv14: in the viewfinder "if you switch to vertical or look down, the */
 cmp 6,d0                         /* regular level gauges come back"): the mode from the getter's orientation, not */
 bcc 80f                          /* from byte 0, whose codes the line took one by one (2, 3, 4, 5, 10, 11; 6..9 while */
 add d0,d0                        /* unstable) and the camera has more of (lv14's log: 12 facing up, not stable): */
 mov hz_omd,a0                    /* any level display gets the line. hz_omd: orientation -> mode d3 (0 landscape, 1 */
 add d0,a0                        /* / 2 portrait), hz_kd (0 upright, 1 upside down, 2 facing up, 3 facing down) */
 movbu (a0),d3
 movbu (1,a0),d0
 movbu d0,(hz_kd)
12:
 mov (hz_b0),d0
 cmp 0,d0
 bne 1f
 call hz_init,[d2,d3,a2,a3],20
 mov (hz_b0),d0
 cmp 0,d0
 beq 80f                          /* no memory: the camera's own gauge */
1:
 movhu (6,sp),d2                  /* d2 = the side tilt (0.1 degree); lv10: in portrait the reading is round +-90 */
 exth d2                          /* degrees (+ for 3, - for 4): the line's own tilt is what is left */
 cmp 450,d2
 ble 13f
 add -900,d2
 bra 14f
13:
 cmp -450,d2
 bge 14f
 add 900,d2
14:
 call hzc_ld,[d2,d3,a2,a3],20     /* lv9: the chosen colours, lv11: what the line shows (once a power-on) */
 movhu (10,sp),d0                 /* lv10: the forward / back tilt (0.1 degree) */
 exth d0
 movbu (hz_kd),d1                 /* lv13: upside down, the side reading is the other way round to the screen; facing */
 cmp 1,d1                         /* up, the forward / back one (the line goes down as it does pointing up) */
 bne 71f
 not d2
 inc d2
71:
 cmp 2,d1
 bne 72f
 not d0
 inc d0
72:
 movbu (hzc_rec + 14),d1          /* lv11 (owner: "choose if you want horziontol leveling, vertical leveling, or */
 cmp 1,d1                         /* both"): Horizontal: no forward / back (the line stays in the middle); Vertical: */
 bne 18f                          /* no side tilt (the line stays flat) */
 clr d0
18:
 cmp 2,d1
 bne 19f
 clr d2
19:
 mov d0,(hz_pit)
 movbu (hz_kd),d1                 /* lv13: the mode key: the mode | hz_kd << 4 */
 asl 4,d1
 or d3,d1
 mov d1,a0
 mov (hz_qm),d1                   /* a new picture when the mode changed or either tilt moved 0.2 degree or more */
 cmp a0,d1
 bne 2f
 mov (hz_q),d1
 mov d2,d0
 sub d1,d0
 cmp 2,d0
 bge 2f
 cmp -2,d0
 ble 2f
 mov (hz_qp),d1
 mov (hz_pit),d0
 sub d1,d0
 cmp 2,d0
 bge 2f
 cmp -2,d0
 bgt 5f                           /* moved less than 0.2 degree: the picture shown stays */
2:
 mov a0,(hz_qm)
 mov (hz_pit),d0
 mov d0,(hz_qp)
 mov d0,d1                        /* lv10: P = the line's shift, HZ_PPX px a degree (at most HZ_PMAX), toward the */
 mov HZ_PSIGN,a0                  /* world's up: the screen's top (landscape), right (portrait 3), left (4) */
 cmp 0,d0
 bge 15f
 not d0
 inc d0
 mov -HZ_PSIGN,a0
15:
 cmp 2,d3
 bne 16f
 mov a0,d1
 not d1
 inc d1
 mov d1,a0
16:
 mov HZ_PPX,d1
 mul d1,d0
 add 5,d0
 clr d1
 mov d1,mdr
 mov 10,d1
 divu d1,d0
 cmp HZ_PMAX,d0
 bls 17f
 mov HZ_PMAX,d0
17:
 mov a0,d1
 mul d1,d0
 mov d0,(hz_P)
 mov d3,(hz_md)
 mov d2,(hz_q)
 mov (USCLK),d0                   /* lv5: the longest picture's time (us; USCLK counts down) for the LEVEL line */
 mov d0,(hz_t0)
 mov d2,d0
 call hz_bld,[d2,d3,a2,a3],40
 mov (hz_t0),d0
 mov (USCLK),d1
 sub d1,d0
 and 0x7fffffff,d0
 mov (hz_bmx),d1
 cmp d1,d0
 bls 21f
 mov d0,(hz_bmx)
21:
 movbu (hz_t),d0
 xor 1,d0
 movbu d0,(hz_t)
 mov (hz_nb),d0
 inc d0
 mov d0,(hz_nb)
5:
 mov 1,d0
 mov d0,(hz_on)
 mov (16,sp),a0
 mov 2,d0
 movbu d0,(a0)                    /* lv10: the landscape gauge's widgets, also in portrait (3 / 4 sent as 2) */
 clr d0
 movbu d0,(1,a0)                  /* nothing past the range */
 movbu d0,(2,a0)
 movbu d0,(3,a0)
 movbu d0,(4,a0)
 mov 3,d0
 movbu d0,(5,a0)                  /* not level: the green arc's widget hidden */
 mov 2,d0
 movbu d0,(6,a0)                  /* the pitch level: no lit bar widgets */
 mov 9,d0
 movbu d0,(8,a0)
 movbu (hz_t),d1                  /* one widget: landscape 12105 (10) or 12095 (8); lv10 portrait 12097 (6) or 12096 */
 mov (hz_md),d2                   /* (7), whose boxes are the portrait picture's own (build.py DATA) */
 mov 10,d0
 cmp 0,d2
 beq 61f
 mov 6,d0
61:
 cmp 0,d1
 beq 6f
 cmp 0,d2
 bne 62f
 add -2,d0
 bra 6f
62:
 inc d0
6:
 movbu d0,(7,a0)
 mov (20,sp),d0
 or 0x1000000,d0
 call hz_lg,[d2,d3,a2,a3],20
 ret [d2,d3,a2,a3],40
80:
 clr d0
 mov d0,(hz_on)
 mov (20,sp),d0
 call hz_lg,[d2,d3,a2,a3],20
 ret [d2,d3,a2,a3],40

/* hz_h2 <- .hook_lv2 (jmp, lv4): the camera's second shooting-screen updater 0x611d307b (called from the first at
 * 0x612309b7 and from 0x61287cce / 0x6128814f), after its 38 item fills and before it compares each item buffer with
 * its last copy (0x611d33d8). The camera sends the level display through it most of the time (lv3's log: 19 runs of
 * .hook_si in a test that showed the level for long); it fills them only at viewfinder Styles 1 / 2 (om-emu runs it
 * there). Its frame: variable 60's buffer at (48,sp) (as 0x611d32bd and 0x611d34ee), the shutter speed's (33) at
 * (28,sp) and the ISO's (38) at (36,sp): after the level, the dial's mark on those two (minss.s ls_mk; this updater
 * just wrote them without it). d0 / d1 / a0 / a1 are free here (reloaded before use); the rest kept. */
hz_h2:
 movm [d2,d3,a2,a3],(sp)
 add -8,sp
 mov mdr,d0
 mov d0,(4,sp)
 mov (hz_n2),d0
 inc d0
 mov d0,(hz_n2)
 mov (24 + 48,sp),a0
 call hz_upd,[d2,d3,a2,a3],40
 mov (24 + 28,sp),a0
 mov (24 + 36,sp),a1
 call ls_mk,[d2,d3,a2,a3],28
 mov (4,sp),d0
 mov d0,mdr
 add 8,sp
 movm (sp),[d2,d3,a2,a3]
 mov 2664,a2                      /* the 5 bytes .hook_lv2 replaced */
 add d3,a2
 jmp hz_back2

.section .hook_lv2,"ax"
 jmp hz_h2                        /* stock 0x611d33d8: mov 2664,a2; add d3,a2 (5 B) */

.section .ext11,"ax"

/* hz_lg: `call hz_lg,[d2,d3,a2,a3],20`, d0 = the change key: a new key goes into the ring of the last 16 (key, update) */
hz_lg:
 mov (hz_lk),d1
 cmp d0,d1
 beq 1f
 mov d0,(hz_lk)
 mov (hz_ri),d1
 mov d1,d2
 inc d2
 mov d2,(hz_ri)
 and 15,d1
 asl2 d1
 asl 1,d1
 mov hz_ring,a0
 add d1,a0
 mov d0,(a0)
 mov (hz_nu),d0
 mov d0,(4,a0)
1:
 ret [d2,d3,a2,a3],20

/* hz_txt: `call hz_txt,[d2,d3,a2,a3],24` from lg_write: the debug log's LEVEL line (lv3, diagnostic) */
hz_txt:
 LGS hz_s1
 mov (hz_nu),d0
 LGD
 LGS hz_s10
 mov (hz_n2),d0
 LGD
 LGS hz_s2
 clr d2
 clr d3                           /* lv15: only the codes seen (d3: one printed) */
1:
 mov d2,d0
 asl2 d0
 mov hz_hist,a0
 add d0,a0
 mov (a0),d0
 cmp 0,d0
 beq 3f
 cmp 0,d3
 beq 2f
 LGS hz_s3
2:
 mov 1,d3
 mov d2,d0
 LGD
 LGS hz_s4
 mov d2,d0
 asl2 d0
 mov hz_hist,a0
 add d0,a0
 mov (a0),d0
 LGD
3:
 inc d2
 cmp 16,d2
 bne 1b
 LGS hz_s5
 mov (hz_nb),d0
 LGD
 LGS hz_s11
 mov (hz_bmx),d0
 LGD
 call hzc_ld,[d2,d3,a2,a3],20     /* lv9: the chosen colours (Grid Settings) */
 LGS hz_s15
 movbu (hzc_rec + 12),d0
 LGD
 LGS hz_s16
 movbu (hzc_rec + 13),d0
 LGD
 LGS hz_s25                       /* lv11: what the line shows (0 Both, 1 Horizontal, 2 Vertical) */
 movbu (hzc_rec + 14),d0
 LGD
 LGS hz_s26                       /* lv14: the gauge (lv17: 0 Standard, 1 Caduceus) */
 movbu (hzc_rec + 15),d0
 LGD
 LGS hz_s27                       /* lv19: widget boxes put right (hzc_rep), refused; the start before (hz_bcin) */
 mov (HZ_BC + 16),d0
 LGD
 LGS hz_s28
 mov (hz_brf),d0
 LGD
 mov (hz_bprev),d0
 cmp 0x3142564c,d0
 beq 31f
 LGS hz_s29
 bra 32f
31:
 mov hz_bprev + 4,a0              /* lv19: every word's complement right, else memory kept over a quick off / on */
 mov 5,d3
33:
 mov (a0),d0
 mov (28,a0),d1
 xor d1,d0
 not d0
 cmp 0,d0
 bne 34f
 add 4,a0
 add -1,d3
 bne 33b
 LGS hz_s30
 mov (hz_bprev + 4),d0
 LGD
 LGS hz_s31
 mov (hz_bprev + 8),d0
 LGD
 LGS hz_s32
 mov (hz_bprev + 12),d0
 LGD
 LGS hz_s33
 mov (hz_bprev + 16),d0
 LGD
 bra 32f
34:
 LGS hz_s34
32:
 LGS hz_s21                       /* lv10b: the picture shown: its colour (palette index), w x h, bytes */
 mov (hz_c),d0
 LGD
 LGS hz_s22
 mov (hz_slot),d2
 mov d2,a0
 movhu (2,a0),d0
 LGD
 LGS hz_s23
 mov d2,a0
 movhu (4,a0),d0
 LGD
 LGS hz_s24
 mov d2,a0
 mov (12,a0),d0
 LGD
 LGS hz_s17                       /* lv10: the last reading (0.1 degree) */
 mov (hz_lr),d0
 call hz_sd,[d2,d3,a2,a3],20
 LGS hz_s18
 mov (hz_lp),d0
 call hz_sd,[d2,d3,a2,a3],20
 LGS hz_s19
 mov (hz_lor),d0
 LGD
 LGS hz_s12                       /* lv6: the intervals between updates with the level shown */
 mov hz_iv,a2
 mov hz_s13,a3
 clr d2
32:
 mov a3,a0
 call lg_s,[],0
 mov (a2),d0
 LGD
 add 4,a2
 add 8,a3
 inc d2
 cmp 5,d2
 bne 32b
 LGS hz_s14
 mov (hz_ivs),d0
 LGD
 LGS hz_s6
 mov (hz_ri),d2                   /* the oldest shown: hz_ri - 8 (0 while fewer; lv11: 8 of the 16 kept, the log is */
 mov d2,d3                        /* full near its end) */
 add -8,d2
 cmp 0,d2
 bge 3f
 clr d2
3:
 cmp d3,d2
 beq 5f
 LGS hz_s7
 mov d2,d0
 and 15,d0
 asl2 d0
 asl 1,d0
 mov hz_ring,a2
 add d0,a2
 mov (4,a2),d0
 LGD
 LGS hz_s8
 movbu (0,a2),d0
 LGD
 LGS hz_s9
 movbu (1,a2),d0
 LGD
 LGS hz_s9
 movbu (2,a2),d0
 LGD
 LGS hz_s9
 movbu (3,a2),d0
 LGD
 inc d2
 bra 3b
5:
 ret [d2,d3,a2,a3],24

/* hz_sd: `call hz_sd,[d2,d3,a2,a3],20`: d0 in decimal with its sign (lv10) */
hz_sd:
 mov d0,d2
 cmp 0,d2
 bge 1f
 LGS hz_s20
 not d2
 inc d2
1:
 mov d2,d0
 LGD
 ret [d2,d3,a2,a3],20

/* hz_init: `call hz_init,[d2,d3,a2,a3],20`: the picture buffer, by its uncached alias (the OSD engine reads memory;
 * as Film Rolls' drawing pages and our own empty picture hz_ep, camera-run). lv7: a static 16 KB in .ext11 (hz_buf);
 * lv1..lv6 took it from the camera's heap, whose largest pool (16,448 B blocks) others use too: a power-on where the
 * pool was out of blocks would leave the camera's own gauge for the whole power-on (owner, lv4..lv6: "doesnt always
 * render on camera power off and on"; analysis, not seen in a log). */
hz_init:
 mov hz_buf + 0x40000000,d0
 mov d0,(hz_b0)
 mov d0,(hz_b1)
 ret [d2,d3,a2,a3],20

/* hz_bld: `call hz_bld,[d2,d3,a2,a3],40`, d0 = the side tilt x 10 (hz_upd: hz_md the mode, hz_P the shift in px,
 * hz_pit the forward / back tilt). The line's picture (type-11 stream, as mkicons.encode11) in the buffer not shown,
 * then published. Locals: (4) h, (8) y, (12) the descriptor, (16) the buffer, (20) the marks' colour on this row.
 * Landscape: HZ_W wide, the line moved up by P (lv10), the marks on the middle rows (the reference). Portrait (lv10):
 * the same line standing up, HZ_PH high, moved right by P, the marks on the middle columns, top and bottom. */
hz_bld:
 movbu (hzc_rec + 12),d1          /* lv9: the colour chosen for tilted (Grid Settings > Level Color (Tilted)), */
 cmp HZ_GRN,d0                    /* within HZ_GRN x 0.1 degree the one for level (lv1..8: white / green); lv10: */
 bgt 1f                           /* level both ways */
 cmp -HZ_GRN,d0
 blt 1f
 mov (hz_pit),d2
 cmp HZ_GRN,d2
 bgt 1f
 cmp -HZ_GRN,d2
 blt 1f
 movbu (hzc_rec + 13),d1
1:
 and LV_NC - 1,d1                 /* lv11: never past the table (hzc_ld / hzc_put keep both < LV_NC) */
 mov hzc_pal,a0                   /* choice -> palette index */
 add d1,a0
 movbu (a0),d1
 mov d1,(hz_c)
 cmp HZ_RMAX,d0                   /* the line stops turning at HZ_RMAX x 0.1 degree */
 ble 2f
 mov HZ_RMAX,d0
2:
 cmp -HZ_RMAX,d0
 bge 3f
 mov -HZ_RMAX,d0
3:
 mov d0,(8,sp)                    /* the sign, for below */
 cmp 0,d0
 bge 4f
 mov d0,d1
 clr d0
 sub d1,d0
4:
 mov 7320,d1                      /* a = |r| x 0.1 degree in radians, Q16 (<= 34313 at 30 degrees) */
 mul d1,d0
 asr 6,d0
 mov d0,d2                        /* lv5: t = tan a = a + a^3 / 3 + 2 a^5 / 15 (0.1 % at 30 degrees; lv1..4: t = a) */
 mov d0,d1
 mul d1,d0
 lsr 16,d0                        /* a^2 */
 mov d0,d3
 mov d2,d1
 mul d1,d0
 lsr 16,d0                        /* a^3 */
 mov d0,a2
 mov d3,d1
 mul d1,d0
 lsr 16,d0                        /* a^5 */
 add d0,d0
 mov 15,d1
 clr d3
 mov d3,mdr
 divu d1,d0
 mov d0,d3                        /* 2 a^5 / 15 */
 mov a2,d0
 mov 3,d1
 clr d1
 mov d1,mdr
 mov 3,d1
 divu d1,d0                       /* a^3 / 3 */
 add d3,d0
 add d2,d0                        /* t, Q16 */
 mov d0,d2                        /* t */
 mov (hz_P),d3                    /* |P| */
 cmp 0,d3
 bge 40f
 not d3
 inc d3
40:
 mov (hz_md),d1
 cmp 0,d1
 bne 42f
 mov 300,d1                       /* landscape: h = 2 (ceil(300 t) + |P| + 2): the line's ends 300 px from the middle */
 mul d1,d0
 add 65535,d0
 lsr 16,d0
 add d3,d0
 add d0,d0
 add 4,d0
 mov d0,(4,sp)
 mov HZ_W,d0
 mov d0,(hz_wd)
 bra 43f
42:
 mov HZ_PW,d0                     /* portrait: w = HZ_PW (the widgets' box: their pictures sit at one side of a */
 mov d0,(hz_wd)                   /* wider box, om-emu), h = HZ_PH */
 mov HZ_PH,d0
 mov d0,(4,sp)
43:
 mov (8,sp),d0                    /* S = the signed slope, Q16: landscape the line's drop per px to the right, */
 cmp 0,d0                         /* portrait its move to the left per row down (the same turn) */
 bge 44f
 not d2
 inc d2
44:
 mov HZ_SIGN,d0
 mul d0,d2
 mov (hz_md),d1
 cmp 0,d1
 beq 45f
 not d2
 inc d2
45:
 mov d2,(hz_S)
 mov (hz_slot),d0                 /* the buffer not shown */
 mov hz_d0,a0
 mov (hz_b0),a1
 cmp hz_d0,d0
 bne 5f
 mov hz_d1,a0
 mov (hz_b1),a1
5:
 mov a0,(12,sp)
 mov a1,(16,sp)
 mov (hz_wd),d0                   /* the stream's word: h - 1, (w - 1) << 12, 11 << 24 */
 add -1,d0
 asl 12,d0
 mov (4,sp),d1
 add -1,d1
 or d1,d0
 or 0x0b000000,d0
 mov d0,(a1)
 add 4,a1
 mov a1,(hz_o)
 clr d0
 mov d0,(hz_k)
 mov d0,(hz_lo)
 mov d0,(hz_hi)
 mov d0,(hz_cl)
 mov d0,(8,sp)
 mov (hz_md),d1
 cmp 0,d1
 bne 60f
 mov 250,d0                       /* landscape: hz_seg's 250 px halves, slope S */
 mov d0,(hz_sl)
 mov (hz_S),d0
 mov d0,(hz_T)
10:
 mov (4,sp),d1                    /* the marks: the line's colour on the middle two rows, a dark edge above and below */
 lsr 1,d1
 mov (8,sp),d0
 sub d1,d0
 clr d1
 cmp -2,d0
 blt 11f
 cmp 1,d0
 bgt 11f
 mov 7,d1
 cmp -1,d0
 blt 11f
 cmp 0,d0
 bgt 11f
 mov (hz_c),d1                    /* lv8: the marks in the line's colour, white / green (owner, lv7; lv1..7: grey 46) */
11:
 mov d1,(20,sp)
 mov (8,sp),d0                    /* A = (H - 2y - 1) / 2 + T (0.5 - 340), Q16: the line's height over this row's */
 add d0,d0                        /* middle at x = 0 */
 mov (4,sp),d1
 sub d0,d1
 add -1,d1
 asl 15,d1
 mov (hz_T),d0
 mov -679,d2
 mul d2,d0
 asr 1,d0
 add d1,d0
 mov (hz_P),d2                    /* lv10: the line HZ_PPX px a degree higher (P > 0) or lower */
 asl 16,d2
 sub d2,d0
 mov d0,(hz_A)
 mov (20,sp),d0
 mov 28,d1
 call hz_run,[d2,d3,a2,a3],20     /* x 0..27 */
 clr d0
 mov 12,d1
 call hz_run,[d2,d3,a2,a3],20     /* x 28..39 */
 mov 40,d0
 call hz_seg,[d2,d3,a2,a3],20     /* x 40..289 */
 clr d0
 mov 100,d1
 call hz_run,[d2,d3,a2,a3],20     /* x 290..389 */
 mov 390,d0
 call hz_seg,[d2,d3,a2,a3],20     /* x 390..639 */
 clr d0
 mov 12,d1
 call hz_run,[d2,d3,a2,a3],20     /* x 640..651 */
 mov (20,sp),d0
 mov 28,d1
 call hz_run,[d2,d3,a2,a3],20     /* x 652..679 */
 mov (hz_cl),d3                   /* the row's last run (no run crosses a row's end) */
 cmp 0,d3
 beq 12f
 mov (hz_cc),d0
 asl 4,d0
 add d3,d0
 add -1,d0
 call hz_tok,[d2,d3,a2,a3],16
 clr d0
 mov d0,(hz_cl)
12:
 mov (8,sp),d0
 inc d0
 mov d0,(8,sp)
 mov (4,sp),d1
 cmp d1,d0
 bcs 10b
 bra 69f
60:
 mov (hz_wd),d0                   /* portrait: each row one hz_seg over the whole width, d = x + 0.5 - the line's x */
 mov d0,(hz_sl)
 mov 65536,d0
 mov d0,(hz_T)
61:
 mov (8,sp),d0                    /* Y = 2 y - h + 1 (twice the row's middle from the picture's middle) */
 add d0,d0
 mov (4,sp),d1
 sub d1,d0
 inc d0
 mov d0,d1
 cmp 0,d1
 bge 62f
 not d1
 inc d1
62:
 cmp 2 * HZ_PG,d1                 /* |Y| < 2 HZ_PG: the gap in the middle */
 bcs 66f
 cmp 2 * HZ_PE + 1,d1             /* up to HZ_PE from the middle: the line */
 bcs 63f
 cmp 2 * HZ_PM,d1                 /* from HZ_PM: the marks */
 bcs 66f
 mov (hz_wd),d0                   /* the marks: the middle column (the reference) */
 lsr 1,d0
 asl 16,d0
 bra 64f
63:
 mov (hz_S),d1                    /* the line: x = w / 2 + P + S Y / 2 */
 mul d1,d0
 asr 1,d0
 mov (hz_wd),d1
 lsr 1,d1
 mov (hz_P),d2
 add d2,d1
 asl 16,d1
 add d1,d0
64:
 mov 32768,d1
 sub d0,d1
 mov d1,(hz_A)
 clr d0
 call hz_seg,[d2,d3,a2,a3],20
 bra 67f
66:
 clr d0
 mov (hz_wd),d1
 call hz_run,[d2,d3,a2,a3],20
67:
 mov (hz_cl),d3                   /* the row's last run (no run crosses a row's end) */
 cmp 0,d3
 beq 68f
 mov (hz_cc),d0
 asl 4,d0
 add d3,d0
 add -1,d0
 call hz_tok,[d2,d3,a2,a3],16
 clr d0
 mov d0,(hz_cl)
68:
 mov (8,sp),d0
 inc d0
 mov d0,(8,sp)
 mov (4,sp),d1
 cmp d1,d0
 bcs 61b
69:
 mov (hz_k),d0                    /* the last word */
 cmp 0,d0
 beq 13f
 mov (hz_o),a0
 mov (hz_lo),d0
 mov d0,(a0)
 mov (hz_hi),d0
 mov d0,(4,a0)
 add 8,a0
 mov a0,(hz_o)
13:
 mov (12,sp),a0                   /* the descriptor: w, h, the size, the stream; then shown */
 mov (hz_wd),d0
 movhu d0,(2,a0)
 mov (4,sp),d0
 movhu d0,(4,a0)
 mov (hz_o),d0
 mov (16,sp),d1
 sub d1,d0
 mov d0,(12,a0)
 mov d1,(16,a0)
 mov a0,(hz_slot)
 ret [d2,d3,a2,a3],40

/* hz_seg: `call hz_seg,[d2,d3,a2,a3],20`, d0 = x0: 250 px of the line from x0. d(i) = the line's height over pixel
 * x0 + i's middle (Q16) = D0 + T i: |d| < 1 the line's colour (2 px), < 2 a dark edge, else clear. lv5: d is
 * monotonic, so the row is at most five runs (clear, edge, colour, edge, clear) whose ends come from four divisions
 * (with T < 0, d and T negated: the same five runs); lv1..lv4 tested each pixel (55,000 steps at 10 degrees). */
hz_seg:
 mov (hz_sl),a0                   /* lv10: the span (landscape 250, portrait the width) */
 mov (hz_T),d1
 mov d0,d2
 mul d1,d2
 mov (hz_A),d0
 add d0,d2                        /* d2 = D0, d1 = T */
 cmp 0,d1
 bge 1f
 clr d0
 sub d1,d0
 mov d0,d1
 clr d0
 sub d2,d0
 mov d0,d2
1:
 mov hz_ths,a2
 mov hz_bs,a3
 mov 4,a1
2:
 mov (a2),d0                      /* the first i with d(i) >= th: 0 when D0 >= th, else ceil((th - D0) / T) */
 sub d2,d0
 cmp 0,d0
 bgt 3f
 clr d0
 bra 5f
3:
 cmp 0,d1
 bne 4f
 mov a0,d0
 bra 5f
4:
 add d1,d0
 add -1,d0
 clr d3
 mov d3,mdr
 divu d1,d0
 cmp a0,d0
 bls 5f
 mov a0,d0
5:
 mov d0,(a3)
 add 4,a2
 add 4,a3
 add -1,a1
 cmp 0,a1
 bne 2b
 clr d0                           /* the five runs */
 mov (hz_bs),d1
 call hz_run,[d2,d3,a2,a3],20
 mov 7,d0
 mov (hz_bs + 4),d1
 mov (hz_bs),d2
 sub d2,d1
 call hz_run,[d2,d3,a2,a3],20
 mov (hz_c),d0
 mov (hz_bs + 8),d1
 mov (hz_bs + 4),d2
 sub d2,d1
 call hz_run,[d2,d3,a2,a3],20
 mov 7,d0
 mov (hz_bs + 12),d1
 mov (hz_bs + 8),d2
 sub d2,d1
 call hz_run,[d2,d3,a2,a3],20
 clr d0
 mov a0,d1
 mov (hz_bs + 12),d2
 sub d2,d1
 call hz_run,[d2,d3,a2,a3],20
 ret [d2,d3,a2,a3],20

/* hz_run: `call hz_run,[d2,d3,a2,a3],20`, d0 = colour, d1 = count: that many pixels of one colour after the run
 * in hz_cc / hz_cl, in tokens of up to 16. */
hz_run:
 mov d0,a2
 mov d1,d2
1:
 cmp 0,d2
 beq 9f
 mov (hz_cl),d3
 cmp 0,d3
 beq 2f
 mov (hz_cc),d0
 cmp a2,d0
 beq 3f
 asl 4,d0
 add d3,d0
 add -1,d0
 call hz_tok,[d2,d3,a2,a3],16
2:
 mov a2,(hz_cc)
 clr d3
3:
 mov 16,d0
 sub d3,d0
 cmp d2,d0
 bls 4f
 mov d2,d0
4:
 add d0,d3
 sub d0,d2
 cmp 16,d3
 bne 5f
 mov a2,d0
 asl 4,d0
 add 15,d0
 call hz_tok,[d2,d3,a2,a3],16
 clr d3
5:
 mov d3,(hz_cl)
 bra 1b
9:
 ret [d2,d3,a2,a3],20

/* hz_tok: `call hz_tok,[d2,d3,a2,a3],16`, d0 = one 12-bit token {colour, run - 1}: five to a 64-bit word, token k at
 * bit 12 k (mkicons.encode11). Keeps d1, a0, a1. */
hz_tok:
 mov (hz_k),d2
 mov (hz_lo),d3
 cmp 0,d2
 bne 1f
 or d0,d3
 bra 8f
1:
 cmp 1,d2
 bne 2f
 asl 12,d0
 or d0,d3
 bra 8f
2:
 cmp 2,d2
 bne 3f
 mov d0,a2
 asl 24,d0
 or d0,d3
 mov a2,d0
 lsr 8,d0
 mov d0,(hz_hi)
 bra 8f
3:
 cmp 3,d2
 bne 4f
 asl 4,d0
 mov (hz_hi),d2
 or d0,d2
 mov d2,(hz_hi)
 mov 3,d2
 bra 8f
4:
 asl 16,d0                        /* k = 4: the word is full */
 mov (hz_hi),d2
 or d0,d2
 mov (hz_o),a2
 mov d3,(a2)
 mov d2,(4,a2)
 add 8,a2
 mov a2,(hz_o)
 clr d0
 mov d0,(hz_lo)
 mov d0,(hz_hi)
 mov d0,(hz_k)
 ret [d2,d3,a2,a3],16
8:
 mov d3,(hz_lo)
 inc d2
 mov d2,(hz_k)
 ret [d2,d3,a2,a3],16

 .balign 4
hz_on:                            /* 1: the last update drew our line (hz_ic answers the gauge's pictures) */
 .long 0
hz_q:                             /* the roll of the picture shown (0.1 degree); none yet */
 .long 0x10000
hz_qp:                            /* lv10: its forward / back tilt, its mode (none yet) */
 .long 0
hz_qm:
 .long -1
hz_kd:                            /* lv13: 0 upright, 1 upside down, 2 facing up, 3 facing down */
 .byte 0
hz_omd:                           /* lv15: by the getter's orientation (0 landscape, 1 / 3 portrait, 2 upside down, 4 / 5
                                   * facing up / down): the mode, hz_kd (lv10: byte 0 3 came with orientation 3) */
 .byte 0, 0,  2, 0,  0, 1,  1, 0,  0, 2,  0, 3
 .balign 4
hz_pit:                           /* lv10: the forward / back tilt now (0.1 degree), the shift (px), the mode */
 .long 0
hz_P:
 .long 0
hz_md:
 .long 0
hz_S:                             /* lv10: the signed slope (Q16), the picture's width, hz_seg's span */
 .long 0
hz_wd:
 .long HZ_W
hz_sl:
 .long 250
hz_lr:                            /* lv10: the last reading: side, forward / back, orientation (the LEVEL line) */
 .long 0
hz_lp:
 .long 0
hz_lor:
 .long 0
hz_nb:                            /* pictures built (debug) */
 .long 0
hz_b0:                            /* the two buffers (uncached), 0 until hz_init */
 .long 0
hz_b1:
 .long 0
hz_T:                             /* hz_bld's: the slope (Q16), the row's A, the line's colour, the out pointer */
 .long 0
hz_A:
 .long 0
hz_c:
 .long 0
hz_o:
 .long 0
hz_lo:                            /* the word being filled, its tokens so far */
 .long 0
hz_hi:
 .long 0
hz_k:
 .long 0
hz_cc:                            /* the run being counted: colour, length */
 .long 0
hz_cl:
 .long 0
 .balign 4
hz_ths:                           /* lv5 hz_seg: the four thresholds of d, Q16 */
 .long -131072, -65536, 65536, 131072
hz_bs:                            /* and the first pixel at each */
 .fill 4, 4, 0
hz_nu:
 .long 0
hz_n2:                            /* lv4: runs of .hook_lv2 (of hz_nu) */
 .long 0
hz_t0:
 .long 0
hz_bmx:                           /* lv5: the longest hz_bld (us) */
 .long 0
hz_tl:                            /* lv6: USCLK at the last update with the level shown */
 .long 0
hz_ivs:                           /* the sum of the intervals (ms) */
 .long 0
hz_iv:                            /* the intervals: < 50, < 100, < 200, < 400 ms, more */
 .fill 5, 4, 0
hz_lk:
 .long 0xffffffff
hz_ri:
 .long 0
hz_hist:                          /* updates by byte 0: 0 .. 14, 15 = more (lv15) */
 .fill 16, 4, 0
hz_ring:                          /* the last 16 changes: key (byte 0, orientation, valid, line on), update */
 .fill 32, 4, 0
hz_s1:
 .asciz "\r\n\r\nLEVEL (#167 lv19): updates "
hz_s2:
 .asciz "); byte 0 seen: "
hz_s3:
 .asciz ", "
hz_s4:
 .asciz ": "
hz_s5:
 .asciz "; pictures "
hz_s6:
 .asciz "; last changes (update: byte 0/orientation/valid/line)"
hz_s7:
 .asciz " "
hz_s8:
 .asciz ":"
hz_s9:
 .asciz "/"
hz_s10:
 .asciz " (second updater "
hz_s11:
 .asciz ", the longest (us) "
hz_s12:
 .asciz "; intervals (ms)"
 .balign 8
hz_s13:                           /* 8 B each */
 .asciz " <50 "
 .balign 8
 .asciz ", <100 "
 .balign 8
 .asciz ", <200 "
 .balign 8
 .asciz ", <400 "
 .balign 8
 .asciz ", more "
 .balign 8
hz_s14:
 .asciz ", all "
hz_s15:
 .asciz "; colours tilted "
hz_s16:
 .asciz ", level "
hz_s17:
 .asciz "; last reading (0.1 degree): side "
hz_s18:
 .asciz ", forward / back "
hz_s19:
 .asciz ", orientation "
hz_s20:
 .asciz "-"
hz_s25:
 .asciz ", shows "
hz_s26:
 .asciz ", gauge "
hz_s27:
 .asciz "; boxes put right "
hz_s28:
 .asciz ", refused "
hz_s29:
 .asciz "; the start before: no restart seen"
hz_s30:
 .asciz "; the start before: RESTARTED, level stage "
hz_s31:
 .asciz ", its last update at (us) "
hz_s32:
 .asciz ", updates "
hz_s33:
 .asciz ", boxes put right "
hz_s34:
 .asciz "; the start before: memory kept over a quick off / on (damaged), not a restart"
hz_s21:
 .asciz "; shown: palette "
hz_s22:
 .asciz ", "
hz_s23:
 .asciz " x "
hz_s24:
 .asciz ", bytes "
 .balign 4
hz_slot:                          /* the slot word hz_ic answers: the descriptor shown */
 .long hz_d1
hz_eslot:
 .long hz_ed
hz_d0:                            /* as lv_desc (editor.s): format 14, w x h, 8; the size; the stream (uncached) */
 .short 14, HZ_W, 4, 8, 0, 0
 .long 0, 0, 0
hz_d1:
 .short 14, HZ_W, 4, 8, 0, 0
 .long 0, 0, 0
hz_ed:                            /* the empty picture: 2 x 2 clear */
 .short 14, 2, 2, 8, 0, 0
 .long hz_epe - hz_ep, hz_ep + 0x40000000, 0
 .balign 8
hz_ep:
 .byte 1, 0x10, 0, 11
 .long 0x00001001, 0
hz_epe:
hz_t:                             /* which 1-tick widget shows: 0 12105, 1 12095 */
 .byte 0
 .balign 4

 .balign 8
hz_buf:                           /* lv7: the line's picture stream (HZ_MAX), written through its uncached alias */
 .fill HZ_MAX, 1, 0

 .include "levelmenu.s"            /* lv9: the two colour rows on Grid Settings */
