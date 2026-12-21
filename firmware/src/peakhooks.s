/* Peaking from the menu (peakmenu.s): the hooks in the camera's RAM and the routines they reach (PEAK on the screen,
 * "Peaking stays on"), the debug log's line. Included by peakmenu.s (.ext16).
 *
 * pk_hooks, from peakmenu.s pk_hp at a shutter event once a menu row is not Off (once a power-on): five changes to
 * the camera's shooting sequence in RAM (pk_tab) (through the uncached view, under LOCK, every site's stock bytes checked
 * before anything is written, each write inside one 16-byte cache line):
 *   0x60cc49b1  0e -> 02   entryREADY_TRIG2 (the full press), its first branch: `cmp 1,d1; beq +14` skips
 *   0x60cc505a  0d -> 02   ... and its second: `beq +13`       setPeakingInfo for operation 1; `beq +2` is the next
 *                          instruction either way, so the camera's own code restricts peaking (bit 16) and stops it
 *                          at the full press. One byte each. Alone they change nothing: as stock, operation 1 is
 *                          already restricted there ("nop already restrict").
 *   0x60cc639a  call target -> pk_r3   entrySTANDBY's startPeaking(16) (Half-press only, peakhp.s)
 *   0x60ced7d6  call target -> pk_r2   startMfAssist's first update (Half-press only, peakhp.s)
 *   0x60cc3c76  6e a2 02 00 -> pk_r1b - 0x60cc3c75   entryREADY (the half-press): its call of setPeakingInfo goes to
 *                          pk_r1b (then pk_r1; the same call instruction and frame, only its target). Written last.
 * Each of our routines reads the menu rows when it runs: with "Peaking at half-press" Off they do what the camera's
 * own code does. */
 .set PK_S1, 0x60cc3c75           /* call setPeakingInfo,[d2,d3,a2],32 in entryREADY */
 .set PK_S2A, 0x60cc49ae          /* cmp 1,d1; beq +14 in entryREADY_TRIG2 */
 .set PK_S2B, 0x60cc5057          /* cmp 1,d1; beq +13 in entryREADY_TRIG2 */
 .set PK_REC, 20
 .set PK_PICTAB, 0x60379740       /* the camera's picture table (pointer) */
 .set PK_HDMI, 0x2a12             /* the [HDMI] indicator's picture */
                                  /* Half-press only (peakhp.s): two more calls go to our routines */
 .set PK_S3, 0x60cc6399           /* call startPeaking,[d2,a2,a3],20 in entrySTANDBY -> pk_r3 */
 .set PK_S4, 0x60ced7d5           /* call the update,[d2,d3,a2,a3],216 in startMfAssist -> pk_r2 */
 .set PK_NREC, 5
 .if (((PK_S3 + 1) >> 4) != ((PK_S3 + 4) >> 4)) || (((PK_S4 + 1) >> 4) != ((PK_S4 + 4) >> 4))
 .error "PK_S3's or PK_S4's displacement crosses a cache line"
 .endif
 .if ((PK_S1 + 1) >> 4) != ((PK_S1 + 4) >> 4)
 .error "PK_S1's displacement crosses a cache line"
 .endif

/* pk_hooks: `call pk_hooks,[d2,d3,a2,a3],24`: pk_tab's sites -> pk_hk. */
pk_hooks:
 mov pk_tab,a0
 mov PK_NREC,d0
 call pk_apply,[d2,d3,a2,a3],36
 movbu d0,(pk_hk)
 ret [d2,d3,a2,a3],24

/* pk_apply: `call pk_apply,[d2,d3,a2,a3],36`, a0 a table of PK_REC records, d0 their number -> d0 1 all written, 2 a
 * site's stock bytes differ (nothing written). Under LOCK, every site checked before any write. Local (4) LOCK's
 * token, (8) the table, (12) the number. */
pk_apply:
 mov a0,(8,sp)
 mov d0,(12,sp)
 clr d0
 call LOCK,[d2],8
 mov d0,(4,sp)
 mov (8,sp),a2
 mov (12,sp),d2
1:                                /* every site's stock bytes first */
 mov (a2),a3
 add 0x40000000,a3
 clr d1
2:
 mov a3,a0
 add d1,a0
 movbu (a0),d0
 mov a2,a0
 add d1,a0
 movbu (8,a0),d3
 cmp d3,d0
 bne 7f
 inc d1
 movbu (4,a2),d3
 cmp d3,d1
 bcs 2b
 add PK_REC,a2
 add -1,d2
 bne 1b
 mov (8,sp),a2                    /* all as stock: the writes, in the table's order */
 mov (12,sp),d2
3:
 mov (a2),a3
 add 0x40000000,a3
 movbu (5,a2),d0
 add d0,a3
 clr d1
4:
 mov a2,a0
 add d1,a0
 movbu (16,a0),d0
 mov a3,a0
 add d1,a0
 movbu d0,(a0)
 inc d1
 movbu (6,a2),d3
 cmp d3,d1
 bcs 4b
 add PK_REC,a2
 add -1,d2
 bne 3b
 mov 1,d0
 bra 8f
7:
 mov 2,d0
8:
 mov d0,(8,sp)
 mov (4,sp),d0
 call UNLOCK,[d2],8
 mov (8,sp),d0
 ret [d2,d3,a2,a3],36

/* PEAK: while "Peaking at half-press" is not Off and the button's peaking is on, drawn or hidden, the shooting screen
 * shows "PEAK" where the camera shows [HDMI] (in the top row, in the remaining movie time's place). Two parts:
 *
 * pk_pic (at each shutter event, with the hooks): the camera's picture table gives the [HDMI] picture's descriptor (<6H3I>: format,
 * w, h, bits, 0, 0, size, payload, flags; the camera reads it again at every draw). Only when it is the stock 14 /
 * 74 x 34 / 8 one: its size and payload become our picture's (pk_pay, built by build.py with firmware/mkicons.py
 * peak_picture: our own lettering, a type-11 stream, read through the uncached view). While it is in, an HDMI cable's
 * indicator reads PEAK too; with the row Off the camera's picture goes back.
 *
 * pk_si <- si_upd's last instruction (through minss.s ls_upd), then back to the updater: our own code, no
 * stock byte. The shooting screen's updater (0x6122fb93, GUI task, about 6 times a second) has
 * built its item buffers and is about to compare them with the last update's and send the changed ones. All
 * registers are the updater's again; d0, d1, a0, a1 are free (the stock code reloads them). (12,sp) = the updater's
 * `this`; its +2156 is 1 from the button switching peaking on until it switches it off (om-emu: also while "only at
 * the half-press" hides it; +2140 follows the drawing instead). (4,sp) = GUI variable 38's buffer; its +399 = 1 shows
 * the [HDMI] indicator (om-emu: steady over 16 updates; the location pin at +394 blinks). It is drawn where the
 * remaining movie time is, so that item is cleared for the update (GUI variable 34 +16, (8,sp), as screen info hides
 * it). The builders set both fields again at every update, so with the field 0 nothing is written and the screen is
 * the camera's at the next update. Not without our picture in (pk_pc). Then the 6 bytes .hook_si replaced, and back. */
pk_si:
 movbu (pk_pc),d0
 cmp 1,d0
 bne 9f
                                  /* and "Peaking at half-press" not Off */
 movbu (pk_on + 0x40000000),d0
 cmp 0,d0
 beq 9f
 mov (12,sp),a0
 movbu (2156,a0),d0
 cmp 1,d0
 bne 9f
 mov (4,sp),a0
 mov 1,d0
 movbu d0,(399,a0)
 mov (8,sp),a0                    /* GUI variable 34: its +16 = the remaining movie time shown (screeninfo.s's item) */
 clr d0
 movbu d0,(16,a0)                 /* the indicator sits in its place: not both at once */
9:
 mov 0x62ceeb54,a0                /* the 6 bytes .hook_si replaced */
 jmp si_back

/* pk_pic: `call pk_pic,[d2,d3,a2,a3],24` from pk_hp at each shutter event, the hooks in: our picture in while
 * "Peaking at half-press" is not Off, the camera's back while it is. Local (4) LOCK's token. */
pk_pic:
 movbu (pk_pc),d0
 cmp 2,d0
 beq 9f                           /* not the stock descriptor: left alone */
 movbu (pk_on + 0x40000000),d1
 cmp 0,d1
 bne 1f
 cmp 1,d0
 bne 9f                           /* Off and ours not in: nothing */
1:
 cmp 1,d0
 bne 2f
 cmp 0,d1
 bne 9f                           /* on and ours in: nothing */
2:
 mov (PK_PICTAB),a0
 cmp 0,a0
 beq 9f
 add PK_HDMI * 4,a0               /* (two steps: om-emu traps on `mov (d32,an),an`) */
 mov (a0),a2                      /* its descriptor */
 cmp 0,a2
 beq 9f
 movbu (pk_pc),d0
 cmp 1,d0
 bne 3f
 clr d0                           /* ours in, the row Off: the camera's size and payload back */
 call LOCK,[d2],8
 mov d0,(4,sp)
 mov (pk_old),d0
 mov d0,(12,a2)
 mov (pk_old + 4),d0
 mov d0,(16,a2)
 clr d0
 movbu d0,(pk_pc)
 mov (4,sp),d0
 call UNLOCK,[d2],8
 bra 9f
3:
 mov 2,d0
 movbu d0,(pk_pc)                 /* there, but not the stock one: left alone */
 mov (a2),d0                      /* u16 format 14 | u16 w 74 */
 cmp 0x004a000e,d0
 bne 9f
 mov (4,a2),d0                    /* u16 h 34 | u16 bits 8 */
 cmp 0x00080022,d0
 bne 9f
 clr d0
 call LOCK,[d2],8
 mov d0,(4,sp)
 mov (12,a2),d0                   /* kept, to give back */
 mov d0,(pk_old)
 mov (16,a2),d0
 mov d0,(pk_old + 4)
 mov PK_PAYLEN,d0
 mov d0,(12,a2)
 mov pk_pay + 0x40000000,d0       /* in the firmware's RAM: the uncached view, as the firmware's own pictures */
 mov d0,(16,a2)
 mov 1,d0
 movbu d0,(pk_pc)
 mov (4,sp),d0
 call UNLOCK,[d2],8
9:
 ret [d2,d3,a2,a3],24


/* "Peaking stays on" On: button peaking that was on comes back by itself after whatever the camera switched it off for
 * (the menu, the super control panel, the mode or creative dial, playback, a lens change, ...), and at power-on with a
 * lens without contacts it comes on by itself at the first half-press. Photo modes only (not video, not B). Two more
 * RAM sites, put in with pk_tab's (pa_tab, peakmenu.s pk_hp):
 *   0x610aae0f  call 0x6108dda6,[d2],8 -> pa_off   the Peaking button's toggle, its OFF (peaking on): the user's off.
 *   0x61081b5f  call 0x610b9eb7,[d2,d3,a2,a3],24 -> pa_pre   the GUI task's message loop, before each message's
 *               handler: the check that starts it again.
 * Only the call targets change (the same instruction and frame). */
 .set PA_S1, 0x610aae0f           /* the toggle: call 0x6108dda6,[d2],8 (PA_END) */
 .set PA_S2, 0x61081b5f           /* the GUI loop: call 0x610b9eb7,[d2,d3,a2,a3],24 (PA_B9) */
 .set PA_KIND, 0x62b7f7e8         /* u32 the GUI's MF Assist kind: 0 none, 3 the button's peaking, 1 / 2 the ring's */
 .set PA_LG, 0x62ce5864           /* u16 the display's state: 0x0801 the shooting screen */
 .set PA_LENS, 0xa32d3d32         /* u8 1 an electronic lens attached, 0 none or one without contacts */
 .set PA_DIAL, 0xa32d9d0c         /* u8 the mode dial: 8 = B */
 .set PA_BACK, 0x0300006d        /* the GUI's message when the shooting screen is back (om-emu) */
 .set PA_NON, 0                   /* u32 starts that worked */
 .set PA_NFAIL, 4                 /* u32 starts the camera refused */
 .set PA_NOFF, 8                  /* u32 the button's offs */
 .set PA_ST, 12                   /* (unused) */
 .set PA_HK, 13                   /* its hooks: 0 not tried, 1 in, 2 the camera's bytes differ */
 .set PA_WANT, 14                 /* 1 peaking wanted on */
 .set PA_BOOT, 15                 /* 1 until the first check after the hooks went in */
 .set PA_GO, 16                   /* 1 a start is due (pa_chk) */
 /* PA_START 0x6108dcc7 (d0 kind -> 0 started), PA_END 0x6108dda6, PA_DMODE 0x61087e84, PA_B9 0x610b9eb7: camera
  * addresses called or jumped to (editor.ld). */
 .if ((PA_S1 + 1) >> 4) != ((PA_S1 + 4) >> 4) || ((PA_S2 + 1) >> 4) != ((PA_S2 + 4) >> 4)
 .error "a pa site's displacement crosses a cache line"
 .endif

/* pa_off <- the toggle's OFF call (its `[d2],8` frame): the user switched it off; then the camera's end, in this frame
 * (its ret returns to the toggle). */
pa_off:
 mov pa_v,a0
 clr d0
 movbu d0,(PA_WANT,a0)
 mov (PA_NOFF,a0),d0
 inc d0
 mov d0,(PA_NOFF,a0)
 jmp PA_END

/* pa_pre <- the GUI loop's call of its first handler (its `[d2,d3,a2,a3],24` frame; a0 a1 d0 d1 that handler's
 * arguments, a3 the message: the loop reads its id at (a3) after the call): pa_chk with the id, then the handler in this
 * frame (its retf returns to the loop through MDR, its ret restores d2..a3). The message's own handler runs after. */
pa_pre:
 mov a0,a2
 mov d0,d2
 mov d1,d3
 mov (a3),d0                      /* the message id */
 mov a1,a3
 call pa_chk,[d2,d3,a2,a3],24
 mov (24,sp),d0                   /* this frame's return address (the loop's call slot, above our 24 B) */
 mov d0,mdr                       /* our call took MDR, and the handler returns with retf */
 mov a2,a0
 mov a3,a1
 mov d2,d0
 mov d3,d1
 jmp PA_B9

/* pa_chk: `call pa_chk,[d2,d3,a2,a3],24`, d0 the message (GUI task, before the message's handlers). The button's peaking
 * on: wanted. Off and wanted: started as the button does (kind 3) when a "go" is due: the message 0x300006d (the
 * camera's last one when the shooting screen is back: the menu or the panel closed, a mode or lens change), the first
 * check after the hooks went in, or a half-press with it off (pa_ev); and only on the shooting screen, in a photo mode
 * but B, not in the display mode the toggle treats apart. One try per go. A start just before a menu's or the panel's
 * own message is ended by it as the camera ends the button's. a3 = pa_v throughout (the calls keep it). */
pa_chk:
 mov pa_v,a3
                                  /* "Peaking stays on" Off: nothing wanted, nothing started */
 movbu (pk_aon + 0x40000000),d1
 cmp 0,d1
 bne 0f
 movbu d1,(PA_WANT,a3)
 movbu d1,(PA_GO,a3)
 movbu d1,(PA_BOOT,a3)
 bra 9f
0:
 mov (PA_KIND),d2
 clr d3
 cmp 3,d2
 bne 1f
 mov 1,d1
 movbu d1,(PA_WANT,a3)
 movbu d3,(PA_BOOT,a3)
 movbu d3,(PA_GO,a3)
 bra 9f
1:
 mov 1,d1
 cmp PA_BACK,d0
 bne 2f
 movbu d1,(PA_GO,a3)              /* the shooting screen is back */
2:
 movbu (PA_BOOT,a3),d0
 cmp 0,d0
 beq 3f
 movbu d3,(PA_BOOT,a3)
 movbu d1,(PA_GO,a3)
 movbu (PA_LENS),d0               /* power-on: wanted with a lens without contacts */
 cmp 0,d0
 bne 3f
 movbu d1,(PA_WANT,a3)
3:
 cmp 0,d2
 bne 9f                           /* the ring's MF Assist: left alone */
 movbu (PA_WANT,a3),d0
 cmp 1,d0
 bne 9f
 movbu (PA_GO,a3),d0
 cmp 1,d0
 bne 9f
 movhu (PA_LG + 0x40000000),d0    /* set by the display's task too: through the uncached view */
 cmp 0x0801,d0
 bne 9f                           /* not the shooting screen: the go waits */
 movbu d3,(PA_GO,a3)
 mov (rc_in),a0
 cmp 0,a0
 beq 9f
 call ss_photo,[],0
 cmp 0,d0
 beq 9f                           /* video / S&Q: not ours */
 movbu (PA_DIAL),d0
 cmp 8,d0
 beq 9f                           /* B: not ours */
 call PA_DMODE,[d2],8
 cmp 6,d0
 beq 9f                           /* the display mode the toggle follows up: left to the button */
 mov 3,d0
 call PA_START,[d2,d3,a2,a3],24
 mov PA_NON,d1
 cmp 0,d0
 beq 4f
 mov PA_NFAIL,d1
4:
 mov d1,a0
 add a3,a0
 mov (a0),d0
 inc d0
 mov d0,(a0)
9:
 ret [d2,d3,a2,a3],24

/* pa_ev: `call pa_ev,[d2,d3,a2,a3],24` from pk_hp (every shutter event, the hooks in): with it off, a go */
pa_ev:
 mov (PA_KIND + 0x40000000),d0    /* the GUI task's: through the uncached view */
 cmp 0,d0
 bne 9f
 mov pa_v,a0
 mov 1,d0
 movbu d0,(PA_GO,a0)
9:
 ret [d2,d3,a2,a3],24

/* pa_txt: `call pa_txt,[d2,d3,a2,a3],24` from pk_txt (the debug log): file, hooks, wanted, kind, back, refused, offs */
pa_txt:
 mov pa_s,a2
 mov pa_v,a3
 mov pa_ld,d2
1:
 mov a2,a0
 call lg_s,[],0
2:
 movbu (a2),d0                    /* past this string */
 inc a2
 cmp 0,d0
 bne 2b
 mov d2,a0
 movbu (a0),d0
 cmp 0xff,d0
 beq 9f
 inc d2
 cmp 0xfe,d0
 bne 3f
 mov (PA_KIND + 0x40000000),d0
 bra 5f
3:
 btst 0x80,d0
 beq 4f
 and 0x7f,d0
 add a3,d0
 mov d0,a0
 movbu (a0),d0
 bra 5f
4:
 add a3,d0
 mov d0,a0
 mov (a0),d0
5:
 LGD
 bra 1b
9:
 ret [d2,d3,a2,a3],24

 .balign 4
pa_tab:                           /* as pk_tab */
 .long PA_S1
 .byte 7, 1, 4, 0
 .byte 0xdd, 0x97, 0x2f, 0xfe, 0xff, 0x80, 0x08, 0
 .long pa_off - PA_S1
 .long PA_S2
 .byte 7, 1, 4, 0
 .byte 0xdd, 0x58, 0x83, 0x03, 0x00, 0xf0, 0x18, 0
 .long pa_pre - PA_S2
pa_v:                             /* "stays on"'s variables, by offset */
 .space 20
pa_ld:                            /* pa_txt: after each string, a byte variable (0x80 | offset), a word (offset), 0xfe the kind, 0xff end */
 .byte 0x80 | PA_HK, 0x80 | PA_WANT, 0xfe, PA_NON, PA_NFAIL, PA_NOFF, 0xff
pa_s:
 .asciz "; always on: hooks "
 .asciz ", wanted "
 .asciz ", kind (3 on) "
 .asciz ", brought back "
 .asciz ", refused "
 .asciz ", button offs "
 .asciz ""
 .balign 4


/* pk_txt: `call pk_txt,[d2,d3,a2,a3],24` from isocard.s pi_txt (the debug log, before Film ISO's line) */
pk_txt:
 call pk_ld,[d2,d3,a2,a3],20
 LGS pk_s1
 movbu (pk_rec + 12),d0
 LGD
 LGS pk_s1b
 movbu (pk_rec + 13),d0
 LGD
 LGS pk_s2
 movbu (pk_hk),d0
 LGD
 LGS pk_s3
 mov (pk_n),d0
 LGD
 LGS pk_s4
 mov (pk_mode + 0x40000000),d0
 LGD
 LGS pk_s5
 mov (pk_n3 + 0x40000000),d0
 LGD
 LGS pk_s6
 movbu (pk_pc),d0
 LGD
 call pa_txt,[d2,d3,a2,a3],24
 ret [d2,d3,a2,a3],24

 .balign 4
pk_tab:                           /* site; bytes to check, write offset, bytes to write, 0; 8 stock bytes; 4 new */
 .long PK_S2A
 .byte 4, 3, 1, 0
 .byte 0xa5, 0x01, 0xc8, 0x0e, 0, 0, 0, 0
 .byte 0x02, 0, 0, 0
 .long PK_S2B
 .byte 4, 3, 1, 0
 .byte 0xa5, 0x01, 0xc8, 0x0d, 0, 0, 0, 0
 .byte 0x02, 0, 0, 0
 .long PK_S3
 .byte 7, 1, 4, 0
 .byte 0xdd, 0xb6, 0x7c, 0x02, 0x00, 0xb0, 0x14, 0
 .long pk_r3 - PK_S3
 .long PK_S4
 .byte 7, 1, 4, 0
 .byte 0xdd, 0xab, 0x43, 0xf2, 0xff, 0xf0, 0xd8, 0
 .long pk_r2 - PK_S4
 .long PK_S1
 .byte 7, 1, 4, 0
 .byte 0xdd, 0x6e, 0xa2, 0x02, 0x00, 0xe0, 0x20, 0
 .long pk_r1b - PK_S1
 .balign 4
 .balign 8                        /* a payload's address: a multiple of 8 (build.py's pictures) */
pk_pay:
 .include "peakpic.inc"           /* the build's: PK_PAYLEN and the picture's bytes (build.py, mkicons.peak_picture) */
 .balign 4
pk_s1:
 .asciz "\r\nPeaking: at half-press (0 Off, 1 Keep on, 2 Half-press only) "
pk_s1b:
 .asciz ", stays on (0 Off, 1 On) "
pk_s2:
 .asciz ", hooks (1 in, 2 the camera's bytes differ, 0 none) "
pk_s3:
 .asciz ", half-presses that kept it "
pk_s4:
 .asciz "; half-press only "
pk_s5:
 .asciz ", half-presses that showed it "
pk_s6:
 .asciz "; PEAK on the screen while it is on (1 our picture in, 2 the camera's picture differs, 0 none) "
 .balign 4
