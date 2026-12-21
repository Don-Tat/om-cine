/* ------------------------------------------------------------------ per-film R / G / B tone curves (feature/rgb-curves)
 * Each COLOR k has three curves (red, green, blue), 5 points each at input 0 / 25 / 50 / 75 / 100 % of the gamma
 * tables' 12-bit output (test 4, the owner's choice: on the page grid's quarter lines), an offset -7..+7 of CV_STEP
 * each (research/rgbcurves/model.py is the exact model). A curve keeps 6 values, as tests 1..2b had 6 points
 * (0 / 10 / 25 / 50 / 75 / 100 %): the points are values 0, 2, 3, 4, 5; value 1 (the old 10 % point) is unused, kept
 * 0 (cv_load clears it), so the record and slots keep their layout. st_run
 * (split toning's pass over the job's R / G / B tables, camera-tested since v0.26) adds the curve's delta D(t) to each
 * entry of its channel, with split toning's own delta, then its clamp and running max. All zero = no work.
 * Values (cv_ram; record 'OM3R' at M + 0x3B100, which older firmware never reads, holds them packed):
 *   a slot = 26 bytes: its curves (R 6, G 6, B 6 values, -7..+7), then 8 bytes kept for a per-film colour matrix (owner via
 *   the research lab, 2026-11-15: room now, so the record need not change again; zero, nothing reads them yet)
 *   +16 live[4]: COLOR k's slot now, as COLOR k's slot is its other rows now
 *   +120 ed[24]: EDITS record r's (film j, COLOR k's own 20 + k), kept and used with that record
 *   +744 sets[6] {live[4], ed[24]}: per-mode settings, as the 'OM3S' sets (C1..C5, P group)
 * In M (3348 bytes): +0 magic 'OM3R', +4 u16 version 2, +6 u16 length, +8 CRC-32 of 12.., +12 the films block's
 * generation when written (the record is used only with that block: a block written by older firmware drops the
 * curves), +16 the 196 slots in the same order, 17 bytes each: the 18 curve values two to a byte (low nibble first),
 * then the 8 kept bytes (cv_pk / cv_upk).
 * The curves follow the slot: whatever puts a record into COLOR k's slot (pf_put1, ss_slot) puts that record's
 * curves into live[k] (cv_rec: an EDITS record -> its ed[r], anything else -> flat); fl_sw's capture copies live[k]
 * into ed[r] (cv_cap); ss_put / ss_get / ss_ed copy them with the sets; e_rst clears them. */
 .set CV_ESZ, 26                  /* a slot: its curves (18: R 6, G 6, B 6), then 8 bytes kept for a colour matrix */
 .set CV_LV, 16
 .set CV_ED, CV_LV + 4 * CV_ESZ    /* 120 */
 .set CV_SS, CV_ED + 24 * CV_ESZ   /* 744 */
 .set CV_SSZ, 28 * CV_ESZ          /* 728 */
 .set CV_LEN, CV_SS + 6 * CV_SSZ   /* 5112 in RAM */
 .set CV_NE, 7 * 28                /* slots in all */
 .set CV_MLEN, 16 + CV_NE * 17     /* 3348 in M: the curves two to a byte, then the 8 kept bytes */
 .set CV_C, 0x6295b800            /* M image 0x62920700 + 0x3B100 (after 'OM3C' at +0x3B000, before +0x3C000) */
 .set CV_U, 0xa295b800
 .set CV_MAGIC, 0x52334d4f        /* "OM3R" */
 .set CV_STEP, 48
 .set CV_CLK, 14                  /* the most clicks one dial event moves: a value's whole -7..+7 */

.section .ext12,"ax"

/* cv_prm: `call cv_prm,[d2,d3,a2,a3],64`, a0 = a channel's 6 values (s8; its points are values 0, 2, 3, 4, 5), a1 =
 * its 16-word block: Y[5] (offset x CV_STEP), A[4] (+24), B[4] (+44): each segment's Hermite tangent terms h m_i,
 * h m_i+1 (>> 12). Tangents: Catmull-Rom, the mean of the two slopes (until menu-order their harmonic mean), the end
 * ones the end slopes. Locals (4..19) the slopes dQ[4] (Q12), (24..43) the tangents m[5]. Uses d0, d1, a0, a1, MDR. */
cv_prm:
 mov a0,a2
 mov a1,a3
 clr d2
1:
 mov d2,d1                        /* point i -> value i, but value 1 is unused: 0, 2, 3, 4, 5 */
 cmp 0,d1
 beq 9f
 inc d1
9:
 movbu (d1,a2),d0
 extb d0
 cmp -7,d0
 bge 2f
 mov -7,d0
2:
 cmp 7,d0
 ble 3f
 mov 7,d0
3:
 mov CV_STEP,d1
 mul d1,d0
 mov d2,d1
 asl2 d1
 mov d0,(d1,a3)                   /* Y[i] */
 inc d2
 cmp 5,d2
 bne 1b
 mov a3,a0
 mov cv_h,a1
 mov sp,a2
 add 4,a2
 mov 4,d2
4:
 mov (4,a0),d0
 mov (a0),d1
 sub d1,d0
 asl 12,d0
 mov (a1),d1
 ext d0
 div d1,d0                        /* dQ[i] = (Y[i+1] - Y[i]) 4096 / h (truncated) */
 mov d0,(a2)
 add 4,a0
 add 4,a1
 add 4,a2
 add -1,d2
 bne 4b
 mov (4,sp),d0
 mov d0,(24,sp)                   /* m[0] = dQ[0] */
 mov (16,sp),d0
 mov d0,(40,sp)                   /* m[4] = dQ[3] */
 mov sp,a2
 add 4,a2
 mov 3,d3
5:
 mov (a2),d0                      /* a = dQ[i - 1] */
 mov (4,a2),d1                    /* b = dQ[i] */
 add d1,d0
 asr 1,d0                         /* menu-order: m[i] = (a + b) >> 1, Catmull-Rom (the knots are evenly spaced) */
 mov d0,(24,a2)                   /* m[i] at (24 + 4 i, sp) */
 add 4,a2
 add -1,d3
 bne 5b
 mov cv_h,a1
 mov sp,a2
 add 24,a2
 mov a3,a0
 add 24,a0
 mov 4,d3
8:
 mov (a1),d1
 mov (a2),d0
 mul d1,d0
 asr 12,d0
 mov d0,(a0)                      /* A[i] = h m[i] >> 12 */
 mov (4,a2),d0
 mul d1,d0
 asr 12,d0
 mov d0,(20,a0)                   /* B[i] = h m[i + 1] >> 12 */
 add 4,a1
 add 4,a2
 add 4,a0
 add -1,d3
 bne 8b
 ret [d2,d3,a2,a3],64

/* cv_d: `call cv_d,[d2,d3,a2,a3],44`, d0 = t (0..4095), d1 = a channel's block (cv_prm) -> d0 = D(t). Keeps a0, a1
 * (locals (4), (8)); (12) sum, (16) s, (20) s2, (24) s3. Uses d0, d1, MDR. */
cv_d:
 mov a0,(4,sp)
 mov a1,(8,sp)
 mov d1,a2
 mov d0,d2
 lsr 10,d2                        /* i = t >> 10 (test 4: 4 even segments), at most 3 */
 cmp 3,d2
 bls 1f
 mov 3,d2
1:
 mov d2,d3
 asl 10,d3                        /* X[i] */
 sub d3,d0                        /* x */
 mov d2,d1
 asl2 d1
 mov cv_inv,a3
 add d1,a3
 mov (a3),d1
 mul d1,d0
 lsr 12,d0                        /* s (Q12) */
 mov d0,(16,sp)
 mov d0,d3
 mul d0,d0
 lsr 12,d0                        /* s2 */
 mov d0,(20,sp)
 mul d3,d0
 lsr 12,d0                        /* s3 */
 mov d0,(24,sp)
 asl2 d2
 add d2,a2                        /* &Y[i] */
 mov (20,sp),d1
 mov d0,d2                        /* h00 = 2 s3 - 3 s2 + 4096 */
 add d2,d2
 sub d1,d2
 sub d1,d2
 sub d1,d2
 add 4096,d2
 mov (a2),d3
 mul d3,d2
 mov d2,(12,sp)
 mov (20,sp),d2                   /* h01 = 3 s2 - 2 s3 */
 mov d2,d1
 add d1,d1
 add d1,d2
 mov (24,sp),d1
 sub d1,d2
 sub d1,d2
 mov (4,a2),d3
 mul d3,d2
 mov (12,sp),d3
 add d3,d2
 mov d2,(12,sp)
 mov (24,sp),d2                   /* h10 = s3 - 2 s2 + s */
 mov (20,sp),d1
 sub d1,d2
 sub d1,d2
 mov (16,sp),d1
 add d1,d2
 mov (24,a2),d3
 mul d3,d2
 mov (12,sp),d3
 add d3,d2
 mov d2,(12,sp)
 mov (24,sp),d2                   /* h11 = s3 - s2 */
 mov (20,sp),d1
 sub d1,d2
 mov (44,a2),d3
 mul d3,d2
 mov (12,sp),d3
 add d3,d2
 asr 12,d2
 mov d2,d0
 mov (4,sp),a0
 mov (8,sp),a1
 ret [d2,d3,a2,a3],44

/* STC c, k, b: st_all's work on entry a0 of channel c (t in a3), k = with split toning, b = with c's block if any */
 .macro STC c, k, b
 .if \k
 mov (16 + 16 * \c,sp),d2
 mov (80,sp),d1
 mul d1,d2
 mov (20 + 16 * \c,sp),d3
 mov (84,sp),d1
 mul d1,d3
 add d3,d2
 asr 9,d2
 .else
 clr d2
 .endif
 .if \b
 mov (24 + 16 * \c,sp),a2
 cmp 0,a2
 beq 91f
 mov (88,sp),d0
 add d0,a2
 mov (a2),d3
 mov (92,sp),d1
 mul d1,d3
 mov (4,a2),d0
 mov (96,sp),d1
 mul d1,d0
 add d0,d3
 mov (24,a2),d0
 mov (100,sp),d1
 mul d1,d0
 add d0,d3
 mov (44,a2),d0
 mov (104,sp),d1
 mul d1,d0
 add d0,d3
 asr 12,d3
 add d3,d2
91:
 .endif
 mov a3,d0
 add d2,d0
 bge 92f
 clr d0
92:
 cmp 4095,d0
 ble 93f
 mov 4095,d0
93:
 mov (28 + 16 * \c,sp),d1
 cmp d1,d0
 bge 94f
 mov d1,d0
94:
 mov d0,(28 + 16 * \c,sp)
 movhu d0,(640 * \c,a0)
 .endm

/* st_all: `call st_all,[d2,d3,a2,a3],132` (st_run, after its gates), a0 = st_run's sp, a3 = O: the pass over the job's
 * R, G, B tables (256 + 64 entries each, identical before). Each entry t of channel c gets (Ks ws + Kh wh) >> 9 and
 * cv_d's D(t) for c's block, then the clamp and the part's running max, as st_run did one channel at a time. The
 * balance, the weights and the Hermite basis depend on t only: worked out once per entry for the three channels.
 * Locals: (4) the R entry, (8) the part's end, (12) part, (16 + 16 c) channel c: Ks, Kh, block or 0, running max;
 * (64) c, (68) f1, (72) f2, (76) t, (80) ws, (84) wh, (88) 4 i, (92..104) h00 h01 h10 h11, (108) any K, (112) any
 * block. Uses d0, d1, a0, a1, MDR. */
st_all:
 mov a3,d0
 add 1252,d0
 mov d0,(4,sp)
 mov a0,a2
 mov (68,a0),a3                   /* cv_set's area */
 add GS_CVPP,a3
 mov sp,a1
 add 16,a1
 clr d2
 clr d3
 mov 3,d1
1:
 mov (32,a2),d0
 mov d0,(a1)
 or d0,d2
 mov (44,a2),d0
 mov d0,(4,a1)
 or d0,d2
 mov (a3),d0
 mov d0,(8,a1)
 or d0,d3
 add 4,a2
 add 4,a3
 add 16,a1
 add -1,d1
 bne 1b
 mov d2,(108,sp)
 mov d3,(112,sp)
 mov (76,a0),d0
 mov d0,(64,sp)
 mov (80,a0),d0
 mov d0,(68,sp)
 mov (84,a0),d0
 mov d0,(72,sp)
 clr d0
 mov d0,(12,sp)
 mov (4,sp),d1
 add 512,d1
 mov d1,(8,sp)
2:
 clr d0
 mov d0,(28,sp)
 mov d0,(44,sp)
 mov d0,(60,sp)
3:
 mov (4,sp),a0
 movhu (a0),d0
 mov d0,(76,sp)
 mov d0,a3                        /* t, for STC */
 mov (108,sp),d1
 cmp 0,d1
 beq 5f
 mov (64,sp),d1                   /* u = t moved by the balance (as st_run v0.28) */
 cmp d1,d0
 bcc 4f
 mov (68,sp),d1
 mul d1,d0
 lsr 16,d0
 bra 41f
4:
 sub d1,d0
 mov (72,sp),d1
 mul d1,d0
 lsr 16,d0
 add 2048,d0
41:
 mov 4095,d1
 sub d0,d1                        /* s */
 mov d0,d2
 mul d1,d2
 lsr 12,d2
 mul d1,d2
 lsr 12,d2
 mov d2,(80,sp)                   /* ws */
 mov d0,d3
 mul d0,d3
 lsr 12,d3
 mul d1,d3
 lsr 12,d3
 mov d3,(84,sp)                   /* wh */
5:
 mov (112,sp),d1
 cmp 0,d1
 beq 7f
 mov (76,sp),d0                   /* the Hermite basis at t (as cv_d) */
 mov d0,d2
 lsr 10,d2
 cmp 3,d2
 bls 6f
 mov 3,d2
6:
 mov d2,d3
 asl 10,d3
 sub d3,d0                        /* x */
 asl2 d2
 mov d2,(88,sp)
 mov cv_inv,a2
 add d2,a2
 mov (a2),d1
 mul d1,d0
 lsr 12,d0                        /* s */
 mov d0,d3
 mul d0,d0
 lsr 12,d0
 mov d0,d1                        /* s2 */
 mul d3,d0
 lsr 12,d0                        /* s3 */
 mov d0,d2
 add d2,d2
 sub d1,d2
 sub d1,d2
 sub d1,d2
 add 4096,d2
 mov d2,(92,sp)                   /* h00 = 2 s3 - 3 s2 + 4096 */
 mov d1,d2
 add d2,d2
 add d1,d2
 sub d0,d2
 sub d0,d2
 mov d2,(96,sp)                   /* h01 = 3 s2 - 2 s3 */
 mov d0,d2
 sub d1,d2
 sub d1,d2
 add d3,d2
 mov d2,(100,sp)                  /* h10 = s3 - 2 s2 + s */
 mov d0,d2
 sub d1,d2
 mov d2,(104,sp)                  /* h11 = s3 - s2 */
7:
 mov (4,sp),a0
 mov (108,sp),d1
 cmp 0,d1
 beq 72f
 mov (112,sp),d1
 cmp 0,d1
 beq 71f
 STC 0,1,1
 STC 1,1,1
 STC 2,1,1
 bra 79f
71:
 STC 0,1,0
 STC 1,1,0
 STC 2,1,0
 bra 79f
72:
 STC 0,0,1
 STC 1,0,1
 STC 2,0,1
79:
 mov (4,sp),d0
 add 2,d0
 mov d0,(4,sp)
 mov (8,sp),d1
 cmp d1,d0
 bne 3b
 mov (12,sp),d0
 cmp 0,d0
 bne 9f
 inc d0
 mov d0,(12,sp)                   /* part 1: the 64 entries after the 256 */
 add 128,d1
 mov d1,(8,sp)
 bra 2b
9:
 ret [d2,d3,a2,a3],132

/* cv_set: `call cv_set,[d2,d3,a2,a3],20`, d0 = COLOR k (0..3), a0 = the area (gs_own) -> d0 = its channels with a point
 * set (bit c); their blocks into the area + 64 c and its pointer c (+GS_CVPP) = that block, else 0. Uses d0, d1, a0,
 * a1, MDR. */
cv_set:
 mov a0,a3
 mov CV_ESZ,d1
 mul d1,d0
 mov cv_ram + CV_LV,a2
 add d0,a2                        /* live[k] */
 clr d3
 clr d2
1:
 mov a2,a0
 mov 6,d1
2:
 movbu (a0),d0
 cmp 0,d0
 bne 3f
 inc a0
 add -1,d1
 bne 2b
 clr d0                           /* flat: no block */
 bra 4f
3:
 mov d2,d0
 asl 6,d0
 mov a3,a1
 add d0,a1
 mov a2,a0
 call cv_prm,[d2,d3,a2,a3],64
 mov d2,d0
 asl 6,d0
 add a3,d0
 mov 1,d1
 asl d2,d1
 or d1,d3
4:
 mov d2,d1
 asl2 d1
 mov a3,a0
 add GS_CVPP,a0
 add d1,a0
 mov d0,(a0)
 add 6,a2
 inc d2
 cmp 3,d2
 bne 1b
 mov d3,d0
 ret [d2,d3,a2,a3],20

/* cv_rid: `call cv_rid,[],0`, a2 = P, a3 = a record -> d0 = r when a3 is record r (0..23) of the EDITS image in use,
 * else -1. Uses d0, d1, a1. */
cv_rid:
 mov -1,d0
 mov (TORG,a2),a1
 cmp 0,a1
 beq 9f
 add TWO + 16,a1
 clr d1
1:
 cmp a3,a1
 beq 2f
 add 68,a1
 inc d1
 cmp 24,d1
 bne 1b
 ret [],0
2:
 mov d1,d0
9:
 ret [],0

/* cv_lk: `call cv_lk,[],0`, d0 = k -> a0 = live[k]. Uses d0, d1, a0, MDR. */
cv_lk:
 mov CV_ESZ,d1
 mul d1,d0
 mov cv_ram + CV_LV,a0
 add d0,a0
 ret [],0

/* cv_rec: `call cv_rec,[d2,d3,a2,a3],20` (pf_put1, ss_slot: COLOR k's slot <- a record), a2 = P, d2 = k, a3 = the
 * record or 0 -> live[k] <- that record's curves: ed[r] for EDITS record r, else flat. Uses d0, d1, a0, a1, MDR. */
cv_rec:
 jmp ck_rec                        /* v0.30 test 9: and the built-in of the record's film (curvesfile.inc) */

/* cv_cap: `call cv_cap,[d2,d3,a2,a3],20` (fl_sw, after pf_capto put COLOR k into EDITS record a3), a2 = P, d2 = k:
 * ed[r] <- live[k]. Uses d0, d1, a0, a1, MDR. */
cv_cap:
 call cv_rid,[],0
 cmp 0,d0
 blt 9f
 mov CV_ESZ,d1
 mul d1,d0
 mov cv_ram + CV_ED,a1
 add d0,a1
 mov d2,d0
 call cv_lk,[],0
 mov CV_ESZ,d1
1:
 movbu (a0),d0
 movbu d0,(a1)
 inc a0
 inc a1
 add -1,d1
 bne 1b
9:
 ret [d2,d3,a2,a3],20

/* cv_zk: `call cv_zk,[d2],8`, d0 = k: live[k]'s curves flat (e_rst; the RGB page's reset); with CURVES.BIN the film's
 * built-in. */
cv_zk:
 jmp ck_zk                         /* v0.30 test 9: with CURVES.BIN, back to the film's built-in */

/* cv_kset: `call cv_kset,[d2,d3,a2,a3],20`, d2 = k -> d0 1 when COLOR k's curves or colour mix differ from its film's
 * built-in (fl_live: the film's '*'). cv_jset: the same for EDITS record d0's saved ones (fl_fch). Zero built-in
 * without CURVES.BIN, as before. */
cv_kset:
 jmp ck_kset                       /* v0.30 test 9: against the film's built-in (curvesfile.inc) */
cv_jset:
 jmp ck_jset

/* cv_sput: `call cv_sput,[d2,d3,a2,a3],20` (ss_put), d0 = a set: the set's live[4] and ed[24] <- ours; ss_chg = 1
 * when any byte differed (so the set is written). Uses d0, d1, a0, a1, MDR. */
cv_sput:
 mov CV_SSZ,d1
 mul d1,d0
 mov cv_ram + CV_SS,a0
 add d0,a0
 mov cv_ram + CV_LV,a1
 mov CV_SSZ,d1
 call ss_cc,[d2],8
 ret [d2,d3,a2,a3],20

/* cv_sget: `call cv_sget,[d2,d3,a2,a3],20` (ss_get, COLOR k's slot from the set), d0 = the set, d2 = k: live[k] <-
 * the set's. Uses d0, d1, a0, a1, MDR. */
cv_sget:
 mov CV_SSZ,d1
 mul d1,d0
 mov cv_ram + CV_SS,a1
 add d0,a1
 mov CV_ESZ,d0
 mul d2,d0
 add d0,a1
 mov d2,d0
 call cv_lk,[],0
 mov CV_ESZ,d1
1:
 movbu (a1),d0
 movbu d0,(a0)
 inc a0
 inc a1
 add -1,d1
 bne 1b
 mov d2,d0                        /* v0.30 test 9: its following parts take the film's built-in */
 call ck_fixk,[d2,d3,a2,a3],20
 ret [d2,d3,a2,a3],20

/* cv_sed: `call cv_sed,[d2,d3,a2,a3],20` (ss_ed: the set's film changes become the ones in use), d0 = the set:
 * ed[24] <- the set's. Uses d0, d1, a0, a1, MDR. */
cv_sed:
 mov CV_SSZ,d1
 mul d1,d0
 mov cv_ram + CV_SS + 4 * CV_ESZ,a1
 add d0,a1
 mov cv_ram + CV_ED,a0
 mov 24 * CV_ESZ,d1
 call ub_cpy,[],0
 ret [d2,d3,a2,a3],20

/* cv_load: `call cv_load,[d2,d3,a2,a3],20` (ub_pfl, the first half-press; once a power-on): the record in M when it
 * is valid and was written with the films block the camera had at power-on (ub_ok0, generation ub_gen0), unpacked;
 * else every slot zero. */
cv_load:
 movbu (cv_ok),d0
 cmp 0,d0
 bne 9f
 mov 1,d0
 movbu d0,(cv_ok)
 movbu (ub_ok0),d0
 cmp 0,d0
 beq 8f
 mov CV_C,a3
 mov (a3),d0
 cmp CV_MAGIC,d0
 bne 8f
 movhu (4,a3),d0
 cmp 2,d0
 bne 8f
 movhu (6,a3),d0
 cmp CV_MLEN,d0
 bne 8f
 mov (12,a3),d0
 mov (ub_gen0),d1
 cmp d1,d0
 bne 8f
 mov -1,d0
 mov a3,a0
 add 12,a0
 mov CV_MLEN - 12,d1
 call sd_crc,[d2,d3],12
 not d0
 mov (8,a3),d1
 cmp d1,d0
 bne 8f
 mov cv_ram + 16,a0
 mov CV_C + 16,a1
 call cv_upk,[d2,d3],12
 mov cv_ram + 16,a0               /* test 4: value 1 of each curve (tests 1..2b's 10 % point) unused: cleared; red's
                                     (+1) is the black and white filter since feature/color-processing: kept 0..4 */
 mov CV_NE,d1
 clr d0
7:
 movbu (1,a0),d2
 cmp 5,d2
 bcs 6f
 movbu d0,(1,a0)
6:
 movbu d0,(7,a0)
 movbu d0,(13,a0)
 add CV_ESZ,a0
 add -1,d1
 bne 7b
 mov 1,d0
 movbu d0,(cv_v0)
 bra 10f
8:
 mov cv_ram + CV_LV,a0
 mov CV_LEN - CV_LV,d1
 call ub_zero,[],0
10:
 call ck_load,[d2,d3,a2,a3],20    /* v0.30 test 9: the films' built-in curves and mix (CURVES.BIN's copy in M) */
9:
 ret [d2,d3,a2,a3],20

/* cv_hdr: `call cv_hdr,[d2,d3,a2,a3],20` before ub_wr's / ss_wr's locked write (interrupts on), d0 = the films
 * block's generation the record goes with, a0 = that save's own buffer (CV_WRK + CW_SU / CW_SS): cv_ram packed into
 * it, its header and CRC, as the record will be in M. Test 1b..3 did this inside the locked write (212,851
 * instructions with interrupts off; test 3 froze the camera once: research/NOTES.md). Uses d0, d1, a0, a1. */
cv_hdr:
 mov a0,a2
 mov d0,(12,a2)
 mov CV_MAGIC,d0
 mov d0,(a2)
 mov 2,d0
 movhu d0,(4,a2)
 mov CV_MLEN,d0
 movhu d0,(6,a2)
 mov a2,a0
 add 16,a0
 mov cv_ram + 16,a1
 call cv_pk,[d2,d3],12
 mov -1,d0
 mov a2,a0
 add 12,a0
 mov CV_MLEN - 12,d1
 call sd_crc,[d2,d3],12
 not d0
 mov d0,(8,a2)
 ret [d2,d3,a2,a3],20

/* cv_put: `call cv_put,[d2],8` inside ub_wr's / ss_wr's locked write (the camera not saving M), a1 = the buffer cv_hdr
 * made: copied into M, both aliases (word copies only, as the films block's own). Uses d0, d1, a0, a1; keeps d3 (the
 * callers' lock state). */
cv_put:
 movbu (cv_ok),d0                 /* never before the record was read this power-on (it would be overwritten flat) */
 cmp 0,d0
 beq 9f
 mov a1,d2
 mov CV_C,a0
 mov CV_MLEN,d1
 call ub_cpy,[],0
 mov CV_U,a0
 mov d2,a1
 mov CV_MLEN,d1
 call ub_cpy,[],0
 mov (cv_nw),d0
 inc d0
 mov d0,(cv_nw)
9:
 ret [d2],8

/* cv_pk: `call cv_pk,[d2,d3],12`, a0 = M's slots, a1 = cv_ram's: each slot's 18 curve values two to a byte (low
 * nibble first), then its 8 kept bytes. cv_upk: the other way (a0 = cv_ram's, a1 = M's), nibbles sign-extended.
 * Use d0, d1, a0, a1. */
cv_pk:
 mov CV_NE,d3
1:
 mov 9,d2
2:
 movbu (a1),d0
 and 15,d0
 movbu (1,a1),d1
 asl 4,d1
 or d1,d0
 movbu d0,(a0)
 add 2,a1
 inc a0
 add -1,d2
 bne 2b
 mov 8,d2
3:
 movbu (a1),d0
 movbu d0,(a0)
 inc a1
 inc a0
 add -1,d2
 bne 3b
 add -1,d3
 bne 1b
 ret [d2,d3],12
cv_upk:
 mov CV_NE,d3
1:
 mov 9,d2
2:
 movbu (a1),d0
 mov d0,d1
 asl 28,d0
 asr 28,d0
 movbu d0,(a0)
 asl 24,d1
 asr 28,d1
 movbu d1,(1,a0)
 add 2,a0
 inc a1
 add -1,d2
 bne 2b
 mov 8,d2
3:
 movbu (a1),d0
 movbu d0,(a0)
 inc a1
 inc a0
 add -1,d2
 bne 3b
 add -1,d3
 bne 1b
 ret [d2,d3],12

 .balign 4
cv_h:                             /* the segments' widths (test 4: 0 / 25 / 50 / 75 / 100 %) */
 .long 1024, 1024, 1024, 1024
cv_inv:                           /* 2^24 / h */
 .long 16384, 16384, 16384, 16384
cv_nw:
 .long 0
cv_pb:                            /* gs_own's shared area (GS_CV's layout): blocks, pointers, look */
 .space 256
 .balign 4
cv_ram:
 .space CV_LEN
cv_ok:
 .byte 0
cv_v0:
 .byte 0
 .balign 4

/* ------------------------------------------------------------------ the RGB page (mockup B, owner 2026-11-15)
 * The H&S row's Red / Green / Blue pages (menu-order: INFO from its Tone page; the separate RGB row is retired).
 * The H&S row's case (cv_hs -> b5_hs) and INFO (cv_inf) mark our page on (cv_on); every other row (cv_pu) marks it
 * off, any GUI state change too (cv_gx). While it is on, the page's reads of COLOR k's H&S settings (976 + 3k Hi, 977 Mid, 978 Sh) and
 * of its INFO setting 2191 are ours, and their writes leave the camera's values as they are (cv_sv):
 *   Sh (the rear dial, the left header slot) = the offset -7..+7 of the selected point of the selected colour
 *   Hi (the front dial, the right header slot) = the selected point 1..5
 *   Mid = CV_MIDV 0 (the middle slot), 2191 reads 886 (the Sh / Hi mode; the camera sets it on entering the row).
 * Reads are ours only for the page's own callers (cv_get / cv_dflt: return addresses below), so the H&S row's left
 * cell and the '*' checks keep reading the camera's values. The dials and INFO are handled in cv_ev (the camera's dial
 * handler keeps its own running value, so its writes are not used).
 * Pictures while on (cv_ic): the curve halves 4147..4176 clear, the middle curves 4177..4206 our picture of the three
 * curves (cv_draw, drawn when anything changed), the header labels (test 7) "Sh" 4208 -> "Level", "Hi" 4207 -> "Pt" (its "+" blank), "Mid"
 * 4331 -> the colour's name in its colour, the guides 16247 / 16248 -> "Color [INFO]" (firmware/rgbpics.py). */
 .set CV_RFID, 2191               /* cv_sv's refresh write on our pages */
 .set CV_MIDV, 0                  /* a value in -7..+7: the middle curve's object (our picture) shows only then (om-emu) */
 .set HS_GSH, 0x612881f2          /* the page's reads (0x61288159): GetValue Hi / Sh / Mid return here */
 .set HS_GHI, 0x612881de
 .set HS_GMD, 0x61288206
 .set HS_DSH, 0x61288230          /* its GetDefault reads */
 .set HS_DHI, 0x6128821b
 .set HS_DMD, 0x61288245
 .set HS_DIAL, 0x611b43ad         /* the dial handler's read before its write */
 .set HS_PSEL, 124               /* mix test 6: the H&S panel's selector of its look (outer / middle) */
 .set SEL_N, 92                   /* a selector's entry count (u16) and current entry (u16) */
 .set SEL_I, 94
 .set HS_HDRAW, 0x610daa1f        /* mix test 5: the page header's picture draw (its return into the lookup) */
 .set HS_MID0, 0x6146656c         /* its layout records of the middle slot: the dial symbol (Mid look), "Mid", the */
 .set HS_MIDN, 0x61466680 - HS_MID0  /* sign, the digits; the left slot's records lie below, the right's from 0x61466680 */
.set HS_MLAB, 0x61466580         /* test 7: the middle slot's "Mid" label record (om-emu) */
.set HS_DRAW2, 0x610eb160        /* test 7: the second lookup of each header picture (the one drawn; om-emu) */
.set HS_RPM, 0x614666a8          /* test 7: the right slot's "±" and "+" sign records (om-emu; glyphs 1131 / 1132, */
.set HS_RPLUS, 0x614666b8        /* both 13 x 30) */
 .set CVI0, 0x7f60                /* our picture ids (cv_ent order, rgbpics.py; 0x7f60.. is free) */
 .set CVI_N, 14                   /* + colour mix: "Sat" R / G / B, "Hue" R / G / B, the "Mix" cell */
 .set CVI_MXC, CVI0 + 13
 .set CV_WRK, 0xa0fdd000          /* the drawing's work area (uncached). #124: scratch RAM above section 6's loaded end,
                                   * after dg_b0 (not loaded: all of it is written before it is read; build.py checks the place) */
 .set CW_LO, 0                    /* u16 lo[3][300], hi[3][300]: each curve's rows at each column */
 .set CW_HI, 1800
 .set CW_ROW, 3612                /* one row of palette indices: the graph's 300 (x 0 here) */
 .set CW_RP, CW_ROW - CV_PM       /* ... inside the picture's row, CV_PM clear each side (CV_PW) */
 .set CW_ST, 4096                 /* the stream */
 .set CW_END, 0x6000              /* ... up to here (2b: was 0x8000; the largest seen in om-emu is ~13 KB) */
 .set CW_SU, 0x6000               /* 2b: the curves record packed for the films save (ub_wr), and for the custom */
 .set CW_SS, 0x7000               /* modes' save (ss_wr): 3,348 B each, made before the locked write (cv_hdr) */
 .set CW_XR, 0x8000               /* u16 xmin, xmax [3][300]: the columns whose span holds the row (empty: 0xffff, 0) */
 .if CV_WRK + CW_SU - CV_STU
 .error "CV_STU (editor.s) is not CV_WRK + CW_SU"
 .endif
 .if CV_WRK + CW_SS - CV_STS
 .error "CV_STS (editor.s) is not CV_WRK + CW_SS"
 .endif

cv_hs:                            /* the column's update switch for the H&S row (as its case 0x611d04e5): its page (five-point curve, curve5.inc) */
 jmp b5_hs

/* cv_pu, cv_gx: in curve5.inc (five-point curve) */

/* cv_val: `call cv_val,[d2,d3],12`, d1 = id - 976 (0..11) -> d0 = our value for it; cv_k = k. Uses d0, d1, a0. */
cv_val:
 clr d2
1:
 cmp 3,d1
 bcs 2f
 add -3,d1
 inc d2
 bra 1b
2:
 mov d2,(cv_k)
 mov (cv_on),d0                   /* colour mix: the Mix page's values; the Tone page (b5_val) */
 cmp 1,d0
 beq 21f
 jmp b5_val
21:
 cmp 0,d1
 bne 3f
 movbu (cv_p),d0                  /* Hi: the point 1..5 */
 inc d0
 bra 9f
3:
 cmp 1,d1
 bne 4f
 mov CV_MIDV,d0
 bra 9f
4:
 mov CV_ESZ,d3                    /* Sh: the offset */
 mul d2,d3
 movbu (cv_c),d1
 asl 1,d1
 add d1,d3
 asl 1,d1
 add d1,d3
 movbu (cv_p),d1
 cmp 0,d1
 beq 5f
 inc d1                           /* point -> value: 0, 2, 3, 4, 5 */
5:
 add d1,d3
 mov cv_ram + CV_LV,a0
 movbu (d3,a0),d0
 extb d0
9:
 ret [d2,d3],12

/* cv_get <- facade GetValue word 0x60e57480 (CALLS: d0 id, a0 facade, a1 out, MDR return); else sl_get */
cv_get:
 cmp 0,a1
 beq 9f
 mov (cv_on),d1
 cmp 0,d1
 beq 9f
 cmp 2191,d0
 bne 1f
 mov 886,d1
 mov d1,(a1)
 clr d0
 rets
1:
 mov d0,d1
 exthu d1
 add -976,d1
 cmp 12,d1
 bcc 9f
 movm [d2,d3,a2],(sp)
 mov mdr,d2
 cmp HS_GSH,d2
 beq 2f
 cmp HS_GHI,d2
 beq 2f
 cmp HS_GMD,d2
 beq 2f
 cmp HS_DIAL,d2
 beq 2f
 movm (sp),[d2,d3,a2]
 bra 9f
2:
 mov d2,a2
 add -4,sp
 call cv_val,[d2,d3],12
 add 4,sp
 mov d0,(a1)
 mov a2,d2
 mov d2,mdr
 movm (sp),[d2,d3,a2]
 clr d0
 rets
9:
 jmp sl_get

/* cv_dflt <- facade GetDefault word 0x60e57510: the page's own reads -> our value, but Mid's 1 when COLOR k has a
 * point set (the page then counts as changed); else ed_default */
cv_dflt:
 cmp 0,a1
 beq 9f
 mov (cv_on),d1
 cmp 0,d1
 beq 9f
 mov d0,d1
 exthu d1
 add -976,d1
 cmp 12,d1
 bcc 9f
 movm [d2,d3,a2],(sp)
 mov mdr,d2
 cmp HS_DSH,d2
 beq 2f
 cmp HS_DHI,d2
 beq 2f
 cmp HS_DMD,d2
 beq 2f
 movm (sp),[d2,d3,a2]
 bra 9f
2:
 mov d2,a2
 add -4,sp
 call cv_val,[d2,d3],12
 cmp HS_DMD,a2                    /* Mid's default: 1 when COLOR k has a point set, so the page counts as changed */
 bne 3f                           /* (its Reset guide) */
 mov (cv_on),d0
 cmp 2,d0
 beq 40f
 call t5_chg,[d2,d3,a2],20        /* Tone, Red, Green, Blue: one reset, so one guide for the five points and the curves */
 cmp 0,d0
 bne 42f
 mov a1,d3                        /* ck_star uses a1 */
 mov (cv_k),d0
 clr d1
 call ck_star,[d3,a2,a3],16
 mov d3,a1
 mov 1,d0
 sub d2,d0
 bra 42f
40:                               /* colour mix: on the Mix page, its six values */
 mov (cv_k),d0
 call cv_lk,[],0
 add 18,a0
 mov 6,d1
 clr d0
4:
 movbu (a0),d3
 or d3,d0
 inc a0
 add -1,d1
 bne 4b
42:
 cmp 0,d0
 beq 3f
 mov CV_MIDV + 1,d0
3:
 add 4,sp
 mov d0,(a1)
 mov a2,d2
 mov d2,mdr
 movm (sp),[d2,d3,a2]
 clr d0
 rets
9:
 jmp b5_df                        /* five-point curve test 7: a film's own H&S defaults, else ed_default */

/* cv_sv <- .hook_set (the facade SetValue's manager call, entered as the manager: d0 id, d1 value, a0 inner, a1 mode;
 * d2 / d3 / a2 / a3 saved by the call, frame 68, the return address at (68,sp)): while our page is on, COLOR k's H&S
 * ids and 2191 keep the camera's own values (the manager gets 2191 back: no change, the page refreshes, as ed_set);
 * our values change in cv_ev only, and on the camera's reset of our row (cv_rst). Else sl_set. */
cv_sv:
 mov (cv_on),d2
 cmp 0,d2
 beq 9f
 movbu (b5_own),d2                /* menu-order: the Tone page's own Sh / Mid / Hi writes (t5_set) */
 cmp 0,d2
 bne 9f
 cmp 2191,d0
 beq 8f
 mov d0,d2
 exthu d2
 add -976,d2
 cmp 12,d2
 bcc 9f
 movbu (cv_rst),d2                /* the camera's reset of our row (OK held): COLOR k's curves flat, once */
 cmp 1,d2
 bne 7f
 mov 2,d2
 movbu d2,(cv_rst)
 mov d0,a3
 mov d1,d3
 mov (cv_k),d0
 add -4,sp
 call cv_zx,[d2],8                /* the open page's: curves or mix */
 call cv_dty,[d2,d3,a2,a3],20
 add 4,sp
 mov a3,d0
 mov d3,d1
7:
 mov (cv_on),d2                   /* on the Tone and RGB pages the reset's own writes (the film's Sh / Mid / Hi, */
 cmp 2,d2                         /* b5_df) go through */
 beq 71f
 movbu (cv_rst),d2
 cmp 0,d2
 bne 9f
71:
 mov CV_RFID,d0                   /* the refresh: the panel's mode 2191 with its own value (~20k instructions; the H&S */
8:                                /* id's write re-checks 37 more settings, ~355k). The page redraws the same. */
 mov d0,d2
 mov a0,d3
 mov a1,a2
 add -4,sp
 call sget,[],4
 add 4,sp
 mov d0,d1
 mov (68,sp),d0
 mov d0,mdr
 mov d2,d0
 mov d3,a0
 mov a2,a1
 jmp manager
9:
 jmp sl_set

/* cv_ev <- .hook_pme (Picture Mode's event handler, CALLS: d0 event, d1, a0, a1; MDR return). On our page: the front dial (0x9031, a1 its clicks) moves the point (the way the camera's
 * Highlights value goes for it), the rear dial (0x9032) the offset (as the camera's Shadows), INFO (0x9014) picks the
 * next colour. The events then go on to the camera (pm_ev) as they came: its dial handler writes its own running
 * value and its panel toggles 2191 on INFO (cv_inf), both refused by cv_sv, and it redraws the page as for its own
 * rows (consuming the event, or passing another in its place, left the page stale or closed it: om-emu). OK held
 * (0xf802 while OK is down, 0x900c .. 0x900d) -> cv_rst: the camera's own reset of the row follows (cv_rsi), and its
 * first write makes COLOR k's curves flat (cv_sv); without one, the release does it. */
cv_ev:
 movm [d2,d3,a2,a3],(sp)
 add -24,sp                       /* (0) call slot, (4) MDR, (8) d0, (12) d1, (16) a0, (20) a1 */
 mov mdr,d2
 mov d2,(4,sp)
 mov d0,(8,sp)
 mov d1,(12,sp)
 mov a0,(16,sp)
 mov a1,(20,sp)
 mov (cv_on),d2
 cmp 0,d2
 bne 1f
 jmp cv_ev90
1:
 cmp 0x900c,d0                    /* OK pressed / released: the reset counts only while it is held */
 bne 2f
 mov 1,d2
 movbu d2,(cv_okd)
 jmp 90f
2:
 cmp 0x900d,d0
 bne 3f
 clr d2
 movbu d2,(cv_okd)
 movbu (cv_rst),d2                /* a reset the camera made no write for: the curves flat now */
 cmp 1,d2
 bne 21f
 mov (cv_k),d0
 call cv_zx,[d2],8                /* the open page's: curves or mix */
 call cv_dty,[d2,d3,a2,a3],20
21:
 clr d2
 movbu d2,(cv_rst)
 jmp 90f
3:
 cmp 0x9031,d0                    /* a dial turned with OK still held: the reset is over, or cv_sv would let the */
 beq 34f                          /* camera's dial writes reach Sh / Mid / Hi */
 cmp 0x9032,d0
 bne 35f
34:
 movbu (cv_rst),d2
 cmp 2,d2
 bne 35f
 clr d2
 movbu d2,(cv_rst)
35:
 mov a1,d3                        /* the dials' clicks, signed: a fast turn brings several in one event (the camera's */
 cmp -CV_CLK,d3                   /* own pages count them all) */
 bge 30f
 mov -CV_CLK,d3
30:
 cmp CV_CLK,d3
 ble 31f
 mov CV_CLK,d3
31:
 mov (cv_on),d2                   /* colour mix: the Mix page's dials; the Tone page (b5_ev) */
 cmp 1,d2
 beq 311f
 jmp b5_ev
311:
 cmp 0x9031,d0                    /* front dial: the point */
 bne 4f
 movbu (cv_p),d2
 add d3,d2
 cmp 0,d2
 bge 32f
 clr d2
32:
 cmp 4,d2                         /* test 4: 5 points */
 ble 33f
 mov 4,d2
33:
 movbu d2,(cv_p)
 jmp 80f
4:
 cmp 0x9032,d0                    /* rear dial: the offset of the selected point of the selected colour */
 bne 5f
 mov (cv_k),d0
 call cv_lk,[],0
 movbu (cv_c),d2
 mov d2,d0
 add d0,d0
 add d2,d0
 add d0,d0
 movbu (cv_p),d2
 cmp 0,d2
 beq 43f
 inc d2                           /* point -> value: 0, 2, 3, 4, 5 */
43:
 add d2,d0
 add d0,a0
 movbu (a0),d2
 extb d2
 sub d3,d2
 cmp -7,d2
 bge 41f
 mov -7,d2
41:
 cmp 7,d2
 ble 42f
 mov 7,d2
42:
 movbu d2,(a0)
 mov 1,d1                         /* v0.30 test 9: the curves are the user's own now */
 call ck_own,[d2,d3,a2,a3],20
 PVAL 80f
 mov 1,d3
 movbu d3,(DIRTY,a2)              /* saved at the next half-press / on leaving Picture Mode */
 jmp 80f
5:
cv_ev5:
 cmp 0x9014,d0                    /* INFO: the next colour */
 bne 6f
 movbu (b5_pg),d2                 /* menu-order: on the H&S row cv_inf steps the colour */
 cmp 1,d2
 beq 80f
 movbu (cv_c),d2
 inc d2
 cmp 3,d2
 bcs 51f
 clr d2
51:
 movbu d2,(cv_c)
 jmp 80f                          /* ... and goes on to the camera: its panel toggles 2191 (cv_inf lets it reach */
                                  /* the panel on our row; cv_sv refuses the write) and redraws the page */
6:
 cmp 0xf802,d0                    /* OK held */
 bne 90f
 movbu (cv_okd),d2
 cmp 0,d2
 beq 90f
 mov 1,d2                         /* the camera's own reset of the row follows (cv_rsi lets it reach the panel): */
 movbu d2,(cv_rst)                /* its first write makes COLOR k's curves flat (cv_sv), and it redraws the page */
 bra 90f
80:
cv_ev80:
 mov (cv_gen),d0                  /* changed: drawn again; the event goes on to the camera, whose writes cv_sv */
 inc d0                           /* refuses but which refreshes the page as for its own rows */
 mov d0,(cv_gen)
90:
cv_ev90:
 mov (4,sp),d2
 mov d2,mdr
 mov (8,sp),d0
 mov (12,sp),d1
 mov (16,sp),a0
 mov (20,sp),a1
 add 24,sp
 movm (sp),[d2,d3,a2,a3]
 jmp pm_ev

/* cv_dty: `call cv_dty,[d2,d3,a2,a3],20`: P dirty (saved at the next half-press / on leaving Picture Mode), the
 * curves drawn again. Uses d0. */
cv_dty:
 PVAL 1f
 mov 1,d0
 movbu d0,(DIRTY,a2)
1:
 mov (cv_gen),d0
 inc d0
 mov d0,(cv_gen)
 ret [d2,d3,a2,a3],20

/* cv_inf <- .hook_inf (0x611c29c2 in the column's row event function, d2 = the current item): INFO goes to the row's
 * panel for 5397 / 5398 (stock) and MX_IT. cv_rsi <- .hook_rsi (0x611c296f): the held-OK reset the same for 5052 /
 * 5396 / 5397 / 5398 (stock) and MX_IT; 111 its own; else nothing. */
/* cv_inf: in curve5.inc (five-point curve) */
cv_rsi:
 exthu d2
 cmp 5052,d2
 beq 1f
 cmp 5396,d2
 beq 1f
 cmp 5397,d2
 beq 1f
 cmp ST_IT,d2                     /* the Split toning row */
 beq 1f
 cmp 5398,d2
 beq 1f
 cmp MX_IT,d2
 beq 1f
 cmp 111,d2
 bne 2f
 jmp RSI_111
2:
 jmp RSI_NO
1:
 jmp RSI_GO

.section .hook_inf,"ax"
 jmp cv_inf                       /* stock 0x611c29c2: exthu d2; cmp 5397,d2 */
.section .hook_rsi,"ax"
 jmp cv_rsi                       /* stock 0x611c296f: exthu d2; cmp 5052,d2 */
.section .ext12,"ax"

.section .ext15,"ax"                /* five-point curve: cv_ic and cv_pic moved out of the full .ext12 */
/* cv_ic <- .hook_ic (the picture lookup, d0 id -> a0 its slot, `retf`): our pictures CVI0.., and while the page is
 * on the curve page's swaps (above); else ar_ic. Uses d1, a0 (cv_pic keeps the rest). */
/* CV_XY BOX: a0 = the curve object -> d1 = BOX (the rear screen's x, y), or in the viewfinder, where the camera has
 * the object CV_EVF_DX px further left (464, stock or grown), BOX moved with it. */
 .macro CV_XY box
 movhu (8,a0),d1
 cmp CV_XMID,d1
 mov \box,d1
 bge 97f
 mov \box - CV_EVF_DX,d1
97:
 .endm
/* cv_grow OUT: a0 = an object; the curve object (class, id checked) gets our box (cv_box), else to OUT. Uses d1.
 * Inline: a call would overwrite MDR, which the lookup returns by. */
 .macro cv_grow out
 mov (a0),d1
 cmp CV_OBVT,d1
 bne \out
 movhu (6,a0),d1
 cmp CV_OBID,d1
 bne \out
 CV_XY CV_BOX1
 mov d1,(8,a0)
 mov CV_BOXW1,d1
 mov d1,(12,a0)
 .endm

cv_ic:
 mov (cv_on),d1                   /* camera test 4 (owner: "clicking info shows the right things, but the start text */
 cmp 0,d1                         /* is still cut off"): on our curve pages, at every lookup, the guide object known */
 beq 0f                           /* from before grown at once, or looked for in this caller's frame (cv_gear), so */
 mov mdr,d1                       /* the page's first draw has it too. MDR kept and put back. */
 mov d1,(cv_gmd)
 mov sp,a0
 mov a0,(cv_gsp)
 call cv_gear,[d2,d3,a2,a3],24
 mov (cv_gmd),d1
 mov d1,mdr
0:
 mov d0,d1
 exthu d1
 cmp CVI0,d1
 bcs 1f
 cmp CVI0 + CVI_N,d1
 bcc 1f
 add -CVI0,d1
 asl2 d1
 mov cv_ent,a0
 add d1,a0
 retf [],0
1:
 mov mdr,d1                       /* mix test 5 (owner: "turn the center dial and number black"): on our pages the */
 cmp HS_HDRAW,d1                  /* H&S header's middle (its dial symbol, name, number) clear. The header's draw */
 bne 18f                          /* (return HS_HDRAW) passes in a0 the layout record of the spot: the middle's are */
 mov (cv_on),d1                   /* HS_MID0.. (om-emu, in both of the panel's looks); the left and right values' */
 cmp 0,d1                         /* records lie below and above, so their pictures, which the middle shares, stay */
 beq 12f
 cmp 2,d1                         /* colour menu (test 7, spec section 4): on RGB the right value's sign records */
 beq 15f                          /* ("±", "+") get a clear picture (14 x 30; the glyphs are 13 x 30), so it reads */
 cmp HS_RPM,a0                    /* "Pt 2". Each header lookup is followed at once by a second one for the same id */
 beq 17f                          /* (return HS_DRAW2, om-emu) whose picture is the one drawn: cv_sgn marks it */
 cmp HS_RPLUS,a0
 bne 15f
17:
 mov 1,d1
 mov d1,(cv_sgn)
 mov cv_ent + 4 * (CVI_N + 1),a0
 retf [],0
18:
 cmp HS_DRAW2,d1
 bne 12f
 mov (cv_sgn),d1
 cmp 0,d1
 beq 12f
 mov 0,d1
 mov d1,(cv_sgn)
 mov (cv_on),d1
 cmp 2,d1                         /* RGB and Tone */
 beq 12f
 mov cv_ent + 4 * (CVI_N + 1),a0
 retf [],0
15:
 mov 0,d1
 mov d1,(cv_sgn)
 mov a0,d1
 add -HS_MID0,d1
 cmp HS_MIDN,d1
 bcc 12f
 cmp HS_MLAB - HS_MID0,d1         /* test 7: the "Mid" label's record -> the colour's name in its colour */
 beq 16f
 mov cv_ent + 4 * CVI_N,a0        /* a clear picture the size of the slot (a small one left old pixels, om-emu) */
 retf [],0
16:
 mov (cv_on),d1                   /* the Tone page: nothing in the middle */
 cmp 3,d1
 bne 160f
 mov cv_ent + 4 * CVI_N,a0
 retf [],0
160:
 movbu (cv_c),d1
 add 10,d1
 asl2 d1
 mov cv_ent,a0
 add d1,a0
 retf [],0
12:
 mov d0,d1
 exthu d1
 cmp CV_GFID,d1                   /* the guide's frame, drawn just before its picture: the picture's object TITLE_H */
 bne 122f                         /* rows taller on the curve pages, for "Curves" over the guide (rgbpics.titled); */
 mov mdr,d1                       /* stock elsewhere. camera test 2 (owner, 2026-12-13): on the camera the title and */
 mov d1,(cv_gmd)                  /* guide were cut to the stock 50 rows (not grown); cv_gfd also looks for the object */
 mov (16,sp),a0                   /* near the frame's (not only CV_PRNX above) and counts for the debug log (cv_glog). */
 mov a0,(cv_gfo)                  /* A call overwrites MDR, which the lookup returns by: kept in cv_gmd, put back. */
 call cv_gfd,[d2,d3,a2,a3],24
 mov (cv_gmd),d1
 mov d1,mdr
123:
 mov d0,d1
 exthu d1
122:
 mov (cv_on),a0
 cmp 0,a0
 bne 121f
 jmp cv_ic8
121:
 cmp 10912,d1                     /* mix test 6, a backstop: the middle look's full dial pictures (10912 / 10913, */
 beq 13f                          /* 10919) cleared on our pages, by any lookup */
 cmp 10913,d1
 beq 13f
 cmp 10919,d1
 bne 14f
13:
 mov cv_ent + 4 * CVI_N,a0
 retf [],0
14:
 cmp CV_PRID,d1                   /* the picture drawn just before our curve object: that object's box grown here, */
 bne 140f                         /* before the page takes the curve's clip from it (cv_box) */
 mov mdr,d1
 cmp HS_HDRAW,d1
 bne 141f
 mov (16,sp),a0
 add CV_PRNX,a0
 cv_grow 141f
141:
 mov d0,d1
 exthu d1
 mov (cv_on),a0                   /* the curve pages: our graph (rgbpics.py rgb_graph), the camera's grey one's place, */
 cmp 2,a0                         /* tinted for the page (cv_tset); the Mix page its wheel (rgbpics.mix_wheel; the */
 bne 142f                         /* spokes and dots over it: mx_line) */
 mov cv_ent + 4 * CV_WHEEL,a0
 retf [],0
142:
 cmp 0,a0
 beq 140f
 mov cv_ent + 4 * CV_GRAPH,a0
 retf [],0
140:
 mov cv_ent,a0                    /* entry 0: clear */
 cmp 4147,d1
 bcs 3f
 cmp 4177,d1
 bcs 7f                           /* the halves */
 cmp 4207,d1
 bcs cv_box                       /* the middle curves: ours */
3:
 cmp 4331,d1                      /* test 7: "Mid" (any other lookup) -> the colour's name, as above */
 beq 16b
 cmp 4208,d1
 bne 4f
 mov (cv_on),a0                   /* test 7 (spec section 4): "Sh" -> "Level" on RGB, "Sat" on Mix */
 cmp 2,a0
 beq 31f
30:
 mov cv_ent + 4 * 9,a0
 retf [],0
31:
 mov cv_ent + 4 * 7,a0
 retf [],0
4:
 cmp 4207,d1
 bne 5f
 mov (cv_on),a0
 cmp 2,a0
 beq 41f
40:
 mov cv_ent + 16,a0               /* "Hi" -> "Pt" */
 retf [],0
41:
 mov cv_ent + 4 * 8,a0            /* colour mix: "Hue" */
 retf [],0
5:
 cmp 16247,d1
 beq 6f
 cmp 16248,d1
 bne 8f
6:
 mov mdr,d1                       /* camera test 3 (2026-12-13): on the camera the guide frame (CV_GFID) is never */
 mov d1,(cv_gmd)                  /* looked up here, so its picture's object was never grown: here, at the guide */
 mov sp,a0                        /* picture's own lookup, cv_gpd looks for that object in the caller's frame and */
 mov a0,(cv_gsp)                  /* grows it (MDR kept and put back: the lookup returns by it) */
 call cv_gpd,[d2,d3,a2,a3],24
 mov (cv_gmd),d1
 mov d1,mdr
 mov (cv_on),d1                   /* the guide names the page that is on: "Tone [INFO]" */
 cmp 3,d1
 bne 61f
 mov cv_ent + 4 * CV_TGUIDE,a0
 retf [],0
61:
 cmp 1,d1                         /* the RGB pages: "Red / Green / Blue [INFO]" under "Curves" (rgbpics.py */
 bne 62f                          /* entries 18..20) */
 movbu (cv_c),d1
 asl2 d1
 mov cv_ent + 4 * CV_RGUIDE,a0
 add d1,a0
 retf [],0
62:
 movbu (cv_c),d1                  /* the Mix page: "Red / Green / Blue [INFO]" under "Color Mix" (entries 21..23) */
 asl2 d1
 mov cv_ent + 4 * CV_MGUIDE,a0
 add d1,a0
7:
 retf [],0
8:
cv_ic8:                           /* the camera's own H&S page (not a film): its curve object's box as stock (cv_box) */
 cmp 4177,d1
 bcs 9f
 cmp 4207,d1
 bcc 9f
 mov mdr,d1
 cmp HS_HDRAW,d1
 bne 9f
 mov (16,sp),a0
 mov (a0),d1
 cmp CV_OBVT,d1
 bne 9f
 movhu (6,a0),d1
 cmp CV_OBID,d1
 bne 9f
 CV_XY CV_BOX0
 mov d1,(8,a0)
 mov CV_BOXW0,d1
 mov d1,(12,a0)
 mov mdr,d1                       /* camera test 4 (owner: "color mix looks fine now, but curves is still cut off at */
 mov d1,(cv_gmd)                  /* first"): the guide object put back to stock only here, on the camera's own H&S */
 mov sp,a0                        /* (test 5: cv_gbk also looks in this frame when the object is not known yet) */
 mov a0,(cv_gsp)
 call cv_gbk,[d2,d3,a2,a3],24     /* page (it was at every lookup off our pages, so the Tone page's first draw, */
 mov (cv_gmd),d1                  /* before cv_on says ours, had it at stock). MDR kept and put back. */
 mov d1,mdr
9:
 jmp ar_ic

/* cv_box (from cv_ic: our curve picture's lookup; d0 the id; d1, a0 free): at the object's own draw (return HS_HDRAW,
 * the object at (16,sp); om-emu: object 3991 at x 544 (viewfinder 464), y 150, 300 x 300, its box clipping the picture, which is
 * centred in it) the box CV_PM wider each side, so the end points are drawn whole over the graph's edge. */
/* cv_gfd: `call cv_gfd,[d2,d3,a2,a3],24` from cv_ic at the guide frame's lookup (CV_GFID), (cv_gmd) = its MDR,
 * (cv_gfo) = (16,sp) there (the frame's object when MDR is HS_HDRAW). The guide picture's object (class CV_OBVT, id
 * CV_GDID, x 360 or 310, w 180) at CV_PRNX past the frame's (om-emu) or, if not, the nearest within +-4 KB: grown for
 * the title on the curve pages (cv_on 1..3), back to stock elsewhere from our grown box, as before. Only reads near
 * the frame's object; writes only a matched object's y / h. Counts for cv_glog. Uses d1, a0 (keeps d0, a1). */
cv_gfd:
 mov (cv_gn),d2
 inc d2
 mov d2,(cv_gn)
 mov (cv_gmd),d2
 cmp HS_HDRAW,d2
 beq 1f
 mov d2,(cv_gmx)                  /* another caller: its return, for the log; (16,sp) means nothing there */
 mov (cv_gnx),d2
 inc d2
 mov d2,(cv_gnx)
 bra 9f
1:
 mov (cv_gfo),a2
 mov a2,a3
 add CV_PRNX,a3
 call cv_gok,[],0
 cmp 0,d1
 bne 5f
 mov (CV_PRNX,a2),d2              /* not at CV_PRNX: what is there, for the log */
 mov d2,(cv_gw)
 movhu (CV_PRNX + 6,a2),d2
 mov d2,(cv_gi)
 mov 4,d3                         /* the nearest match: +4, -4, +8, -8, ... up to 4 KB each way */
2:
 mov a2,a3
 add d3,a3
 call cv_gok,[],0
 cmp 0,d1
 bne 5f
 mov a2,a3
 sub d3,a3
 call cv_gok,[],0
 cmp 0,d1
 bne 5f
 add 4,d3
 cmp 0x1000,d3
 bls 2b
 mov (cv_gnf),d2
 inc d2
 mov d2,(cv_gnf)
 bra 9f
5:
 mov a3,d2                        /* found: its offset from the frame's object */
 sub a2,d2
 mov d2,(cv_gof)
 mov (cv_gnfd),d2
 inc d2
 mov d2,(cv_gnfd)
 mov (cv_on),d2                   /* Tone, RGB and Mix (1..3) */
 cmp 0,d2
 bne 6f
 movhu (10,a3),d2                 /* elsewhere: back to stock only from our grown box (the wheel / Split toning pages */
 cmp CV_GD1Y,d2                   /* grow it for their hint: build.py) */
 bne 9f
 mov CV_GD0,d2
 mov (cv_gns),d1
 inc d1
 mov d1,(cv_gns)
 bra 7f
6:
 mov CV_GD1,d2
 mov (cv_gng),d1
 inc d1
 mov d1,(cv_gng)
7:
 movhu d2,(10,a3)
 lsr 16,d2
 movhu d2,(14,a3)
9:
 ret [d2,d3,a2,a3],24

/* cv_gpd: `call cv_gpd,[d2,d3,a2,a3],24` from cv_ic at the guide picture's lookup (16247 / 16248 on our curve pages),
 * (cv_gsp) = sp there. The guide picture's object (cv_gok) is looked for in the caller's frame: each word at
 * (4..64, sp) that could be a RAM address, the object there or CV_PRNX either side of it. Found: kept (cv_gobj) and
 * grown for the title (once grown it stays so for the page's later draws). Counts and, when not found, the frame's
 * words for the debug log. Only reads (aligned, 0x60000000..0x63ffffff); writes only a matched object's y / h.
 * Uses d1, a0 (keeps d0, a1). */
cv_gpd:
 mov (cv_pn),d2
 inc d2
 mov d2,(cv_pn)
 mov (cv_gmd),d2
 mov d2,(cv_pmx)
 mov (cv_gsp),a2
 mov 4,d3
1:
 mov a2,a0
 add d3,a0
 mov (a0),a3
 call cv_gck,[d2],8
 cmp 0,d1
 bne 5f
 add 4,d3
 cmp 64,d3
 bls 1b
 mov (cv_pnf),d2                  /* not found: the frame's words 4..64 for the log */
 inc d2
 mov d2,(cv_pnf)
 mov 4,d3
2:
 mov a2,a0
 add d3,a0
 mov (a0),d2
 mov cv_pfw - 4,a0
 add d3,a0
 mov d2,(a0)
 add 4,d3
 cmp 64,d3
 bls 2b
 bra 9f
5:
 mov a3,(cv_gobj)
 mov d3,(cv_psl)
 mov a3,d2
 mov d2,(cv_pob)
 mov (cv_pnfd),d2
 inc d2
 mov d2,(cv_pnfd)
 movhu (10,a3),d2
 cmp CV_GD1Y,d2
 beq 9f                           /* grown already */
 mov CV_GD1,d2
 movhu d2,(10,a3)
 lsr 16,d2
 movhu d2,(14,a3)
 mov (cv_png),d2
 inc d2
 mov d2,(cv_png)
9:
 ret [d2,d3,a2,a3],24

/* cv_gear: `call cv_gear,[d2,d3,a2,a3],24` from cv_ic's start on our curve pages (cv_on 1..3), (cv_gsp) = sp there.
 * The guide object known (cv_gobj) and still one (cv_gok): grown if not yet; else the caller's frame words looked at
 * as cv_gpd does, and a match kept and grown. Counts for the log. Uses d1, a0 (keeps d0, a1). */
cv_gear:
 mov (cv_gobj),a3
 cmp 0,a3
 beq 2f
 call cv_gok,[],0
 cmp 0,d1
 beq 2f
 movhu (10,a3),d2
 cmp CV_GD1Y,d2
 beq 9f
 mov (cv_peg),d2                  /* the known object grown early */
 inc d2
 mov d2,(cv_peg)
 bra 6f
2:
 mov (cv_gsp),a2
 mov 4,d3
3:
 mov a2,a0
 add d3,a0
 mov (a0),a3
 call cv_gck,[d2],8
 cmp 0,d1
 bne 5f
 add 4,d3
 cmp 64,d3
 bls 3b
 bra 9f
5:
 mov a3,(cv_gobj)
 mov a3,d2
 mov d2,(cv_pob)
 mov (cv_pes),d2                  /* found early in a frame */
 inc d2
 mov d2,(cv_pes)
 movhu (10,a3),d2
 cmp CV_GD1Y,d2
 beq 9f
6:
 mov CV_GD1,d2
 movhu d2,(10,a3)
 lsr 16,d2
 movhu d2,(14,a3)
9:
 ret [d2,d3,a2,a3],24

/* cv_gck: `call cv_gck,[d2],8`, a3 = a word from the frame: d1 = 1 and a3 = the guide picture's object if a3 is it, or
 * it lies CV_PRNX after or before a3; else d1 = 0. Reads only aligned addresses 0x60000000..0x63ffffff. Uses d1, a3. */
cv_gck:
 mov a3,d1
 and 3,d1
 bne 8f
 mov a3,d1
 cmp 0x60000000,d1
 bcs 8f
 cmp 0x63fff000,d1
 bcc 8f
 call cv_gok,[],0
 cmp 0,d1
 bne 7f
 add CV_PRNX,a3
 call cv_gok,[],0
 cmp 0,d1
 bne 7f
 add -0x340,a3                    /* -2 x CV_PRNX (0x1a0, defined below) */
 call cv_gok,[],0
 cmp 0,d1
 bne 7f
8:
 clr d1
7:
 ret [d2],8

/* cv_gbk: `call cv_gbk,[d2,d3,a2,a3],24` from cv_ic8 at the camera's own H&S page's curve draw: the guide object cv_gpd
 * grew, if it still is one and still grown, back to stock (50 rows at y 528). Uses d1, a0 (keeps d0, a1). */
cv_gbk:
 mov (cv_gobj),a3
 cmp 0,a3
 beq 2f
 call cv_gok,[],0
 cmp 0,d1
 bne 4f
2:
 mov (cv_gsp),a2                  /* test 5 (the widget grown from Picture Mode's opening, build.py): not known yet: */
 mov 4,d3                         /* this frame's words, as cv_gpd */
3:
 mov a2,a0
 add d3,a0
 mov (a0),a3
 call cv_gck,[d2],8
 cmp 0,d1
 bne 5f
 add 4,d3
 cmp 64,d3
 bls 3b
 bra 9f
5:
 mov a3,(cv_gobj)
4:
 movhu (10,a3),d2
 cmp CV_GD1Y,d2
 bne 9f
 mov CV_GD0,d2
 movhu d2,(10,a3)
 lsr 16,d2
 movhu d2,(14,a3)
 mov (cv_pns),d2
 inc d2
 mov d2,(cv_pns)
9:
 ret [d2,d3,a2,a3],24

/* cv_gok: `call cv_gok,[],0`, a3 = a candidate: d1 = 1 if it is the guide picture's object (class, id, x 163 / 113,
 * w 180), else 0. Uses d1 only. */
cv_gok:
 mov (a3),d1
 cmp CV_OBVT,d1
 bne 8f
 movhu (6,a3),d1
 cmp CV_GDID,d1
 bne 8f
 movhu (12,a3),d1
 cmp 180,d1
 bne 8f
 movhu (8,a3),d1
 cmp 163,d1                       /* #159 camera-titles-6: the object at x 163 / 113 (build.py; was 360 / 310) */
 beq 7f
 cmp 113,d1
 bne 8f
7:
 mov 1,d1
 retf [],0
8:
 clr d1
 retf [],0

/* cv_glog: `call cv_glog,[d2,d3,a2,a3],24` from the debug log's summary (uses d0, d1, a0, a1, MDR) */
cv_glog:
 mov cv_gt1,a0
 call lg_s,[],0
 mov (cv_gn),d0
 call lg_d,[d2,d3],12
 mov cv_gt2,a0
 call lg_s,[],0
 mov (cv_gnx),d0
 call lg_d,[d2,d3],12
 mov cv_gt3,a0
 call lg_s,[],0
 mov (cv_gmx),d0
 call lg_h,[],0
 mov cv_gt4,a0
 call lg_s,[],0
 mov (cv_gnfd),d0
 call lg_d,[d2,d3],12
 mov cv_gt5,a0
 call lg_s,[],0
 mov (cv_gof),d0
 call lg_h,[],0
 mov cv_gt6,a0
 call lg_s,[],0
 mov (cv_gng),d0
 call lg_d,[d2,d3],12
 mov cv_gt7,a0
 call lg_s,[],0
 mov (cv_gns),d0
 call lg_d,[d2,d3],12
 mov cv_gt8,a0
 call lg_s,[],0
 mov (cv_gnf),d0
 call lg_d,[d2,d3],12
 mov cv_gt9,a0
 call lg_s,[],0
 mov (cv_gw),d0
 call lg_h,[],0
 mov cv_gt10,a0
 call lg_s,[],0
 mov (cv_gi),d0
 call lg_d,[d2,d3],12
 mov cv_gt11,a0
 call lg_s,[],0
 mov cv_pt1,a0                    /* camera test 3: at the guide picture's own lookup (cv_gpd, cv_gbk) */
 call lg_s,[],0
 mov (cv_pn),d0
 call lg_d,[d2,d3],12
 mov cv_pt2,a0
 call lg_s,[],0
 mov (cv_pmx),d0
 call lg_h,[],0
 mov cv_pt3,a0
 call lg_s,[],0
 mov (cv_pnfd),d0
 call lg_d,[d2,d3],12
 mov cv_pt4,a0
 call lg_s,[],0
 mov (cv_psl),d0
 call lg_d,[d2,d3],12
 mov cv_pt5,a0
 call lg_s,[],0
 mov (cv_pob),d0
 call lg_h,[],0
 mov cv_pt6,a0
 call lg_s,[],0
 mov (cv_png),d0
 call lg_d,[d2,d3],12
 mov cv_gt7,a0
 call lg_s,[],0
 mov (cv_pns),d0
 call lg_d,[d2,d3],12
 mov cv_gt8,a0
 call lg_s,[],0
 mov (cv_pnf),d0
 call lg_d,[d2,d3],12
 mov cv_pt9,a0                    /* camera test 4: the early grows (cv_gear) */
 call lg_s,[],0
 mov (cv_peg),d0
 call lg_d,[d2,d3],12
 mov cv_pt10,a0
 call lg_s,[],0
 mov (cv_pes),d0
 call lg_d,[d2,d3],12
 mov (cv_pnf),d0
 cmp 0,d0
 beq 3f
 mov cv_pt7,a0                    /* not found: the caller's frame words 4..64 */
 call lg_s,[],0
 mov 0,d2
2:
 mov cv_pfw,a0
 add d2,a0
 mov (a0),d0
 call lg_h,[],0
 mov cv_pt8,a0
 call lg_s,[],0
 add 4,d2
 cmp 64,d2
 bcs 2b
3:
 ret [d2,d3,a2,a3],24

 .balign 4
cv_gmd:
 .long 0                          /* the guide frame lookup's MDR (put back after cv_gfd) */
cv_gfo:
 .long 0                          /* (16,sp) at that lookup */
cv_gn:
 .long 0                          /* guide frame lookups */
cv_gnx:
 .long 0                          /* of them from another caller than the header draw */
cv_gmx:
 .long 0                          /* that caller's return, the last */
cv_gnfd:
 .long 0                          /* guide picture objects found */
cv_gof:
 .long 0                          /* the last one's offset from the frame's object */
cv_gng:
 .long 0                          /* grown for the title */
cv_gns:
 .long 0                          /* put back to stock */
cv_gnf:
 .long 0                          /* not found */
cv_gw:
 .long 0                          /* the word at CV_PRNX past the frame's object when not found */
cv_gi:
 .long 0                          /* the u16 at CV_PRNX + 6 there */
cv_gt1:
 .asciz "\r\nCurves title: guide frame lookups "
cv_gt2:
 .asciz ", from another caller "
cv_gt3:
 .asciz " (last "
cv_gt4:
 .asciz "), guide object found "
cv_gt5:
 .asciz " (offset "
cv_gt6:
 .asciz "), grown "
cv_gt7:
 .asciz ", put back "
cv_gt8:
 .asciz ", not found "
cv_gt9:
 .asciz " (word there "
cv_gt10:
 .asciz ", id "
cv_gt11:
 .asciz ")"
cv_pt1:
 .asciz "\r\nCurves title at the guide's own lookup: lookups "
cv_pt2:
 .asciz " (last return "
cv_pt3:
 .asciz "), object found "
cv_pt4:
 .asciz " (frame word "
cv_pt5:
 .asciz ", at "
cv_pt6:
 .asciz "), grown "
cv_pt7:
 .asciz "; frame words:"
cv_pt8:
 .asciz " "
cv_pt9:
 .asciz "; before the guide: the known object grown "
cv_pt10:
 .asciz ", found in a frame "
 .balign 4
cv_gsp:
 .long 0                          /* sp at the guide picture's lookup */
cv_gid:
 .long 0                          /* the picture id, kept over cv_gbk */
cv_gobj:
 .long 0                          /* the guide picture's object cv_gpd found last */
cv_pn:
 .long 0                          /* guide picture lookups on our curve pages */
cv_pmx:
 .long 0                          /* their return (MDR), the last */
cv_pnfd:
 .long 0                          /* the object found */
cv_psl:
 .long 0                          /* in the frame word at (this, sp) */
cv_pob:
 .long 0                          /* its address */
cv_png:
 .long 0                          /* grown by cv_gpd */
cv_pns:
 .long 0                          /* put back by cv_gbk */
cv_pnf:
 .long 0                          /* not found */
cv_peg:
 .long 0                          /* the known guide object grown at another lookup (cv_gear) */
cv_pes:
 .long 0                          /* the guide object found in another lookup's frame (cv_gear) */
cv_pfw:
 .space 64                        /* the caller's frame words (4..64, sp) at the last lookup without it */
 .balign 4

 .set CV_OBVT, 0x6135993c         /* a picture object's class (its first word) */
 .set CV_OBID, 3991               /* the H&S page's curve object (u16 at +6) */
 .set CV_BOX0, 150 << 16 | 544    /* its x, y (+8, +10) and w, h (+12, +14) as stock, and ours */
 .set CV_BOXW0, 300 << 16 | 300
 .set CV_EVF_DX, 544 - 464        /* the rear screen's x less the viewfinder's (the layout's two rectangles) */
 .set CV_XMID, 500                /* between the two, grown or not */
 .set CV_BOX1, (150 - CV_PM) << 16 | (544 - CV_PM)
 .set CV_BOXW1, CV_PW << 16 | CV_PW
 .set CV_PRID, 4145               /* the picture drawn just before it (om-emu), its object CV_PRNX bytes below ours */
 .set CV_PRNX, 0x1a0
 .set CV_TGUIDE, 16               /* cv_ent: the Tone page's guide with its title */
 .set CV_GRAPH, 17                /* cv_ent: the curve pages' graph, its tints the page's (cv_tset; rgbpics.py) */
 .set CV_RGUIDE, 18               /* the RGB pages' guides, R / G / B, with their title */

 .set CV_WHEEL, 24                /* the Mix page's wheel */
 .set CV_MGUIDE, 21               /* the Mix page's guides, R / G / B, with its title */
 .set CV_GFID, 10172              /* the H&S page's guide frame picture (om-emu), its object 966 */
 .set CV_GDID, 967                /* the guide picture's object: x 360, y 528, 180 x 50 as stock */
 .set CV_GD0, 50 << 16 | 528      /* its y (+10) and h (+14): stock, and with the title (rgbpics.py TITLE_H 70) */
 .set CV_GD1Y, 528 - 70
 .set CV_GD1, (50 + 70) << 16 | CV_GD1Y
cv_box:
 mov mdr,d1
 cmp HS_HDRAW,d1
 bne cv_pic
 mov (16,sp),a0
 cv_grow cv_pic
 bra cv_pic

/* cv_pic: (from cv_ic) our curves' picture, drawn again when anything changed (cv_gen) -> a0 = its slot */
cv_pic:
 movm [d2,d3,a2,a3],(sp)
 add -8,sp
 mov mdr,d2
 mov d2,(4,sp)
 mov (cv_gen),d0
 mov (cv_dgen),d1
 cmp d1,d0
 beq 1f
 mov d0,(cv_dgen)
 call b5_cd,[d2,d3,a2,a3],20      /* cv_draw (the Tone page: its selected point big first) */
1:
 call cv_tset,[d2,d3,a2,a3],20
 mov (4,sp),d2
 mov d2,mdr
 add 8,sp
 movm (sp),[d2,d3,a2,a3]
 mov cv_slot,a0
 retf [],0

/* cv_tset: `call cv_tset,[d2,d3,a2,a3],20`: the graph's two tints (curve layer palette entries CV_TINT0, + 1, and
 * their copies 128 on) the page's (cv_tint, rgbpics.tint_argb: the RGB pages' colour, the Tone page's grey), in the
 * table and on the screen (GPISetPalette, as hb_spal), when they changed. Uses d0, d1, a0, a1. */
 .set CV_TINT0, 32
 .set CV_PAL0, 29                  /* 29, 30 blue, 32, 33 the graph's tints, 34..36 the Mix wheel's thirds */
 .set CV_PALN, 8
 .set CV_PALT, 0x614a5fe0 + 4 * CV_TINT0
cv_tset:
 mov (cv_palk),d0                 /* once: all our colors of this palette (CV_PAL0.., build.py) to the screen. The */
 cmp 0,d0                         /* camera sends the palette when the control panel or Picture Mode opens: on the SD */
 bne 2f                           /* card build that can be before our code is in (no blue, no wheel tints) */
 mov 1,d0
 mov d0,(cv_palk)
 mov CV_PAL0,d0
 mov CV_PALN,d1
 mov cv_lobj,a0
 mov 0x614a5fe0 + 4 * CV_PAL0,a1
 calls gpi_setpal
2:
 mov (cv_on),d0
 cmp 3,d0                         /* the Tone page: tints 3 */
 beq 1f
 cmp 1,d0
 bne 9f
 movbu (cv_c),d0
 cmp 3,d0
 bcc 9f
1:
 mov (cv_tk),d1
 cmp d1,d0
 beq 9f
 mov d0,(cv_tk)
 asl 3,d0
 mov cv_tint,a0
 add d0,a0
 mov (a0),d1
 mov d1,(CV_PALT)
 mov d1,(CV_PALT + 512)
 mov (4,a0),d1
 mov d1,(CV_PALT + 4)
 mov d1,(CV_PALT + 516)
 mov CV_TINT0,d0
 mov 2,d1
 mov cv_lobj,a0
 mov CV_PALT,a1
 calls gpi_setpal
9:
 ret [d2,d3,a2,a3],20
 .balign 4
cv_tk:                            /* the tints set, 0..3 (build.py sets red's) */
 .long 0
cv_palk:                          /* 1: our colors of the palette sent */
 .long 0
cv_lobj:                          /* the curve layer as GPISetPalette reads it: (72) -> the layer number (hb_lobj's) */
 .space 72
 .long cv_lnum
cv_lnum:
 .short CV_LAYER
 .balign 4
 .set CV_LAYER, 2

.section .ext12,"ax"
/* cv_draw: `call cv_draw,[d2,d3,a2,a3],128`: COLOR cv_k's three curves as a 300 x 300 OSD type-11 picture (the curve
 * layer's palette: white 14, black 2, grey 20, cv_col) at
 * CV_WRK + CW_ST, cv_desc's size and payload. Each column's span of the selected curve (lo / hi: this and the last
 * column's rows, 3 px) and each row's range of such columns (CW_XR), then row by row: the diagonal, the selected curve (white), its 5 points
 * (the selected one white, bigger: radius CV_RS, else CV_R), runs packed five 12-bit tokens a 64-bit word. Locals: (4) k, (8) c, (12) p,
 * (16) y / x, (20) write pointer, (24) / (28) the word being packed, (32) tokens in it, (36) channel, (40) last row,
 * (44) live[k], (48..59) points' rows (u16), (60) colour, (64) the row's x, (68) run start, (72) half width,
 * (76) flat, (80) r, (84) dy, (88) point i, (92) r^2, (96) (r - 2)^2, (100) the fill, (104) / (108) the end points'
 * columns. The RGB pages' tinted graph is a picture of its own (rgb_graph, cv_ic). */
 .set CV_PM, 12                   /* the picture's margin round the graph: the end points drawn whole (cv_box) */
 .set CV_R, 6                     /* a point's radius, the selected one's (menu-order: 5 / 8 were hard to see) */
 .set CV_RS, 9
 .set CV_PW, 300 + 2 * CV_PM
cv_draw:
 mov (cv_on),d0                   /* colour mix: the Mix page's picture (mx_pre, mx_line) */
 cmp 2,d0
 bne cvd_rgb
 call mx_pre,[d2,d3,a2,a3],20
 movbu (cv_c),d0
 mov d0,(8,sp)
 jmp cvd_st
cvd_rgb:
 mov (cv_on),d0                   /* the Tone page's made-up record (b5_dr -> cvd_go) */
 cmp 3,d0
 bne 2f
 jmp b5_dr
2:
 mov (cv_k),d0
 cmp 4,d0
 bcs 1f
 clr d0
1:
 mov d0,(4,sp)
 call cv_lk,[],0
 mov a0,(44,sp)
 movbu (cv_c),d0
 mov d0,(8,sp)
 movbu (cv_p),d0
 mov d0,(12,sp)
cvd_go:
 mov (8,sp),d0                    /* 1. the spans, the selected colour's only (the only curve drawn) */
 mov d0,(36,sp)
 mov (36,sp),d0
 mov d0,d1
 add d1,d1
 add d0,d1
 add d1,d1                        /* 6 ch */
 mov (44,sp),a0
 add d1,a0
 mov a0,a2
 mov 6,d1
 mov 1,d2                         /* flat? */
11:
 movbu (a2),d0
 cmp 0,d0
 beq 12f
 clr d2
12:
 inc a2
 add -1,d1
 bne 11b
 mov d2,(76,sp)
 cmp 0,d2
 bne 13f
 mov cv_pd,a1
 call cv_prm,[d2,d3,a2,a3],64
13:
 clr d0                           /* half width: 1 for the selected colour */
 mov (36,sp),d1
 mov (8,sp),d2
 cmp d1,d2
 bne 14f
 mov 1,d0
14:
 mov d0,(72,sp)
 clr d0
 mov d0,(108,sp)                  /* columns at 0 from the left */
 mov 300,d0
 mov d0,(104,sp)                  /* the first of the columns at 4095 to the right end (300: none) */
 clr d0
 mov d0,(16,sp)                   /* x */
 mov -1,d0
 mov d0,(40,sp)
 mov (36,sp),d0                   /* this channel's row ranges: all empty */
 mov 1200,d1
 mul d1,d0
 mov CV_WRK + CW_XR,a0
 add d0,a0
 mov 0x0000ffff,d0
 mov 300,d1
151:
 mov d0,(a0)
 add 4,a0
 add -1,d1
 bne 151b
15:
 mov (16,sp),d0
 mov 14024,d1
 mul d1,d0
 lsr 10,d0                        /* t = x 4095 / 299 */
 mov d0,d2
 mov (76,sp),d1
 cmp 0,d1
 bne 16f
 mov cv_pd,d1
 call cv_d,[d2,d3,a2,a3],44
 mov (cv_on),d1                   /* five-point curve: a step of 2 CV_STEP (cv_prm keeps values to -7..+7, so the */
 cmp 3,d1                         /* doubling is here and at the dots, not in the record: camera test c1, the ends */
 bne 163f                         /* stopped half way to their dots) */
 add d0,d0
163:
 add d0,d2
16:
 cmp 0,d2
 bge 161f
 clr d2
161:
 cmp 4095,d2
 ble 162f
 mov 4095,d2
162:
 mov (cv_on),d1                   /* the tone pages: the film's Blacks / Whites, as the camera applies them */
 cmp 3,d1
 bne 164f
 mov d2,d0
 call b5_map,[d2,d3],20
 mov d0,d2
164:
 mov (16,sp),d3                   /* the ends clipped to black / white: where the curve leaves them */
 cmp 0,d2
 bne 165f
 mov (108,sp),d1
 cmp d3,d1
 bne 167f
 inc d1
 mov d1,(108,sp)
 bra 167f
165:
 cmp 4095,d2
 beq 166f
 mov 300,d1
 mov d1,(104,sp)
 bra 167f
166:
 mov (104,sp),d1
 cmp 300,d1
 bcs 167f
 mov d3,(104,sp)
167:
 mov 4787,d1
 mul d1,d2
 lsr 16,d2
 mov 299,d0
 sub d2,d0                        /* this column's row */
 mov (40,sp),d1
 cmp 0,d1
 bge 17f
 mov d0,d1
17:
 mov d0,(40,sp)
 mov d0,d2                        /* lo = min - w, hi = max + w */
 mov d1,d3
 cmp d3,d2
 ble 18f
 mov d1,d2
 mov d0,d3
18:
 mov (72,sp),d1
 sub d1,d2
 add d1,d3
 cmp 0,d2
 bge 181f
 clr d2
181:
 cmp 299,d3
 ble 182f
 mov 299,d3
182:
 mov (36,sp),d0                   /* lo[ch][x], hi[ch][x] */
 mov 600,d1
 mul d1,d0
 mov (16,sp),d1
 add d1,d1
 add d1,d0
 mov CV_WRK + CW_LO,a0
 add d0,a0
 movhu d2,(a0)
 movhu d3,(CW_HI,a0)
 mov (36,sp),d0                   /* rows lo..hi: this x is in their range (x only grows) */
 mov 1200,d1
 mul d1,d0
 mov d2,d1
 asl2 d1
 add d1,d0
 mov CV_WRK + CW_XR,a0
 add d0,a0
 sub d2,d3
 inc d3
 mov (16,sp),d0
183:
 movhu (a0),d1
 cmp 300,d1
 bcs 184f
 movhu d0,(a0)
184:
 movhu d0,(2,a0)
 add 4,a0
 add -1,d3
 bne 183b
 mov (16,sp),d0
 inc d0
 mov d0,(16,sp)
 cmp 300,d0
 bcs 15b
 mov (108,sp),d0                  /* the end points' columns: black at the last column at 0, white at the first */
 add -1,d0                        /* at 4095 (cv_px 0 / 299 when the curve does not reach them) */
 bge 19f
 clr d0
19:
 mov d0,(cv_px)
 mov (104,sp),d0
 cmp 300,d0
 bcs 191f
 mov 299,d0
191:
 mov d0,(cv_px + 16)
 clr d2                           /* 2. the selected colour's points: rows (u16 at (48 + 2 i)) */
20:
 mov (8,sp),d0
 mov d0,d1
 add d1,d1
 add d0,d1
 add d1,d1
 add d2,d1
 cmp 0,d2
 beq 201f
 inc d1                           /* point -> value: 0, 2, 3, 4, 5 */
201:
 mov (44,sp),a0
 movbu (d1,a0),d0
 extb d0
 mov CV_STEP,d1
 mul d1,d0
 mov (cv_on),d1                   /* five-point curve: as the curve, 2 CV_STEP a step */
 cmp 3,d1
 bne 202f
 add d0,d0
202:
 mov d2,d1
 asl2 d1
 mov cv_h0,a0
 add d1,a0
 mov (a0),d1
 add d1,d0
 cmp 0,d0
 bge 21f
 clr d0
21:
 cmp 4095,d0
 ble 22f
 mov 4095,d0
22:
 mov (cv_on),d1                   /* the tone pages: as the curve */
 cmp 3,d1
 bne 23f
 call b5_map,[d2,d3],20
23:
 mov 4787,d1
 mul d1,d0
 lsr 16,d0
 mov 299,d1
 sub d0,d1
 mov sp,a0
 add 48,a0
 mov d2,d0
 add d0,d0
 movhu d1,(d0,a0)
 inc d2
 cmp 5,d2
 bcs 20b
cvd_st:
 mov CV_WRK + CW_ST,a0            /* 3. the stream: its header, then row by row */
 mov 0x0b000000 | (CV_PW - 1) << 12 | (CV_PW - 1),d0   /* CV_PW x CV_PW, type 11 */
 mov d0,(a0)
 add 4,a0
 mov a0,(cv_wp)
 clr d0
 mov d0,(cv_wn)
 mov -CV_PM,d0
 mov d0,(16,sp)                   /* y: the graph's rows 0..299 and the margin's */
30:
 mov (cv_wp),d0                   /* room for one more row (300 tokens at worst) */
 cmp CV_WRK + CW_END - 520,d0
 bcs 31f
 clr d0
 mov d0,(cv_desc + 12)            /* too big: nothing shown */
 jmp 99f
31:
 mov (16,sp),d0                   /* a margin row: clear, then the end points only */
 cmp 300,d0
 bcs 312f
 mov CV_WRK + CW_RP,a0
 call cv_clr,[],0
 mov (cv_on),d0
 cmp 2,d0
 bne 313f
 jmp cvd_enc
313:
 jmp 371f
312:
 mov CV_WRK + CW_RP,a0
 call cv_clr,[],0
 mov (cv_on),d0                   /* colour mix: its row instead */
 cmp 2,d0
 bne cvd_crv
 mov (16,sp),d0
 call mx_line,[d2,d3,a2,a3],20
 jmp cvd_enc
cvd_crv:
 mov CV_WRK + CW_ROW,a0           /* the diagonal */
 mov 299,d0
 mov (16,sp),d1
 sub d1,d0
 mov 20,d1
 movbu d1,(d0,a0)
 clr d3                           /* the curves: the other two, then the selected one */
33:
 cmp 2,d3                         /* one curve only (menu-order: the RGB page's other two hidden too) */
 beq 331f
 jmp cvd_37
331:
 mov (8,sp),d2                    /* the selected colour's, white */
 mov 14,d0
 mov d0,(60,sp)
 mov 600,d0
 mul d2,d0
 mov d0,d1
 add d1,d1
 mov CV_WRK + CW_LO,a1
 add d0,a1                        /* lo[ch] */
 mov (16,sp),d2                   /* y */
 mov d2,d0
 asl2 d0
 add d0,d1
 mov CV_WRK + CW_XR,a0
 add d1,a0
 movhu (a0),d0                    /* only columns xmin..xmax can hold this row */
 movhu (2,a0),d1
 cmp d0,d1
 bcs 37f
 sub d0,d1
 inc d1
 mov CV_WRK + CW_ROW,a0
 add d0,a0
 add d0,d0
 add d0,a1
35:
 movhu (a1),d0
 cmp d0,d2
 blt 36f
 movhu (CW_HI,a1),d0
 cmp d0,d2
 bgt 36f
 mov (60,sp),d0
 movbu d0,(a0)
36:
 inc a0
 add 2,a1
 add -1,d1
 bne 35b
37:
cvd_37:
 inc d3
 cmp 3,d3
 bcc 371f
 jmp 33b
371:
 clr d0                           /* the selected colour's points */
 mov d0,(88,sp)
40:
 mov (88,sp),d2
 mov sp,a0
 add 48,a0
 mov d2,d0
 add d0,d0
 movhu (d0,a0),d0
 mov (16,sp),d1
 sub d0,d1
 mov d1,(84,sp)                   /* dy */
 mov CV_R,d0                      /* r: CV_R, its fill grey; the selected point CV_RS, white (as the Tone page) */
 mov 20,d1
 mov (12,sp),d3
 cmp d3,d2
 bne 41f
 mov CV_RS,d0
 mov 14,d1
41:
 mov (cv_on),d3                   /* five-point curve: the two ends big and white, the three between small, grey */
 cmp 3,d3
 bne 411f
 mov CV_R,d0
 mov 20,d1
 movbu (b5_mk),d3                 /* the Tone page's selected point big (bit = point; b5_cd) */
 lsr d2,d3
 btst 1,d3
 beq 411f
 mov CV_RS,d0
 mov 14,d1
411:
 mov d1,(100,sp)
 mov d0,(80,sp)
 mov d0,d1
 mul d0,d1
 mov d1,(92,sp)                   /* r^2 */
 mov d0,d1
 add -2,d1
 mul d1,d1
 mov d1,(96,sp)                   /* (r - 2)^2 */
 mov (84,sp),d1
 cmp 0,d1
 bge 42f
 not d1
 inc d1
42:
 cmp d0,d1
 bgt 49f                          /* not on this row */
 mov d2,d1
 asl2 d1
 mov cv_px,a0
 add d1,a0
 mov (a0),d1
 mov d1,(64,sp)                   /* the point's column */
 mov d0,d3
 not d3
 inc d3                           /* dx = -r .. r */
43:
 mov (64,sp),d2
 add d3,d2
 cmp -CV_PM,d2
 blt 48f
 cmp 299 + CV_PM,d2
 bgt 48f
 mov d3,d0
 mul d3,d0
 mov (84,sp),d1
 mul d1,d1
 add d1,d0                        /* dx^2 + dy^2 */
 mov (92,sp),d1
 cmp d1,d0
 bgt 48f
 mov (96,sp),d1
 cmp d1,d0
 bgt 44f
 mov (100,sp),d1                  /* inside: the fill */
 bra 45f
44:
 mov 2,d1                         /* the ring: black */
45:
 mov CV_WRK + CW_ROW,a0
 movbu d1,(d2,a0)
48:
 inc d3
 mov (80,sp),d0
 cmp d0,d3
 ble 43b
49:
 mov (88,sp),d0
 inc d0
 mov d0,(88,sp)
 cmp 5,d0
 bcs 40b
cvd_enc:
 mov CV_WRK + CW_RP,a2            /* the picture's row's runs (<= 16, never past its end) as tokens */
 clr d3
50:
 mov a2,a0
 add d3,a0
 movbu (a0),d0
 cmp 0,d0
 beq 55f
 mov d3,d1                        /* 16 of one colour: one token, unrolled */
 add 16,d1
 cmp CV_PW,d1
 bgt 500f
 .irp k, 1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11, 12, 13, 14, 15
 movbu (\k,a0),d2
 cmp d0,d2
 bne 500f
 .endr
 mov d1,d3
 asl 4,d0
 or 15,d0
 call cv_tok,[d2,d3],12
 cmp CV_PW,d3
 bcs 50b
 bra 59f
500:
 mov d3,d1                        /* a1: the run's end at most */
 add 16,d1
 cmp CV_PW,d1
 ble 501f
 mov CV_PW,d1
501:
 mov a2,a1
 add d1,a1
51:
 inc a0
 cmp a1,a0
 bcc 52f
 movbu (a0),d2
 cmp d0,d2
 beq 51b
52:
 mov a0,d1
 mov a2,d2
 sub d2,d1                        /* the next run's start */
 mov d1,d2
 sub d3,d1
 mov d2,d3
 asl 4,d0
 add -1,d1
 or d1,d0
 call cv_tok,[d2,d3],12
 cmp CV_PW,d3
 bcs 50b
 bra 59f
55:                               /* colour 0: up to the next pixel of another colour (a0) or the row's end, word by */
 mov a2,a1                        /* word where aligned, then the same 16-pixel runs as above */
 add CV_PW,a1
56:
 inc a0
 cmp a1,a0
 bcc 58f
 mov a0,d1
 and 3,d1
 beq 57f
 movbu (a0),d1
 cmp 0,d1
 beq 56b
 bra 58f
57:
 mov (a0),d1
 cmp 0,d1
 bne 571f
 add 4,a0
 cmp a1,a0
 bcs 57b
 bra 58f
571:
 movbu (a0),d1
 cmp 0,d1
 bne 58f
 inc a0
 bra 571b
58:
 mov a0,d1
 mov a2,d2
 sub d2,d1
 mov d1,d2
 sub d3,d2                        /* d2 = the length, d3 = the next run's start */
 mov d1,d3
581:
 cmp 16,d2
 bcs 582f
 mov 15,d0
 call cv_tok,[d2,d3],12
 add -16,d2
 bra 581b
582:
 cmp 0,d2
 beq 583f
 mov d2,d0
 add -1,d0
 call cv_tok,[d2,d3],12
583:
 cmp CV_PW,d3
 bcs 50b
59:
 mov (16,sp),d0                   /* next row */
 inc d0
 mov d0,(16,sp)
 cmp 300 + CV_PM,d0
 bge 60f
 jmp 30b
60:
 mov (cv_wn),d0                   /* the last word, then the descriptor */
 cmp 0,d0
 beq 61f
 mov (cv_wp),a0
 mov (cv_wl),d0
 mov d0,(a0)
 mov (cv_wh),d0
 mov d0,(4,a0)
 add 8,a0
 mov a0,(cv_wp)
61:
 mov (cv_wp),d0
 add -(CV_WRK + CW_ST),d0
 mov d0,(cv_desc + 12)
 mov CV_WRK + CW_ST,d0
 mov d0,(cv_desc + 16)
99:
 ret [d2,d3,a2,a3],128

/* cv_clr: `call cv_clr,[],0`, a0 = the picture's row (cv_draw): CV_PW bytes and a little more 0, three
 * words a turn. Uses d0, d1, a0. */
 .set CV_CLRN, (CV_PW + 11) / 12
cv_clr:
 clr d0
 mov CV_CLRN,d1
1:
 mov d0,(a0)
 mov d0,(4,a0)
 mov d0,(8,a0)
 add 12,a0
 add -1,d1
 bne 1b
 retf [],0

/* cv_tok: `call cv_tok,[d2,d3],12`, d0 = a 12-bit token: packed five a 64-bit word (cv_wl / cv_wh, cv_wn of them),
 * the full word stored at cv_wp. Uses d0, d1, a0. */
cv_tok:
 mov (cv_wn),d1
 cmp 0,d1
 bne 1f
 mov d0,(cv_wl)
 clr d2
 mov d2,(cv_wh)
 bra 8f
1:
 cmp 1,d1
 bne 2f
 asl 12,d0
 mov (cv_wl),d2
 or d0,d2
 mov d2,(cv_wl)
 bra 8f
2:
 cmp 2,d1
 bne 3f
 mov d0,d2
 asl 24,d2
 mov (cv_wl),d3
 or d2,d3
 mov d3,(cv_wl)
 lsr 8,d0
 mov d0,(cv_wh)
 bra 8f
3:
 cmp 3,d1
 bne 4f
 asl 4,d0
 mov (cv_wh),d2
 or d0,d2
 mov d2,(cv_wh)
 bra 8f
4:
 asl 16,d0
 mov (cv_wh),d2
 or d0,d2
 mov (cv_wp),a0
 mov (cv_wl),d3
 mov d3,(a0)
 mov d2,(4,a0)
 add 8,a0
 mov a0,(cv_wp)
 mov -1,d1
8:
 inc d1
 mov d1,(cv_wn)
 ret [d2,d3],12

 .balign 4
cv_col:                           /* per colour: dim, bright. The curve layer has 32 colours, none red or blue (its
                                   * palette 0x614a5fe0): red = orange 6 / 4, green 8 / 9; test 2 (owner: "the line
                                   * isn't blue"): blue = 30 / 29, unused fillers made blue by build.py (31 fills
                                   * whole screens; 27..30 changed nothing on 29 screens in om-emu) */
 .byte 6, 4, 8, 9, 30, 29
 .balign 4
cv_px:                            /* the 5 points' columns and inputs (test 4: the grid's quarter lines) */
 .long 0, 75, 150, 224, 299
cv_h0:
 .long 0, 1024, 2048, 3072, 4095
cv_pd:
 .space 64
cv_on:
 .long 0
cv_sgn:                           /* test 7: 1 between RGB's right sign lookup and its second (drawn) lookup */
 .long 0
cv_gen:
 .long 0
cv_dgen:
 .long -1
cv_k:
 .long 0
cv_wp:
 .long 0
cv_wl:
 .long 0
cv_wh:
 .long 0
cv_wn:
 .long 0
cv_slot:
 .long cv_desc
cv_desc:                          /* format 14, CV_PW square (the camera's curve pictures are 300; cv_box); size and payload from cv_draw */
 .short 14, CV_PW, CV_PW, 8, 0, 0
 .long 0, 0, 0, 0
cv_c:
 .byte 0
cv_p:
 .byte 0
cv_okd:
 .byte 0
cv_rst:
 .byte 0
.section .ext11,"ax"                /* colour mix: the pictures moved here (ext12 is nearly full) */
 .balign 4
 .include "rgbpics.inc"
