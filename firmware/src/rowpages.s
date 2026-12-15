/* ================================================================== the row pages (feature/menu-order)
 * One row each for Halation (Strength + Radius), Film Grain (Strength + Size), Corrections (Vignette + Noise Filter) and
 * Glow / Clarity (one value), all its values on one page: the rows open the colour wheel screen as the Split toning
 * row does, on its Balance step's footing (the Highlights page with st_bal: no camera wheel, no "Color" / "Tint"
 * labels, no rear-dial mark; splitrow.s sp_case), and in the guide picture's place (680 x 120) card/mkrowpage.py's
 * page: the title (and a note), then two bars, each a slider or Off / On words.
 *  - The switches: the rows' panel cases are the wheel row's (build.py), their left cells and '*' their own as
 *    before; the update case mo_case_* notes the row and runs sp_case's body (sp_case1).
 *  - sp_sync puts the rows on page 6 with st_bal; st_bv / sp_all (the rear dial's read and write) go to mo_bv / mo_set
 *    there; st_l / st_r (the front dial) to mo_fl / mo_fr, then the camera's own cursor step for the refresh (the
 *    cursor is not shown on these pages); st_rd (the readout's picture) to pg_rd.
 * Values (rear dial / front dial): Halation Strength slot +30 (0..5) / Radius rz_eff / rz_wr (1 Tight, 0 = 2 Medium,
 * 3 Wide); Film Grain gs_eff / gs_wr (Strength 0..5 / Size 0..2); Vignette Correction slot +52 (0 On, 1 Off) /
 * Noise Filter, our bar NRB + k (-2 Off .. +1 High; read with sget, written with SetValue from the dial's own event,
 * never inside the rear dial's write); Glow / Clarity slot +49 (-5 Glow .. +5 Clarity, shown the other way) on both
 * dials, as the camera's own one-slider pages. */
.section .ext11,"ax"
.section .ext16,"ax"                /* the pages' tables and pool (~39 KB): section 4's gap (GX5), .ext11 has no room */
 .include "rowpage.inc"           /* PG_*, pg_pal, pg_bd, pg_t, pg_nm, pg_dg, pg_cs, pg_lt, pg_lg, pg_cmap, pg_pool */
.section .ext11,"ax"
 .balign 4
pg_key:                           /* what the page on screen shows (page << 8 | strength << 4 | second), -1 none */
 .long -1
pg_left:                          /* pg_row: the part's pixels left */
 .long 0
pgj_y:                            /* pg_join: the row in the band, the bar, its tables, cell count, caret, cell */
 .long 0
pgj_bar:
 .long 0
pgj_nm:
 .long 0
pgj_dg:
 .long 0
pgj_c:
 .long 0
pgj_n:
 .long 0
pgj_i:
 .long 0
pgj_cw:
 .long 0
pgj_k:
 .long 0
pgj_bd:                           /* pg_join: the bar's pg_bd entry */
 .long 0
mo_sv:                            /* mo_fd: the front dial's d0, d1, a0, a1 */
 .long 0, 0, 0, 0
mo_dir:                           /* mo_fd: -1 from st_l, 1 from st_r */
 .long 0
mo_slot:                          /* mo_fd / mo_set: COLOR k's slot */
 .long 0
mo_s:
 .long 0
mo_a1:                            /* mo_bv: tn_get's a1 */
 .long 0
mo_k:                             /* mo_fd: COLOR k */
 .long 0
pg_v:                             /* the page (mkrowpage.PAGES), the rear dial's value step, the front dial's */
 .byte 0, 0, 0, 0
 .balign 2

/* mo_case_* <- the column update's row switch 0x615510cc for HL_IT / GS_IT / VF_IT / GL_IT (build.py): sp_case for the row */
mo_case_h:
 mov HL_IT,d0
 jmp sp_case1
mo_case_g:
 mov GS_IT,d0
 jmp sp_case1
mo_case_v:
 mov VF_IT,d0
 jmp sp_case1
mo_case_l:
 mov GL_IT,d0
 jmp sp_case1

/* pg_nr: `call pg_nr,[d2,d3,a2,a3],20`, d0 = k -> d0 = COLOR k's Noise Filter (-2 Off .. +1 High; the camera's own
 * when the look keeps it), as the Noise Filter row read it (sl_gb: sl_slot, SL_VAL); 0 Std without a look. The stock
 * getter sget knows only the camera's ids: our NRB faults there (om-emu). Uses d1, a0, a1. */
pg_nr:
 add NRB,d0
 call sl_slot,[d2,d3,a2],16
 cmp 0,a0
 beq 1f
 SL_VAL
 ret [d2,d3,a2,a3],20
1:
 clr d0
 ret [d2,d3,a2,a3],20

/* pg_nset: `call pg_nset,[d2,d3,a2,a3],20`, d0 = k, d1 = value: SetValue(NRB + k, mode 0, value), as the Noise
 * Filter row's own strip wrote it (sl_set: slot +51). Only from a dial's own event (mo_fd), never inside a SetValue.
 * Uses d0, d1, a0, a1. */
pg_nset:
 add NRB,d0
 mov d0,(mo_s)
 mov d1,(mo_a1)
 call facade,[],4
 mov (a0),a2
 mov (4,a2),a2                    /* SetValue(id, mode 0, value) */
 mov (mo_a1),a1
 clr d1
 mov (mo_s),d0
 calls (a2)
 ret [d2,d3,a2,a3],20

/* mo_bv <- jmp from st_bv on the Balance footing of our rows (d3 = the item, a2 = P + 64k + 2): d0 = the value the
 * rear dial steps: Strength (0..5), Vignette Correction (0 Off, 1 On), Glow / Clarity as shown (-5 Clarity .. +5
 * Glow). Keeps a1 (tn_get's out). */
mo_bv:
 cmp HL_IT,d3
 bne 1f
 movbu (60,a2),d0                 /* slot +30 */
 bra 8f
1:
 cmp VF_IT,d3
 bne 2f
 movbu (82,a2),d0                 /* slot +52: 0 On (the camera's), 1 Off */
 cmp 0,d0
 beq 11f
 clr d0
 ret [],0
11:
 mov 1,d0
 ret [],0
2:
 cmp GL_IT,d3
 bne 3f
 movbu (79,a2),d0                 /* slot +49: -5 Glow .. +5 Clarity; shown + Glow */
 extb d0
 not d0
 inc d0
 ret [],0
3:
 mov a1,(mo_a1)
 mov a2,a0
 add 30,a0                        /* COLOR k's slot */
 add -4,sp
 call gs_eff,[d2,d3,a2],16        /* d0 strength, d1 size */
 add 4,sp
 mov (mo_a1),a1
8:
 cmp 6,d0
 bcs 9f
 mov 5,d0
9:
 ret [],0

/* mo_set <- jmp from sp_all (its frame; d1 the rear dial's new value, d3 = k, a2 = P) on our rows: the rear dial's
 * value <- d1 (mo_bv's range) -> d0 = 2 (st_tset: s_cur on st_boff, the refresh), out of range 1 (nothing). */
mo_set:
 mov d3,d0
 asl 6,d0
 add 32,d0
 mov d0,a3                        /* P offset of COLOR k's slot */
 movhu (hb_item),d0
 cmp VF_IT,d0
 bne 3f
 cmp 0,d1                         /* Correction: 0 Off, 1 On -> slot +52 = 1 Off, 0 On */
 blt 7f
 cmp 1,d1
 bgt 7f
 mov a3,d0
 add 52,d0
 mov d0,(st_boff)
 mov 1,d2
 sub d1,d2
 movbu d2,(d0,a2)
 bra 8f
3:
 cmp GL_IT,d0
 bne 4f
 cmp -5,d1                        /* Glow / Clarity as shown -> slot +49 = -value */
 blt 7f
 cmp 5,d1
 bgt 7f
 mov a3,d0
 add 49,d0
 mov d0,(st_boff)
 clr d2
 sub d1,d2
 movbu d2,(d0,a2)
 bra 8f
4:
 cmp 0,d1
 blt 7f
 cmp 5,d1
 bgt 7f
 movhu (hb_item),d0
 cmp HL_IT,d0
 bne 2f
 mov a3,d0
 add 30,d0
 mov d0,(st_boff)
 movbu d1,(d0,a2)
 bra 8f
2:
 mov d1,(mo_s)
 mov a3,a0
 add a2,a0
 mov a0,(mo_slot)
 add -4,sp
 call gs_eff,[d2,d3,a2],16        /* d1 the size kept */
 mov (mo_s),d0
 mov (mo_slot),a0
 call gs_wr,[d2,d3,a2],16
 add 4,sp
 mov a3,d0
 add 53,d0                        /* the level byte: s_cur's offset in the slot */
 mov d0,(st_boff)
8:
 mov 2,d0
 jmp sp_all8
7:
 mov 1,d0
 jmp sp_all8

/* mo_fl / mo_fr <- jmp from st_l / st_r on the Balance footing (every register as at entry): on our rows the front
 * dial steps the Radius / Size / Noise Filter, on Glow / Clarity (one slider) its value as the rear dial does, then
 * ed_l / ed_r (the cursor's step: the readout's refresh); on Split toning's Balance step nothing (d0 = 1). */
mo_fl:
 mov d0,(mo_sv)
 mov -1,d0
 bra mo_fd
mo_fr:
 mov d0,(mo_sv)
 mov 1,d0
mo_fd:
 mov d0,(mo_dir)
 mov d1,(mo_sv + 4)
 mov a0,(mo_sv + 8)
 mov a1,(mo_sv + 12)
 movhu (hb_item),d0
 cmp HL_IT,d0
 beq 1f
 cmp GS_IT,d0
 beq 1f
 cmp VF_IT,d0
 beq 1f
 cmp GL_IT,d0
 beq 1f
 mov 1,d0
 rets
1:
 movm [d2,d3,a2,a3],(sp)
 add -4,sp
 PVAL 8f
 movbu (EDK,a2),d0
 cmp 4,d0
 bcc 8f
 mov d0,(mo_k)
 movhu (hb_item),d1
 cmp VF_IT,d1
 bne 10f
 call pg_nr,[d2,d3,a2,a3],20      /* Noise Filter, written as its row's strip wrote it */
 mov (mo_dir),d1                  /* as Contrast's front dial: ed_l (its sub+1 in om-emu) steps down */
 add d1,d0
 cmp -2,d0
 bge 11f
 mov -2,d0
11:
 cmp 1,d0
 ble 12f
 mov 1,d0
12:
 mov d0,d1
 mov (mo_k),d0
 call pg_nset,[d2,d3,a2,a3],20
 bra 8f
10:
 asl 6,d0
 add a2,d0
 add 32,d0
 mov d0,a0
 mov d0,(mo_slot)
 movhu (hb_item),d0
 cmp GS_IT,d0
 beq 4f
 cmp GL_IT,d0
 bne 13f
 movbu (49,a0),d0                 /* Glow / Clarity: slot +49 = - the value shown, so the shown value + dir is */
 extb d0                          /* the slot - dir, -5..+5 */
 mov (mo_dir),d1
 sub d1,d0
 cmp -5,d0
 bge 14f
 mov -5,d0
14:
 cmp 5,d0
 ble 15f
 mov 5,d0
15:
 movbu (49,a0),d1                 /* at the end of the range: no write, no save, only the refresh */
 extb d1
 cmp d1,d0
 beq 8f
 movbu d0,(49,a0)
 bra 7f
13:
 call rz_eff,[d2,d3,a2],16        /* 0 (Medium, as built), 1 Tight, 2 Medium, 3 Wide */
 cmp 0,d0
 bne 2f
 mov 2,d0
2:
 mov (mo_dir),d1                  /* as Contrast's front dial: ed_l (its sub+1 in om-emu) steps down */
 add d1,d0
 cmp 1,d0
 bge 3f
 mov 1,d0
3:
 cmp 3,d0
 ble 31f
 mov 3,d0
31:
 cmp 2,d0                         /* Medium: stored as built (0) */
 bne 32f
 clr d0
32:
 mov (mo_slot),a0
 call rz_wr,[d2,d3,a2],16
 bra 7f
4:
 call gs_eff,[d2,d3,a2],16        /* d0 strength, d1 size 0..2 */
 mov d0,(mo_s)
 mov (mo_dir),d0
 add d0,d1
 cmp 0,d1
 bge 5f
 clr d1
5:
 cmp 2,d1
 ble 6f
 mov 2,d1
6:
 mov (mo_s),d0
 mov (mo_slot),a0
 call gs_wr,[d2,d3,a2],16
7:
 mov 1,d0
 movbu d0,(DIRTY,a2)              /* saved to the card at the next half-press */
8:
 add 4,sp
 movm (sp),[d2,d3,a2,a3]
 mov (mo_dir),d0
 cmp 0,d0
 blt 9f
 mov (mo_sv),d0
 mov (mo_sv + 4),d1
 mov (mo_sv + 8),a0
 mov (mo_sv + 12),a1
 jmp ed_r
9:
 mov (mo_sv),d0
 mov (mo_sv + 4),d1
 mov (mo_sv + 8),a0
 mov (mo_sv + 12),a1
 jmp ed_l

/* mo_def <- jmp from fl_isdef (its frame: `call fl_isdef,[d2,d3,a2],24`), d0 = HLB + k, GSB + k or VFB + k: the row's
 * '*' and Reset guide count both its values -> d0 1 when both are as built (Strength and Radius / Size, Vignette
 * and Noise Filter), else 0. */
mo_def:
 mov d0,(4,sp)
 call fl_isdef0,[d2,d3,a2],24
 cmp 0,d0
 beq 9f
 mov (4,sp),d0
 exthu d0
 mov d0,d1
 add -HLB,d1
 cmp 4,d1
 bcc 1f
 add RZB - HLB,d0
 bra 2f
1:
 mov d0,d1
 add -VFB,d1
 cmp 4,d1
 bcc 3f
 add NRB - VFB,d0                 /* Vignette Correction with Noise Filter (our bar id NRB + k) */
 bra 2f
3:
 add SZB - GSB,d0
2:
 call fl_isdef0,[d2,d3,a2],24
9:
 ret [d2,d3,a2],24

/* pg_rd <- jmp from st_rd on our rows (its frame: ST_F, (4..16) the caller's d0, d1, a0, a1; a2 = P): the page into
 * the stream buffer not on screen and GDESC, when something on it changed, as st_rd. */
pg_rd:
 mov (hb_b0),d0
 cmp 0,d0
 beq 9f
 mov (EMARK,a2),d0
 cmp EMAGIC,d0
 bne 9f
 movbu (EDK,a2),d0
 cmp 4,d0
 bcc 9f
 mov GDESC,a0                     /* the camera's 14 / 175 x 50 / 8 descriptor, or ours (HB_W x HB_PH) */
 movhu (a0),d1
 cmp 14,d1
 bne 9f
 movhu (2,a0),d1
 movhu (4,a0),d2
 cmp 175,d1
 bne 1f
 cmp 50,d2
 beq 3f
 bra 9f
1:
 cmp HB_W,d1
 bne 9f
 cmp HB_PH,d2
 bne 9f
3:
 movhu (6,a0),d1
 cmp 8,d1
 bne 9f
 mov (16,a0),d1                   /* holding the camera's guide, a picture of ours, GUIDES.BIN's or TONES.BIN's */
 cmp GSTOCK_P,d1
 beq 2f
 mov (hb_b0),d2
 cmp d2,d1
 beq 2f
 mov (hb_b1),d2
 cmp d2,d1
 beq 2f
 mov (tg_ptr),d2
 cmp 0,d2
 beq 1f
 mov d1,a1
 sub d2,a1
 cmp 16448,a1
 bcs 2f
1:
 mov (GPTR,a2),d2
 cmp 0,d2
 beq 9f
 mov d1,a1
 sub d2,a1
 cmp 24576,a1
 bcc 9f
2:
 asl 6,d0                         /* COLOR k's slot: P + 32 + 64k */
 mov a2,a0
 add d0,a0
 add 32,a0
 movhu (hb_item),d1
 cmp GS_IT,d1
 beq 5f
 cmp VF_IT,d1
 beq 52f
 cmp GL_IT,d1
 beq 54f
 clr d1
 movbu d1,(pg_v)
 movbu (30,a0),d0                 /* Halation Strength */
 cmp 6,d0
 bcs 3f
 mov 5,d0
3:
 movbu d0,(pg_v + 1)
 call rz_eff,[d2,d3,a2],16
 cmp 0,d0                         /* as built: Medium */
 bne 4f
 mov 2,d0
4:
 add -1,d0
 movbu d0,(pg_v + 2)
 bra 6f
5:
 mov 1,d0
 movbu d0,(pg_v)
 call gs_eff,[d2,d3,a2],16
 cmp 6,d0
 bcs 51f
 mov 5,d0
51:
 movbu d0,(pg_v + 1)
 movbu d1,(pg_v + 2)
 bra 6f
52:
 mov 2,d1                         /* Corrections: Vignette (slot +52: 0 On, 1 Off), Noise Filter + 2 (0 Off .. 3 High) */
 movbu d1,(pg_v)
 movbu (52,a0),d1
 mov 1,d2
 cmp 0,d1
 beq 53f
 clr d2
53:
 movbu d2,(pg_v + 1)
 movbu (EDK,a2),d0                /* k (d0 holds 64k here) */
 call pg_nr,[d2,d3,a2,a3],20
 add 2,d0
 cmp 4,d0
 bcs 531f
 mov 2,d0
531:
 movbu d0,(pg_v + 2)
 bra 6f
54:
 mov 3,d1                         /* Glow / Clarity: as shown (- slot +49) + 5 */
 movbu d1,(pg_v)
 movbu (49,a0),d0
 extb d0
 mov 5,d1
 sub d0,d1
 cmp 11,d1
 bcs 55f
 mov 5,d1
55:
 movbu d1,(pg_v + 1)
 clr d1
 movbu d1,(pg_v + 2)
6:
 movbu (pg_v),d3                  /* the key */
 asl 8,d3
 movbu (pg_v + 1),d0
 asl 4,d0
 or d0,d3
 movbu (pg_v + 2),d0
 or d0,d3
 mov d3,(20,sp)
 mov (pg_key),d0                  /* nothing changed and the page on screen: done */
 cmp d0,d3
 bne 7f
 mov GDESC,a0
 mov (16,a0),d0
 mov (hb_cur),d1
 cmp d0,d1
 beq 9f
7:
 mov (hb_cur),d0                  /* the buffer not on screen */
 mov (hb_b0),a1
 cmp a1,d0
 bne 8f
 mov (hb_b1),a1
8:
 call pg_join,[d2,d3,a2,a3],64    /* a1 = the buffer -> d0 = the stream's length */
 mov GDESC,a0
 mov HB_W,d1
 movhu d1,(2,a0)
 mov HB_PH,d1
 movhu d1,(4,a0)
 mov d0,(12,a0)
 mov a1,(16,a0)
 mov a1,(hb_cur)
 mov (20,sp),d0
 mov d0,(pg_key)
 mov -1,d0                        /* the two bars' pictures and colours are gone */
 mov d0,(hb_key)
 mov d0,(st_key)
 call pg_spal,[d2,d3,a2,a3],20
 call hv_off,[],0                 /* no bar colours on a row page (hvbars.s) */
9:
 mov (4,sp),d0
 mov (8,sp),d1
 mov (12,sp),a0
 mov (16,sp),a1
 ret [d2,d3,a2,a3],ST_F

/* pg_spal: `call pg_spal,[d2,d3,a2,a3],20`: the page's scale colours (pg_pal, by pg_key) into palette 62's entries 108..116, in its
 * table and on the screen (GPISetPalette), as hb_spal. Uses d0, d1, a0, a1, mdr. */
pg_spal:
 mov pg_pal,a0
 movbu (pg_key + 1),d0            /* the page (pg_key's bits 8..15): its PG_NPAL colours */
 mov PG_NPAL * 4,d1
 mul d1,d0
 add d0,a0
 mov HB_PALT,a1
 clr d1
1:
 mov (d1,a0),d0
 mov d0,(d1,a1)
 add 4,d1
 cmp PG_NPAL * 4,d1
 bne 1b
 mov HB_SLOT0,d0
 mov PG_NPAL,d1
 mov hb_lobj,a0
 mov HB_PALT,a1
 calls gpi_setpal
 ret [d2,d3,a2,a3],20

/* pg_row: `call pg_row,[],0`, d0 = a part's first token in pg_pool (9 bits: pg_cmap code << 4 | run - 1), d1 = its
 * width: as bar_row (hbar.s) on our pool. Uses d0, d1, a0, a1 (HB_PUT: d2, d3, a2, a3). */
pg_row:
 mov d1,(pg_left)
 mov d0,d1
 asl 3,d0
 add d1,d0
 mov d0,a0
1:
 mov a0,d0
 lsr 3,d0
 add pg_pool,d0
 mov d0,a1
 movbu (a1),d0
 movbu (1,a1),d1
 asl 8,d1
 or d1,d0
 mov a0,d1
 and 7,d1
 lsr d1,d0
 and 0x1ff,d0
 mov d0,d1
 and 15,d1
 lsr 4,d0
 add pg_cmap,d0
 mov d0,a1
 movbu (a1),d0
 asl 4,d0
 or d1,d0
 inc d1
 mov d1,a1
 HB_PUT
 mov (pg_left),d1
 mov a1,d0
 sub d0,d1
 mov d1,(pg_left)
 add 9,a0
 cmp 0,d1
 bne 1b
 retf [],0

/* pg_join: `call pg_join,[d2,d3,a2,a3],64`, a1 = a stream buffer (HB_BUF bytes): pg_v's page as mkrowpage.stream ->
 * d0 = its length; a1 kept. Locals (40) the buffer. */
pg_join:
 mov a1,(40,sp)
 mov HB_HDR,d0                    /* HB_W x HB_PH, type 11 */
 mov d0,(a1)
 mov a1,a3
 add 4,a3
 clr d2
 clr d3
 mov 0,a2
 clr d0                           /* the title band */
 mov d0,(pgj_y)
1:
 movbu (pg_v),d1
 mov PG_TH,d0
 mul d1,d0
 mov (pgj_y),d1
 add d1,d0
 add d0,d0
 add pg_t,d0
 mov d0,a0
 movhu (a0),d0
 mov HB_W,d1
 call pg_row,[],0
 mov (pgj_y),d0
 inc d0
 mov d0,(pgj_y)
 cmp PG_TH,d0
 bne 1b
 clr d0
 mov d0,(pgj_bar)
2:                                /* a bar (pg_bd, mkrowpage.inc: name, steps, cells, cell width, value base, lead, trail, value) */
 movbu (pg_v),d0
 add d0,d0
 mov (pgj_bar),d1
 add d1,d0
 asl 5,d0
 add pg_bd,d0
 mov d0,a0
 mov a0,(pgj_bd)
 movhu (2,a0),d0                  /* steps; 0: the legend, PG_BH full-width rows */
 cmp 0,d0
 bne 3f
 movhu (a0),d0
 add d0,d0
 add pg_lg,d0
 mov d0,(pgj_c)
 clr d0
 mov d0,(pgj_y)
21:
 mov (pgj_y),d0
 add d0,d0
 mov (pgj_c),a0
 movhu (d0,a0),d0
 mov HB_W,d1
 call pg_row,[],0
 mov (pgj_y),d0
 inc d0
 mov d0,(pgj_y)
 cmp PG_BH,d0
 bne 21b
 bra 7f
3:
 mov d0,(pgj_n)
 movhu (18,a0),d0                 /* the value this bar shows: the rear dial's (pg_v + 1) or the front's (+ 2) */
 add pg_v + 1,d0
 mov d0,a1
 movbu (a1),d0
 mov (pgj_n),d1
 cmp d1,d0
 bcs 31f
 add -1,d1
 mov d1,d0
31:
 mov d0,(pgj_i)
 movhu (a0),d1                    /* the name part */
 mov PG_BH * 2,d0
 mul d0,d1
 add pg_nm,d1
 mov d1,(pgj_nm)
 movhu (8,a0),d1                  /* the value part: base + step, or blank */
 cmp 0xffff,d1
 bne 32f
 mov PG_DGB,d1
 bra 33f
32:
 mov (pgj_i),d0
 add d0,d1
33:
 mov PG_BH * 2,d0
 mul d0,d1
 add pg_dg,d1
 mov d1,(pgj_dg)
 movhu (4,a0),d0                  /* the set's cells: pg_cs + set offset halfwords */
 add d0,d0
 add pg_cs,d0
 mov d0,(pgj_c)
 movhu (6,a0),d1
 mov d1,(pgj_cw)
 clr d0
 mov d0,(pgj_y)
5:                                /* a row: name, value, filler */
 mov (pgj_y),d0
 add d0,d0
 mov (pgj_nm),a0
 movhu (d0,a0),d0
 mov PG_NW,d1
 call pg_row,[],0
 mov (pgj_y),d0
 add d0,d0
 mov (pgj_dg),a0
 movhu (d0,a0),d0
 mov PG_DW,d1
 call pg_row,[],0
 mov (pgj_bd),a0                  /* the lead: the filler and the slider's - */
 movhu (10,a0),d0
 mov (pgj_y),d1
 add d1,d0
 add d0,d0
 add pg_lt,d0
 mov d0,a1
 movhu (a1),d0
 movhu (12,a0),d1
 call pg_row,[],0
 clr d0
 mov d0,(pgj_k)
6:                                /* the cells: cell k's part, selected (the knob, the word's box) on cell i */
 mov (pgj_k),d0
 mov (pgj_i),d1
 cmp d0,d1
 bne 61f
 mov 1,d1
 bra 62f
61:
 clr d1
62:
 add d0,d0
 add d1,d0
 mov PG_BH,d1
 mul d1,d0
 mov (pgj_y),d1
 add d1,d0
 add d0,d0
 mov (pgj_c),a0
 movhu (d0,a0),d0
 mov (pgj_cw),d1
 call pg_row,[],0
 mov (pgj_k),d0
 inc d0
 mov d0,(pgj_k)
 mov (pgj_n),d1
 cmp d1,d0
 bne 6b
 mov (pgj_bd),a0                  /* the trail: the slider's +, the ground to the picture's width */
 movhu (14,a0),d0
 mov (pgj_y),d1
 add d1,d0
 add d0,d0
 add pg_lt,d0
 mov d0,a1
 movhu (a1),d0
 movhu (16,a0),d1
 call pg_row,[],0
 mov (pgj_y),d0
 inc d0
 mov d0,(pgj_y)
 cmp PG_BH,d0
 bne 5b
7:
 mov (pgj_bar),d0
 inc d0
 mov d0,(pgj_bar)
 cmp 2,d0
 bne 2b
50:                               /* zero tokens to the end of the word */
 cmp 0,a2
 beq 60f
 add 12,d3
 add 1,a2
 cmp 5,a2
 bne 51f
 mov 0,a2
 add 4,d3
51:
 cmp 8,d3
 bcs 50b
 movbu d2,(a3)
 inc a3
 lsr 8,d2
 add -8,d3
 bra 51b
60:
 mov (40,sp),a1
 mov a3,d0
 mov a1,d1
 sub d1,d0
 ret [d2,d3,a2,a3],64
