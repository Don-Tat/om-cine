/* ---- Picture Mode on a button (#137, feature/button-color-profiles, 2026-12-12). A Button Function choice,
 * "Picture Mode" (code PM_CODE), that opens Picture Mode (COLOR 1-4 and the films) straight from the shooting screen,
 * as OK and then OK on the control panel's Picture Mode cell do. Issue #137 (beericee): "Fn button pulls up color
 * profiles, instead of having to use the control panel" (the E-P7 had it).
 *
 * CHANGES STOCK BEHAVIOUR only for a button set to Picture Mode: its press and release do what OK's do on the
 * shooting screen, and the control panel that OK opens comes up on Picture Mode instead. Nothing changes for a camera
 * with no button set to it, and OK itself is left as it is.
 *
 * - The press (research/notes/2026-12-12-picture-mode-on-a-button.md). Every assignable button's press reaches the
 *   camera application's state machine as one event, 0x1000032 (its release 0x1000033), with the button's own event
 *   at the machine's +4 (Delete is looked up as itself, 0x1000026 / 0x1000027, editor.s #37; +4 is 0 then). In
 *   stills / movie live view (states 0x5100 / 0x5300) that press runs 0x610a2407 (Delete: our dl_lv), which asks the
 *   button dispatcher for the function and runs it. pm_look, at the state block walk's end (.hook_dl, before editor.s
 *   dl_look), sees such a press of a button set to PM_CODE and runs OK's press handler 0x6109faf7 instead: the camera
 *   goes to OK's "pressed" state 0x5911. The button's release in that state runs OK's release handler 0x6109fbec (the
 *   entry {0x100001b, 1, 1}), as a real OK release would. That handler checks the released key against the pressed
 *   one (0x610842ca on the machine's +0), so +0 becomes the button's own release instead of the shared 0x1000033. The
 *   camera then opens the control panel as for OK (SS_MENU_LV), so every key there works as for the panel.
 * - Picture Mode, not the panel: after that release (pm_req) the camera application's post of the GUI's "open screen"
 *   event 0x9715 with 0 (the panel) gets 4 (Picture Mode, ID_ST_DIRECT_PICTUREMODE_ART): pm_post, just before the
 *   post's call 0x6119a06b. Film Rolls did the same at that call for OK at a roll's end (camera-tested 2026-11-25,
 *   test 22; frblock.s fb_tpost, a card-file hook there, which this one leaves free). The post comes right
 *   after the release handler, before the next walk (om-emu), so pm_req lives only from that release to the next walk.
 * - Anywhere else (menus, playback, recording state 0x5400, a button not set to it) nothing changes. If OK's press
 *   handler refuses (the camera is busy), the camera stays where it was and the release is left as it is.
 * - The dispatcher answers PM_CODE itself with action 0 (dialswap.s ds_val), so its other callers (the key handler's
 *   checks) see a button with nothing to run.
 * - The menu: build.py dial_swap_menu puts PM_CODE right after Dial Swap in every Button Function list, with our name
 *   and help line (pm_str) and the row's value picture (pm_ic).
 * - The debug log: "Picture Mode button: presses N, opened M, panel turned to Picture Mode K". */
 .set PM_CODE, 3991               /* our function code (no stock table holds it; Dial Swap is 3990) */
 .set PM_ST0, 0x7d04              /* our strings: the name, the help line (after minss.s 0x7d02 / 0x7d03) */
 .set PM_IC, 0x7d03               /* the row's value picture "Picture Mode" (after minss.s 0x7d02) */
 .set PM_KEY, 0x1000032           /* an assignable button's press as the state machine looks it up (+1 the release) */
 .set PM_DEL, 0x1000026           /* Delete's press (editor.s DL_PRESS; +1 the release) */
 .set PM_LV, 0x5100               /* stills live view */
 .set PM_MV, 0x5300               /* movie live view */
 .set PM_OKST, 0x5911             /* the state OK's press handler leaves the camera in until the release */
 .set PM_EV, 0x9715               /* the GUI's "open screen" event: 0 the control panel, 4 Picture Mode */
 .set PM_UP, 0x100000a            /* pm5: the arrows' presses (key table 0x612f3100 keys 4..7, phase 0; +1 the
                                   * release; +4 empty): ▲ 0x100000a, ▼ 0x100000e, ◀ 0x1000012, ▶ 0x1000016
                                   * (research/notes/2026-11-09-arrow-keys-and-button-function.md). The dispatcher's
                                   * key table has them (▲ 50, ▼ 51, ◀ 52, ▶ 53), so pm_is asks it as for the others.
                                   * (pm4 took 0x1000000..0a for the arrows: 0x1000002 is the half-press.) */
 .set PM_PAD, 158                 /* pm4: the arrow-pad mode setting (2 = Direct Function; editor.s ar_get) */
                                  /* PM_VALF, PM_OKP, PM_OKR, pm_gc: editor.ld */

.section .hook_pmp,"ax"
 jmp pm_post                       /* stock 0x6119a063: mov sp,a2; add 36,a2; mov a2,(4,sp); mov 0,a0; mov a0,a1 (8 B),
                                   * just before the call of the message builder at 0x6119a06b (Film Rolls' card hook) */
 .byte 0xcb, 0xcb, 0xcb

.section .ext16,"ax"
/* pm_look <- .hook_dl (editor.s; the state block walk's end 0x610ba015), in the walk's frame: (40,sp) the state
 * machine (+4 the button's own event, +188 the state), d0 the event looked up, a3 = 1 found (a2 its handler), d1 / a1
 * as the walk left them. Then on to dl_look with them (a2 / a3 changed for our button). Uses d2, a0 (dl_look's own). */
pm_look:
 mov d0,d2                        /* pm3: a key event (0x1000000..0x10000ff: the arrows too) into the log's key
                                   * record (pm3: Picture Mode on an arrow is not caught yet; the arrows' presses and
                                   * releases take other states and handlers, see the note) */
 add -0x1000000,d2
 cmp 0x100,d2
 bcc 0f
 add -8,sp
 mov d3,(0,sp)
 mov a1,(4,sp)
 mov (pm_ri),d3
 mov d3,d2
 inc d2
 and 7,d2
 mov d2,(pm_ri)
 mov d3,d2                        /* entry d3: 20 B {event, machine +4, state, found, handler} */
 asl2 d2
 add d3,d2
 asl2 d2
 mov pm_ring,a0
 add d2,a0
 mov d0,(a0)
 mov a3,(12,a0)
 mov a2,(16,a0)
 mov (48,sp),a1                   /* the state machine ((40,sp) before the 8 B above) */
 mov (4,a1),d2
 mov d2,(4,a0)
 mov (188,a1),d2
 mov d2,(8,a0)
 mov (4,sp),a1
 mov (0,sp),d3
 add 8,sp
0:
 clr d2
 mov d2,(pm_req)
                /* the release's post is done by any later walk */
 cmp PM_KEY,d0
 beq 1f
 cmp PM_DEL,d0
 beq 1f
 cmp PM_KEY + 1,d0
 beq 5f
 cmp PM_DEL + 1,d0
 beq 5f
 mov d0,d2                        /* pm5: the arrows: PM_UP + 0 / 4 / 8 / 12 a press, + 1 / 5 / 9 / 13 a release */
 add -PM_UP,d2
 cmp 16,d2
 bcc 0f
 btst 2,d2
 bne 0f
 btst 1,d2
 bne 5f
 bra 6f
0:
 jmp dl_look
1:                                 /* a press: found, the button-function handler, live view, our button? */
 cmp 0,a3
 beq 9f
 cmp dl_fn,a2
 beq 2f
 cmp dl_lv,a2
 bne 9f
 bra 2f
6:                                 /* pm5: an arrow's press: found, whatever handler its state gives it */
 cmp 0,a3
 beq 9f
2:
 mov (40,sp),a0
 mov (188,a0),d2
 cmp PM_LV,d2
 beq 3f
 cmp PM_MV,d2
 bne 9f
3:
 add -16,sp                       /* (0) call slot, (4) d0, (8) d1, (12) a1 */
 mov d0,(4,sp)
 mov d1,(8,sp)
 mov a1,(12,sp)
 cmp PM_DEL,d0                    /* Delete: its own event; the others: the machine's +4 */
 beq 4f
 mov (4,a0),d2
 cmp 0,d2                         /* pm2: +4 empty (AF-ON's own press is 0x1000032): the event itself */
 beq 4f
 mov d2,d0
4:
 mov (pm_ni),d2
 inc d2
 mov d2,(pm_ni)
 call pm_is,[d2,d3,a2,a3],24
 mov d0,d2
 mov (12,sp),a1
 mov (8,sp),d1
 mov (4,sp),d0
 add 16,sp
 cmp 0,d2
 beq 9f
 mov d0,d2
 cmp PM_DEL,d0
 beq 4f
 mov (40,sp),a0
 mov (4,a0),d2
 cmp 0,d2
 bne 4f
 mov d0,d2
4:
 inc d2
 mov d2,(pm_wait)                 /* its release, to come */
 mov (pm_np),d2
 inc d2
 mov d2,(pm_np)
 mov PM_OKP,a2                    /* OK's press handler */
 jmp dl_look
5:                                 /* a release: of the button we turned into OK, in OK's pressed state? */
 mov (pm_wait),d2
 cmp 0,d2
 beq 9f
 mov d0,a0                        /* Delete: its own event; the others: the machine's +4 */
 cmp PM_DEL + 1,d0
 beq 4f
 mov (40,sp),a0
 mov (4,a0),a0
 cmp 0,a0
 bne 4f
 mov d0,a0
4:
 cmp d2,a0
 bne 9f
 clr d2
 mov d2,(pm_wait)
 mov (40,sp),a0
 mov (188,a0),d2
 cmp PM_OKST,d2
 bne 9f                           /* OK's press handler did not take it: the release as it is */
 mov (4,a0),d2                    /* OK's release handler checks the released key against the one pressed
                                   * (0x610842ca on the machine's +0): the button's own release, not the shared one */
 cmp 0,d2
 beq 8f
 mov d2,(a0)
8:
 mov 1,d2                         /* as the walk does for OK's release entry {0x100001b, 1, 1, 0x6109fbec} */
 mov d2,(32,a0)
 mov (204,a0),a3
 cmp 1,a3
 bne 6f
 mov d2,(200,a0)
 bra 7f
6:
 mov d2,(192,a0)
7:
 mov 1,a3
 mov PM_OKR,a2                    /* OK's release handler */
 mov d2,(pm_req)
 mov (pm_nr),d2
 inc d2
 mov d2,(pm_nr)
9:
 jmp dl_look

/* pm_is: `call pm_is,[d2,d3,a2,a3],24`, d0 = a button's own event -> d0 1 when its Button Function is PM_CODE (the
 * dispatcher's own two steps: the key table walk -> the setting, then its value) */
pm_is:
 mov d0,(pm_lk)                   /* pm4: the log's last check: the event */
 clr d1
 mov d1,(pm_lk + 4)
 mov d1,(pm_lk + 8)
 mov d1,(pm_lk + 12)
 mov d0,d1                        /* pm4 / pm5: an arrow only with the arrow pad on Direct Function */
 add -PM_UP,d1
 cmp 16,d1
 bcc 1f
 btst 3,d1
 bne 1f
 mov d0,d3
 mov PM_PAD,d0
 call ar_getv,[d2,a2],24
 mov d0,(pm_lk + 4)               /* pm4: the log's last check: the arrow-pad mode */
 cmp 2,d0
 bne 8f
 mov d3,d0
1:
 call DS_K1F,[d2,d3,a2,a3],20     /* 0x610830c9: the button's setting (stills or movie), 3200 none */
 mov d0,(pm_lk + 8)               /* pm4: the setting */
 cmp 3200,d0
 beq 8f
 call PM_VALF,[d2],8              /* 0x610833b3: its value (editor.s ar_get: Delete's too) */
 mov d0,(pm_lk + 12)              /* pm4: its value */
 cmp PM_CODE,d0
 bne 8f
 mov 1,d0
 bra 9f
8:
 clr d0
9:
 ret [d2,d3,a2,a3],24

/* pm_post <- .hook_pmp in the camera application's table post: d0 the GUI event, d1 its parameter (a0 / a1 / a2 are
 * set next). After our button's release (pm_req): the panel's request 0x9715 / 0 asks for Picture Mode. Then the five
 * stock instructions and on to the builder's call (0x6119a06b, untouched: Film Rolls' card file may hook it). */
pm_post:
 mov (pm_req),a0
 cmp 0,a0
 beq 9f
 cmp PM_EV,d0
 bne 9f
 cmp 0,d1
 bne 9f
 mov 4,d1
 mov 0,a0
 mov a0,(pm_req)
 mov (pm_nf),a0
 inc a0
 mov a0,(pm_nf)
9:
 mov sp,a2
 add 36,a2
 mov a2,(4,sp)
 mov 0,a0
 mov a0,a1
 jmp pm_gc

pm_str:                            /* jmp from minss.s ls_str's chain (dialswap.s ds_str; its frame, ret [d2],8; d0 the
                                   * id): our two strings, else on to peakmenu.s pk_str */
 cmp PM_ST0,d0
 beq 1f
 cmp PM_ST0 + 1,d0
 beq 2f
 jmp pk_str
1:
 mov pm_t_name,a0
 ret [d2],8
2:
 mov pm_t_help,a0
 ret [d2],8

pm_ic:                             /* jmp from dialswap.s ds_ic (d0 the id, d1 its exthu): our row picture, else crop.s
                                   * cr_ic; a0 <- &descriptor word, retf as ar_ic */
 cmp PM_IC,d1
 beq 1f
 jmp cr_ic
1:
 mov pm_icp,a0
 retf [],0

/* pm_log: `call pm_log,[d2,d3,a2,a3],24` from the debug log's summary (uses d0, d1, a0, a1, MDR) */
pm_log:
 LGS pm_t1
 mov (pm_np),d0
 LGD
 LGS pm_t2
 mov (pm_nr),d0
 LGD
 LGS pm_t3
 mov (pm_nf),d0
 LGD
 LGS pm_t4                        /* pm2: presses that reached the button check, then the key record */
 mov (pm_ni),d0
 LGD
 LGS pm_t8                        /* pm4: the last check */
 mov pm_lk,a2
 mov 0,a3
2:
 mov a2,d0
 add a3,d0
 mov d0,a0
 mov (a0),d0
 LGD
 LGS pm_t7
 add 4,a3
 cmp 16,a3
 bcs 2b
 LGS pm_t9                        /* pm4: the key handler's lookups, oldest first */
 mov (pm_qi),d2
 mov 8,d3
1:
 mov d2,d0
 asl2 d0
 asl2 d0
 mov pm_q,a2
 add d0,a2
 mov (12,a2),d0
 cmp 0,d0
 beq 3f
 LGS pm_t6
 mov 0,a3
2:
 mov a2,d0
 add a3,d0
 mov d0,a0
 mov (a0),d0
 LGD
 LGS pm_t7
 add 4,a3
 cmp 16,a3
 bcs 2b
3:
 inc d2
 and 7,d2
 add -1,d3
 bne 1b
 LGS pm_t5
 mov (pm_ri),d2                   /* oldest first */
 mov 8,d3
1:
 mov d2,d0
 asl2 d0
 add d2,d0
 asl2 d0
 mov pm_ring,a2
 add d0,a2
 mov (a2),d0
 cmp 0,d0
 beq 3f
 LGS pm_t6
 mov 0,a3
2:
 mov a2,d0
 add a3,d0
 mov d0,a0
 mov (a0),d0
 LGD
 LGS pm_t7
 add 4,a3
 cmp 20,a3
 bcs 2b
3:
 inc d2
 and 7,d2
 add -1,d3
 bne 1b
 ret [d2,d3,a2,a3],24

 .balign 4
pm_wait:
 .long 0                          /* the release event of the button turned into OK, 0 none */
pm_np:
 .long 0                          /* presses turned into OK's */
pm_nr:
 .long 0                          /* releases turned into OK's (the panel opened) */
pm_nf:
 .long 0                          /* panel requests turned to Picture Mode */
pm_req:
 .long 0                          /* 1 from our release to the next walk: the panel's request asks for Picture Mode */
pm_ni:
 .long 0                          /* pm2: presses that reached pm_is */
pm_ri:
 .long 0                          /* pm2: the key record's next entry */
pm_qi:
 .long 0                          /* pm4: the lookup record's next entry */
pm_qp:
 .long 0                          /* pm4: its newest entry (ds_val fills the code) */
pm_q:
 .space 128                       /* pm4: the key handler's last 8 dispatcher lookups {event, setting, code, caller} */
pm_lk:
 .long 0, 0, 0, 0                 /* pm4: the last check {event, arrow-pad mode, setting, value} */
pm_ring:
 .space 160                       /* pm2: the last 8 button events at the walk's end, 20 B each */
pm_t1:
 .asciz "\r\nPicture Mode button: presses "
pm_t2:
 .asciz ", opened "
pm_t3:
 .asciz ", panel turned to Picture Mode "
pm_t4:
 .asciz ", checked "
pm_t5:
 .asciz "\r\nPicture Mode button keys (event, +4, state, found, handler; oldest first):"
pm_t8:
 .asciz "\r\nPicture Mode button last check (event, arrow pad, setting, value): "
pm_t9:
 .asciz "\r\nPicture Mode button lookups (event, setting, code, caller; oldest first):"
pm_t6:
 .asciz "\r\n  "
pm_t7:
 .asciz " "
 .balign 2
pm_t_name:                         /* "Picture Mode" (UTF-16) */
 .short 80, 105, 99, 116, 117, 114, 101, 32, 77, 111, 100, 101, 0
pm_t_help:                         /* "Opens Picture Mode (COLOR 1-4 / and the films) from the shooting screen." (UTF-16;
                                   * CR LF between the lines, as the camera's help lines) */
 .short 79, 112, 101, 110, 115, 32, 80, 105, 99, 116, 117, 114, 101, 32, 77, 111, 100, 101, 32, 102
 .short 114, 111, 109, 32, 116, 104, 101, 13, 10, 115, 104, 111, 111, 116, 105, 110, 103, 32, 115, 99
 .short 114, 101, 101, 110, 32, 40, 67, 79, 76, 79, 82, 32, 49, 45, 52, 44, 32, 102, 105, 108, 109, 115
 .short 41, 46, 0
 .balign 4
pm_icp:
 .long pm_icd                     /* pm_ic's answer: the descriptor's address */
pm_icd:                            /* the picture's descriptor (build.py dial_swap_menu: 6H 3I as ds_icd) */
 .short 14, 0, 0, 8, 0, 0
 .long 0, 0, 0
