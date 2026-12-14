/* ---- Dial Swap (feature/dial-swap, 2026-12-07; research/NOTES.md "Dial Swap"). A Button Function choice, "Dial Swap"
 * (code DS_CODE), that does what the Fn lever does in its mode1: the front and rear dials take the jobs set for lever
 * position 2 in Custom Menu > Dial Function (per shooting mode), and a second press gives them back the position-1
 * jobs. Owner (2026-12-07): "the swap should be switching as in mode 1"; built on v0.41-beta8.
 *
 * CHANGES STOCK BEHAVIOUR only while a button is set to Dial Swap and has been pressed: the dials' jobs (as mode1's
 * lever would set them). Nothing changes for a camera with no button set to it.
 *
 * - The camera picks the dial jobs in one place for every dial turn and for the shooting screen's dial marks (▼ / ◠ over
 *   the values the dials set): 0x610835de, called only from 0x610834f4 (0x61083554). It returns one of four tables,
 *   position 1 / 2 x front / rear; position 2 only with Fn Lever Function mode1 (534 = 8) and the lever on 2.
 *   ds_res takes its answer and, while Dial Swap is on, gives the other position's table of the same dial. The
 *   second reader of those tables, 0x6108369f (exposure compensation's dial set-up, one caller 0x6109fca9), picks the
 *   position the same way: ds_sel.
 * - The shooting screen's dial marks (▼ / ◠, and which values show) do not ask 0x610835de: three of its builders
 *   pick the position-1 or position-2 Dial Function settings themselves, each with the same test (Fn Lever Function
 *   4 or 0, the lever on 1, or 0x61246c97 = 1 -> position 1): 0x6124433d, 0x61244ae3, 0x61245084 (the only screen
 *   code that reads both 534 / 1326 and the lever). ds_m1 / ds_m2 / ds_m3 make the same test (ds_pos2) and flip it
 *   while Dial Swap is on. The dial jobs the screen keeps (which values show, e.g. the exposure bar) come from its
 *   state filler 0x6122d04b, one block per shooting mode with the same test (and its own "lever does nothing" flag
 *   d3): ds_f1 .. ds_f9 (ds_fpos). After a press, ds_press sends the screen what a lever move sends it (the lever handler's
 *   0x6108c7b0..0x6108c7c9: the object 0x612fcefd's +536 with the lever's position, read as the handler reads it),
 *   so the screen is drawn again at once.
 * - So with the lever in mode1 the button flips whatever the lever chose; with mode2 or Off (where the lever never
 *   picks position 2) the button alone switches between the two sets.
 * - The lever wins: any lever move ends a swap (fnlever.s fnl_flip, and fnl_mv for a move its hook missed), so the
 *   dials are always what the lever position says after a flip. The two cannot drift apart: the button keeps only
 *   "flipped or not", never a position.
 * - Not kept over power-off: every power-on starts unswapped (ds_on is in loaded RAM, 0 at start).
 * - The press: the button dispatcher 0x61083022 (research/BUTTONS.md "Press pipeline") reads the button's function
 *   code; ds_val answers DS_CODE itself (action 0, nothing else runs) and the function table is not asked. The key
 *   event is kept by ds_k1 at the dispatcher's start. A toggle only for a press (phase 0 in the key table 0x612f3100)
 *   from the key handler (the dispatcher's caller 0x61084dc4), at most one per 250 ms: one press reaches the dispatcher
 *   twice, and other callers only ask what a button does (seen on a camera with an earlier button test).
 * - The menu: build.py dial_swap_menu adds DS_CODE, just after Off (every stock entry keeps its place), to every
 *   Button Function list (stills: Fn, the other function buttons, L-Fn, Delete, ▲ ◀ ▶ ▼; movie: the same rows but
 *   the arrow pad's two small lists), with our name and help line (ds_str) and the row's value picture (ds_ic), all
 *   in copies in ds_buf.
 * - The debug log: "Dial Swap: on|off, presses N, ended by the lever M, other callers K". */
 .set DS_CODE, 3990               /* our function code (no stock table holds it; the dial rows use 3800 / 3900 + n) */
 .set DS_KTAB, 0x612f3100         /* key events: 259 x {event, key, phase (0 the press), group mask, code} */
 .set DS_KN, 259
 .set DS_KCALL, 0x61084dc4        /* the key handler's call of the dispatcher (its return address): a real press */
 .set DS_DEB, 250000              /* one toggle per 250 ms */
 .set DS_TF1, 0x612f2788          /* the dial-job tables: front / rear, position 1 / 2 (12 B {mode, code, setting}) */
 .set DS_TR1, 0x612f2800
 .set DS_TF2, 0x612f2878
 .set DS_TR2, 0x612f28f0
 .set DS_LEVH, 0x612fcee9         /* the lever handler's lever object (0x6108c63b): its +236 = the position */
 .set DS_LEVN, 0x612fcefd         /* the object the handler tells of a move (0x6108c7b0), +536 */
 .set DS_ST0, 0x7d00              /* our strings: the name, the help line (ds_str; the camera's own ids end far below) */
 .set DS_IC, 0x7d00               /* the row's value picture "Dial Swap" (ds_ic; build.py dial_swap_menu draws it) */
                                  /* DS_K1F .. DS_S2, DS_LEVO, DS_MKQ, DS_M1A .. DS_M3B, DS_OBJ, DS_F_xxxx: editor.ld */

.section .hook_dsk,"ax"
 jmp ds_k1                         /* stock 0x61083040: mov d3,d0; call 0x610830c9,[d2,d3,a2,a3],20 (6 bytes) */
 .byte 0xcb
.section .hook_dsv,"ax"
 jmp ds_val                        /* stock 0x61083052: mov d0,d2; mov d3,d0; call 0x610831c2,[d2,d3],8 (7 bytes) */
 .byte 0xcb, 0xcb
.section .hook_dsr,"ax"
 jmp ds_res                        /* stock 0x61083554: call 0x610835de,[d2,d3,a2,a3],28; mov a0,a2 (6 bytes) */
 .byte 0xcb
.section .hook_dss,"ax"
 jmp ds_sel                        /* stock 0x610836d8: cmp 8,d0; beq +5; jmp 0x6108376c (7 bytes) */
 .byte 0xcb, 0xcb
.section .hook_dm1,"ax"
 jmp ds_m1                         /* stock 0x6124433d: mov (68,sp),d0; cmp 4,d0; beq 0x61244369 (6 bytes) */
 .byte 0xcb
.section .hook_dm2,"ax"
 jmp ds_m2                         /* stock 0x61244ae3: mov (68,sp),d0; cmp 4,d0; beq 0x61244b0f (6 bytes) */
 .byte 0xcb
.section .hook_dm3,"ax"
 jmp ds_m3                         /* stock 0x61245084: mov (156,sp),d0; cmp 4,d0; beq 0x612450b2 (6 bytes) */
 .byte 0xcb
.section .hook_df1,"ax"
 jmp ds_f1                         /* stock 0x6122d5b9: mov (68,sp),d0; cmp 4,d0; beq +6 (6 bytes) */
 .byte 0xcb
.section .hook_df2,"ax"
 jmp ds_f2                         /* stock 0x6122d67c: mov (68,sp),d0; cmp 4,d0; beq +6 (6 bytes) */
 .byte 0xcb
.section .hook_df3,"ax"
 jmp ds_f3                         /* stock 0x6122d73f: mov (68,sp),d0; cmp 4,d0; beq +6 (6 bytes) */
 .byte 0xcb
.section .hook_df4,"ax"
 jmp ds_f4                         /* stock 0x6122d802: mov (68,sp),d0; cmp 4,d0; beq +6 (6 bytes) */
 .byte 0xcb
.section .hook_df5,"ax"
 jmp ds_f5                         /* stock 0x6122d8c5: mov (44,sp),d0; cmp 4,d0; beq +6 (6 bytes) */
 .byte 0xcb
.section .hook_df6,"ax"
 jmp ds_f6                         /* stock 0x6122d986: mov (44,sp),d0; cmp 4,d0; beq +6 (6 bytes) */
 .byte 0xcb
.section .hook_df7,"ax"
 jmp ds_f7                         /* stock 0x6122da47: mov (44,sp),d0; cmp 4,d0; beq +6 (6 bytes) */
 .byte 0xcb
.section .hook_df8,"ax"
 jmp ds_f8                         /* stock 0x6122db08: mov (44,sp),d0; cmp 4,d0; beq +6 (6 bytes) */
 .byte 0xcb
.section .hook_df9,"ax"
 jmp ds_f9                         /* stock 0x6122db7e: mov (44,sp),d0; cmp 4,d0; beq +6 (6 bytes) */
 .byte 0xcb

.section .ext16,"ax"
ds_k1:                             /* jmp from .hook_dsk, the dispatcher's frame: d3 = the key event */
 mov d3,(ds_ev)
 mov d3,d0                        /* the stock two instructions */
 call DS_K1F,[d2,d3,a2,a3],20
 mov (16,sp),d1                   /* pm4: the key handler's questions (caller 0x61084000..0x61084fff) into the debug
                                   * log's lookup record (pmbtn.s pm_q: event, setting, code, caller); d1 / a0 / a1 only */
 add -0x61084000,d1
 cmp 0x1000,d1
 bcc 9f
 mov (pm_qi),d1
 mov d1,a1
 inc d1
 and 7,d1
 mov d1,(pm_qi)
 mov a1,d1
 asl2 d1
 asl2 d1
 mov pm_q,a0
 add d1,a0
 mov a0,(pm_qp)
 mov d3,(a0)
 mov d0,(4,a0)
 clr d1
 mov d1,(8,a0)
 mov (16,sp),d1
 mov d1,(12,a0)
9:
 jmp DS_K1B                       /* 0x61083046: mov d0,d3 (the button's setting) */

ds_val:                            /* jmp from .hook_dsv: d0 = the button's function code, d3 = its setting */
 mov (16,sp),d1                   /* pm4: the key handler's question: its code into the lookup record */
 add -0x61084000,d1
 cmp 0x1000,d1
 bcc 0f
 mov (pm_qp),a0
 cmp 0,a0
 beq 0f
 mov d0,(8,a0)
0:
 mov d0,d2
 cmp DS_CODE,d2
 beq 1f
 cmp PM_CODE,d2                   /* #137 Picture Mode on a button (pmbtn.s): runs from the state machine */
 beq 2f                           /* (pm_look), so here action 0, nothing else */
 mov d3,d0                        /* not ours: the stock instructions */
 call DS_FULL,[d2,d3],8
 jmp DS_VB                        /* 0x61083059: cmp 1,d0 */
1:
 mov (16,sp),d0                   /* the dispatcher's caller (its `ret [d2,d3],16`) */
 call ds_press,[d2,d3,a2,a3],24
 clr d2                           /* action 0: nothing else */
 jmp DS_VE
2:
 clr d2
 jmp DS_VE                        /* 0x6108306b: mov d2,d0; ret [d2,d3],16 */

/* ds_press: `call ds_press,[d2,d3,a2,a3],24`, d0 = the dispatcher's caller. A press from the key handler (one per
 * 250 ms) switches Dial Swap. */
ds_press:
 mov d0,d3
 mov (ds_ev),d1
 mov DS_KTAB,a0
 mov DS_KN,d2
2:
 mov (a0),d0
 cmp d1,d0
 beq 3f
 add 20,a0
 add -1,d2
 bne 2b
 bra 9f
3:
 mov (8,a0),d0
 cmp 0,d0
 bne 9f                           /* a release or a hold: nothing */
 cmp DS_KCALL,d3
 beq 4f
 mov (ds_no),d0                   /* not the key handler: a question, not a press */
 inc d0
 mov d0,(ds_no)
 bra 9f
4:
 mov (USCLK),d0                   /* counts down */
 mov (ds_bt),d1
 mov d0,(ds_bt)
 sub d0,d1
 cmp DS_DEB,d1
 bcs 9f
 movbu (ds_on),d0
 xor 1,d0
 movbu d0,(ds_on)
 mov (ds_np),d0
 inc d0
 mov d0,(ds_np)
 mov DS_LEVH,a0                   /* the screen redraws its dial marks: the lever handler's own message */
 call DS_OBJ,[a2],12
 mov (a0),a1
 clr d0
 mov (236,a1),a1
 calls (a1)                       /* d0 = the lever's position (0x6108c64d..0x6108c65d) */
 mov d0,d2
 mov DS_LEVN,a0
 call DS_OBJ,[a2],12
 mov (a0),a1
 mov d2,d0
 mov (536,a1),a1
 calls (a1)                       /* as 0x6108c7b0..0x6108c7c9 */
9:
 ret [d2,d3,a2,a3],24

ds_res:                            /* jmp from .hook_dsr in 0x610834f4's frame: d0 = the dial event (a3 too) */
 call DS_RESF,[d2,d3,a2,a3],28
 mov a0,a2                        /* the stock two instructions: a2 = the table (or 0) */
 movbu (ds_on),d0
 cmp 0,d0
 beq 9f
 mov a2,d0                        /* swapped: the other position's table of the same dial */
 cmp DS_TF1,d0
 bne 1f
 mov DS_TF2,a2
 bra 9f
1:
 cmp DS_TF2,d0
 bne 2f
 mov DS_TF1,a2
 bra 9f
2:
 cmp DS_TR1,d0
 bne 3f
 mov DS_TR2,a2
 bra 9f
3:
 cmp DS_TR2,d0
 bne 9f
 mov DS_TR1,a2
9:
 jmp DS_RB                        /* 0x6108355a: cmp 0,a2 */

ds_sel:                            /* jmp from .hook_dss in 0x6108369f: d0 = 534 (Fn Lever Function), d2 = the lever
                                   * position (1 = position 2); d0 / d1 are written next on both paths */
 clr d1
 cmp 8,d0
 bne 1f
 cmp 1,d2
 bne 1f
 mov 1,d1                         /* stock: position 2 (mode1, lever on 2) */
1:
 movbu (ds_on),d0
 xor d0,d1
 cmp 0,d1
 beq 2f
 jmp DS_S2                        /* 0x610836e6: the position-2 tables */
2:
 jmp DS_S1                        /* 0x6108376c: the position-1 tables */

ds_m1:                             /* jmp from .hook_dm1 (the builder's frame): (68,sp) = 534 / 1326 */
 mov (68,sp),d0
 call ds_pos2,[d2,d3,a2,a3],24
 cmp 0,d0
 bne 1f
 jmp DS_M1A                       /* 0x61244369: position 1 */
1:
 jmp DS_M1B                       /* 0x612443c5: position 2 */
ds_m2:
 mov (68,sp),d0
 call ds_pos2,[d2,d3,a2,a3],24
 cmp 0,d0
 bne 1f
 jmp DS_M2A                       /* 0x61244b0f */
1:
 jmp DS_M2B                       /* 0x61244b6b */
ds_m3:
 mov (156,sp),d0
 call ds_pos2,[d2,d3,a2,a3],24
 cmp 0,d0
 bne 1f
 jmp DS_M3A                       /* 0x612450b2 */
1:
 jmp DS_M3B                       /* 0x6124517f */

/* ds_f1 .. ds_f9: jmp from .hook_df1 .. 9 in the screen state's filler 0x6122d04b (its frame): one block per shooting
 * mode (movie: (68,sp) = 1326, stills: (44,sp) = 534), each choosing the position-1 or position-2 Dial Function
 * settings for the dial jobs the screen shows; the position-1 branch is the block's `jmp` after `beq`, the position-2
 * one follows its `cmp 1,d3; beq` */
ds_f1:
 mov (68,sp),d0
 call ds_fpos,[d2,d3,a2,a3],24
 cmp 0,d0
 bne 1f
 jmp DS_F_D65C
1:
 jmp DS_F_D604
ds_f2:
 mov (68,sp),d0
 call ds_fpos,[d2,d3,a2,a3],24
 cmp 0,d0
 bne 1f
 jmp DS_F_D71F
1:
 jmp DS_F_D6C7
ds_f3:
 mov (68,sp),d0
 call ds_fpos,[d2,d3,a2,a3],24
 cmp 0,d0
 bne 1f
 jmp DS_F_D7E2
1:
 jmp DS_F_D78A
ds_f4:
 mov (68,sp),d0
 call ds_fpos,[d2,d3,a2,a3],24
 cmp 0,d0
 bne 1f
 jmp DS_F_D8A5
1:
 jmp DS_F_D84D
ds_f5:
 mov (44,sp),d0
 call ds_fpos,[d2,d3,a2,a3],24
 cmp 0,d0
 bne 1f
 jmp DS_F_D968
1:
 jmp DS_F_D910
ds_f6:
 mov (44,sp),d0
 call ds_fpos,[d2,d3,a2,a3],24
 cmp 0,d0
 bne 1f
 jmp DS_F_DA29
1:
 jmp DS_F_D9D1
ds_f7:
 mov (44,sp),d0
 call ds_fpos,[d2,d3,a2,a3],24
 cmp 0,d0
 bne 1f
 jmp DS_F_DAEA
1:
 jmp DS_F_DA92
ds_f8:
 mov (44,sp),d0
 call ds_fpos,[d2,d3,a2,a3],24
 cmp 0,d0
 bne 1f
 jmp DS_F_DC20
1:
 jmp DS_F_DB53
ds_f9:
 mov (44,sp),d0
 call ds_fpos,[d2,d3,a2,a3],24
 cmp 0,d0
 bne 1f
 jmp DS_F_DC20
1:
 jmp DS_F_DBC9

/* ds_fpos: `call ds_fpos,[d2,d3,a2,a3],24`, d0 = Fn Lever Function, d3 = the filler's own "lever does nothing" flag
 * -> d0 1 = the position-2 settings: the stock test (as 0x6122d986..0x6122d9cf), flipped while Dial Swap is on */
ds_fpos:
 cmp 1,d3
 beq 1f
 cmp 4,d0
 beq 1f
 cmp 0,d0
 beq 1f
 call DS_LEVO,[],4
 mov (a0),a1
 clr d0
 mov (236,a1),a1
 calls (a1)                       /* the lever: 1 = position 2 */
 cmp 1,d0
 bne 1f
 mov 1,d1                         /* stock: position 2 */
 bra 2f
1:
 clr d1
2:
 movbu (ds_on),d0
 xor d1,d0
 ret [d2,d3,a2,a3],24

/* ds_pos2: `call ds_pos2,[d2,d3,a2,a3],24`, d0 = Fn Lever Function (534 / 1326) -> d0 1 = the position-2 settings:
 * the stock test (as 0x61245084..0x612450ad; 0x61246c97 sets its own a0), flipped while Dial Swap is on */
ds_pos2:
 cmp 4,d0
 beq 1f
 cmp 0,d0
 beq 1f
 call DS_LEVO,[],4
 mov (a0),a1
 clr d0
 mov (236,a1),a1
 calls (a1)                       /* the lever: 0 = position 1 */
 cmp 0,d0
 beq 1f
 call DS_MKQ,[a2],220
 exthu d0
 cmp 1,d0
 beq 1f
 mov 1,d1                         /* stock: position 2 */
 bra 2f
1:
 clr d1                           /* stock: position 1 */
2:
 movbu (ds_on),d0
 xor d1,d0
 ret [d2,d3,a2,a3],24

/* ds_lev: `call ds_lev,[],0` from the Fn lever's flip (fnlever.s fnl_flip) and its missed-move catch (fnl_mv): the
 * lever wins, a swap ends (uses d0 only). */
ds_lev:
 movbu (ds_on),d0
 cmp 0,d0
 beq 9f
 clr d0
 movbu d0,(ds_on)
 mov (ds_nl),d0
 inc d0
 mov d0,(ds_nl)
9:
 ret [],0

ds_str:                            /* jmp from editor.s st_stk (the string getter's chain, its frame, ret [d2],8; d0 the
                                   * id): our two strings, else on to peakmenu.s pk_str as before */
 cmp DS_ST0,d0
 beq 1f
 cmp DS_ST0 + 1,d0
 beq 2f
 jmp pm_str                       /* #137: Picture Mode on a button's strings (pmbtn.s), then pk_str */
1:
 mov ds_t_name,a0
 ret [d2],8
2:
 mov ds_t_help,a0
 ret [d2],8

ds_ic:                             /* jmp from editor.s ar_ic (d0 the id, d1 its exthu): our row picture, else crop.s
                                   * cr_ic as before; a0 <- &descriptor word, retf as ar_ic */
 cmp DS_IC,d1
 beq 1f
 jmp pm_ic                        /* #137: Picture Mode on a button's picture (pmbtn.s), then cr_ic */
1:
 mov ds_icp,a0
 retf [],0

/* ds_log: `call ds_log,[d2,d3,a2,a3],24` from the debug log's summary (uses d0, d1, a0, a1, MDR) */
ds_log:
 LGS ds_t1
 movbu (ds_on),d0
 mov ds_toff,a0
 cmp 0,d0
 beq 1f
 mov ds_ton,a0
1:
 call lg_s,[],0
 LGS ds_t2
 mov (ds_np),d0
 LGD
 LGS ds_t3
 mov (ds_nl),d0
 LGD
 LGS ds_t4
 mov (ds_no),d0
 LGD
 ret [d2,d3,a2,a3],24

 .balign 4
ds_ev:
 .long 0                          /* the key event the dispatcher was given last */
ds_bt:
 .long 0                          /* USCLK at the last toggle */
ds_np:
 .long 0                          /* toggles */
ds_nl:
 .long 0                          /* swaps ended by the lever */
ds_no:
 .long 0                          /* presses from other callers (not toggles) */
ds_on:
 .byte 0                          /* 1 = the dials have the other position's jobs */
ds_t1:
 .asciz "\r\nDial Swap: "
ds_ton:
 .asciz "on"
ds_toff:
 .asciz "off"
ds_t2:
 .asciz ", presses "
ds_t3:
 .asciz ", ended by the lever "
ds_t4:
 .asciz ", other callers "
 .balign 2
ds_t_name:                         /* "Dial Swap" (UTF-16) */
 .short 68, 105, 97, 108, 32, 83, 119, 97, 112, 0
ds_t_help:                         /* "Switches the dials' functions, / as the Fn lever does in mode1." (UTF-16; CR LF
                                   * between the lines, as the camera's help lines) */
 .short 83, 119, 105, 116, 99, 104, 101, 115, 32, 116, 104, 101, 32, 100, 105, 97, 108, 115, 39, 32
 .short 102, 117, 110, 99, 116, 105, 111, 110, 115, 44, 13, 10, 97, 115, 32, 116, 104, 101, 32, 70
 .short 110, 32, 108, 101, 118, 101, 114, 32, 100, 111, 101, 115, 32, 105, 110, 32, 109, 111, 100, 101
 .short 49, 46, 0
 .balign 4
ds_icp:
 .long ds_icd                     /* ds_ic's answer: the descriptor's address */
ds_icd:                            /* the picture's descriptor (build.py: 6H 3I as ar_dN) */
 .short 14, 0, 0, 8, 0, 0
 .long 0, 0, 0
 .balign 8
ds_buf:                            /* build.py dial_swap_menu: the picture's stream, then the lists' copies (#137: also Picture Mode's) */
 .space 16384
ds_bend:
