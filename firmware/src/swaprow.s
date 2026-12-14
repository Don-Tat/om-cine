/* Channel Swap (2026-12-09): a row on COLOR 1-4 that swaps the colour channels, for infrared-film looks.
 * A choice row after Border: Off / R-G / G-B / R-B / GBR / BRG, per COLOR and so per film. The colour mix hook
 * (colourmix.inc mx_go, photos only, as the mix) takes the camera's colours with two channels swapped (or the three
 * turned round) before our mix: ours = Mix x P, P[i][p[i]] = 1, so output channel i is the input channel p[i].
 *   1 R-G p = 1,0,2   2 G-B p = 0,2,1   3 R-B p = 2,1,0   4 GBR p = 1,2,0   5 BRG p = 2,0,1
 * Storage: the curves record's flags byte (cv_ram live[k] +24) bits 3..5 (unused before; bit 7 = the flags are set),
 * so the swap goes wherever COLOR k's curves and mix go (EDITS records, the per-mode sets, the record in M). Written
 * through ck_fl so the other flags stay as they were. Firmware without this row ignores bits 3..5.
 * Ids: SW_IT 5374 (the Film Rolls row's old id; that row is not in this build), bars SWB + k (class 18), strings
 * ST_SWT .. ST_SWS + 5. Code in .ext16 (section 4's GX5-proven gap). Debug log: NOW's "Channel Swap on COLOR 1-4". */
 .section .ext16,"ax"
 .balign 4
sw_tab:                           /* picture mode -> the row's bar id (as nr_tab) */
 .long 54, SWB, 55, SWB + 1, 56, SWB + 2, 64, SWB + 3
sw_title:
 .short 4, ST_SWT
 .long 0x6154b480
sw_l0:                            /* the title with its value */
 OPT 0, 4, ST_SW0
 OPT 1, 4, ST_SW0 + 1
 OPT 2, 4, ST_SW0 + 2
 OPT 3, 4, ST_SW0 + 3
 OPT 4, 4, ST_SW0 + 4
 OPT 5, 4, ST_SW0 + 5
sw_l1:                            /* the left column: an icon over the word (menu-order; mkicons swap_cell, type 3: the
                                   * pictures that were Halation Radius's, its row out of the list) */
 OPT 0, 3, IC_RZ0
 OPT 1, 3, IC_RZ0 + 1
 OPT 2, 3, IC_RZ0 + 2
 OPT 3, 3, IC_RZ0 + 3
 OPT 4, 3, IC_RZS
 OPT 5, 3, IC_RZS + 1
sw_l2:                            /* the strip: the same words */
 OPT 0, 4, ST_SWS
 OPT 1, 4, ST_SWS + 1
 OPT 2, 4, ST_SWS + 2
 OPT 3, 4, ST_SWS + 3
 OPT 4, 4, ST_SWS + 4
 OPT 5, 4, ST_SWS + 5
sw_strs:
 .long swt_str, sw0_str, sw1_str, sw2_str, sw3_str, sw4_str, sw5_str, sws0_str, sws1_str, sws2_str, sws3_str
 .long sws4_str, sws5_str
sw_perms:                         /* p for swap 1..5 */
 .byte 1, 0, 2, 0, 2, 1, 2, 1, 0, 1, 2, 0, 2, 0, 1
 .balign 2
swt_str:                          /* "Channel Swap" */
 .short 67, 104, 97, 110, 110, 101, 108, 32, 83, 119, 97, 112, 0
sw0_str:                          /* "Channel Swap: Off" */
 .short 67, 104, 97, 110, 110, 101, 108, 32, 83, 119, 97, 112, 58, 32, 79, 102, 102, 0
sw1_str:                          /* "Channel Swap: R-G" */
 .short 67, 104, 97, 110, 110, 101, 108, 32, 83, 119, 97, 112, 58, 32, 82, 45, 71, 0
sw2_str:                          /* "Channel Swap: G-B" */
 .short 67, 104, 97, 110, 110, 101, 108, 32, 83, 119, 97, 112, 58, 32, 71, 45, 66, 0
sw3_str:                          /* "Channel Swap: R-B" */
 .short 67, 104, 97, 110, 110, 101, 108, 32, 83, 119, 97, 112, 58, 32, 82, 45, 66, 0
sw4_str:                          /* "Channel Swap: GBR" */
 .short 67, 104, 97, 110, 110, 101, 108, 32, 83, 119, 97, 112, 58, 32, 71, 66, 82, 0
sw5_str:                          /* "Channel Swap: BRG" */
 .short 67, 104, 97, 110, 110, 101, 108, 32, 83, 119, 97, 112, 58, 32, 66, 82, 71, 0
sws0_str:                         /* "Off" */
 .short 79, 102, 102, 0
sws1_str:                         /* "R-G" */
 .short 82, 45, 71, 0
sws2_str:                         /* "G-B" */
 .short 71, 45, 66, 0
sws3_str:                         /* "R-B" */
 .short 82, 45, 66, 0
sws4_str:                         /* "GBR" */
 .short 71, 66, 82, 0
sws5_str:                         /* "BRG" */
 .short 66, 82, 71, 0
 .balign 2

/* sw_str <- jmp from st_get (its frame: ret [d2],8), d0 = ST_SWT .. ST_SWS + 5 -> a0 the UTF-16 string. */
sw_str:
 mov d0,d2
 add -ST_SWT,d2
 asl2 d2
 mov sw_strs,a0
 add d2,a0
 mov (a0),a0
 ret [d2],8

/* sw_lc <- jmp from gr_lc (same frame), d0 = SW_IT: sw_tab, 4 entries. */
sw_lc:
 mov sw_tab,a3
 mov 4,d2
 jmp lc_back

/* Row-switch cases (build.py sw_add, as Noise Filter's): the choice row's id is ours, SWB + k. */
 CHC sw_a, SWB, cha_back
 CHC sw_b, SWB, chb_back
 CHC sw_c, SWB, chc_back
 CHC sw_d, SWB, chd_back
 CHC sw_f, SWB, chf_back
lc_sw:                            /* row switch 0x6155124c (the left column's cell): as lc_nr */
 mov SW_IT,d2
 jmp lc_go

/* sw_fa: `call sw_fa,[d2,d3,a2],16`, a1 = COLOR k's slot (P + 32 + 64k) -> a0 = &flags (cv_ram live[k] +24), or 0.
 * Uses d0, d1, a0. */
sw_fa:
 call gs_ga,[d2,d3,a2],16
 cmp 0,a0
 beq 9f
 add -1,a0
9:
 ret [d2,d3,a2],16

/* sw_eff: `call sw_eff,[d2,d3,a2],16`, a0 = COLOR k's slot -> d0 its swap 0..5 (0 also with no settings block).
 * Uses d0, d1, a0, a1 (keeps a3). */
sw_eff:
 mov a0,a1
 call sw_fa,[d2,d3,a2],16
 clr d0
 cmp 0,a0
 beq 9f
 movbu (a0),d1
 call sw_of,[],0
9:
 ret [d2,d3,a2],16

/* sw_of: `call sw_of,[],0`, d1 = a flags byte -> d0 its swap 0..5 (0 when the flags are not set or out of range).
 * Uses d0. */
sw_of:
 clr d0
 btst 0x80,d1
 beq 9f
 mov d1,d0
 lsr 3,d0
 and 7,d0
 cmp 6,d0
 bcs 9f
 clr d0
9:
 ret [],0

/* sw_row: `call sw_row,[d2,d3,a2,a3],40` from sl_set0 (class 18), d1 the new value, d2 = P + 64k -> d1 0 stored, 1 out
 * of range. Keeps d0, a0, a1 (s_dirty reads them) and a2. Locals (4) d0, (8) a0, (12) a1. */
sw_row:
 mov d0,(4,sp)
 mov a0,(8,sp)
 mov a1,(12,sp)
 cmp 6,d1
 bcc 8f
 mov d1,d3
 mov d2,a1
 add 32,a1
 call sw_fa,[d2,d3,a2],16
 cmp 0,a0
 beq 7f
 mov a0,a2
 add -24,a2                       /* the slot (ck_fl: its flags, set) */
 call ck_fl,[d2],8
 and 0xc7,d0
 movbu (ck_have),d1               /* Channel Swap: with CURVES.BIN the mix (and so the swap) is the user's own from
                                     now on, as ck_own; the Mix row's reset makes both follow the film again */
 cmp 0,d1
 beq 6f
 and 0xfd,d0
6:
 asl 3,d3
 or d3,d0
 movbu d0,(24,a2)
7:
 clr d1
 bra 9f
8:
 mov 1,d1
9:
 mov (4,sp),d0
 mov (8,sp),a0
 mov (12,sp),a1
 ret [d2,d3,a2,a3],40

/* sw_def: `call sw_def,[d2,d3,a2],16` (fl_isdef: the row's '*' and Reset guide), d0 = SWB + k, a2 = P -> d0 1 when
 * the row is its film's own swap (Channel Swap: CURVES.BIN's, Off without one), else 0. */
sw_def:
 exthu d0
 add -SWB,d0
 mov d0,d3
 asl 6,d0
 add 32,d0
 mov a2,a0
 add d0,a0
 call sw_eff,[d2,d3,a2],16
 mov d0,d2
 mov d3,d0
 call ck_bik,[],4
 movbu (25,a0),d0
 cmp d0,d2
 beq 1f
 clr d0
 ret [d2,d3,a2],16
1:
 mov 1,d0
 ret [d2,d3,a2],16

/* sw_any: `call sw_any,[d2],8` (mx_go, in place of mx_any) -> d0 != 0 when any COLOR has a mix or a swap. Uses d0, d1,
 * a0, a1. */
sw_any:
 call mx_any,[d2],8
 mov cv_ram + CV_LV + 24,a1
 mov 4,d1
1:
 movbu (a1),d2
 btst 0x80,d2
 beq 2f
 and 0x38,d2
 or d2,d0
2:
 add CV_ESZ,a1
 add -1,d1
 bne 1b
 ret [d2],8

/* sw_perm: `call sw_perm,[d2,d3,a2,a3],56` (mx_go, ours built), a0 = ours (3 x 3 s16, row-major), d0 = swap 1..5 ->
 * ours = ours x P: column j moves to column p[j]. Locals (4..21) a copy. Uses d0, d1, a0, a1, MDR. */
sw_perm:
 mov a0,a2
 mov sw_perms - 3,a3
 mov d0,d1
 add d0,d0
 add d1,d0
 add d0,a3                        /* p */
 mov sp,a1
 add 4,a1
 mov 9,d1
1:
 movhu (a0),d0
 movhu d0,(a1)
 add 2,a0
 add 2,a1
 add -1,d1
 bne 1b
 clr d2                           /* j */
2:
 mov a3,a0
 add d2,a0
 movbu (a0),d3
 add d3,d3                        /* 2 p[j] */
 mov d2,d0
 add d0,d0
 add 4,d0
 mov sp,a0
 add d0,a0                        /* copy[0][j] */
 mov a2,a1
 add d3,a1                        /* ours[0][p[j]] */
 mov 3,d1
3:
 movhu (a0),d0
 movhu d0,(a1)
 add 6,a0
 add 6,a1
 add -1,d1
 bne 3b
 inc d2
 cmp 3,d2
 bcs 2b
 ret [d2,d3,a2,a3],56

/* lg_swn: `call lg_swn,[d2,d3,a2,a3],24`: NOW's "Channel Swap on COLOR 1-4: Off, R-G, ..." (sw_eff). */
lg_swn:
 LGS lg_sw0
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
 call sw_eff,[d2,d3,a2],16
 mov lg_sww,a0
 call lg_nth,[],0
 call lg_s,[],0
 inc d3
 cmp 4,d3
 bcs 1b
9:
 ret [d2,d3,a2,a3],24
lg_sw0:
 .asciz "\r\nChannel Swap on COLOR 1-4: "
lg_sww:
 .ascii "Off\000R-G\000G-B\000R-B\000GBR\000BRG\000"
 .balign 4
