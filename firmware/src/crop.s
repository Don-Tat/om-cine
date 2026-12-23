/* Custom crop modes (feature/crop-modes, 2026-11-17): crop round 1 = the parts of feature/composition-guides c5 that
 * worked on the camera (c1..c6, 2026-11-13/14), with nothing of ours at start-up. research/NOTES.md "Crop modes ...".
 *
 * The camera's still aspect setting 269 gets three more values: 5 (5:4, the camera's own hidden ratio, native in every
 * size table), 6 (repurposed from 7:6 -> XPan 65:24) and 7 (repurposed from 6:5 -> 21:9), after Caduceus for the E-P7
 * (cakelesscoder, docs/ASPECT.md: ids 6 / 7 -> Panorama / Wide). Code and data here are ours, written for the OM-3 1.1
 * addresses; firmware/crop.py fills the tables and points the camera at them.
 *
 * Start-up: built-in since step 1 (2026-12-17): the camera saves 5 / 6 / 7 as themselves and starts in the crop, as
 * in its own ratios (until then it saved the base + our tag and cr_rst put the crop back: #83, #105, xs1). Left out of
 * c5's build: the c4 / c5 run counters and the 0x6043900f counter hook, the playback label diagnosis, the SetValue hook
 * (cr_set), and c6's AF target lists (c6 was the only build with black screens). */

/* Round 7b (round 7 boot-looped the camera: research/NOTES.md "Crop round 7: the boot loop"). The firmware's sections
 * are copied 1..10 while the camera starts, and code in a section already in runs before the later ones arrive, so
 * nothing in sections 1..5 may reach .ext11..13 (section 6) unless section 6 is in (tools/test/static_check.py,
 * section-order). The two lists that section-2 records point to live in sections 1 / 2. (Until step 1 the two
 * store-write hooks in section 1 went through cr_g1 / cr_g2, which checked the camera's own ready bit for section 6,
 * SEC_READY, first.) */
 .set SEC_READY, 0xa32de58c       /* bit id - 1: section id is in (set at 0x60046064) */
.section .ext2,"ax"
cr_vlist:                         /* validator list of 269 (stock 1,3,2,4,9 at 0x60616696; record 0x6061b670, section 2) */
 .byte 1, 3, 2, 4, 9, 5, 6, 7
.section .ext1,"ax"
 .balign 4                        /* as the stock map's (u16 pairs) */
cr_rmap:                          /* the stills rule's allowed values (stock 0x605d100c, 6 entries) + 5, 6, 7 (rule
                                     0x605d1134, section 2) */
 .space 9 * 4
.section .ext12,"ax"
 .balign 4
cr_stra:                          /* SCP strip lists A / B (stock 0x6155ea2c / 0x6155ea68, 5 x 12 B) + 3 entries */
 .space 8 * 12
cr_strb:
 .space 8 * 12

/* Live view / preview boxes in CapThr_ThroughImage: six switches on the aspect id pick a box in the 640 class (7:6
 * 560 x 480, 6:5 576 x 480 in stock). Their jump-table entries for ids 6 / 7 come here: 640 x 240 (65:24) and 640 x 272
 * (21:9), heights in multiples of 16 as every size the camera makes. Each block sets the switch's width / height places
 * as the stock cases do and jumps to the stock code after them. (They run only behind a mode check: c4 counted none
 * while shooting; the live view itself takes ratioToConvertSize below.) */
/* getOutputSize (jump table 0x60e90f28): width -> (40,sp), height at 0x60c14d28 -> (44,sp) */
cr_os6:
 mov 640,d0
 mov d0,(40,sp)
 mov 240,d0
 jmp cr_os_j
cr_os7:
 mov 640,d0
 mov d0,(40,sp)
 mov 272,d0
 jmp cr_os_j
/* getTakeAreaSize (jump table 0x60e90f54): width -> (36,sp), height at 0x60c15156 -> (40,sp) */
cr_ta6:
 mov 640,d0
 mov d0,(36,sp)
 mov 240,d0
 jmp cr_ta_j
cr_ta7:
 mov 640,d0
 mov d0,(36,sp)
 mov 272,d0
 jmp cr_ta_j
/* switch after GetValue(269) at 0x60c066b7 (jump table 0x60e88188): width d3, height d2, then 0x60c0670e */
cr_sa6:
 mov 640,d3
 mov 240,d2
 jmp cr_sa_j
cr_sa7:
 mov 640,d3
 mov 272,d2
 jmp cr_sa_j
/* switch after GetValue(269) at 0x60c28c24 (jump table 0x60e9b0b8): width d1, height d0, then 0x60c28c7b */
cr_sb6:
 mov 640,d1
 mov 240,d0
 jmp cr_sb_j
cr_sb7:
 mov 640,d1
 mov 272,d0
 jmp cr_sb_j
/* switch after GetValue(269) at 0x60c2ab11 (jump table 0x60e9b678): width d0, height d1, then 0x60c2ab68 */
cr_sc6:
 mov 640,d0
 mov 240,d1
 jmp cr_sc_j
cr_sc7:
 mov 640,d0
 mov 272,d1
 jmp cr_sc_j
/* playback get_aspect_frame (jump table 0x60eac870): width a0, height d2, then 0x60c66889 */
cr_pb6:
 mov 640,a0
 mov 240,d2
 jmp cr_pb_j
cr_pb7:
 mov 640,a0
 mov 272,d2
 jmp cr_pb_j

/* cr_gv <- the shooting screen's own reads of 269 (`mov 269,d0; call 0x610fd8ef,[d2,d3,a2,a3],28`, a0 = where the
 * value goes; crop.py GV_SITES). Entered with that call's frame. They look positions up by aspect in lists that only
 * know 1, 2, 3, 4, 9 (10): AF frame, grid, layouts (a miss draws nothing: the AF frame vanished at 5 / 6 / 7 in om-emu).
 * So these reads get the ratio the crop sits inside: 5 (5:4) -> 1 (4:3), 6 / 7 (XPan, 21:9) -> 3 (16:9), as the
 * E-P7's issue #23 fix. The getter's own result (d0) is kept. */
cr_gv:
 mov a0,(8,sp)                    /* the stock getter keeps a0 there too: our frame's slot */
 call cr_gv0,[d2,d3,a2,a3],28
 mov (8,sp),a0
 mov (a0),d1
 cmp 5,d1
 bne 1f
 mov 1,d1
 mov d1,(a0)
 bra 9f
1:
 cmp 6,d1
 beq 2f
 cmp 7,d1
 bne 9f
2:
 mov 3,d1
 mov d1,(a0)
9:
 ret [d2,d3,a2,a3],28

/* cr_gvl <- the two label reads among them (0x611d8467 the SCP cell, 0x612357fb the top bar) and the top bar's "show the
 * label?" (0x612356c0): each crop borrows a label slot of its own, so the camera redraws on every change, and 5:4
 * borrows 1:1's (the top bar hides 4:3's label): 5 -> 4, 6 -> 3, 7 -> 2. cr_ic then shows our picture there. */
cr_gvl:
 mov a0,(8,sp)
 call cr_gv0,[d2,d3,a2,a3],28
 mov (8,sp),a0
 mov (a0),d1
 cmp 5,d1
 bne 1f
 mov 4,d1
 bra 8f
1:
 cmp 6,d1
 bne 2f
 mov 3,d1
 bra 8f
2:
 cmp 7,d1
 bne 9f
 mov 2,d1
8:
 mov d1,(a0)
9:
 ret [d2,d3,a2,a3],28

/* framelines-1 (2026-11-18; owner: "Can we get the frame lines ... to match the crop mode like it does on the default
 * crop modes"). The shooting screen's aspect frame (the green lines at the picture's edges) comes from a style that
 * 0x6123853c writes into the screen object at +2962 from its read of 269 (0x612385d1; a3 points at the style, its
 * frame is [d2,d3,a2,a3],52), and the frame widget takes the style's rectangle from 0x60377760 (lookup 0x61176b7a).
 * Through cr_gv the crops got 16:9's / 4:3's style, so 16:9's lines. crop.py fills six unused entries with the
 * crops' rectangles. cr_gvf <- that read: as cr_gv, and with a crop set (Image Aspect 5..7, a photo mode) it
 * sends the function's return (its 52 + this call's 28: (80,sp)) through cr_fst, which writes the crop's style over
 * the one just written. One at a time (cr_fra). In video: as cr_gv.
 * In .ext13 (section 6 as .ext12, which is full). */
.section .ext13,"ax"
cr_gvf:
 mov a0,(8,sp)
 call cr_gv0,[d2,d3,a2,a3],28
 mov d0,d2                        /* the getter's result, kept */
 mov (cr_ebx),d1                  /* built-in 4: the camera's Style 1 / 2 boxes back (4:3, 16:9); cr_fst may */
 mov d1,(cr_ebt + 2)              /* put a crop's in after this */
 mov (cr_ebx + 4),d1
 mov d1,(cr_ebt + 6)
 mov (cr_ebx + 8),d1
 mov d1,(cr_ebt + 22)
 mov (cr_ebx + 12),d1
 mov d1,(cr_ebt + 26)
 mov (8,sp),a0
 mov (a0),d1
 cmp 5,d1
 bcs 9f
 cmp 8,d1
 bcc 9f
 mov 1,d3                         /* as cr_gv: 5 -> 1, 6 / 7 -> 3 */
 cmp 5,d1
 beq 1f
 mov 3,d3
1:
 mov d3,(a0)
 mov (cr_fra),d1
 cmp 0,d1
 bne 9f
 call cr_pho,[],0
 cmp 0,d0
 beq 9f
 mov a3,(cr_fsp)                  /* where the style goes */
 mov (80,sp),d1
 mov d1,(cr_fra)
 mov cr_fst,d1
 mov d1,(80,sp)
9:
 mov d2,d0
 ret [d2,d3,a2,a3],28

/* #220: focus stacking's frame (the part of the picture its result keeps) has its own style and table: 0x61238902
 * writes the style at +2960 from its read of 269 (0x61238985; a3 points at the style, its frame is [d2,d3,a2,a3],32)
 * and 0x6117df23 takes the rectangle from 0x603781d4. Through cr_gv the crops got 16:9's / 4:3's frame, taller (5:4:
 * wider) than the crop. cr_gvs <- that read: as cr_gvf, with its return at 32 + 28. cr_fst gives the crop's style and
 * crop.py 4d puts the crops' rectangles in the table (cr_fss). */
cr_gvs:
 mov a0,(8,sp)
 call cr_gv0,[d2,d3,a2,a3],28
 mov d0,d2
 mov (8,sp),a0
 mov (a0),d1
 cmp 5,d1
 bcs 9f
 cmp 8,d1
 bcc 9f
 mov 1,d3
 cmp 5,d1
 beq 1f
 mov 3,d3
1:
 mov d3,(a0)
 mov (cr_fra),d1
 cmp 0,d1
 bne 9f
 call cr_pho,[],0
 cmp 0,d0
 beq 9f
 mov a3,(cr_fsp)
 mov (60,sp),d1
 mov d1,(cr_fra)
 mov cr_fst,d1
 mov d1,(60,sp)
9:
 mov d2,d0
 ret [d2,d3,a2,a3],28

/* Also from cr_gvs: focus stacking's 0x61238902 (`ret [d2,d3,a2,a3],32`, style at +2960). It never writes 2, 4 or 32,
 * so the cases for those, and their +2962, are 0x6123853c's only.
 * cr_fst <- 0x6123853c's `ret [d2,d3,a2,a3],52` when cr_gvf sent it here: its caller's registers and sp. The style
 * it wrote -> the crop's (crop.py 4b): rear 16:9 (10) -> XPan 26, 21:9 27; rear 4:3 (8) -> 5:4 29; viewfinder 16:9
 * (16) -> XPan 30, 21:9 31; viewfinder 4:3 (32, no frame; (6916,this) 5) -> 5:4 22; any other style as it is. Back
 * to the caller through MDR (free after a call): d0, d1, a0, a1 as the function left them.
 * Crop built-in 4 (camera cb3, viewfinder Style 1 / 2: "it shows the correct ratio, but the outside gridlines are the
 * 4:3 (for 5:4) and 16:9 for the other two"): there the function writes 2..7, which have no frame lines; the picture's
 * box comes from them through a second lookup (0x6117d010, table 0x60378140, 6 x {u16 style, i16 x0, y0, x1, y1} in
 * the viewfinder's 1024 x 768). The table is read from cr_ebt (crop.py 4c); at a crop the style stays 4 / 2 (its box
 * drawing knows only 2..7: om-emu drew nothing for a style of our own) and cr_fst puts the crop's box in its entry;
 * cr_gvf puts the camera's own boxes back first, on every pass. */
cr_fst:
 mov d0,(cr_fsv)
 mov d1,(cr_fsv + 4)
 mov a0,(cr_fsv + 8)
 mov a1,(cr_fsv + 12)
 mov (cr_fsp),a0
 movhu (a0),d0
 movbu (CR_A1),d1
 cmp 5,d1
 beq 5f
 cmp 6,d1
 beq 6f
 cmp 7,d1
 bne 8f
 cmp 10,d0                        /* 21:9 */
 bne 1f
 mov 27,d0
 bra 7f
1:
 cmp 16,d0
 bne 1f
 mov 31,d0
 bra 7f
1:
 cmp 4,d0                         /* built-in 4: viewfinder Style 1 / 2's 16:9 box -> 21:9's */
 bne 8f
 mov (cr_ebx + 24),d1
 mov d1,(cr_ebt + 22)
 mov (cr_ebx + 28),d1
 mov d1,(cr_ebt + 26)
 bra 7f
6:
 cmp 10,d0                        /* XPan */
 bne 1f
 mov 26,d0
 bra 7f
1:
 cmp 16,d0
 bne 1f
 mov 30,d0
 bra 7f
1:
 cmp 4,d0                         /* built-in 4: viewfinder Style 1 / 2's 16:9 box -> XPan's */
 bne 8f
 mov (cr_ebx + 16),d1
 mov d1,(cr_ebt + 22)
 mov (cr_ebx + 20),d1
 mov d1,(cr_ebt + 26)
 bra 7f
5:
 cmp 8,d0                         /* 5:4 */
 bne 1f
 mov 29,d0
 bra 7f
1:
 cmp 14,d0                        /* focus stacking's viewfinder 4:3 (cr_gvs) -> 5:4's */
 bne 1f
 mov 22,d0
 bra 7f
1:
 cmp 2,d0                         /* built-in 4: viewfinder Style 1 / 2's 4:3 box -> 5:4's */
 bne 1f
 mov (cr_ebx + 32),d1
 mov d1,(cr_ebt + 2)
 mov (cr_ebx + 36),d1
 mov d1,(cr_ebt + 6)
 bra 7f
1:
 cmp 32,d0
 bne 8f
 mov a0,a1
 add -2962,a1
 mov (6916,a1),d1
 cmp 5,d1
 bne 8f
 mov 22,d0
7:
 movhu d0,(a0)
 mov (cr_nfr),d1
 inc d1
 mov d1,(cr_nfr)
8:
 mov (cr_fra),d0
 mov d0,mdr
 clr d0
 mov d0,(cr_fra)
 mov (cr_fsv),d0
 mov (cr_fsv + 4),d1
 mov (cr_fsv + 8),a0
 mov (cr_fsv + 12),a1
 retf [],0
 .balign 4
cr_fra:                           /* cr_fst's way back (0: none due), the style's place, the registers, the styles set */
 .long 0
cr_fsp:
 .long 0
cr_fsv:
 .space 16
cr_nfr:
 .long 0
.section .ext12,"ax"

/* Built-in crops (step 1, 2026-12-17; owner: "start step 1"): the camera saves Image Aspect 5 / 6 / 7 as itself and
 * starts in the crop with its own settings load, as for its own ratios. Gone with it: the save as the crop's base +
 * our tag (cr_sin / cr_sinr / cr_sbuf, hooks 0x60061183 / 0x6006120e), the restore after start-up (cr_el / cr_hp /
 * cr_rst) and the watch that kept it (cr_chk / cr_sv): #83, crop83-1..3, #105 and xs1 came from them. A crop saved
 * the old way (the base + tag at M + 0x39FF0) starts once in its base (owner, 2026-12-17: "Start once in 16:9");
 * the old tag is left as it is (nothing reads it). Store M (RAM image 0x62920700) keeps 269 at +0x2c2 and
 * +0x32458. */
 .set CR_A1, 0x629209c2           /* M + 0x2c2 */
 .set CR_DSP, 0xa32dd210          /* round 2: the live view display set-up's id (u8), +10 / +12 its picture area (u16) */
 .set CR_GUI, 0x603713a4          /* -> the GUI state (2 bytes: class, state; 0x0108 shooting, 0x0508 playback; om-emu) */

/* cr_pho: `call cr_pho,[],0` -> d0 1 in a photo mode, as el_ok reads it: ss_photo once the manager's handle is seen,
 * else the photo / movie / S&Q switch (UI_PSW 2). Uses d1, a0. */
cr_pho:
 mov (rc_in),a0
 cmp 0,a0
 beq 1f
 jmp ss_photo                     /* its ret [],0 returns from here */
1:
 movbu (UI_PSW),d1
 clr d0
 cmp 2,d1
 bne 2f
 mov 1,d0
2:
 ret [],0

.section .ext12,"ax"

/* Labels for the new ratios. Pictures CR_IC0 + 0..8 (5:4, XPan, 21:9 for the SCP strip 100 x 76, the top bar 46 x 34
 * and the SCP cell 160 x 48; our drawing, firmware/mkicons.py crop_label_streams), answered here at the end of the
 * picture hook chain (ar_ic); strings CR_ST0 + 0..2 (the same words, for the menus' text lists) at the end of st_get's
 * chain. */
 .set CR_IC0, 0x7fc4              /* free: ours are 0x7f70.., 0x7f80..0x7fc3, 0x7fd0..0x7fd8, 0x7fe0..0x7fff */
 .set CR_NIC, 9
 .set CR_ST0, 0x7f68              /* free: our strings are 0x7f00..0x7f09, 0x7f10.., 0x7f30.., 0x7f48..0x7f63 */
 .set CR_IC2, 0x7d40              /* crop built-in 6: RAW Data Edit's 82 x 62 labels (5:4, XPan, 21:9) -> cr_ent 9..11
                                   * (no other picture id near: ours are 0x7d00..0x7d03 and 0x7f60..; the camera's end
                                   * near 20000) */
cr_ic:                            /* d0 = the id, d1 = its exthu (ar_ic); a0 <- &descriptor word, retf as ar_ic */
 cmp CR_IC2,d1                    /* crop built-in 6: RAW Data Edit's labels */
 bcs 0f
 cmp CR_IC2 + 3,d1
 bcc 0f
 add 9 - CR_IC2,d1
 bra 8f
0:
 cmp CR_IC0,d1
 bcs 1f
 cmp CR_IC0 + CR_NIC,d1
 bcc 1f
 add -CR_IC0,d1
8:
 asl2 d1
 mov cr_ent,a0
 add d1,a0
 retf [],0
1:                                /* round 9c: in playback (GUI state classes 5..7) the label of the photo shown
                                   * (the info line's 10931 4:3 / 10930 16:9) -> ours while SimplePlayCommon found that
                                   * photo to be a 5:4 / XPan / 21:9 shape (cr_pbk) */
 mov (CR_GUI),a0
 cmp 0,a0
 beq 9f
 movbu (a0),d1
 cmp 5,d1
 bcs 2f
 cmp 8,d1
 bcc 9f
 movbu (cr_pbk),d1
 cmp 0,d1
 beq 9f
 mov d1,a0                        /* 6 5:4, 7 XPan, 8 21:9 */
 mov d0,d1
 exthu d1
 cmp 10931,d1
 beq 3f
 cmp 10930,d1
 bne 9f
 cmp 6,a0
 beq 9f
 mov a0,d1                        /* XPan 7 -> CR_IC0 + 4, 21:9 8 -> + 5 (the top bar's, drawn as 10930) */
 add -3,d1
 bra 8b
3:
 cmp 6,a0
 bne 9f
 mov 3,d1                         /* 5:4 -> CR_IC0 + 3 */
 bra 8b
2:                                /* the current value's label, asked through cr_gvl as 1:1 / 16:9 / 3:2 (top bar
                                   * 10934 / 10930 / 10932, SCP cell 5860 / 5859 / 5862) -> ours while 269 holds the
                                   * crop that borrows that slot (5 / 6 / 7); only on the shooting screens (GUI state
                                   * class below 5: playback shows a photo's own value through the same pictures) */
 mov (CR_GUI),a0
 cmp 0,a0
 beq 9f
 movbu (a0),d1
 cmp 5,d1
 bcc 9f
 cmp 3,d1
 beq 9f
 movbu (CR_A1),d1
 cmp 5,d1
 bcs 9f
 cmp 8,d1
 bcc 9f
 mov d1,a0                        /* the crop */
 mov d0,d1
 exthu d1
 cmp 10934,d1
 beq 5f
 cmp 10930,d1
 beq 6f
 cmp 10932,d1
 beq 7f
 cmp 5860,d1
 beq 51f
 cmp 5859,d1
 beq 61f
 cmp 5862,d1
 beq 71f
 bra 9f
5:
 cmp 5,a0
 bne 9f
 mov 3,d1
 bra 8b
6:
 cmp 6,a0
 bne 9f
 mov 4,d1
 bra 8b
7:
 cmp 7,a0
 bne 9f
 mov 5,d1
 bra 8b
51:
 cmp 5,a0
 bne 9f
 mov 6,d1
 bra 8b
61:
 cmp 6,a0
 bne 9f
 mov 7,d1
 bra 8b
71:
 cmp 7,a0
 bne 9f
 mov 8,d1
 bra 8b
9:
 mov d0,d1                        /* as ar_ic left it */
 exthu d1
 jmp fg_ic                        /* #104 framing-lines-3: the Cross / Ticks pictures (gridlines.s), then ic_get */
cr_str:                           /* st_get's frame, d0 = the id: a0 <- our UTF-16 string, ret [d2],8 as st_get */
 cmp CR_ST0,d0
 bcs 1f
 cmp CR_ST0 + 3,d0
 bcc 1f
 mov d0,d1
 add -CR_ST0,d1
 asl2 d1
 mov cr_strs,a0
 add d1,a0
 mov (a0),a0
 ret [d2],8
1:
 jmp cr_stk
 .balign 4
cr_strs:
 .long cr_s54, cr_sxp, cr_s219
cr_s54:
 .short 53, 58, 52, 0             /* "5:4" */
cr_sxp:
 .short 88, 80, 97, 110, 0        /* "XPan" */
cr_s219:
 .short 50, 49, 58, 57, 0         /* "21:9" */
 .balign 4
cr_ent:
 .long cr_d0, cr_d1, cr_d2, cr_d3, cr_d4, cr_d5, cr_d6, cr_d7, cr_d8, cr_d9, cr_d10, cr_d11
cr_d0:                            /* <6H3I> descriptors, filled by crop.py */
 .short 14, 0, 0, 8, 0, 0
 .long 0, 0, 0
cr_d1:
 .short 14, 0, 0, 8, 0, 0
 .long 0, 0, 0
cr_d2:
 .short 14, 0, 0, 8, 0, 0
 .long 0, 0, 0
cr_d3:
 .short 14, 0, 0, 8, 0, 0
 .long 0, 0, 0
cr_d4:
 .short 14, 0, 0, 8, 0, 0
 .long 0, 0, 0
cr_d5:
 .short 14, 0, 0, 8, 0, 0
 .long 0, 0, 0
cr_d6:
 .short 14, 0, 0, 8, 0, 0
 .long 0, 0, 0
cr_d7:
 .short 14, 0, 0, 8, 0, 0
 .long 0, 0, 0
cr_d8:
 .short 14, 0, 0, 8, 0, 0
 .long 0, 0, 0
cr_rl0:                           /* crop built-in 6: RAW Data Edit's two aspect picture lists (stock 0x616462e8 82 x 62,
                                   * 0x61647330 100 x 76; 5 x {u32 value, u32 picture}) + 5:4, XPan, 21:9 (crop.py) */
 .space 8 * 8
cr_rl1:
 .space 8 * 8
cr_lst:                           /* the SCP strip's picture list (stock 0x615491c0, 5 x 12 B) + 3 entries */
 .space 8 * 12
cr_ebx:                           /* built-in 4: viewfinder Style 1 / 2 boxes {x0, y0, x1, y1}: the camera's 4:3, 16:9, then
                                   * XPan, 21:9, 5:4 (crop.py 4c) */
 .space 5 * 8
 .space 2
cr_ebt:                           /* built-in 4: the camera's Style 1 / 2 box table (stock 0x60378140, 6 x 10 B), read from
                                   * here; at cr_ebt + 2 so each box is word aligned */
 .space 6 * 10
 .balign 4
cr_fss:                           /* #220: focus stacking's frame table (stock 0x603781d4, 10 x {u16 style, i16 x0, y0, x1,
                                   * y1}) + the crops' 6 (crop.py 4d) */
 .space 16 * 10
cr_spt:                           /* #184: the full Super Control Panel's Image Aspect cell, its value -> label slot
                                   * list (stock 0x615582b4, 5 x {u32 value, u32 slot}) + 5, 6, 7 (crop.py) */
 .space 8 * 8
cr_ml0:                           /* the three Image Aspect menu lists (stock 6 x 12 B) + 3 entries each */
 .space 9 * 12
cr_ml1:
 .space 9 * 12
cr_ml2:
 .space 9 * 12
 .balign 8
cr_pay:                           /* the picture streams (crop.py) */
 .space 12288
cr_pend:

/* The size text over the SCP strip ("5184x3888"): 0x6129fc29.. searches table 0x61600c10 (u16 ids 1,3,2,4,9, then 11
 * rows {u16 key, w[5], h[5]}); a ratio it does not know leaves the size unset (om-emu showed "36224x25159"). Our copy
 * with 8 columns (+ 5, 6, 7, filled by crop.py from the recorded-size lists), the function's constants changed to suit
 * (as the E-P7's v7 did for theirs). */
 .balign 4
cr_rtab:
 .space 16 + 11 * 34

/* The live view crop ratio (camera c1: live view showed no XPan strip). 0x60bf2cc8.. reads 269 (or the live view object's
 * +260) and picks the width : height pair through jump table 0x60e81df0 (index id - 1; 7:6 / 6:5 for ids 6 / 7), width
 * -> (24,sp), height at 0x60bf2d2b -> (28,sp) (= the E-P7's 0x60552d75 pair, their v5). */
cr_lr6:
 mov 65,d0
 mov d0,(24,sp)
 mov 24,d0
 jmp cr_lr_j
cr_lr7:
 mov 21,d0
 mov d0,(24,sp)
 mov 9,d0
 jmp cr_lr_j

/* The live view's own ratio (c5, camera-tested: the XPan / 21:9 strip). getOutputSize / getOutputSizeForFineZoom's
 * normal path asks ratioToConvertSize 0x60c0d30b (jump table 0x60e905b8 by id 0..10: 7:6 / 6:5 for 6 / 7) for w : h,
 * a1 -> the pair, the join 0x60c0d35f stores h at (4,a1) and retf (mdr untouched here); CapThr::
 * calculationOfDisplayAreaByAspect then fits it. */
cr_rc6:
 mov 65,d0
 mov d0,(a1)
 mov 24,d0
 jmp cr_rc_j
cr_rc7:
 mov 21,d0
 mov d0,(a1)
 mov 9,d0
 jmp cr_rc_j
/* getOutputAspect 0x60c14b28 (jump table 0x60e90efc by id 0..10): w -> (12,sp), h at the join 0x60c14b95 -> (16,sp) */
cr_oa6:
 mov 65,d0
 mov d0,(12,sp)
 mov 24,d0
 jmp cr_oa_j
cr_oa7:
 mov 21,d0
 mov d0,(12,sp)
 mov 9,d0
 jmp cr_oa_j

/* The debug log's CROP MODES line (cr_txt from lg_write): Image Aspect now (built-in since step 1: the camera saves
 * and loads the crop itself, nothing to put back), the live view display set-up, and the counters of the remaps. */
cr_t1:
 .asciz "\r\n\r\nCROP MODES (built-in 3): Image Aspect now "
cr_t6:                            /* round 2: the live view display set-up's id and picture area (0xa32dd210, 21a, 21c) */
 .asciz "; display "
cr_t7:
 .asciz ", "
cr_t8:
 .asciz " x "
cr_t14:
 .asciz "; screen specs mapped "
cr_t15:
 .asciz "; histogram area "
cr_t16:
 .asciz ", trimmed "
cr_t29:
 .asciz "; frame lines set to the crop "
cr_t30:                           /* #97 */
 .asciz "; zoom reads given the base "
cr_t31:                           /* built-in 2: magnify */
 .asciz "; magnify kept to the crop "
cr_t32:                           /* built-in 3: subject frames */
 .asciz "; subject frames kept to the crop "
cr_t33:                           /* built-in 5: the AF target's area */
 .asciz "; AF area kept to the crop "
cr_t34:                           /* built-in 5, cb7: the AF module's ratio */
 .asciz "; AF ratio given the base "
cr_t35:                           /* built-in 5, cb8: the boxes' screen row */
 .asciz "; boxes on 16:9's row "
cr_t36:                           /* built-in 6: photos tagged with their crop (cr_xmp) */
 .asciz "; photos tagged "
cr_t37:                           /* built-in, SD card build (cr_sdr): its decision, CR_SD* */
 .asciz "; start-up check (1 no crop, 2 full firmware, 3 SD card: set again) "
cr_t38:
 .asciz " at Image Aspect "
cr_t39:
 .asciz ", set again "
cr_t40:                           /* review (crombach: XPan stretched at an SD card start): when the check ran */
 .asciz ", checked at (ms after switch-on) "
cr_t41:                           /* review (crombach: the label of the photo before): cr_lbs */
 .asciz "; playback labels drawn again "
 .balign 2
cr_txt:                           /* `call cr_txt,[d2,d3,a2,a3],24` */
 LGS cr_t1
 movbu (CR_A1),d0
 LGD
 LGS cr_t6
 movbu (CR_DSP),d0
 LGD
 LGS cr_t7
 movhu (CR_DSP + 10),d0
 LGD
 LGS cr_t8
 movhu (CR_DSP + 12),d0
 LGD
 LGS cr_t14
 mov (cr_spn),d0
 LGD
 LGS cr_t15                       /* round 4: the histogram area asked (w x h), areas trimmed */
 mov (cr_hw),d0
 LGD
 LGS cr_t8
 mov (cr_hh),d0
 LGD
 LGS cr_t16
 mov (cr_hn),d0
 LGD
 LGS cr_t29                       /* framelines-1 */
 mov (cr_nfr),d0
 LGD
 LGS cr_t30                       /* #97 */
 mov (cr_zn),d0
 LGD
 LGS cr_t31                       /* built-in 2 */
 mov (cr_zln),d0
 LGD
 LGS cr_t32                       /* built-in 3 */
 mov (cr_sfk),d0
 LGD
 LGS cr_t33                       /* built-in 5 */
 mov (cr_akn),d0
 LGD
 LGS cr_t34                       /* built-in 5, cb7 */
 mov (cr_afn),d0
 LGD
 LGS cr_t35                       /* built-in 5, cb8 */
 mov (cr_rpn),d0
 LGD
 LGS cr_t36                       /* built-in 6 */
 mov (cr_xcn),d0
 LGD
 LGS cr_t37                       /* built-in, SD card build: the decision (cr_sdr), Image Aspect then, times set */
 movbu (cr_sdw),d0
 LGD
 LGS cr_t38
 movbu (cr_sda),d0
 LGD
 LGS cr_t39
 mov (cr_sdn),d0
 LGD
 LGS cr_t40
 mov (cr_sdt),d0
 LGD
 LGS cr_t41
 mov (cr_lbn),d0
 LGD
 ret [d2,d3,a2,a3],24

/* ---- Grid lines inside the strip (crop round 2; camera c5: "the gridlines/guides do not match the framing"). The
 * shooting screen's grid reads 269 through cr_gv (a crop -> the ratio it sits in), so its lines are 16:9's (4:3's for
 * 5:4). With a crop set, the border preview's grid read (bl_gv, editor.s) also marks the grid value BL_C: the line
 * lookup misses it, and bl_tail copies the value's own lines (thirds, golden, 6x4) and jumps to cr_gx, which maps
 * them from the picture's place (the table's thirds record) into the crop's strip, centred in it (XPan / 21:9: full
 * width; 5:4: full height), and gives bl_tail the strip as the picture's place, so a Border's frame line sits inside
 * the strip too. Photo modes (mx_photo), stills grid (155 / 2047). */
 .balign 4
cr_px:                            /* the picture's place (x0, y0, w, h) and the strip's (x0, y0, w, h) */
 .long 0
cr_py:
 .long 0
cr_pw:
 .long 0
cr_ph:
 .long 0
cr_sx:
 .long 0
cr_sy:
 .long 0
cr_sw:
 .long 0
cr_sh:
 .long 0

/* cr_gm: `call cr_gm,[d2,d3,a2,a3],28` from bl_gv (after its own work), a0 -> the grid value, a3 = bl_gv's mx_photo
 * (0: not the stills grid 155 / 2047, or not a photo mode): + BL_C when a crop is set and the value draws lines
 * (thirds 1, 6x4 5, golden 6, #104 Cross 10 / Ticks 11, or a Border's value). */
cr_gm:
 movbu (CR_A1),d0
 cmp 5,d0
 bcs 9f
 cmp 8,d0
 bcc 9f
 mov a3,d0                        /* bl_gv's mx_photo */
 cmp 0,d0
 beq 9f
 mov a0,a2
 mov (a2),d0
 mov d0,d1
 and 0xfffff900,d1                /* #127: drop the low byte (v, L), BL_C (bit 9, ours here anyway) and BLB
                                     * (bit 10, black Border) so the test below sees only BL_V */
 cmp BL_V,d1
 beq 2f                           /* a Border's value: its frame goes in the strip too */
 cmp 0,d1
 bne 9f
 cmp 1,d0
 beq 2f
 cmp 5,d0
 beq 2f
 cmp 10,d0                        /* #104: Cross / Ticks (gridlines.s) */
 beq 2f
 cmp 11,d0
 beq 2f
 cmp 6,d0
 bne 9f
2:
 or BL_C,d0
 mov d0,(a2)
9:
 ret [d2,d3,a2,a3],28

 .macro CRMAP off, p0, pn, s0, sn  /* the u16 at (\off,a0): from the picture's (\p0, \pn) to the strip's (\s0, \sn) */
 movhu (\off,a0),d0
 mov (\p0),d1
 sub d1,d0
 bcc 7771f
 clr d0                           /* (never left of / above the picture) */
7771:
 mov (\sn),d1
 mul d1,d0
 clr d1
 mov d1,mdr
 mov (\pn),d1
 divu d1,d0
 mov (\s0),d1
 add d1,d0
 movhu d0,(\off,a0)
 .endm

/* cr_gx <- jmp from bl_tail (its frame: no calls; it returns through the stack, so mdr is free): a2 = bl_r (5 + 3 line
 * rects {x0, y0, x1, y1}), a3 = bl_q (the picture's x0, x1, y0, y1). -> jmp bl_cgb with bl_q = the strip. */
cr_gx:
 movhu (0,a3),d0
 mov d0,(cr_px)
 movhu (2,a3),d1
 sub d0,d1
 mov d1,(cr_pw)
 movhu (4,a3),d0
 mov d0,(cr_py)
 movhu (6,a3),d3
 sub d0,d3
 mov d3,(cr_ph)
 movbu (CR_A1),d0
 cmp 5,d0
 bne 1f
 mov d3,(cr_sh)                   /* 5:4 in 4:3: full height, width h x 5 / 4 */
 mov d3,d0
 mov 5,d2
 mul d2,d0
 lsr 2,d0
 mov d0,(cr_sw)
 bra 3f
1:
 mov d1,(cr_sw)                   /* XPan / 21:9 in 16:9: full width, height w x 24 / 65 or w x 9 / 21 */
 mov d1,d2
 cmp 6,d0
 bne 2f
 mov 24,d0
 mov 65,d3
 bra 21f
2:
 mov 9,d0
 mov 21,d3
21:
 mul d2,d0
 clr d1
 mov d1,mdr
 divu d3,d0
 mov d0,(cr_sh)
3:
 mov (cr_sh),d0                   /* never larger than the picture */
 mov (cr_ph),d1
 cmp d1,d0
 bls 31f
 mov d1,(cr_sh)
31:
 mov (cr_sw),d0
 mov (cr_pw),d1
 cmp d1,d0
 bls 32f
 mov d1,(cr_sw)
32:
 mov (cr_pw),d0                   /* centred */
 mov (cr_sw),d1
 sub d1,d0
 lsr 1,d0
 mov (cr_px),d1
 add d1,d0
 mov d0,(cr_sx)
 mov (cr_ph),d0
 mov (cr_sh),d1
 sub d1,d0
 lsr 1,d0
 mov (cr_py),d1
 add d1,d0
 mov d0,(cr_sy)
 mov (cr_pw),d0
 cmp 0,d0
 beq 8f
 mov (cr_ph),d0
 cmp 0,d0
 beq 8f
 clr d3                           /* each line rect that is not empty */
4:
 mov a2,a0
 add d3,a0
 mov (a0),d0
 mov (4,a0),d1
 or d1,d0
 beq 7f
 CRMAP 0, cr_px, cr_pw, cr_sx, cr_sw
 CRMAP 2, cr_py, cr_ph, cr_sy, cr_sh
 CRMAP 4, cr_px, cr_pw, cr_sx, cr_sw
 CRMAP 6, cr_py, cr_ph, cr_sy, cr_sh
7:
 add 8,d3
 cmp 64,d3
 bcs 4b
8:
 mov (cr_sx),d0                   /* the strip -> bl_q */
 movhu d0,(0,a3)
 mov (cr_sw),d1
 add d1,d0
 movhu d0,(2,a3)
 mov (cr_sy),d0
 movhu d0,(4,a3)
 mov (cr_sh),d1
 add d1,d0
 movhu d0,(6,a3)
 jmp bl_cgb

/* ---- Crop round 3: the AF target (camera, round 2: still not drawn at XPan; camera, round 3: drawn and moved).
 * (A copy of the AF driver's live view pair at 0x60882acd was mapped too; the round 3 camera log showed it never ran,
 * so round 4 leaves it out.) */

/* (d) Round 3, the cause (pinned om-emu reproduces the camera): the GUI's screen spec builder (0x611cb1c4..) copies
 * Image Aspect (its facade read at 0x611cadba into the object's +1056) into the spec's ratio byte (+9, 0x611cb24d);
 * 0x611caf1d then picks the layout element from it (1, 2, 3, 4, 9 only; any other ratio keeps element 1), and the AF
 * target screen's layout search 0x61291206 looks up (element, ratio) in tables for ratios 1, 2, 3, 4, 9, 10: at XPan
 * (1, 6) found nothing, so no target and no area outline were drawn. cr_spec: a crop's ratio -> its base in the spec
 * (5 -> 1, 6 / 7 -> 3); the element and the layouts follow its base's. */
cr_spec:                          /* jmp from 0x611cb24d (a3 = the spec; d0 / a0 free) */
 mov (8,sp),a0                    /* the stock: mov (8,sp),a0; mov (a0),d0; movbu d0,(9,a3) */
 mov (a0),d0
 movbu d0,(9,a3)
 movbu (9,a3),d0
 cmp 5,d0
 bne 1f
 mov 1,d0
 bra 3f
1:
 cmp 6,d0
 beq 2f
 cmp 7,d0
 bne 9f
2:
 mov 3,d0
3:
 movbu d0,(9,a3)
 mov (cr_spn),d0
 inc d0
 mov d0,(cr_spn)
9:
 jmp cr_spec_back                 /* 0x611cb253 */
 .balign 4
cr_spn:                           /* specs mapped this power-on (the log) */
 .long 0
.section .hook_crg,"ax"
 jmp cr_spec                      /* stock 0x611cb24d: mov (8,sp),a0; mov (a0),d0; movbu d0,(9,a3) */
 .byte 0xcb
.section .ext12,"ax"

/* #220 (2026-12-23): six more GUI reads of 269 that only know the stock ratios: the panels' AF position guide (three
 * layouts; on the first, XPan and 5:4 drew only a dot at the top left, om-emu; the other two by analysis) and the AF
 * target of the sequential shooting screen (its area key). Each site is `mov 269,d0; calls (a2)`, the settings object's read into *a1; the stub does
 * that, then hands the value's place to cr_rb. None of them uses d0, d1, a0 or a1 after the read. The value gets the
 * ratio the crop sits inside, as in cr_gv; cr_akr narrows the area to the strip where a key is used. */
cr_rb:                            /* a0 -> the ratio read: 5 -> 1, 6 / 7 -> 3 (d0 used) */
 mov (a0),d0
 cmp 5,d0
 bne 1f
 mov 1,d0
 bra 3f
1:
 cmp 6,d0
 beq 2f
 cmp 7,d0
 bne 9f
2:
 mov 3,d0
3:
 mov d0,(a0)
9:
 ret [],0
cr_rg1:                           /* 0x611e429e: the full panel's position guide */
 mov 269,d0
 calls (a2)
 mov a3,a0
 call cr_rb,[],0
 jmp cr_rg1_back
cr_rg2:                           /* 0x611eabe5: the same on the second panel layout */
 mov 269,d0
 calls (a2)
 mov a3,a0
 call cr_rb,[],0
 jmp cr_rg2_back
cr_rg3:                           /* 0x611d5187: the same on the third panel layout */
 mov 269,d0
 calls (a2)
 mov sp,a0
 add 16,a0
 call cr_rb,[],0
 jmp cr_rg3_back
cr_rc1:                           /* 0x6122bc2d: sequential shooting's AF target: the screen opens */
 mov 269,d0
 calls (a2)
 mov d2,a0
 call cr_rb,[],0
 jmp cr_rc1_back
cr_rc2:                           /* 0x6122c2ba: its update, first read */
 mov 269,d0
 calls (a2)
 mov d2,a0
 call cr_rb,[],0
 jmp cr_rc2_back
cr_rc3:                           /* 0x6122c348: its update, second read */
 mov 269,d0
 calls (a2)
 mov (28,sp),a0
 call cr_rb,[],0
 jmp cr_rc3_back
.section .hook_rg1,"ax"
 jmp cr_rg1                       /* stock 0x611e429e: mov 269,d0; calls (a2) */
.section .hook_rg2,"ax"
 jmp cr_rg2                       /* stock 0x611eabe5: mov 269,d0; calls (a2) */
.section .hook_rg3,"ax"
 jmp cr_rg3                       /* stock 0x611d5187: mov 269,d0; calls (a2) */
.section .hook_rc1,"ax"
 jmp cr_rc1                       /* stock 0x6122bc2d: mov 269,d0; calls (a2) */
.section .hook_rc2,"ax"
 jmp cr_rc2                       /* stock 0x6122c2ba: mov 269,d0; calls (a2) */
.section .hook_rc3,"ax"
 jmp cr_rc3                       /* stock 0x6122c348: mov 269,d0; calls (a2) */
.section .ext12,"ax"

/* ---- Crop built-in 5 (#204; owner 2026-12-17: "focus should only cover visible strip just like every other crop
 * mode"). The AF target screens take the area the target may move in from 0x6129212b: {u8 key, column min, max, row
 * min, max} on the 39 x 27 AF point grid, 15 rows at 0x615ee5c0, the key from the GUI spec (1 = 4:3 0..38 / 0..26,
 * 3 = 16:9 rows 4..22, 4 = 1:1 columns 5..33, ...). cr_spec gives the crops their base's spec, so the key was 4:3's /
 * 16:9's and the target went into the bars. cr_akr, by Image Aspect as stored (CR_A1; the screen caches its area when it
 * opens, before a new spec is built) and only with the switch at photo (UI_PSW 2; movies keep their own area): key 3 at
 * XPan / 21:9 -> 16 / 17, key 1 at 5:4 -> 18, looked up in
 * cr_akt (the stock rows + the crops', crop.py), whose rows hold only the points inside the strip (as the camera's own
 * 1:1 / 3:4 rows do): XPan rows 7..19, 21:9 rows 6..20, 5:4 columns 2..36. The loop's count (cmp 15 at 0x61292156)
 * is 21 (crop.py). Two more cases have rows of their own (feffef on #210, 2026-12-21): the Digital Tele-converter on
 * (setting 34; the stock's keys 8 / 10, half the frame): 19 = XPan / 21:9 rows 10..16, 20 = 5:4 columns 11..27, as the
 * target's limits (0x603f42e5, +-3 / +-8); Sequential SH2 / ProCap SH2 (setting 3265 = 41 / 43; 4:3's key 2, rows
 * 2..24): 21 = 5:4 columns 2..36 of those rows (16:9's key 3 is the same there). cr_afw gives the AF module's points and
 * crop.py the target's limits the same windows. */
 .macro AKMAP                     /* d0 = a key (extbu) -> the crop's own (photo modes, Image Aspect 5 / 6 / 7); uses d1 */
 movbu (UI_PSW),d1
 cmp 2,d1
 bne 9f
 movbu (CR_A1),d1
 cmp 5,d1
 beq 1f
 cmp 6,d1
 beq 2f
 cmp 7,d1
 bne 9f
2:                                /* XPan / 21:9 (base 16:9) */
 cmp 10,d0
 beq 3f                           /* 16:9's with the Digital Tele-converter on -> 19 */
 cmp 3,d0
 bne 9f
 mov d1,d0
 add 10,d0                        /* 6 / 7 -> 16 / 17 */
 bra 8f
3:
 mov 19,d0
 bra 8f
1:                                /* 5:4 (base 4:3) */
 cmp 8,d0
 beq 4f                           /* 4:3's with the Digital Tele-converter on -> 20 */
 cmp 2,d0
 beq 5f                           /* 4:3's in Sequential SH2 / ProCap SH2 -> 21 */
 cmp 1,d0
 bne 9f
 mov 18,d0
 bra 8f
4:
 mov 20,d0
 bra 8f
5:
 mov 21,d0
8:
 mov (cr_akn),d1
 inc d1
 mov d1,(cr_akn)
9:
 .endm
cr_akr:                           /* jmp from 0x6129212f (d0 = the key, extbu; d1 / a2 free; retf after: no call) */
 AKMAP
 mov cr_akt,a2
 jmp cr_akr_back                  /* 0x61292135: setlb */

/* The target's move itself (0x61291330, the AF target screens' arrow keys) looks the table up a third time (pointer
 * and count: crop.py), by the spec's key (0x6129136d, cr_spec's base) or 0x612925b1's (cr_akq): cr_akm maps it as
 * cr_akr does (om-emu: without it the target stepped to 16:9's edge at XPan, which the target's limits then refused,
 * and the screen reset it to the far side). */
cr_akm:                           /* jmp from 0x61291370 (d0 = the key, low byte; d1 free) */
 extbu d0
 AKMAP
 mov 0x615f11be,d1                /* the stock: mov 0x615f11be,d1 (a log string) */
 jmp cr_akm_back                  /* 0x61291376 */
 .balign 4
cr_akn:                           /* lookups given a crop's area this power-on (debug log) */
 .long 0
cr_akt:                           /* 21 x 5 B: the stock 15 rows, then the crops' 16..21 (crop.py) */
 .space 21*5
 .balign 4
.section .hook_cak,"ax"
 jmp cr_akr                       /* stock 0x6129212f: mov 0x615ee5c0,a2 */
 .byte 0xcb
.section .ext12,"ax"

/* The target's step (0x6119c350, the AF target screens' move) clamps the new position to the area from 0x612926b2,
 * which looks the same table up (pointer and count: crop.py) by a key of its own, 0x612925b1, from Image Aspect read
 * as it is: 1, 2, 3, 4, 9 -> 1..5 (other cases for the smaller areas), anything else -> 0, found nowhere, so the clamp
 * took stale stack bytes (om-emu: at XPan the target went past the strip's edge and jumped to the far side). cr_akq:
 * a key of 0 in a photo mode at 5 / 6 / 7 -> the crop's area for the same settings the stock looks at: 18 / 16 / 17, with
 * the Digital Tele-converter on 20 / 19 / 19, in SH2 21 at 5:4. */
cr_akq:                           /* jmp from 0x612926ad (d2 = the key; sp: +4 setting 34, +8 Image Aspect, +12 3265) */
 mov d2,d0
 cmp 0,d0
 bne 9f
 movbu (UI_PSW),d1
 cmp 2,d1
 bne 9f
 mov (8,sp),d1
 cmp 5,d1
 beq 1f
 cmp 6,d1
 beq 2f
 cmp 7,d1
 bne 9f
2:
 mov d1,d0
 add 10,d0                        /* 6 / 7 -> 16 / 17 */
 mov (4,sp),d1
 cmp 0,d1
 beq 8f
 mov 19,d0
 bra 8f
1:
 mov 20,d0
 mov (4,sp),d1
 cmp 0,d1
 bne 8f                           /* the tele-converter first, as the stock (0x612925f6) */
 mov 21,d0
 mov (12,sp),d1
 cmp 41,d1
 beq 8f
 cmp 43,d1
 beq 8f
 mov 18,d0
8:
 mov (cr_akn),d1
 inc d1
 mov d1,(cr_akn)
9:
cr_akq_r:                         /* (emu_test.py crop-af-target-half-size-area stops here) */
 extbu d0
 ret [d2,d3,a2],32                /* the stock's own return (0x612926af) */
.section .hook_cam,"ax"
 jmp cr_akm                       /* stock 0x61291370: mov 0x615f11be,d1 */
 .byte 0xcb
.section .hook_caq,"ax"
 jmp cr_akq                       /* stock 0x612926ad: mov d2,d0; extbu d0; ret [d2,d3,a2],32 */
.section .ext12,"ax"

/* ---- Subject frames (camera, v0.41.1: no white face / eye frames in live view at 5:4 / XPan / 21:9; the AF targets
 * still found the eye). The detection (mdet_laf_dl_get_subject_detect_frame, 0x6087256d) hands its frames over with the
 * ratio it worked at, and knows 1, 2, 3, 4, 9, 10 only: anything else is handed over as 1 (4:3). The frame drawing
 * (0x6104274d, a CPU 3 task) compares that with Image Aspect as it is (d3) and draws no frame when they differ, so never
 * at 5 / 6 / 7. The frames are in the same 640 x 480 picture at every ratio (the ratio only trims the area, 0x60a0bed4),
 * and d3 then only picks the screen's row for them (0x60046a03). cr_sf, at the compare: 5 -> 1 (4:3's row); 6 / 7 -> 3
 * (16:9's row: full width, centred, as the strips), and the 1 handed over there counts as 3. Registers only (it runs on
 * CPU 3); any other ratio: the stock instructions. The hook stays inside one 16-byte cache line: the SD card build puts
 * it in while CPU 3 runs, and empties CPU 0's instruction cache only. */
cr_sf:                            /* jmp from 0x61042760 (a2 = the frames, d3 = Image Aspect; d0 / d1 free) */
 movbu (a2),d1                    /* the stock: movbu (a2),d1; clr d0; movhu d0,(16,sp); cmp d3,d1 */
 clr d0
 movhu d0,(16,sp)
 cmp 5,d3
 beq 1f
 cmp 6,d3
 beq 2f
 cmp 7,d3
 bne 9f
2:
 mov 3,d3
 cmp 1,d1
 bne 9f
 mov 3,d1
 bra 9f
1:
 mov 1,d3
9:
 cmp d3,d1
 jmp cr_sf_back                   /* 0x61042767: bne (no frames) */
.section .hook_crf,"ax"
 jmp cr_sf                        /* stock 0x61042760: see cr_sf */
 .byte 0xcb, 0xcb
.section .ext12,"ax"

/* ---- Subject frames kept inside the crop (crop built-in 3; camera cb2: "the subject frame lines still went beyond the
 * crop" at 21:9 and XPan). cr_sf hands XPan / 21:9 16:9's row and 5:4 4:3's; each row ends in the clip rectangle the
 * frames are cut to {x0, y0, x1, y1} at +16 (0x60046a8f -> 0x60046a35), so the frames ran over the bands. cr_sfr, after
 * the row pick of the frame hand-over: with Image Aspect 5 / 6 / 7 the row is copied to cr_sfw and its clip narrowed,
 * centred, to the crop's share of it: XPan / 21:9 the height (24/65 and 3/7 of the width, over 16:9's 9/16), 5:4 the
 * width (15/16 of 4:3's). The same for every screen's row (rear, viewfinder, HDMI). A frame partly outside is cut at
 * the strip's edge, one wholly outside gets no height, as the stock does at its own ratios' edges. CPU 3, registers
 * and cr_sfw only. */
cr_sfr:                           /* jmp from 0x610427a0 (d1 = the row, the stock's add d0,d1 done; d0, d2, d3, a0, a1 free) */
 mov (8,sp),a0
 movbu (12781,a0),d2              /* Image Aspect as the drawing has it (+0x31ed) */
 mov 61440,d3                     /* 5:4: 15 / 16 of 4:3's width, x 65536 */
 mov 16,d0                        /* the clip's x0 (x1 at +20) */
 cmp 5,d2
 beq 2f
 mov 43018,d3                     /* XPan: (24 / 65) / (9 / 16) x 65536 */
 mov 18,d0                        /* the clip's y0 (y1 at +22) */
 cmp 6,d2
 beq 2f
 mov 49932,d3                     /* 21:9: (3 / 7) / (9 / 16) x 65536 */
 cmp 7,d2
 bne 9f
2:
 mov d1,a0                        /* the row, 24 B, to cr_sfw */
 mov cr_sfw,a1
 mov 6,d2
3:
 mov (a0),d1
 mov d1,(a1)
 add 4,a0
 add 4,a1
 add -1,d2
 bne 3b
 mov cr_sfw,a0
 add d0,a0                        /* a0 -> the clip's low edge, its high edge at +4 */
 movhu (a0),d0
 movhu (4,a0),d2
 sub d0,d2                        /* d2 = the clip's size */
 mov d2,d1
 mul d3,d1
 lsr 16,d1                        /* d1 = the crop's share */
 sub d1,d2
 lsr 1,d2
 add d2,d0                        /* centred */
 movhu d0,(a0)
 add d1,d0
 movhu d0,(4,a0)
 mov (cr_sfk),d0
 inc d0
 mov d0,(cr_sfk)
 mov cr_sfw,d1
9:
 mov d1,(12,sp)
 movhu (16,sp),d3
 jmp cr_sfr_back                  /* 0x610427a5: clr d2 */
 .balign 4
cr_sfw:                           /* the row, its clip narrowed to the crop */
 .space 24
cr_sfk:                           /* rows narrowed this power-on (debug log) */
 .long 0
.section .hook_csf,"ax"
 jmp cr_sfr                       /* stock 0x610427a0: mov d1,(12,sp); movhu (16,sp),d3 (review: 0x6104279f's jump
                                   * crossed the cache line at 0x610427a0; one instruction later it sits in one line) */
.section .ext12,"ax"

/* ---- Crop round 5: the live histogram (camera, round 3: at XPan "one tall spike at black above a low curve": the
 * dark bands above and below the strip counted; round 4's wrapper on 0x60c772c0 never ran: "histogram area 0 x 0").
 * The live histogram's area is handed to the display by Dev_HistogramFactory's Set_Histogram_CalcMode (0x60dc4bb1,
 * a method: entry `movm [d2,d3,a2,a3],(sp); add -256,sp`, d0 the mode, a1 -> the main area {x, y, w, h}, d1 -> the sub
 * area; it copies them for 0x6041847b). cr_dhm at its entry: the stock entry, then cr_trim on the main area, then the
 * stock body. cr_trim: with a crop set, an area larger than the crop is trimmed to
 * it, centred (XPan / 21:9: full width; 5:4: full height). Camera-only (om-emu does not run the live view). */
 .balign 4
cr_hw:                            /* the last main area asked (w, h), areas trimmed this power-on */
 .long 0
cr_hh:
 .long 0
cr_hn:
 .long 0
cr_dhm:                           /* jmp from 0x60dc4bb1 */
 movm [d2,d3,a2,a3],(sp)          /* the stock entry */
 add -256,sp
 cmp 0,a1
 beq 9f
 call cr_trim,[],0                /* d0, d1, a0, a1 kept (the method's inputs) */
9:
 jmp cr_dhm_back                  /* 0x60dc4bb7 */

cr_trim:                          /* `call cr_trim,[],0`, a1 -> {x, y, w, h} (u16); uses d2, d3, a2, mdr only */
 movhu (4,a1),d2
 mov d2,(cr_hw)
 movhu (6,a1),d2
 mov d2,(cr_hh)
 movbu (CR_A1),d3
 cmp 5,d3
 beq 5f
 cmp 6,d3
 beq 6f
 cmp 7,d3
 bne 9f
 mov 9,d2                         /* 21:9: h' = w x 9 / 21 */
 mov 21,a2
 bra 7f
6:
 mov 24,d2                        /* XPan: h' = w x 24 / 65 */
 mov 65,a2
7:
 movhu (4,a1),d3
 mul d2,d3
 clr d2
 mov d2,mdr
 mov a2,d2
 divu d2,d3                       /* d3 = h' */
 movhu (6,a1),d2                  /* h */
 cmp d2,d3
 bcc 9f                           /* not larger than the crop: as it is */
 movhu d3,(6,a1)
 sub d3,d2
 lsr 1,d2
 movhu (2,a1),d3
 add d2,d3
 movhu d3,(2,a1)                  /* y + (h - h') / 2 */
 bra 8f
5:
 movhu (6,a1),d3                  /* 5:4: w' = h x 5 / 4 */
 mov 5,d2
 mul d2,d3
 lsr 2,d3
 movhu (4,a1),d2
 cmp d2,d3
 bcc 9f
 movhu d3,(4,a1)
 sub d3,d2
 lsr 1,d2
 movhu (0,a1),d3
 add d2,d3
 movhu d3,(0,a1)                  /* x + (w - w') / 2 */
8:
 mov (cr_hn),d2
 inc d2
 mov d2,(cr_hn)
9:
 ret [],0
.section .hook_crh,"ax"
 jmp cr_dhm                       /* stock 0x60dc4bb1: movm [d2,d3,a2,a3],(sp); add -256,sp */
 .byte 0xcb
.section .ext12,"ax"

/* (Round 6's playback stack diagnosis found the label's widget path: 0x611509bc reads the photo info's ratio code
 * (+78) and shows entry code - 1 of the 5-entry list; research/NOTES.md. Removed in round 7.) */

/* ---- Crop round 7: the Border inside the crop (camera, round 6: "the borders get cropped off on the new crop
 * sizes"). bd_run (editor.s) paints the border on the finished buffer, which is the full 4:3 frame: the camera cuts the
 * photo it keeps out of it afterwards, so at any other ratio the border's top / bottom or sides fell outside.
 * 2026-11-18 (owner's camera, Border 5: the border cut off at 16:9, 3:2, 1:1 and 3:4, the camera's own ratios): the
 * same for every ratio, from one table by Image Aspect id (cr_bdt).
 * cr_bdc: `call cr_bdc,[d2,d3,a2,a3],28` from bd_run after its checks, d0 = W, a0 -> bd_run's locals ((8) P pairs,
 * (12) H, (16) pitch, (20) bus) -> d0 = the W to use (a0 kept). A ratio cut from the rows (3:2, 16:9, XPan, 21:9) keeps
 * the full width and Hc = ((W num + add) / (den << q)) << q rows, centred (y0 even); one cut from the sides (1:1, 5:4,
 * 3:4) keeps the full height and Wc = ((H num + add) / (den << q)) << q, centred; a buffer no larger is left as it is.
 * The width B then follows the crop's short side, as the live view frame line (round 2). The stock ratios' rounding
 * gives the camera's own photo sizes (0x606e60c0 / 0x606e6270) for every size of 4:3 frame they list (5184 x 3888:
 * 5184 x 3456, 5184 x 2920, 3888 x 3888, 2912 x 3888); 5:4, XPan and 21:9 as round 7. research/border/model.py
 * crop_area is the exact model. */
 .set CR_MR, 32                    /* 2026-11-18: the border goes this many rows / pairs past a crop's cut sides (as */
 .set CR_MP, 16                   /* far as the buffer goes): the camera cuts its 1600 px preview a few px wider */
 .balign 4
cr_mr:                            /* -> bd_run: rows past the cut top / bottom, pairs past the cut sides (0: no crop) */
 .long 0
cr_mp:
 .long 0
cr_bdt:                           /* by Image Aspect id 1..9: side (1 rows, 2 sides, 0 none), num, den, q; u16 add, 0 */
 .byte 0, 0, 0, 0
 .hword 0, 0                      /* 1 4:3 */
 .byte 1, 2, 3, 3
 .hword 23, 0                     /* 2 3:2: W 2 / 3 up to 8 */
 .byte 1, 9, 16, 3
 .hword 127, 0                    /* 3 16:9: W 9 / 16 up to 8 */
 .byte 2, 1, 1, 4
 .hword 0, 0                      /* 4 1:1: H down to 16 */
 .byte 2, 5, 4, 4
 .hword 32, 0                     /* 5 5:4: H 5 / 4 to the nearest 16 (round 7) */
 .byte 1, 24, 65, 4
 .hword 520, 0                    /* 6 XPan 65:24: W 24 / 65 to the nearest 16 (round 7) */
 .byte 1, 9, 21, 4
 .hword 168, 0                    /* 7 21:9: W 9 / 21 to the nearest 16 (round 7) */
 .byte 0, 0, 0, 0
 .hword 0, 0                      /* 8 7:5 (not offered) */
 .byte 2, 3, 4, 4
 .hword 32, 0                     /* 9 3:4: H 3 / 4 to the nearest 16 */
cr_bdc:
 clr d1
 mov d1,(cr_mr)
 mov d1,(cr_mp)
 mov a0,a3
 mov d0,a2                        /* W */
 movbu (CR_A1),d1
 add -1,d1
 cmp 9,d1
 bcc 9f                           /* not 1..9 */
 asl 3,d1
 mov cr_bdt,a0
 add d1,a0                        /* a0 -> the ratio's record */
 movbu (a0),d1                    /* side */
 cmp 0,d1
 beq 9f
 mov a2,d0                        /* rows: X = W */
 cmp 1,d1
 beq 1f
 mov (12,a3),d0                   /* sides: X = H */
1:
 movbu (1,a0),d1
 mul d1,d0                        /* X num */
 movhu (4,a0),d1
 add d1,d0                        /* + add */
 movbu (3,a0),d2                  /* q */
 movbu (2,a0),d1
 asl d2,d1                        /* den << q */
 clr d3
 mov d3,mdr
 divu d1,d0
 asl d2,d0                        /* Xc */
 movbu (a0),d1
 cmp 1,d1
 bne 5f
 mov (12,a3),d1                   /* H */
 cmp d1,d0
 bcc 9f
 mov d0,(12,a3)                   /* H = Hc */
 sub d0,d1
 lsr 1,d1
 and 0xfffffffe,d1                /* y0, even (the rows below: y0 or y0 + 1) */
 mov d1,d3                        /* rows past the cut: min(CR_MR, y0) */
 cmp CR_MR,d3
 bls 2f
 mov CR_MR,d3
2:
 mov d3,(cr_mr)
 mov (16,a3),d0
 mul d0,d1
 mov (20,a3),d0
 add d1,d0
 mov d0,(20,a3)                   /* bus + y0 pitch */
 bra 9f
5:
 mov a2,d1                        /* W */
 cmp d1,d0
 bcc 9f
 mov d0,a2                        /* W = Wc */
 sub d0,d1                        /* W - Wc = the left offset in bytes ((W - Wc) / 2 px, 2 bytes each) */
 mov d1,d3                        /* pairs past the cut: min(CR_MP, (W - Wc) / 4, the same on the right) */
 lsr 2,d3
 cmp CR_MP,d3
 bls 3f
 mov CR_MP,d3
3:
 mov d3,(cr_mp)
 mov (20,a3),d2
 add d1,d2
 mov d2,(20,a3)
 lsr 1,d0
 mov d0,(8,a3)                    /* P = Wc / 2 */
9:
 mov a2,d0
 mov a3,a0
 ret [d2,d3,a2,a3],28

/* ---- (Crop round 7's playback info diagnosis, cr_pbi at 0x6057fb1b, is removed: that hook sat in section 2 and jumped
 * into section 6's extension, and the camera boot-looped. research/NOTES.md "Crop round 7: the boot loop".) */

/* ---- Crop round 9c: the playback ratio label (2026-11-17). Playback sorts a photo by its shape into the five stock
 * ratios (the GUI's 0x61101381: w x 10000 / h against 8750 / 11667 / 14166 / 16389 -> codes 3, 5, 1, 2, else 4), so
 * XPan / 21:9 show 16:9's label (10930) and 5:4 4:3's (10931). Round 9 changed the camera's own values and 9b
 * patched the label elements to 8 states; both rebooted the camera in image review, 9b also for a plain 3:4 photo
 * (research/NOTES.md "Crop round 9b: the reboot"). Round 9c changes no stock value or layout: the single frame's info
 * build (CPlaySingleFrame::SimplePlayCommon, right after its 0x61101381 call at 0x61113417) notes the crop shape from
 * the photo's own w x h in cr_pbk (6 5:4, 7 XPan, 8 21:9, else 0), and cr_ic answers that label's picture request
 * with ours (the top bar's, drawn as 10930 / 10931) in playback. The widget asks the picture getter (0x610f5611,
 * our .hook_ic) at each draw and keeps no copy (0x610db0df: its 32 slots at +172 stay 0). The quality label stays
 * as stock (none for a crop). The hook is in section 7, the code in .ext12 (section 6, loaded before it). */
cr_pbk:
 .byte 0
 .balign 4
cr_pbsv:                          /* cr_pbk1: d0, d1; the label updates: d1 */
 .space 12
cr_pbk1:                          /* jmp from 0x6111341e (d0 = the stock code; a2 -> w, a3 -> h; d2 and a0 are set
                                     by the stock instructions next) */
 mov d0,(cr_pbsv)
 mov d1,(cr_pbsv + 4)
 clr d2
 movhu (a3),d1                    /* h */
 cmp 0,d1
 beq 8f
 mov d1,a0
 lsr 4,d1
 add a0,d1
 add a0,d1                        /* 2h + h/16 (2.0625) */
 movhu (a2),d0                    /* w */
 cmp d1,d0
 bls 4f
 mov a0,d1                        /* wide: XPan above 2h + h/2 + h/64 (2.5156), else 21:9 */
 lsr 6,d1
 add a0,d1
 add a0,d1
 mov a0,d2
 lsr 1,d2
 add d2,d1
 mov 7,d2
 cmp d1,d0
 bhi 8f
 mov 8,d2
 bra 8f
4:
 mov a0,d1                        /* 5:4: h + h/8 + h/32 + h/64 (1.1719) < w <= h + h/4 + h/32 + h/128 (1.2891) */
 lsr 3,d1
 add a0,d1
 mov a0,d2
 lsr 5,d2
 add d2,d1
 mov a0,d2
 lsr 6,d2
 add d2,d1
 clr d2
 cmp d1,d0
 bls 8f
 mov a0,d1
 lsr 2,d1
 add a0,d1
 mov a0,d2
 lsr 5,d2
 add d2,d1
 mov a0,d2
 lsr 7,d2
 add d2,d1
 clr d2
 cmp d1,d0
 bhi 8f
 mov 6,d2
8:
 movbu d2,(cr_pbk)
 add -8,sp                        /* #93: the photo's own film for its picture-mode label (playfilm.s pb_note); our */
 call pb_note,[d2,d3,a2,a3],24    /* own call slot below SimplePlayCommon's frame */
 add 8,sp
 mov (cr_pbsv),d0
 mov (cr_pbsv + 4),d1
 mov (2844,sp),d2                 /* the stock instructions */
 mov 78,a0
 jmp cr_pbk1_back                 /* 0x61113424 */
.section .hook_crk,"ax"
 jmp cr_pbk1                      /* stock 0x6111341e: mov (2844,sp),d2; mov 78,a0 */
 .byte 0xcb
.section .ext12,"ax"

.section .hook_crl,"ax"
 call cr_lbs,[d2,a2],12           /* stock 0x611509c2: call 0x6128abe0,[d2,a2],12 (the ratio label's choice) */
.section .ext12,"ax"

/* ---- Crop built-in review (crombach, 2026-12-20): stepping in playback from an XPan photo to a 21:9 one (or from a
 * 16:9 photo to a crop, a 4:3 one to 5:4, and back) left the ratio label of the photo before. The label widget's
 * choice is the photo info's ratio code - 1 (0x611509bc), and both crops of a pair have the same code (XPan / 21:9
 * 16:9's, 5:4 4:3's: cr_pbk1). The choice setter (0x6128abe0, scw_set) does nothing when the choice is the one the
 * widget holds, so the widget was not drawn again and cr_ic was not asked for the new photo's picture. cr_lbs: when
 * the photo's crop shape (cr_pbk) differs from the one last set here, it sets another choice first, then the photo's,
 * so the widget draws again (the same way as fl_scw, the Picture Mode cell after a film change, editor.s). Section 7
 * site -> section 6's extension (.ext12), loaded before it, as .hook_crk. */
 .balign 4
cr_lbn:                           /* times the label was made to draw again (debug log) */
 .long 0
cr_lbp:                           /* cr_pbk when the label's choice was last set */
 .byte 0
cr_lbs:                           /* a0 = the label widget, d0 = its choice; the call's frame as scw_set's own */
 movbu (cr_pbk),d1
 mov d1,a1
 movbu (cr_lbp),d1
 cmp a1,d1
 beq 9f
 mov a1,d1
 movbu d1,(cr_lbp)
 mov (cr_lbn),d1
 inc d1
 mov d1,(cr_lbn)
 add -12,sp
 mov a0,(4,sp)
 mov d0,(8,sp)
 mov d0,d1                        /* another choice: 1 for 0, else 0 (both on every list) */
 clr d0
 cmp 0,d1
 bne 1f
 mov 1,d0
1:
 call scw_set,[d2,a2],12
 mov (4,sp),a0
 mov (8,sp),d0
 add 12,sp
 mov (sp),d1                      /* MDR = our caller's return address again (the nested call overwrote it) */
 mov d1,mdr
9:
 jmp scw_set


/* ---- Crop round 10: the playback quality label (2026-11-17). The play component (Cmp_PlayComponentBase, section 6)
 * looks a photo's record mode up by its shape class and exact size (0x60c7c18a: {k, w, h, 0, code} per class); a
 * crop's size is in no table, so it gets 57, and the GUI's quality lookup (0x6110130d: file type d0, record mode d1
 * -> the quality picture code; SimplePlayCommon 0x611133cd -> item 197 + 260) has no entry for 57: no label. Round 9
 * changed 0x60c7c18a's result (and rebooted, most likely for its label elements). Round 10 changes no stock result:
 * cr_pqo only reads 0x60c7c18a's inputs and notes (cr_pqm / cr_pqw / cr_pqh) the code the crop's base size has (the
 * 16:9 entry of the same k and width for a wide crop, the 4:3 entry of the same k and height for a 5:4), and returns
 * into the stock function unchanged; cr_pqg gives SimplePlayCommon's quality lookup that code instead of 57 when the
 * photo's pictureSize is the noted one. Item 197 then holds the quality code a stock photo of the base size has. */
 .balign 4
cr_pqm:                           /* the base size's record mode for the last crop looked up (0: none) */
 .long 0
cr_pqw:
 .short 0
cr_pqh:
 .short 0
cr_pqsv:
 .space 12

cr_pqo:                           /* jmp from 0x60c7c18a ([d2,d3,a2,a3],20 frame, retf: mdr is the return, so no
                                     mul / div / call): d0 the mode, d1 the class (0 4:3, 1 16:9), a1 the compression,
                                     (24,sp) w, (28,sp) h. Reads only; d0 / d1 / a1 and the stack as they were. */
 mov d0,(cr_pqsv)
 mov d1,(cr_pqsv + 4)
 cmp 1,d0                         /* the modes the stock looks up */
 beq 1f
 cmp 5,d0
 bne 9f
1:
 movhu (28,sp),d3                 /* h */
 cmp 0,d3
 beq 8f
 movhu (24,sp),d2                 /* w */
 mov a1,d0                        /* k as the stock makes it: <= 3 0, <= 6 1, <= 8 2, else 3 */
 exthu d0
 mov 0,a3
 cmp 3,d0
 ble 2f
 mov 1,a3
 cmp 6,d0
 ble 2f
 mov 2,a3
 cmp 8,d0
 ble 2f
 mov 3,a3
2:
 cmp 1,d1
 bne 4f
 mov d3,d0                        /* 16:9 class: a wide crop when w > 2.0625 h */
 lsr 4,d0
 add d3,d0
 add d3,d0
 cmp d0,d2
 bls 8f
 mov 0x60ead1f8,a0                /* the 16:9 table (28): the entry of this k and width */
 mov 28,d1
3:
 movhu (a0),d0
 cmp a3,d0
 bne 31f
 movhu (2,a0),d0
 cmp d2,d0
 beq 7f
31:
 add 12,a0
 add -1,d1
 bne 3b
 bra 8f
4:
 cmp 0,d1
 bne 8f
 mov d3,d0                        /* 4:3 class: a 5:4 crop when w <= 1.28 h */
 lsr 5,d0
 add d3,d0
 mov d3,d1
 lsr 2,d1
 add d1,d0
 cmp d0,d2
 bhi 8f
 mov 0x60ead048,a0                /* the 4:3 table (36): the entry of this k and height */
 mov 36,d1
5:
 movhu (a0),d0
 cmp a3,d0
 bne 51f
 movhu (4,a0),d0
 cmp d3,d0
 beq 7f
51:
 add 12,a0
 add -1,d1
 bne 5b
 bra 8f
7:
 mov (8,a0),d0                    /* its code */
 mov d0,(cr_pqm)
 movhu d2,(cr_pqw)
 movhu d3,(cr_pqh)
 bra 9f
8:
 clr d0
 mov d0,(cr_pqm)
9:
 mov (cr_pqsv),d0
 mov (cr_pqsv + 4),d1
 mov d0,d3                        /* the stock instructions */
 mov 57,a3
 mov a3,(sp)
 jmp cr_pq_back                   /* 0x60c7c18f */
.section .hook_crq,"ax"
 jmp cr_pqo                       /* stock 0x60c7c18a: mov d0,d3; mov 57,a3; mov a3,(sp) */
.section .ext12,"ax"

cr_pqg:                           /* jmp from 0x611133cd (SimplePlayCommon: (1012,sp) the file type, (1016,sp) the
                                     record mode, (872,sp) / (874,sp) pictureSize; a0 / a1 free) */
 mov (1012,sp),d0                 /* the stock instructions */
 mov (1016,sp),d1
 cmp 57,d1                        /* the play component's miss */
 bne 9f
 mov d0,(cr_pqsv + 8)
 mov (cr_pqm),d0
 cmp 0,d0
 beq 8f
 movhu (872,sp),d0
 movhu (cr_pqw),d1
 cmp d1,d0
 bne 7f
 movhu (874,sp),d0
 movhu (cr_pqh),d1
 cmp d1,d0
 bne 7f
 mov (cr_pqm),d1                  /* the base size's record mode */
 bra 8f
7:
 mov 57,d1
8:
 mov (cr_pqsv + 8),d0
9:
 jmp cr_pqg_back                  /* 0x611133d5: call 0x6110130d */
.section .hook_crr,"ax"
 jmp cr_pqg                       /* stock 0x611133cd: mov (1012,sp),d0; mov (1016,sp),d1 */
 .byte 0xcb, 0xcb, 0xcb
.section .ext12,"ax"

/* ---- #97 (2026-11-20): Magnify in a crop, and the Image Aspect screen's sizes for 5:4 / XPan / 21:9.
 * (1) The live view's zoom (CapThr_ThroughImage, section 6) reads the ratio through its getAspectRatio 0x60c14644
 * (Image Aspect as it is: 6 at XPan; 10 / 1 / 3 in video and some scene modes) and turns it into a table row with a
 * compare chain for 1, 2, 3, 4, 9, 10 only. getZoomArea 0x60c15477 returns no area (0) for 5 / 6 / 7 and
 * adjustCoordinates 0x60c14581 reads the area's four limit bytes from address 0 without a check (om-emu, Magnify on
 * Delete at XPan: getZoomArea's miss 19 times per press); adjustZoomFrameLimitPos 0x60c13f91 takes 4:3's row. The two
 * getAspectRatio calls in those (hook_cz1 0x60c15483, hook_cz2 0x60c13f97) come here: the stock call, then cr_zm
 * gives the zoom tables the crop's base, 5:4 -> 4:3 (1), XPan / 21:9 -> 16:9 (3), as the AF target screen does
 * (cr_spec). getOutputSize / getOutputAspect / getTakeAreaSize, the other readers, keep the crop (round 1's cases).
 * Only in the zoom path (Magnify, MF assist); section 6 code into its own tail (ext6): no gate.
 * (2) The Image Aspect screen 0x611f9572 (Shooting Menu 1 > Image Aspect) shows the sizes of the ratio under its cursor
 * from 266-B records {u16 ratio, 11 UTF-16 sizes of 24 B} at 0x61577278, one each for 4:3, 16:9, 3:2, 1:1, 3:4: on 5:4 /
 * XPan / 21:9 nothing matched, so the sizes stayed the last ratio's and the row names (RAW, Large ...) went. hook_cz3
 * (0x611f965a, the loop's `add 0x61577278,a1`) hands the loop's first pass our record from the GUIDES.BIN code block
 * (xb_szr, made by crop.size_records from the camera's own size tables) for those three ratios; no block yet (before
 * the first half-press): the stock records, as before. Its name list is crop.py's (cr_ml0). */
 .set XB_SZO, 152                 /* xblock.s: the code block's word +152 = the offset of xb_szr */
.section .hook_cz1,"ax"
 jmp cr_za1                       /* stock 0x60c15483: call 0x60c14644,[d2],16 (getZoomArea) */
.section .hook_cz2,"ax"
 jmp cr_za2                       /* stock 0x60c13f97: call 0x60c14644,[d2],16 (adjustZoomFrameLimitPos) */
.section .hook_cz3,"ax"
 jmp cr_szr                       /* stock 0x611f965a: add 0x61577278,a1 */
 .byte 0xcb
.section .ext6,"ax"
cr_za1:
 call cr_gar,[d2],16              /* the stock call */
 call cr_zm,[],0
 jmp cr_za1_back                  /* 0x60c15488: mov d0,d2 */
cr_za2:
 call cr_gar,[d2],16
 call cr_zm,[],0
 jmp cr_za2_back                  /* 0x60c13f9c: mov d0,d2 */
 .balign 4
cr_zn:                            /* zoom table reads, and Magnify places after AF (cr_fau), given the crop's base (debug log) */
 .long 0
/* fixes2 (2026-11-20): ext6 is full with #99's code: cr_zm goes to the section-4 tail (loaded before section 6, whose
 * zoom code calls it, and cr_fau below for section 6's finishedAfUpdate), cr_szr to section 6's ext14 (loaded with section 6, before the section-7 GUI code
 * that jumps there). The code is fix97-1's, camera-tested. */
.section .ext4,"ax"
cr_zm:                            /* d0 = the ratio -> the one the zoom tables have (d1 used: free after the call) */
 cmp 5,d0
 bne 1f
 mov 1,d0                         /* 5:4 -> 4:3 */
 bra 2f
1:
 cmp 6,d0
 bcs 9f
 cmp 8,d0
 bcc 9f
 mov 3,d0                         /* XPan / 21:9 -> 16:9 */
2:
 mov (cr_zn),d1
 inc d1
 mov d1,(cr_zn)
9:
 ret [],0
/* #220 (2026-12-23): finishedAfUpdate 0x60c0dfa0 (section 6; the place Magnify opens at after AF) scales the focused
 * point by Image Aspect. On the two 16:9 outputs (types 16 / 17) its read 0x60c0e191 took only 3 and 10 as wide; it
 * calls this instead of the getter (crop.py): a crop as its base, whose coordinates the point is in. */
cr_fau:                           /* d0 = 269 -> d0 = the ratio */
 call cr_get,[],4
 call cr_zm,[],0
 ret [],4
/* ---- Crop built-in 6 (2026-12-18, #204; owner: RAW Data Edit offers the crops, "yes"): its 82 x 62 labels (cr_ic
 * CR_IC2 + 0..2), here for room (.ext12 is nearly full); section 6 as .ext12, read only by the GUI (section 7). */
.section .ext15,"ax"
 .balign 4
cr_d9:                            /* <6H3I> descriptors, filled by crop.py */
 .short 14, 0, 0, 8, 0, 0
 .long 0, 0, 0
cr_d10:
 .short 14, 0, 0, 8, 0, 0
 .long 0, 0, 0
cr_d11:
 .short 14, 0, 0, 8, 0, 0
 .long 0, 0, 0
 .balign 8
cr_pay2:                          /* their streams (crop.py) */
 .space 3712
cr_pend2:
/* ---- Crop built-in 6 (2026-12-18, #204; owner: a tag apps can read, "Do it"): the crop in the JPEG's XMP. The camera's
 * own data names XPan 7:6 (maker note AspectRatio) and 21:9 6:5, so the photo says which crop it is: cad:Crop="5:4" /
 * "XPan" / "21:9" (docs/FORMATS.md "XMP fields", Crop). `call cr_xmp,[d2,d3,a2,a3],28` from editor.s s_xmp after the
 * code block's look fields (or with no block), d2 = the packet as copied into this JPEG (2301 B; the camera's own
 * packet is never changed). With Image Aspect 5 / 6 / 7: the text goes in front of the packet's tail ("/>" and the
 * closing lines, XMP_TAIL), with the namespace first when no look field is there (the Rating's closing quote is then
 * followed by the tail itself); the tail moves right over the blank padding. Nothing when the packet is not one we
 * know (no Rating in its first 600 bytes, no tail before the end marker) or the padding is short. Locals (4) the name
 * (8) a scan point; `ret [d2,d3,a2,a3],28`.
 * cb10 (camera cb9, owner: a RAW shot at XPan developed in RAW Data Edit to 21:9 came out 21:9 but was tagged XPan):
 * the crop is the photo's own, not Image Aspect's: the photo-info block the camera writes the JPEG's Exif from (its
 * a0 to 0x60454b84 and to the XMP writer 0x60455cfa; all 3 callers, shooting 0x60558a64 and the edits 0x618e2b90 /
 * 0x6191eff6, pass the same) holds the maker note's AspectRatio at +0x1dc6 (tag 0x1112, 2 bytes; table entry
 * 0x6062b8b0, copied by the IFD writer 0x6045523d from a0 + the entry's offset): 5 5 / 6 6 / 7 7 for the crops, as the
 * photos' maker notes show (5:4 5 5, XPan 6 6, 21:9 7 7). cr_xsv (.ext1) keeps that a0 at the writer's entry (cr_xsp);
 * both bytes must agree. In .ext12 (section 6, as .ext15), moved from .ext15 on 2026-12-22: with main's #222 the two together
 * were 192 B over .ext15, and .ext12 has room again. */
.section .ext12,"ax"
cr_xmp:
 mov (cr_xsp),a0                  /* the photo-info block (cb10) */
 cmp 0,a0
 beq 90f
 movbu (0x1dc6,a0),d0             /* the maker note's AspectRatio, 2 bytes */
 movbu (0x1dc7,a0),d1
 cmp d0,d1
 bne 90f
 add -5,d0
 cmp 3,d0
 bcc 90f                          /* not a crop */
 asl2 d0
 mov cr_xmn,a0
 add d0,a0
 mov (a0),a0
 mov a0,(4,sp)                    /* the crop's name */
 clr d3
1:                                /* xmp:Rating=" in the first 600 bytes */
 mov d2,a0
 add d3,a0
 mov cr_xrat,a1
 mov 12,d0
 call cr_meq,[d2],8
 cmp 1,d0
 beq 2f
 inc d3
 cmp 600,d3
 bne 1b
 bra 90f
2:
 mov d2,a0
 add d3,a0
 movbu (13,a0),d0                 /* its closing quote */
 cmp 34,d0
 bne 90f
 add 14,a0
 mov a0,a2                        /* ins */
 mov d2,a3
 add 2282,a3                      /* the end marker's place (2301 - 19) */
3:                                /* the tail, first one at or after ins */
 cmp a3,a0
 bcc 90f
 movbu (a0),d0
 cmp 47,d0
 bne 4f
 mov a0,(8,sp)
 mov cr_xtl,a1
 mov 28,d0
 call cr_meq,[d2],8
 cmp 1,d0
 beq 5f
 mov (8,sp),a0
4:
 inc a0
 bra 3b
5:
 mov cr_xbuf,a1                   /* the text: (namespace,) cad:Crop="name" */
 mov (8,sp),a0
 cmp a0,a2
 bne 6f                           /* look fields there: their namespace is too */
 mov cr_xns,a0
 call cr_cpy,[],0
6:
 mov cr_xcrp,a0
 call cr_cpy,[],0
 mov (4,sp),a0
 call cr_cpy,[],0
 mov 34,d0
 movbu d0,(a1)
 inc a1
 mov a1,d3
 mov cr_xbuf,d0
 sub d0,d3                        /* L */
 mov (8,sp),a2                    /* T */
 mov a2,a0
 add 28,a0                        /* after the tail: L blanks needed */
 mov d3,d1
7:
 cmp a3,a0
 bcc 90f
 movbu (a0),d0
 cmp 32,d0
 bne 90f
 inc a0
 add -1,d1
 bne 7b
 mov 28,d1                        /* the tail right by L, from its end */
8:
 add -1,d1
 mov a2,a0
 add d1,a0
 movbu (a0),d0
 add d3,a0
 movbu d0,(a0)
 cmp 0,d1
 bne 8b
 mov cr_xbuf,a1                   /* the text where the tail was */
9:
 movbu (a1),d0
 movbu d0,(a2)
 inc a1
 inc a2
 add -1,d3
 bne 9b
 mov (cr_xcn),d0
 inc d0
 mov d0,(cr_xcn)
90:
 ret [d2,d3,a2,a3],28
cr_meq:                           /* `call cr_meq,[d2],8`: a0, a1 = texts, d0 = length -> d0 1 when equal, else 0 */
 mov d0,d2
1:
 movbu (a0),d0
 movbu (a1),d1
 cmp d1,d0
 bne 8f
 inc a0
 inc a1
 add -1,d2
 bne 1b
 mov 1,d0
 ret [d2],8
8:
 clr d0
 ret [d2],8
cr_cpy:                           /* leaf: a0 = NUL-ended text -> appended at a1. Uses d0, a0, a1 */
 movbu (a0),d0
 cmp 0,d0
 beq 9f
 movbu d0,(a1)
 inc a0
 inc a1
 bra cr_cpy
9:
 retf [],0
cr_xrat:
 .ascii "xmp:Rating=\""
cr_xtl:                           /* the packet's tail (the code block's xb_xtail, 28 B) */
 .ascii "/>\n </rdf:RDF>\n</x:xmpmeta>\n"
cr_xns:                           /* docs/xmp-fields.json's namespace (crop.py checks it) */
 .asciz " xmlns:cad=\"https://caduceus.om-recipes.com/ns/1/\""
cr_xcrp:
 .asciz " cad:Crop=\""
cr_xn5:
 .asciz "5:4"
cr_xn6:
 .asciz "XPan"
cr_xn7:
 .asciz "21:9"
 .balign 4
cr_xmn:
 .long cr_xn5, cr_xn6, cr_xn7
cr_xcn:
 .long 0
cr_xbuf:
 .space 80

/* ---- Crop built-in 6, cb10 (2026-12-18, #204): the photo-info block for cr_xmp. The JPEG's XMP writer 0x60455cfa is
 * called with a0 = the photo-info block (the same block its caller gave the Exif writer 0x60454b84 just before) and
 * does not use it (a0 is reused at 0x60455d14). cr_xsv keeps it in cr_xsp, then the two stock instructions. Section 1
 * site -> section 1 tail (.ext1): loaded together, no gate. Nothing jumps into the site's 5 bytes. */
.section .hook_crx,"ax"
 jmp cr_xsv                       /* stock 0x60455cfa: mov 255,d0; movbu d0,(a1) */
.section .ext1,"ax"
cr_xsv:
 mov a0,(cr_xsp)
 mov 255,d0
 movbu d0,(a1)
 jmp cr_xsv_back                  /* 0x60455cff */
 .balign 4
cr_xsp:                           /* the photo-info block of the JPEG being written (cr_xmp) */
 .long 0

/* ---- Crop built-in 5, cb8 (2026-12-18, #204): the boxes' screen row. Camera cb7 (owner's video, XPan, Single target
 * at the strip's top-left corner): the green AF box sat at 8/9 of the target's distance from the centre, both ways,
 * and the photo's focus with it. 0x60046a03 picks the row of the per-screen frame -> screen tables (0x6036de7c: {w, h,
 * x / y scale, x0, y0, clip}) by ratio: 1, 3, 2, 4, 9, 10 -> 0..5, anything else 0 (4:3's). At XPan / 21:9 the boxes
 * drawn through it (0x60046dda's callers; the CPU 3 drawing at 0x6104254e / 0x61042847 / 0x610428d8 / 0x61042ce5)
 * took 4:3's row (scale 10 / 8, x0 50) on a picture drawn as 16:9 (45 / 32, full width): 8/9 toward the centre. cr_rowp,
 * the picker's last compares: 6 / 7 -> 1 (16:9's row), as the camera's 17:9 gets 17:9's; 5 stays 0 (4:3's row: 5:4 is
 * 4:3's height and centre). The subject frames' own call (0x6104278c) gets 3 from cr_sf already. Section 1 site ->
 * section 1 tail (.ext1): loaded together, no gate. */
.section .hook_crp,"ax"
 jmp cr_rowp                      /* stock 0x60046a19: cmp 10,d0; beq 0x60046a2f; bra 0x60046a31 */
 .byte 0xcb
.section .ext1,"ax"
cr_rowp:                          /* d0 = the ratio (extbu), d1 = 0 (the stock's default row); d0 free after */
 cmp 10,d0
 beq 1f
 cmp 6,d0
 bcs 9f
 cmp 8,d0
 bcc 9f
 mov 1,d1                         /* XPan / 21:9 -> 16:9's row */
 mov (cr_rpn),d0
 inc d0
 mov d0,(cr_rpn)
 bra 9f
1:
 mov 5,d1                         /* the stock: 17:9 -> its row */
9:
 jmp cr_rowp_back                 /* 0x60046a31: mov d1,d0; retf [],0 */
 .balign 4
cr_rpn:                           /* boxes given 16:9's screen row at XPan / 21:9 this power-on (debug log) */
 .long 0
/* ---- Crop built-in, the SD card build (2026-12-18, #204; owner: "Yes, do that"; review fixes 2026-12-19). The SD card
 * build flashes only the loader (and the crops' plain tables, build_sd.py crop.sd_tables); our code comes from the card
 * ~1.7 s after the start. A start-up with a crop saved runs without it: the AF module takes the crop unmapped (cr_afi
 * not in), the live view its ratio from the stock jump tables (7:6 / 6:5 for XPan / 21:9). cr_sdr, once per power-on,
 * puts Image Aspect back through the camera's own setter as the old restore did (cr_rst, camera-tested, v0.40 ..
 * v0.42-beta): the base, then the crop, so the camera sets live view and focus up again, with our code in. Whether the
 * start ran without our code: cr_sdl, 0 in the build, set to 1 only by CADUCEUS.BIN's word table (build_sd.py, the
 * SD card install; review: cr_afn, counting the AF module's reads, also counts on the SD card build once the card code
 * is in). Not before all ten sections are in (#124, as el_go / fnl_el), photo modes only (#53: no setting writes while
 * video live view starts), section 7 in (ar_setv, as cr_rst). Called from gx_map at each GUI state change (GUI task)
 * and from lg_pr at each shutter event, `call cr_sdr,[d2,d3,a2,a3],20`. The decision and Image Aspect then go to the
 * debug log (cr_sdw / cr_sda), and with a crop set, when the check ran, in ms after switch-on (cr_sdt; crombach's
 * review: XPan stretched at an SD card start, so a log tells how long the start ran without our code). */
 .set CR_SDNONE, 1                /* cr_sdw: no crop set */
 .set CR_SDFULL, 2                /*         a full firmware start (cr_sdl 0) */
 .set CR_SDSET, 3                 /*         an SD card start with a crop: set again */
.section .ext12,"ax"
cr_sdr:
 movbu (cr_sdd),d0
 cmp 0,d0
 bne 9f
 mov (SECBITS),d0                 /* #124: as el_go / fnl_el, nothing before all ten sections are in */
 and 0x3ff,d0
 cmp 0x3ff,d0
 bne 9f
 movbu (CR_A1),d2
 mov CR_SDNONE,d1
 cmp 5,d2
 bcs 8f                           /* no crop: nothing to do this power-on */
 cmp 8,d2
 bcc 8f
 mov (USCLK),d3                   /* review (stretched start): when the check ran, ms after switch-on (the */
 mov 0x7fffffff,d0                /* firmware's clock 0x60023c0d: 0x7fffffff minus the down-counter) */
 sub d3,d0
 call lg_ums,[],0                 /* d0 -> ms; uses d1, MDR */
 mov d0,(cr_sdt)
 mov CR_SDFULL,d1
 mov (cr_sdl),d0
 cmp 0,d0
 beq 8f                           /* not started from the card: a full firmware start */
 call cr_pho,[],0
 cmp 0,d0
 beq 9f                           /* not a photo mode: a later call tries again */
 mov 3,d1                         /* the base: 5:4 -> 4:3, XPan / 21:9 -> 16:9 */
 cmp 5,d2
 bne 1f
 mov 1,d1
1:
 mov 1,d0
 movbu d0,(cr_sdd)                /* decided (before the setter: a state change it makes calls this again) */
 mov 269,d0
 mov (SEC_READY),d3               /* ar_setv is in section 7: not in yet, a later call tries again */
 and 0x40,d3
 beq 7f
 call ar_setv,[d2,a2],20
 mov 269,d0
 mov d2,d1                        /* then the crop */
 mov (SEC_READY),d3
 and 0x40,d3
 beq 9f
 call ar_setv,[d2,a2],20
 mov (cr_sdn),d0
 inc d0
 mov d0,(cr_sdn)
 movbu d2,(cr_sda)
 mov CR_SDSET,d0
 movbu d0,(cr_sdw)
 bra 9f
7:
 clr d0
 movbu d0,(cr_sdd)
 bra 9f
8:
 movbu d1,(cr_sdw)
 movbu d2,(cr_sda)
 mov 1,d0
 movbu d0,(cr_sdd)
9:
 ret [d2,d3,a2,a3],20
 .balign 4
cr_sdn:                           /* times set again this power-on (debug log) */
 .long 0
cr_sdl:                           /* 1: started from the SD card (written by CADUCEUS.BIN's word table only) */
 .long 0
cr_sdt:                           /* ms after switch-on when the check ran with a crop set (debug log) */
 .long 0
cr_sdd:                           /* 1: decided this power-on */
 .byte 0
cr_sdw:                           /* the decision (CR_SD*), 0 not yet */
 .byte 0
cr_sda:                           /* Image Aspect at the decision */
 .byte 0
 .balign 4

/* ---- Crop built-in 5, cb7 (2026-12-18, #204): the AF module's own read of Image Aspect. Camera cb5 / cb6 (owner): at
 * XPan / 21:9 the camera focused closer to the centre than the target, up / down and left / right, the further out
 * the more. The AF module (CPU 0, section 4) keeps Image Aspect in its settings block (0xa33f2cb0, read at (20,a0) by
 * its grid, area and point code) through 0x609b3c1f: `mov 12417,d0; call 0x60063380` (Image Aspect), then 17:9 (10) ->
 * 16:9 (3), so the camera's own 17:9 focuses as 16:9. The crops reached it as themselves (5 / 6 / 7), which its tables
 * do not know. cr_afi, after that read: 5:4 -> 4:3, XPan / 21:9 -> 16:9, as the camera's 17:9 (the target screens
 * draw the crops on their base's grid). Section 4 site -> section 4 tail (.ext4): loaded together, no gate. */
.section .hook_cai,"ax"
 jmp cr_afi                       /* stock 0x609b3c2c: mov d0,d1; extbu d1; cmp 10,d1; bne +4 */
 .byte 0xcb
.section .ext4,"ax"
cr_afi:                           /* d0 = Image Aspect as read; d1 free (the stock's copy for the compare) */
 extbu d0
 movbu d0,(cr_afr)                /* as it is, for cr_afw */
 cmp 10,d0
 beq 3f
 cmp 5,d0
 bne 1f
 mov 1,d0                         /* 5:4 -> 4:3 */
 bra 2f
1:
 cmp 6,d0
 bcs 9f
 cmp 8,d0
 bcc 9f
 mov 3,d0                         /* XPan / 21:9 -> 16:9 */
2:
 mov (cr_afn),d1
 inc d1
 mov d1,(cr_afn)
 bra 9f
3:
 mov 3,d0                         /* the stock: 17:9 -> 16:9 */
9:
 jmp cr_afi_back                  /* 0x609b3c34: extbu d0; ret [],4 */
 .balign 4
cr_afn:                           /* AF ratio reads given the crop's base this power-on (debug log) */
 .long 0
cr_afr:                           /* Image Aspect as the AF module last read it (0: not yet) */
 .byte 0
 .balign 4
/* ---- The AF points the camera may pick, kept to the strip (feffef on #210, 2026-12-21: with AF Area Pointer On2, in-focus
 * squares in the bars). The AF module picks among the points of a window centred on the 39 x 27 point grid: 0x60903e88
 * writes its size {u16 rows, columns} from the tables 0x60a3cd1e (setting block +62 = 100) / 0x60a3cd4a (200, the Digital
 * Tele-converter), 0x60913aad turns it into columns 19 -+ n/2, rows 13 -+ n/2. With the base's ratio (cr_afi) a crop got
 * its base's window, bars included. cr_afw, after the photo branch's table read: the crop's own window, the same points as
 * its target area (cr_akt): XPan 13 rows, 21:9 15, 5:4 35 columns; with the tele-converter 7 rows / 17 columns. The
 * camera's step after it (SH2: 23 rows at 4:3) is kept. Section 4 to section 4, no gate. */
.section .hook_cgw,"ax"
 jmp cr_afw                       /* stock 0x60903ff5: mov sp,a0; add 30,a0; movhu (a0),d0 */
.section .ext4,"ax"
cr_afw:                           /* d2 = the AF settings block; (28,sp) rows, (30,sp) columns; d0 / d1 / a0 / a2 free */
 mov d2,a0
 movhu (62,a0),d1
 movbu (cr_afr),d0
 cmp 5,d0
 beq 3f
 cmp 6,d0
 beq 1f
 cmp 7,d0
 bne 9f
 mov 15,d0                        /* 21:9 */
 bra 2f
1:
 mov 13,d0                        /* XPan */
2:
 cmp 100,d1
 beq 4f
 cmp 200,d1
 bne 9f
 mov 7,d0
4:
 movhu d0,(28,sp)
 bra 9f
3:                                /* 5:4 */
 mov 35,d0
 cmp 100,d1
 beq 5f
 cmp 200,d1
 bne 9f
 mov 17,d0
5:
 movhu d0,(30,sp)
9:
 mov sp,a0
 add 30,a0
 movhu (a0),d0
 jmp cr_afw_back                  /* 0x60903ffa: mov sp,a2 */
 .balign 4
/* ---- Crop built-in 2 (2026-12-17, #204): Magnify kept inside the crop. adjustZoomFrameLimitPos (0x60c13f91) limits
 * where the magnify frame may go from a rectangle per ratio row (16 B, the four corners {x0, y0, x1, y0, x0, y1, x1,
 * y1} in screen pixels, rows in the CapThr object filled at run time; om-emu, rear screen: 4:3 x 50..850, 16:9's row
 * y 61..539). Since #97 the crops get their base's row (cr_zm), so at XPan / 21:9 the frame could go into the bars
 * above and below the strip, at 5:4 left and right of it. cr_zl, after the row is picked: with the ratio as it is
 * (getAspectRatio again: 10 / 1 / 3 in video, so photo crops only) 5 / 6 / 7, the row is copied to cr_zb and
 * narrowed to the crop, centred as the base's: XPan height = width x 24 / 65, 21:9 width x 3 / 7, 5:4 width =
 * height x 5 / 4 (rear: XPan y 134..465, 21:9 y 107..493, 5:4 x 75..825, the crop frame lines' places). A row already
 * as narrow is left as it is. Section 6 code into section 6's tail (.ext12): no gate. */
.section .hook_czl,"ax"
 jmp cr_zl                        /* stock 0x60c140a6: asl 4,d0; add d0,a0 */
.section .ext12,"ax"
cr_zl:                            /* adjustZoomFrameLimitPos' frame: d0 = the row, a0 = the rows, (32,sp) = this;
                                   * d0 / d1 / d2 / a1 / MDR free here (d2 is written at 0x60c140ab) */
 asl 4,d0
 add d0,a0
 mov a0,(cr_zla)
 mov (32,sp),a0
 call cr_gar,[d2],16              /* d0 = Image Aspect as getAspectRatio gives it */
 mov (cr_zla),a0
 cmp 5,d0
 beq 5f
 mov 24197,d1                     /* 24 / 65 x 65536 */
 cmp 6,d0
 beq 6f
 cmp 7,d0
 bne 9f
 mov 28087,d1                     /* 3 / 7 x 65536 */
6:                                /* XPan / 21:9: the height from the width */
 movhu (4,a0),d0
 movhu (a0),d2
 sub d2,d0
 mul d1,d0
 lsr 16,d0                        /* d0 = the strip's height */
 movhu (2,a0),d1
 movhu (10,a0),d2
 add d1,d2
 sub d0,d2
 lsr 1,d2                         /* d2 = its top, centred as the row */
 cmp d1,d2
 bls 9f                           /* not narrower: as it is */
 call cr_zlc,[],0
 movhu d2,(2,a1)
 movhu d2,(6,a1)
 add d0,d2
 movhu d2,(10,a1)
 movhu d2,(14,a1)
 bra 8f
5:                                /* 5:4: the width from the height */
 movhu (10,a0),d0
 movhu (2,a0),d2
 sub d2,d0
 mov d0,d1
 lsr 2,d1
 add d1,d0                        /* d0 = the strip's width */
 movhu (a0),d1
 movhu (4,a0),d2
 add d1,d2
 sub d0,d2
 lsr 1,d2                         /* d2 = its left */
 cmp d1,d2
 bls 9f
 call cr_zlc,[],0
 movhu d2,(a1)
 movhu d2,(8,a1)
 add d0,d2
 movhu d2,(4,a1)
 movhu d2,(12,a1)
8:
 mov a1,a0
 mov (cr_zln),d1
 inc d1
 mov d1,(cr_zln)
9:
 jmp cr_zl_back                   /* 0x60c140ab: movhu (a0),d2 */
cr_zlc:                           /* a1 <- cr_zb, a copy of the row at a0 (d0 / d2 kept, d1 used) */
 mov cr_zb,a1
 mov (a0),d1
 mov d1,(a1)
 mov (4,a0),d1
 mov d1,(4,a1)
 mov (8,a0),d1
 mov d1,(8,a1)
 mov (12,a0),d1
 mov d1,(12,a1)
 retf [],0
 .balign 4
cr_zb:                            /* the crop's row */
 .space 16
cr_zla:
 .long 0
cr_zln:                           /* rows narrowed to the crop (debug log) */
 .long 0
.section .ext14,"ax"
cr_szr:                           /* jmp from .hook_cz3, the frame of 0x611f9572: a1 = index x 266, d2 = the index,
                                   * (56,sp) = the ratio under the cursor; d0 / d1 / MDR free, a0 kept */
 cmp 0,d2
 bne 8f
 mov (56,sp),d0
 add -5,d0
 cmp 3,d0
 bcc 8f                           /* not 5:4 / XPan / 21:9 */
 mov d0,d1
 call xp,[],0                     /* a1 = the code block or 0 (uses d0, MDR) */
 beq 8f                           /* none: a1 = 0 = index x 266 */
 mov (XB_SZO,a1),d0               /* the block's +152: where its records are */
 add d0,a1
 mov 266,d0
 mul d1,d0
 add d0,a1                        /* our record (its ratio is the cursor's: the loop takes it) */
 jmp cr_szb
8:
 add cr_szt,a1                    /* the stock instruction */
 jmp cr_szb                       /* 0x611f9660 */
.section .ext12,"ax"
