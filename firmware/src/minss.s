/* ---- Lowest S/S on a dial in A (feature/min-shutter-a, 2026-12-07; research/NOTES.md "Lowest S/S on a dial"). A new
 * choice in Custom Menu > Dial Settings > Dial Function for A mode (either dial, either Fn lever position), named as the
 * camera's own setting "ISO-A Lowest S/S" (Shooting Menu 1 > 3. ISO/Noise Reduction). Owner (2026-12-07): the
 * camera's own setting does the exposure (works only with Auto ISO, as stock; with a fixed ISO or a film's own ISO
 * nothing changes; once Auto ISO is at its upper limit the shutter goes slower, as stock); chosen in Dial Function.
 *
 * CHANGES STOCK BEHAVIOUR only for a camera whose A-mode Dial Function has this choice on a dial: that dial steps the
 * camera's ISO-A Lowest S/S. Nothing changes otherwise (the choice is new; P / S / M / movie never have it).
 *
 * - The dial: the camera's own dial handler steps whatever setting its Dial Function choice names (A's choices are
 *   setting ids: 1697 aperture, 2 exposure comp., 1578 ISO, ...): with 1173 (ISO-A Lowest S/S' speed, APEX Tv x 256,
 *   1/3 steps 60" .. 1/8000) it sends SetValue(1173, step) itself (om-emu). ls_sv, first in our SetValue chain,
 *   adds the camera's own Auto / speed switch (1172: 0 Auto, 1 the speed) as one more step below 60": a step slower
 *   than 60" turns it to Auto ("Off"); while it is Auto a step faster turns the speed on at the speed it had (1/250 on
 *   a camera that never set it; 60" after Off was reached through 60") and moves nothing, a step slower does nothing
 *   (the end, as a stop). Every other SetValue goes on unchanged.
 * - The menu (build.py min_shutter_menu): A's choice list (validator 0x6061748e, A's four dial rows only) and the
 *   Dial Function screen's A page (descriptor 0x6156e068: names, pictures) get 1173 after the stock seven; the A page's
 *   up / down ring (0x6037e2c4 / 0x6037e2fc, 7 entries, count 6 shared with P and S at 0x6128f62d) is ls_ring with 8
 *   and count 7, through .hook_msr1 / .hook_msr2 (A's two branches only).
 * - The screen: ls_upd, in the shooting screen's updater chain (after screeninfo.s si_upd, before peakhooks pk_si), in
 *   A only (only A's dial lists can hold the choice), for LS_SHOW after each step of it shows ISO-A Lowest S/S in the
 *   shutter speed's place instead of the metered speed, with the dial's mark (front ▼ 2 / rear ◠ 1) over it, so the
 *   camera draws it lit as S's dial-set speed (its own display codes, table 0x61545af8). At rest, and while it is
 *   Auto, the metered speed stays in its place with that dial's mark over it, so it is lit (owner, 2026-12-07: "so I
 *   know what function I am using"; min-shutter-1 left it unmarked). Not before the first shutter event (start-up
 *   left alone).
 * - The debug log: "Lowest S/S: Auto|<Tv>, dial steps N, turned on K, turned off J, shown M, marked L".
 *
 * ---- ISO upper limit on a dial in A (feature/min-shutter-mark, 2026-12-07; owner: "ISO upper limit on a dial", "A
 * only", shown "like Lowest S/S"). A ninth choice for A's dials, "ISO-A Upper Limit": the camera's own ISO-Auto upper
 * limit (setting 112, Shooting Menu 1 > 3. ISO-A Upper/Default; APEX Sv x 256, 1/3 steps ISO 200 .. 102400). The dial
 * steps it with the camera's own SetValue (no switch of ours); lu_sv only stops a step below the ISO-A default
 * (setting 172), so the limit never goes under it. Screen (ls_upd): while a dial has it, the ISO gets that dial's mark
 * (lit, as the stock ISO choice: +64 2, +407 the mark in the ISO's buffer at (4,sp)); for LS_SHOW after a step the ISO
 * number shown is the limit (+412, u32; the Auto flag +409 as the camera left it). Log: "ISO upper limit: <Sv>, dial
 * steps N, stopped at the default K, shown M, marked L". */
 .set LS_ID, 1173                 /* ISO-A Lowest S/S: the speed (APEX Tv x 256) */
 .set LS_SW, 1172                 /* ISO-A Lowest S/S: 0 Auto, 1 the speed */
 .set LS_SLOW, -1536              /* 60", the slowest speed the setting takes */
 .set LS_DSLOW, 2                 /* the dial's step mode toward slower speeds (1 next, 2 previous in the list) */
 .set LS_EVF, 0x01010002          /* the front dial's event (0x610834f4's argument) */
 .set LS_EVR, 0x01010003          /* the rear dial's */
 .set LS_SHOW, 2000000            /* us the value stays shown after a step */
 .set LS_TVT, 0x61545af8          /* the camera's {s32 Tv, u32 display code} pairs, 60" .. 1/8000 and on (build.py checks) */
 .set LS_TVN, 87
 .set LS_ST0, 0x7d02              /* our string: the choice's name (after Dial Swap's 0x7d00 / 0x7d01) */
 .set LS_IC, 0x7d01               /* the choice's picture on the Dial Function screen (after Dial Swap's 0x7d00) */
 .set LU_ID, 112                  /* ISO-A Upper Limit (APEX Sv x 256; list 0x606162ca, 28 values 1536 .. 3840) */
 .set LU_DEF, 172                 /* ISO-A Default: the limit stops there */
 .set LU_DLOW, 2                  /* the dial's step mode toward lower ISOs (previous in the list) */
 .set LU_LST, 0x606162ca          /* 112's list (build.py checks it against lu_iso) */
 .set LU_N, 28
 .set LU_ST0, 0x7d03              /* our string: "ISO-A Upper Limit" */
 .set LU_IC, 0x7d02               /* its picture on the Dial Function screen */
                                  /* LS_DJOB (0x610834f4), LS_RGB (0x6128f685): editor.ld */

.section .hook_msr1,"ax"
 jmp ls_rg                        /* stock 0x6128f5ab: mov 0x6037e2c4,d0; bra 0x6128f628 (8 bytes; A, exposure comp.) */
 .byte 0xcb, 0xcb, 0xcb
.section .hook_msr2,"ax"
 jmp ls_rg                        /* stock 0x6128f5ba: mov 0x6037e2fc,d0; bra 0x6128f628 (8 bytes; A, flash comp.) */
 .byte 0xcb, 0xcb, 0xcb

.section .ext16,"ax"

ls_rg:                            /* jmp from .hook_msr1 / 2 (the Dial Function screen's A page, its frame): as
                                   * 0x6128f628..0x6128f62f with our ring and its count (the two stock rings are the
                                   * same seven), then on at 0x6128f685 */
 mov ls_ring,d0
 mov (16,sp),a0
 mov d0,(48,a0)
 mov 8,d0                         /* stock 6: two more entries */
 jmp LS_RGB

/* ls_sv <- peakmenu.s pk_wsv (the facade's SetValue, CALLS: d0 id, d1 mode, a1 the value, a0 the facade): a dial
 * step (mode 1 / 2) of 1173 -> the Auto switch as above, else on to si_sv unchanged */
ls_sv:
 cmp LU_ID,d0
 beq lu_sv
 cmp LS_ID,d0
 beq 1f
0:
 jmp si_sv
1:
 cmp 1,d1
 beq 2f
 cmp 2,d1
 bne 0b
2:
 movm [d2,d3,a2,a3],(sp)
 add -20,sp                       /* (0) call slot, (4) MDR, (8) d1, (12) a0, (16) a1 */
 mov d1,(8,sp)
 mov a0,(12,sp)
 mov a1,(16,sp)
 mov mdr,d0
 mov d0,(4,sp)
 mov d1,d2                        /* the step */
 mov (USCLK),d0
 mov d0,(ls_t)
 mov 1,d0
 movbu d0,(ls_adj)
 mov (ls_ns),d0
 inc d0
 mov d0,(ls_ns)
 mov LS_SW,d0
 call sget,[],4
 cmp 0,d0
 bne 3f
 cmp LS_DSLOW,d2
 beq 7f                           /* Auto, a step slower: Auto stays (it is the slow end, as a stop) */
 mov LS_SW,d0                     /* Auto, a step faster: the speed on at the speed it had, nothing moved */
 mov 1,d1
 call ar_setv,[d2,a2],20
 mov (ls_non),d0
 inc d0
 mov d0,(ls_non)
 bra 7f
3:
 cmp LS_DSLOW,d2
 bne 6f
 mov LS_ID,d0
 call sget,[],4
 exth d0
 cmp LS_SLOW,d0
 bne 6f
 mov LS_SW,d0                     /* slower than 60": back to Auto */
 clr d1
 call ar_setv,[d2,a2],20
 mov (ls_noff),d0
 inc d0
 mov d0,(ls_noff)
7:
 mov (4,sp),d0
 mov d0,mdr
 add 20,sp
 movm (sp),[d2,d3,a2,a3]
 clr d0
 rets
6:
 mov (4,sp),d0                    /* the stock step, as it came */
 mov d0,mdr
 mov (8,sp),d1
 mov (12,sp),a0
 mov (16,sp),a1
 add 20,sp
 movm (sp),[d2,d3,a2,a3]
 mov LS_ID,d0
 jmp si_sv

/* lu_sv <- ls_sv: a dial step (mode 1 / 2) of 112 -> counted, a step lower at or below the default swallowed, else
 * on to si_sv unchanged */
lu_sv:
 cmp 1,d1
 beq 2f
 cmp 2,d1
 beq 2f
 jmp si_sv
2:
 movm [d2,d3,a2,a3],(sp)
 add -20,sp                       /* (0) call slot, (4) MDR, (8) d1, (12) a0, (16) a1 */
 mov d1,(8,sp)
 mov a0,(12,sp)
 mov a1,(16,sp)
 mov mdr,d0
 mov d0,(4,sp)
 mov d1,d2
 mov (USCLK),d0
 mov d0,(lu_t)
 mov 1,d0
 movbu d0,(lu_adj)
 mov (lu_ns),d0
 inc d0
 mov d0,(lu_ns)
 cmp LU_DLOW,d2
 bne 6f
 mov LU_ID,d0
 call sget,[],4
 exth d0
 mov d0,d3
 mov LU_DEF,d0
 call sget,[],4
 exth d0
 cmp d0,d3
 bgt 6f
 mov (lu_nst),d0                  /* at the default already: the step stops there */
 inc d0
 mov d0,(lu_nst)
 mov (4,sp),d0
 mov d0,mdr
 add 20,sp
 movm (sp),[d2,d3,a2,a3]
 clr d0
 rets
6:
 mov (4,sp),d0                    /* the stock step, as it came */
 mov d0,mdr
 mov (8,sp),d1
 mov (12,sp),a0
 mov (16,sp),a1
 add 20,sp
 movm (sp),[d2,d3,a2,a3]
 mov LU_ID,d0
 jmp si_sv

/* ls_upd <- screeninfo.s si_upd's end (jmp; the shooting screen updater's frame: item buffers at (slot,sp), the
 * shutter speed's at (88,sp), the ISO's in the one at (4,sp)): ls_mk on them. d0 / d1 / a0 / a1 free, d2 / d3 / a2 /
 * a3 kept. On to pk_si. At viewfinder Styles 1 / 2 the camera's second updater (0x611d307b) then fills both items
 * again from its own dial choices and sends them without our mark: level.s hz_h2 calls ls_mk there too. */
ls_upd:
 movm [d2,d3,a2,a3],(sp)
 add -8,sp                        /* (0) call slot, (4) MDR */
 mov mdr,d0
 mov d0,(4,sp)
 mov (24 + 88,sp),a0
 mov (24 + 4,sp),a1
 call ls_mk,[d2,d3,a2,a3],28
 mov (4,sp),d0
 mov d0,mdr
 add 8,sp
 movm (sp),[d2,d3,a2,a3]
 jmp pk_si

/* ls_mk: `call ls_mk,[d2,d3,a2,a3],28`, a0 = the shutter speed's buffer (GUI variable 33: +0 display code, +4 shown,
 * +5 dial-set highlight, +7 2 = seconds, +20 dial mark), a1 = the ISO's (variable 38: +2 shown, +64 2 while a dial
 * sets it, +407 dial mark, +409 Auto, +412 the ISO, u32). For each dial (front, mark 2; rear, mark 1) whose job now is
 * 1173 or 112: the mark on that item, and for LS_SHOW after a step of it the setting's own value. */
ls_mk:
 mov a0,(4,sp)                    /* (0) call slot, (4) the shutter speed's buffer, (8) the ISO's */
 mov a1,(8,sp)
 movhu (STATE),d0
 cmp 0,d0
 beq 9f                           /* before the first shutter event: nothing (start-up left alone) */
 movbu (el_hold),d0
 cmp 0,d0
 bne 9f
 clr d2                           /* d2: bit 0 show 1173's value, bit 1 show 112's (a step within LS_SHOW) */
 movbu (ls_adj),d0
 cmp 0,d0
 beq 0f
 mov (USCLK),d0                   /* counts down */
 mov (ls_t),d1
 sub d0,d1
 cmp LS_SHOW,d1
 bcc 1f
 or 1,d2
 bra 0f
1:
 clr d0                           /* LS_SHOW over: the value goes, the mark stays */
 movbu d0,(ls_adj)
0:
 movbu (lu_adj),d0
 cmp 0,d0
 beq 0f
 mov (USCLK),d0
 mov (lu_t),d1
 sub d0,d1
 cmp LS_SHOW,d1
 bcc 1f
 or 2,d2
 bra 0f
1:
 clr d0
 movbu d0,(lu_adj)
0:
 mov 2,a3                         /* a3: the dial's mark, 2 front then 1 rear */
ls_ua:                            /* (a label for the emulator tests: each dial's job) */
 mov LS_EVF,d0                    /* that dial's job now (lever, Dial Swap and all; only A's lists can hold ours, so
                                   * this is A) */
 cmp 2,a3
 beq 1f
 mov LS_EVR,d0
1:
 call LS_DJOB,[d2,d3,a2,a3],20
 cmp LS_ID,d0
 beq 2f
 cmp LU_ID,d0
 beq 3f
 bra 7f
2:                                /* Lowest S/S: the shutter speed */
 mov (4,sp),a2
 cmp 0,a2
 beq 7f
 movbu (4,a2),d0
 cmp 1,d0
 bne 7f                           /* the shutter speed not on this display */
 mov a3,d0
 movbu d0,(20,a2)                 /* the dial's mark over it, always while a dial has it (owner, 2026-12-07): the
                                   * camera draws a marked value lit, as S's speed, so at rest the metered speed is lit */
 mov (ls_nmk),d0
 inc d0
 mov d0,(ls_nmk)
 btst 1,d2
 beq 7f                           /* at rest: the metered speed, lit */
 mov LS_SW,d0
 call sget,[],4
 cmp 0,d0
 beq 7f                           /* Auto ("Off"): the metered speed, lit */
 mov LS_ID,d0
 call sget,[],4
 exth d0
 mov LS_TVT,a0
 mov LS_TVN,d1
4:
 mov (a0),d3
 cmp d0,d3
 beq 5f
 add 8,a0
 add -1,d1
 bne 4b
 bra 7f                           /* not in the table: as it was */
5:
 mov (4,a0),d1
 mov d1,(a2)                      /* the display code */
 clr d1
 cmp 0,d0
 bgt 6f
 mov 2,d1                         /* 1" and slower: seconds */
6:
 movbu d1,(7,a2)
 mov 1,d1
 movbu d1,(5,a2)
ls_um:                            /* (for the tests: shown) */
 mov (ls_nsh),d0
 inc d0
 mov d0,(ls_nsh)
 bra 7f
3:                                /* ISO upper limit: the ISO */
 mov (8,sp),a2
 cmp 0,a2
 beq 7f
 movbu (2,a2),d0
 cmp 1,d0
 bne 7f                           /* the ISO not on this display */
 mov 2,d0
 movbu d0,(64,a2)                 /* as the stock ISO choice on a dial */
 mov a3,d0
 movbu d0,(407,a2)
 mov (lu_nmk),d0
 inc d0
 mov d0,(lu_nmk)
 btst 2,d2
 beq 7f                           /* at rest: the camera's ISO, lit */
 mov LU_ID,d0
 call sget,[],4
 exth d0
 mov LU_LST,a0
 mov lu_iso,a1
 mov LU_N,d1
4:
 movhu (a0),d3
 exth d3
 cmp d0,d3
 beq 5f
 add 2,a0
 add 4,a1
 add -1,d1
 bne 4b
 bra 7f                           /* not in the list: as it was */
5:
 mov (a1),d0                      /* the ISO number, stored a byte at a time (+412's alignment is the camera's) */
 movbu d0,(412,a2)
 lsr 8,d0
 movbu d0,(413,a2)
 lsr 8,d0
 movbu d0,(414,a2)
 lsr 8,d0
 movbu d0,(415,a2)
 mov (lu_nsh),d0
 inc d0
 mov d0,(lu_nsh)
7:
 add -1,a3
 cmp 0,a3
 bne ls_ua
9:
 ret [d2,d3,a2,a3],28

ls_str:                           /* jmp from editor.s st_stk (the string getter's chain, its frame, ret [d2],8; d0 the
                                   * id): our name, else on to dialswap.s ds_str as before */
 cmp LS_ST0,d0
 beq 1f
 cmp LU_ST0,d0
 beq 2f
 jmp ds_str
1:
 mov ls_t_name,a0
 ret [d2],8
2:
 mov lu_t_name,a0
 ret [d2],8

ls_ic:                            /* jmp from editor.s ar_ic (d0 the id, d1 its exthu): our picture, else dialswap.s
                                   * ds_ic as before; a0 <- &descriptor word, retf as ar_ic */
 cmp LS_IC,d1
 beq 1f
 cmp LU_IC,d1
 beq 2f
 jmp ds_ic
1:
 mov ls_icp,a0
 retf [],0
2:
 mov lu_icp,a0
 retf [],0

/* ls_log: `call ls_log,[d2,d3,a2,a3],24` from the debug log's summary (uses d0, d1, a0, a1, MDR) */
ls_log:
 LGS ls_l1
 mov LS_SW,d0
 call sget,[],4
 cmp 0,d0
 bne 1f
 mov ls_lauto,a0
 call lg_s,[],0
 bra 2f
1:
 mov LS_ID,d0
 call sget,[],4
 exth d0
 LGD
2:
 LGS ls_l2
 mov (ls_ns),d0
 LGD
 LGS ls_l3
 mov (ls_non),d0
 LGD
 LGS ls_l4
 mov (ls_noff),d0
 LGD
 LGS ls_l5
 mov (ls_nsh),d0
 LGD
 LGS ls_l6
 mov (ls_nmk),d0
 LGD
 LGS lu_l1
 mov LU_ID,d0
 call sget,[],4
 exth d0
 LGD
 LGS ls_l2
 mov (lu_ns),d0
 LGD
 LGS lu_l2
 mov (lu_nst),d0
 LGD
 LGS ls_l5
 mov (lu_nsh),d0
 LGD
 LGS ls_l6
 mov (lu_nmk),d0
 LGD
 ret [d2,d3,a2,a3],24

 .balign 4
ls_ring:                          /* the A page's ring: the stock seven {choice, next}, then 1173, 112 (+0: the stock 0 word) */
 .long 0
 .long 3200, 1, 1697, 2, 2, 3, 17, 4, 1701, 5, 1578, 6, 1632, 7, LS_ID, 8, LU_ID, 0
ls_t:
 .long 0                          /* USCLK at the last dial step */
ls_ns:
 .long 0                          /* dial steps of 1173 */
ls_non:
 .long 0                          /* steps that turned the speed on */
ls_noff:
 .long 0                          /* steps that turned it back to Auto */
ls_nsh:
 .long 0                          /* screen updates that showed it */
ls_nmk:
 .long 0                          /* screen updates that put a dial's mark on the shutter speed */
lu_t:
 .long 0                          /* USCLK at 112's last dial step */
lu_ns:
 .long 0                          /* dial steps of 112 */
lu_nst:
 .long 0                          /* steps stopped at the default */
lu_nsh:
 .long 0                          /* screen updates that showed the limit */
lu_nmk:
 .long 0                          /* screen updates that put a dial's mark on the ISO */
lu_iso:                           /* the ISO numbers of 112's list, in order (build.py checks them against the list) */
 .long 200, 250, 320, 400, 500, 640, 800, 1000, 1250, 1600, 2000, 2500, 3200, 4000, 5000, 6400, 8000, 10000
 .long 12800, 16000, 20000, 25600, 32000, 40000, 51200, 64000, 80000, 102400
ls_adj:
 .byte 0                          /* 1 = a step within LS_SHOW */
lu_adj:
 .byte 0                          /* 1 = a step of 112 within LS_SHOW */
ls_l1:
 .asciz "\r\nLowest S/S: "
ls_lauto:
 .asciz "Auto"
ls_l2:
 .asciz ", dial steps "
ls_l3:
 .asciz ", turned on "
ls_l4:
 .asciz ", turned off "
ls_l5:
 .asciz ", shown "
ls_l6:
 .asciz ", marked "
lu_l1:
 .asciz "\r\nISO upper limit: "
lu_l2:
 .asciz ", stopped at the default "
 .balign 2
ls_t_name:                        /* "ISO-A Lowest S/S" (UTF-16), the camera's own name for the setting */
 .short 73, 83, 79, 45, 65, 32, 76, 111, 119, 101, 115, 116, 32, 83, 47, 83, 0
lu_t_name:                        /* "ISO-A Upper Limit" (UTF-16) */
 .short 73, 83, 79, 45, 65, 32, 85, 112, 112, 101, 114, 32, 76, 105, 109, 105, 116, 0
 .balign 4
ls_icp:
 .long ls_icd                     /* ls_ic's answer: the descriptor's address */
ls_icd:                           /* the picture's descriptor (build.py: 6H 3I as ds_icd) */
 .short 14, 0, 0, 8, 0, 0
 .long 0, 0, 0
lu_icp:
 .long lu_icd
lu_icd:                           /* "ISO Limit" (build.py) */
 .short 14, 0, 0, 8, 0, 0
 .long 0, 0, 0
 .balign 8
ls_buf:                           /* build.py min_shutter_menu: the picture's stream, then the lists' copies */
 .space 8960
ls_bend:
