/* ---- #31 Fn lever keeps Drive and Subject Detection per position (fl2, 2026-12-04; research/NOTES.md "#31 Fn lever
 * keeps Drive and Subject Detection"). Each Fn lever position remembers the Drive (setting 3265) and Subject Detection
 * (1712) last set while the lever was on it, and the camera gets them back when the lever is flipped to it.
 * - Keep (fl3, after fl2's camera test: a Subject Detection set on position 1 was never learned from SetValue): at
 *   each flip, the Drive and Subject Detection the camera has now are kept for the position being left, whatever way
 *   they were set (menu, panel, a button, a custom mode). fl2 learned them from the writes reaching sx_set; sx_set now
 *   only notes them for the debug log (and a change made before the first release, below).
 * - Put back: at the end of the camera's own lever routine (changeLeverSwitch 0x6108c62e, after its mode2 AF swap),
 *   stills only (its own movie check 0x610b6882), for each setting with a value kept for the new position that differs from now and that the
 *   facade says is selectable now (else left as is: e.g. a drive the mode refuses): ar_setv, the setter the stock code
 *   calls right there for 679 / 680.
 * - Not while the camera starts (the start-up rule): nothing is learned or written before the GUI's first state change
 *   (fl7: fnl_el from gx_map, the moment the films and #83's crop use; photo modes only) or, failing that, the first
 *   release of the shutter button (fnl_hp from lg_pr, HLS_EVENT task). There, if the lever was flipped before it, or
 *   it is not where the record says it was last, the values now are kept for the position last seen and the
 *   position's own are put back; if Drive / Subject Detection was set before then, it is left as set. Later state
 *   changes and releases catch a lever moved while the camera was "off" without a restart (fnl_mv), and put backs
 *   the camera did not take are tried again at the next releases (fnl_rt, fl5).
 * - Photo modes only (owner, 2026-12-05): nothing in video or S&Q (the handler's own movie check, the UI switch).
 * - Off: Fn Lever Function Off (534 = 7) or the lever used as power lever (15260 != 0): nothing learned or put back.
 * - Per mode (#144, owner 2026-11-14: "Every setting in each custom mode should be independant of the other custom
 *   modes and the apsm modes"): six sets, as the films' 'OM3C' record: P / A / S / M / B one, C1..C5 one each. Each set
 *   keeps both positions' values and the position last seen in that mode. The set in use (fnl_rk) is the mode's
 *   (fnl_grp, cm_gnow); at a mode change (fnl_gc, at the next GUI state change, release or flip) the new mode's set
 *   comes in, and a lever flipped since that mode last saw it is handled as a flip there (the camera has already
 *   brought back the mode's own values: they are kept for that mode's position, the lever position's own go back).
 *   Changes are kept in the mode's set when it keeps its changes (P group always, a custom mode on Save Settings: Hold,
 *   cm_hold); on Reset they last until the dial leaves it or the camera is switched off, as the camera's own settings.
 *   Assign > Set copies the set in use (with the values now for the lever's position) to the custom mode, Assign >
 *   Reset empties its set (fnl_as from cm_rec), Recall takes the custom mode's set into the mode now (fnl_rc from
 *   cm_rcl, at the next look). Movie custom modes: untouched (photo only).
 * - Memory: record 'OM3L' (v2, 48 B; v1 = v0.41's one set, carried over into every mode) in store M's free tail at
 *   M + 0x3C400 (between Screen Info's 'OM3I' at +0x3C000 and the old 'OM3F' place at +0x3C800), written as si_wr
 *   writes its record; the camera saves M at the next return to shooting or power-off (mp1: camera-tested).
 * - The debug log keeps fl1's notes (flips, "set" / "now") and adds what was put back or refused. */
 .set FL_FN, 0x62b7f7d8           /* the lever routine's last function (it stores d2 here at 0x6108c7a4) */
 .set FL_POS, 0x62b7f7d4          /* its last position (d3, at 0x6108c7aa): 0 = position 1, 1 = position 2 */
 .set FL_NE, 32                   /* events kept and printed (a ring of 32) */
 .set FNL_C, 0x6295cb00           /* M image 0x62920700 + 0x3C400 */
 .set FNL_U, 0xa295cb00
 .set FNL_MAGIC, 0x4c334d4f       /* "OM3L" */
 .set FNL_VER, 2                  /* #144: one set per mode (v1, v0.41: one set for all modes, read and carried over) */
 .set FNL_LEN, 52                 /* +0 magic, +4 u16 ver, +6 u16 len, +8 CRC-32 of 12..51, +12 6 sets of 6 B (C1..C5,
                                   * then P / A / S / M / B): Drive pos 1 / 2, Subject Detection pos 1 / 2 (0xff = none
                                   * kept), the position last seen in that mode, 0; +48 0 x 4 (reserved; lv1 kept an off
                                   * switch's flag there, taken out at the owner's word 2026-12-12) */
 .set FNL_FL, 48
 .set FNL_LEN1, 20                /* v1: +12 Drive pos 1 / 2, +14 Subject Detection pos 1 / 2, +16 the position last seen */
                                  /* FNL_FAC, FNL_MOV: editor.ld (a call to a .set address assembles wrong) */

.section .hook_fl,"ax"
 jmp fnl_g                         /* stock 0x6108c7a4: mov d2,(0x62b7f7d8) (6 bytes) */
 .byte 0xcb

.section .ext1,"ax"
fnl_g:                             /* jmp from .hook_fl, in changeLeverSwitch's frame (d0, d1, a0, a1 free: written next) */
 mov d2,(FL_FN)                   /* the stock instruction */
 mov (SEC_READY),d0               /* section 6 (and so section 4's .ext16) ready? Else the stock path only */
 and 0x20,d0
 beq 1f
 jmp fnl_flip
1:
 jmp FL_BACK                      /* 0x6108c7aa: mov d3,(0x62b7f7d4) */

.section .ext16,"ax"
fnl_flip:                          /* from fnl_g: d2 function, d3 position (kept); d0, d1, a0, a1, MDR free */
 mov d3,(FL_POS)                  /* the stock 0x6108c7aa */
 call ds_lev,[],0                 /* Dial Swap: the lever wins, a swap ends (dialswap.s) */
 mov (fnl_nf),d0
 inc d0
 mov d0,(fnl_nf)
 mov d2,d0
 asl 16,d0
 or 70,d0
 call fnl_put,[d2,d3,a2],16
 call fnl_fl,[d2,d3,a2,a3],20
 jmp FL_BACK2                     /* 0x6108c7b0 */

fnl_fl:                            /* `call fnl_fl,[d2,d3,a2,a3],20`: a flip, d2 the lever's function (534 or 1326's value:
                                   * 4 = mode2, camera fl1), d3 position */
 movbu (fnl_live),d0
 cmp 0,d0
 bne 1f
 mov 1,d0                         /* before the first release: fnl_hp puts the position's values back then */
 movbu d0,(fnl_fb)
 bra 9f
1:
 call fnl_ok,[d2,d3,a2,a3],20
 cmp 0,d0
 beq 9f
 mov (SEC_READY),d0               /* stills only: the lever handler's own movie check (section 7; the lever routine */
 and 0x40,d0                      /* is section 7's, so it is in: the gate for static:section-order) */
 beq 9f
 call FNL_MOV,[],4
 cmp 1,d0
 beq 9f
 call fnl_rd,[d2,d3,a2,a3],20
 clr d0                           /* #144: a mode change not seen yet: its set first */
 call fnl_gc,[d2,d3,a2,a3],20
 mov d3,d0
 call fnl_app,[d2,d3,a2,a3],20
9:
 ret [d2,d3,a2,a3],20

fnl_ok:                            /* `call fnl_ok,[d2,d3,a2,a3],20` -> d0 1: the lever is a Fn lever and its function
                                   * not Off (uses d0, d1, a0, a1) */
 mov 15260,d0
 call sget,[],4
 cmp 0,d0
 bne 8f
 mov 534,d0
 call sget,[],4
 cmp 7,d0
 beq 8f
 mov 1,d0
 ret [d2,d3,a2,a3],20
8:
 clr d0
 ret [d2,d3,a2,a3],20

fnl_app:                           /* `call fnl_app,[d2,d3,a2,a3],20`: d0 = the new position (0 / 1). fl3: the values now
                                   * are kept for the position last seen (the one being left; whatever way they were set),
                                   * then the new position's kept values go back, and it becomes the position last seen
                                   * (uses d0, d1, a0, a1, MDR) */
 and 1,d0
 mov d0,d3
 call fnl_rd,[d2,d3,a2,a3],20
 movbu (fnl_rk + 4),d2          /* the position being left (0xff: none yet) */
 cmp d3,d2
 beq 1f
 cmp 1,d2
 bhi 1f
 mov d3,a3
 mov d2,d3
 movbu (fnl_pb),d0                /* fl5: a put back still waiting on the position left: the camera's value is not */
 btst 1,d0                        /* that position's, so it is not kept */
 bne 2f
 mov 3265,d0
 call fnl_lrn,[d2,d3,a2,a3],20
2:
 movbu (fnl_pb),d0
 btst 2,d0
 bne 3f
 mov 1712,d0
 call fnl_lrn,[d2,d3,a2,a3],20
3:
 mov a3,d3
1:
 clr d0                           /* fl5: the waiting put backs are this position's from here */
 movbu d0,(fnl_pb)
 movbu d0,(fnl_pt)
 mov fnl_rk,a0
 add d3,a0
 movbu (a0),d1
 mov 3265,d0
 call fnl_one,[d2,d3,a2,a3],20
 cmp 0,d0
 beq 4f
 movbu (fnl_pb),d0
 or 1,d0
 movbu d0,(fnl_pb)
4:
 mov fnl_rk + 2,a0
 add d3,a0
 movbu (a0),d1
 mov 1712,d0
 call fnl_one,[d2,d3,a2,a3],20
 cmp 0,d0
 beq 5f
 movbu (fnl_pb),d0
 or 2,d0
 movbu d0,(fnl_pb)
5:
 movbu (fnl_rk + 4),d0
 cmp d3,d0
 beq 9f
 movbu d3,(fnl_rk + 4)
 call fnl_wr,[d2,d3,a2,a3],20
9:
 ret [d2,d3,a2,a3],20

fnl_gc:                            /* `call fnl_gc,[d2,d3,a2,a3],20`, d0 where (1 a GUI state change, else 0), after fnl_rd
                                   * and the gates (#144): a Recall's set taken (fnl_rq), or a mode change followed (the
                                   * group now, cm_gnow): that mode's set in use, and when the lever is not where that set
                                   * saw it last, it is handled as a flip in that mode (the values now, the mode's own as
                                   * the camera brought them back, kept for that set's position; the lever position's
                                   * own put back). A live dial turn whose mode code is not in yet waits (as rc_go). */
 mov d0,d2
 mov 0,a2                         /* 1: keep the set (fnl_wr) at the end */
 movbu (fnl_rq),d0
 cmp 0,d0
 beq 1f
 clr d1                           /* a Recall: the custom mode's set into the mode now (kept when it keeps changes) */
 movbu d1,(fnl_rq)
 add -1,d0
 call fnl_sp,[],0
 mov a0,a1
 mov fnl_rk,a0
 call fnl_c5,[],0
 clr d0
 movbu d0,(fnl_pb)
 movbu d0,(fnl_pt)
 mov 1,a2
 bra 3f
1:
 call cm_gnow,[],0
 movbu (fnl_grp),d1
 cmp d1,d0
 beq 9f
 movbu (cm_code),d1
 cmp 0xc0,d1
 bcc 9f                           /* the dial's position only: the camera has not switched its settings yet */
 mov d0,a3
 mov 71,d1                        /* 'G' to Cn (value n), 'P' to P / A / S / M / B */
 inc d0
 cmp 6,d0
 bne 2f
 mov 80,d1
 clr d0
2:
 asl 16,d0
 or d1,d0
 call fnl_put,[d2,d3,a2],16
 mov a3,d0
 call fnl_lds,[d2,d3,a2,a3],20
3:
 mov (FL_POS),d3
 and 1,d3
 movbu (fnl_rk + 4),d0
 cmp 0xff,d0
 bne 4f
 movbu d3,(fnl_rk + 4)            /* nothing seen in this mode yet: this position from now */
 mov 1,a2
 bra 8f
4:
 cmp d3,d0
 beq 8f
 mov d3,d0
 call fnl_app,[d2,d3,a2,a3],20    /* keeps the set itself */
 mov 0,a2
 cmp 1,d2                         /* from a GUI state change: both wait, the next release checks them again (as fnl_mv) */
 bne 8f
 mov 3,d0
 movbu d0,(fnl_pb)
 clr d0
 movbu d0,(fnl_pt)
8:
 mov a2,d0
 cmp 0,d0
 beq 9f
 call fnl_wr,[d2,d3,a2,a3],20
9:
 ret [d2,d3,a2,a3],20

fnl_as:                            /* `call fnl_as,[d2,d3,a2,a3],20` from cm_rec (Custom Mode > Assign, before the camera's
                                   * own): d0 the custom mode 0..4, d1 0 Set, else Reset (#144). Set: that custom mode's
                                   * set = the set in use, with the values now for the lever's position (what the camera's
                                   * Assign keeps), and that position as the one last seen. Reset: nothing kept for it. */
 cmp 5,d0
 bcc 9f
 mov d0,d2
 mov d1,a2
 mov (SEC_READY),d0
 and 0x40,d0
 beq 9f
 call fnl_ok,[d2,d3,a2,a3],20
 cmp 0,d0
 beq 9f
 call FNL_MOV,[],4
 cmp 1,d0
 beq 9f                           /* movie: its own custom modes, not ours */
 call fnl_rd,[d2,d3,a2,a3],20
 mov (FL_POS),d3
 and 1,d3
 mov a2,d0
 cmp 0,d0
 beq 1f
 mov -1,d0                        /* Reset */
 mov d0,(fnl_tmp)
 movbu d0,(fnl_tmp + 4)
 mov 79,d1                        /* 'O' */
 bra 5f
1:
 mov fnl_tmp,a0
 mov fnl_rk,a1
 call fnl_c5,[],0
 movbu d3,(fnl_tmp + 4)
 movbu (fnl_pb),d0                /* a put back still waiting: the camera's value is not the position's */
 btst 1,d0
 bne 2f
 mov 3265,d0
 call sget,[],4
 cmp 255,d0
 bcc 2f
 mov fnl_tmp,a0
 movbu d0,(d3,a0)
2:
 movbu (fnl_pb),d0
 btst 2,d0
 bne 3f
 mov 1712,d0
 call sget,[],4
 cmp 255,d0
 bcc 3f
 mov fnl_tmp + 2,a0
 movbu d0,(d3,a0)
3:
 mov 78,d1                        /* 'N' */
5:
 mov d2,d0                        /* the note: the custom mode's number */
 inc d0
 asl 16,d0
 or d1,d0
 call fnl_put,[d2,d3,a2],16
 mov d2,d0
 call fnl_sp,[],0
 mov fnl_tmp,a1
 call fnl_c5,[],0
 movbu (fnl_grp),d0               /* in that custom mode now: its set in use too */
 cmp d2,d0
 bne 6f
 mov fnl_rk,a0
 mov fnl_tmp,a1
 call fnl_c5,[],0
 movbu d3,(fnl_rk + 4)
6:
 call fnl_wrr,[d2,d3,a2,a3],20
9:
 ret [d2,d3,a2,a3],20

fnl_rc:                            /* `call fnl_rc,[d2,d3,a2,a3],20` from cm_rcl (Custom Mode > Recall, after the camera's
                                   * own): d0 the custom mode 0..4 (#144). Its set is taken at the next look (fnl_gc from
                                   * fnl_mv: the next GUI state change or release), after the camera has applied its part. */
 cmp 5,d0
 bcc 9f
 mov d0,d2
 mov (SEC_READY),d0
 and 0x40,d0
 beq 9f
 call fnl_ok,[d2,d3,a2,a3],20
 cmp 0,d0
 beq 9f
 call FNL_MOV,[],4
 cmp 1,d0
 beq 9f
 mov d2,d0
 inc d0
 movbu d0,(fnl_rq)
 asl 16,d0
 or 82,d0                         /* 'R' */
 call fnl_put,[d2,d3,a2],16
9:
 ret [d2,d3,a2,a3],20

fnl_lrn:                           /* `call fnl_lrn,[d2,d3,a2,a3],20`: d0 id: its value now kept for position d3 (the
                                   * debug log: "drive / subject kept for the position left") */
 mov d0,d2
 call sget,[],4
 mov d0,a3
 asl 16,d0
 or 75,d0                         /* 'K' / 'k' */
 cmp 3265,d2
 beq 1f
 add 32,d0
1:
 call fnl_put,[d2,d3,a2],16
 mov a3,d1
 mov d2,d0
 call fnl_keep,[d2,d3,a2,a3],20
 ret [d2,d3,a2,a3],20

fnl_one:                           /* `call fnl_one,[d2,d3,a2,a3],20`: d0 id, d1 the kept value (0xff none): put back
                                   * when it differs from now and is selectable now -> d0 1: written but the camera
                                   * does not have it after (fl5: tried again), else 0 (uses d0, d1, a0, a1, MDR) */
 cmp 0xff,d1
 beq 9f
 mov d0,d2
 mov d1,a3
 call sget,[],4
 cmp a3,d0
 beq 9f
 call FNL_FAC,[],4                /* a0 = the facade */
 mov (a0),a1
 mov (40,a1),a1
 mov d2,d0
 mov a3,d1
 calls (a1)                       /* selectable? (sl_sel, then the camera's own) */
 mov 88,d1                        /* 'X' / 'Y' refused */
 cmp 0,d0
 beq 7f
 mov 1,d0
 movbu d0,(fnl_self)              /* our own write: not learned */
 mov d2,d0
 mov a3,d1
 mov (SEC_READY),d3               /* ar_setv is in section 7 */
 and 0x40,d3
 beq 6f
 call ar_setv,[d2,a2],20
6:
 clr d0
 movbu d0,(fnl_self)
 mov d2,d0                        /* fl5 (fl4's camera test: a put back at the first release never reached the camera,
                                   * yet was counted): read it back */
 call sget,[],4
 mov 84,d1                        /* 'T' / 'U' did not take */
 cmp a3,d0
 bne 7f
 mov (fnl_nk),d0
 inc d0
 mov d0,(fnl_nk)
 mov 65,d1                        /* 'A' put back */
7:
 cmp 1712,d2                      /* Subject Detection: the kind + 1 ('B' / 'S') */
 bne 8f
 inc d1
8:
 mov a3,d0
 asl 16,d0
 or d1,d0
 call fnl_put,[d2,d3,a2],16       /* keeps d1 */
 clr d0
 cmp 84,d1                        /* fl5: did not take -> 1 */
 beq 6f
 cmp 85,d1
 bne 9f
6:
 mov 1,d0
 ret [d2,d3,a2,a3],20
9:
 clr d0
 ret [d2,d3,a2,a3],20

fnl_keep:                          /* `call fnl_keep,[d2,d3,a2,a3],20`: d0 id (3265 / 1712), d1 value -> kept for
                                   * position d3 (0 / 1), the record written when it changed (uses d0, d1, a0, a1, MDR) */
 cmp 255,d1                       /* a value that does not fit a byte: not kept */
 bcc 9f
 mov fnl_rk,a0
 cmp 3265,d0
 beq 1f
 mov fnl_rk + 2,a0
1:
 mov d3,d0
 and 1,d0
 add d0,a0
 movbu (a0),d0
 cmp d1,d0
 beq 9f
 movbu d1,(a0)
 call fnl_wr,[d2,d3,a2,a3],20
9:
 ret [d2,d3,a2,a3],20

fnl_sx:                            /* jmp from sx_set's start, in its frame (68; d0 id, d1 value, a0, a1 kept): 3265 /
                                   * 1712 -> fnl_set, MDR back from (68,sp); then back (.ext12 is full) */
 cmp 3265,d0
 beq 1f
 cmp 1712,d0
 bne 2f
1:
 call fnl_set,[d2,d3,a2,a3],36    /* keeps d0, d1, a0, a1 */
 mov (68,sp),d2                   /* MDR = the setter's return address again (the call changed it) */
 mov d2,mdr
2:
 jmp fnl_sxb

fnl_set:                           /* `call fnl_set,[d2,d3,a2,a3],36` from sx_set: d0 3265 / 1712, d1 the value (keeps d0,
                                   * d1, a0, a1; MDR changed). (4) d0, (8) d1, (12) a0, (16) a1 */
 mov d0,(4,sp)
 mov d1,(8,sp)
 mov a0,(12,sp)
 mov a1,(16,sp)
 mov 83,d2                        /* the note: 'D' / 'S' set; the last seen (fl1) */
 cmp 3265,d0
 bne 1f
 mov 68,d2
 mov d1,(fnl_ld)
 bra 4f
1:
 mov d1,(fnl_ls)
4:
 mov d1,d0
 asl 16,d0
 or d2,d0
 call fnl_put,[d2,d3,a2],16
 movbu (fnl_self),d0              /* our own put back */
 cmp 0,d0
 bne 9f
 mov 1,d2                         /* bit: 1 Drive, 2 Subject Detection */
 mov (4,sp),d0
 cmp 3265,d0
 beq 2f
 mov 2,d2
2:
 mov d2,d1                        /* fl5: a set not ours ends the wait for that setting (d1 back from (8,sp) below) */
 not d1
 movbu (fnl_pb),d0
 and d1,d0
 movbu d0,(fnl_pb)
 movbu (fnl_live),d0              /* fl3: only noted; a change made before the first release is kept as it is */
 cmp 0,d0
 bne 9f
 movbu (fnl_pre),d0
 or d2,d0
 movbu d0,(fnl_pre)
9:
 mov (4,sp),d0
 mov (8,sp),d1
 mov (12,sp),a0
 mov (16,sp),a1
 ret [d2,d3,a2,a3],36

fnl_cm:                            /* `call fnl_cm,[d2,d3,a2,a3],24` from lg_pr in cm_hp's place (.ext13 is full) */
 call cm_hp,[d2,d3,a2,a3],24
 call fnl_hp,[d2,d3,a2,a3],20
 ret [d2,d3,a2,a3],24

fnl_hp:                            /* `call fnl_hp,[d2,d3,a2,a3],20` from lg_pr (every shutter event, HLS_EVENT task):
                                   * the first release goes live; a record write held back is tried again */
 movbu (fnl_live),d0
 cmp 0,d0
 beq 1f
 call fnl_ms,[d2,d3,a2,a3],20     /* fl6: a lever move the hook did not see */
 call fnl_rt,[d2,d3,a2,a3],20     /* fl5: a put back that did not take, again */
 movbu (fnl_pend),d0
 cmp 0,d0
 beq 9f
 call fnl_wrr,[d2,d3,a2,a3],20
 bra 9f
1:
 movbu (lg_rel),d0                /* at a release only (never while the button is held: Pro Capture) */
 cmp 0,d0
 beq 9f
 clr d0                           /* fl7: the first release, when the end of start-up (fnl_el) did not go live */
 call fnl_go,[d2,d3,a2,a3],20
9:
 ret [d2,d3,a2,a3],20

fnl_el:                            /* `call fnl_el,[d2,d3,a2,a3],20` from gx_map (the GUI task) at each GUI state change
                                   * (fl7, owner 2026-12-05: "switch without the halfpress when the camera
                                   * comes on"). The camera's first one is the end of its start-up, where the films
                                   * (el_go) already go back, camera-tested (the crop did too, cr_el, until crop
                                   * built-in 1): the lever's position gets its Drive / Subject Detection there too.
                                   * As el_go: not before all
                                   * ten sections are in (SECBITS 0x3ff), photo modes only (cr_pho; settings written
                                   * while video starts freeze it, #53); else a later state change or the first release */
 mov (SECBITS),d0
 and 0x3ff,d0
 cmp 0x3ff,d0
 bne 9f
 movbu (UI_PSW),d0                /* the photo / movie / S&Q switch on photo too (om-emu: at a video start-up the mode */
 cmp 2,d0                         /* code still read photo at the GUI's first state change) */
 bne 9f
 call cr_pho,[],0
 cmp 0,d0
 beq 9f
 movbu (fnl_live),d0              /* live: a lever move the hook missed (fnl_mv); else go live (fnl_go) */
 cmp 0,d0
 beq 2f
 mov 1,d0
 call fnl_mv,[d2,d3,a2,a3],20
 bra 9f
2:
 mov 1,d0
 call fnl_go,[d2,d3,a2,a3],20
9:
 ret [d2,d3,a2,a3],20

fnl_go:                            /* `call fnl_go,[d2,d3,a2,a3],20`: d0 where (0 the first release, 1 the end of start-up):
                                   * go live once (claimed under LOCK: the GUI and HLS_EVENT tasks could meet) and, if
                                   * the lever moved (or was flipped) before, the position's values back */
 mov d0,d2
 mov (SEC_READY),d0
 and 0x40,d0
 bne 1f                           /* section 7 not in yet: the next state change or release */
 ret [d2,d3,a2,a3],20
1:
 clr d0
 call LOCK,[d2],8
 mov d0,d3
 movbu (fnl_live),d0
 mov d0,a3
 mov 1,d0
 movbu d0,(fnl_live)
 mov d3,d0
 call UNLOCK,[d2],8
 mov a3,d0
 cmp 0,d0
 beq 1f
 ret [d2,d3,a2,a3],20             /* the other task went live first */
1:
 mov d2,d0                        /* 'L' live, its value: 0 at a release, 1 at the end of start-up */
 asl 16,d0
 or 76,d0
 call fnl_put,[d2,d3,a2],16
 call fnl_ok,[d2,d3,a2,a3],20
 cmp 0,d0
 beq 8f
 mov (SEC_READY),d0
 and 0x40,d0
 beq 8f
 call FNL_MOV,[],4
 cmp 1,d0
 beq 8f                           /* movie: stills settings left alone */
 call fnl_rd,[d2,d3,a2,a3],20
 mov (FL_POS),d3
 and 1,d3
 movbu (fnl_fb),d0                /* flipped before the first release */
 cmp 0,d0
 bne 2f
 movbu (fnl_rk + 4),d0          /* the lever moved while the camera was off */
 cmp d3,d0
 beq 8f                           /* not moved: nothing (the next flip keeps the values now for this position) */
2:
 movbu (fnl_pre),d0               /* Drive / Subject Detection set before this release: kept as set, this position */
 cmp 0,d0                         /* only becomes the one last seen */
 beq 3f
 movbu d3,(fnl_rk + 4)
 call fnl_wr,[d2,d3,a2,a3],20
 bra 8f
3:
 mov d3,d0
 call fnl_app,[d2,d3,a2,a3],20
 cmp 1,d2                         /* fl7: at start-up the camera may still write its own values after ours (crop83-2's
                                   * lesson): both settings wait, so the first release checks them again (fnl_rt) and
                                   * a flip before it keeps nothing over them; a set not ours ends the wait */
 bne 8f
 mov 3,d0
 movbu d0,(fnl_pb)
 clr d0
 movbu d0,(fnl_pt)
8:
 clr d0
 movbu d0,(fnl_pre)
 ret [d2,d3,a2,a3],20

fnl_ms:                            /* `call fnl_ms,[d2,d3,a2,a3],20` from fnl_hp once live (fl6, after fl5's camera test: the
                                   * lever moved while the camera was off reached the camera's store 0x62b7f7d4 by
                                   * another stock path, e.g. 0x6108c0e9 / 0x6108c125 / 0x6108c171 / 0x6108cd25, not
                                   * the hooked end of changeLeverSwitch): at a release, the lever not where the record
                                   * says is handled as a flip */
 movbu (lg_rel),d0                /* at a release only (never while the button is held: Pro Capture) */
 cmp 0,d0
 beq 9f
 clr d0
 call fnl_mv,[d2,d3,a2,a3],20
9:
 ret [d2,d3,a2,a3],20

fnl_mv:                            /* `call fnl_mv,[d2,d3,a2,a3],20`, d0 where: 0 a release (fnl_ms), 1 a GUI state change
                                   * once live (fnl_el, fl7: the camera's "off" that does not end the power-on, fl5's
                                   * camera log, so a switch-on with the lever moved is caught as the screen comes back) */
 mov d0,d2
 call fnl_ok,[d2,d3,a2,a3],20
 cmp 0,d0
 beq 8f
 mov (SEC_READY),d0
 and 0x40,d0
 beq 8f                           /* a short branch: the gate static:section-order reads */
 call FNL_MOV,[],4
 cmp 1,d0
 bne 1f
8:
 ret [d2,d3,a2,a3],20
1:
 call fnl_rd,[d2,d3,a2,a3],20
 mov d2,d0                        /* #144: a mode change or a Recall: that set, and its position's values back */
 call fnl_gc,[d2,d3,a2,a3],20
 mov (FL_POS),d3
 and 1,d3
 movbu (fnl_rk + 4),d0
 cmp d3,d0
 beq 8b
 call ds_lev,[],0                 /* Dial Swap: a lever move, even a missed one, ends a swap (dialswap.s) */
 mov (FL_FN),d0                   /* 'M' missed flip: the function, as a flip's note */
 asl 16,d0
 or 77,d0
 call fnl_put,[d2,d3,a2],16
 mov (fnl_nm),d0
 inc d0
 mov d0,(fnl_nm)
 mov d3,d0
 call fnl_app,[d2,d3,a2,a3],20
 cmp 1,d2                         /* from a GUI state change: both wait, the next release checks them again (as fnl_go) */
 bne 9f
 mov 3,d0
 movbu d0,(fnl_pb)
 clr d0
 movbu d0,(fnl_pt)
9:
 ret [d2,d3,a2,a3],20

fnl_rt:                            /* `call fnl_rt,[d2,d3,a2,a3],20` from fnl_hp once live (fl5): at a release, a put back
                                   * that did not take is tried again, at most 4 times (the setting stays waiting, so not
                                   * kept for this position, until the next flip or a set not ours) */
 movbu (fnl_pb),d0
 cmp 0,d0
 beq 8f
 movbu (lg_rel),d0                /* at a release only (never while the button is held: Pro Capture) */
 cmp 0,d0
 beq 8f
 movbu (fnl_pt),d0
 cmp 4,d0
 bcc 8f
 inc d0
 movbu d0,(fnl_pt)
 call fnl_ok,[d2,d3,a2,a3],20
 cmp 0,d0
 beq 8f
 mov (SEC_READY),d0
 and 0x40,d0
 beq 8f                           /* a short branch: the gate static:section-order reads */
 call FNL_MOV,[],4
 cmp 1,d0
 bne 1f
8:
 ret [d2,d3,a2,a3],20
1:
 call fnl_rd,[d2,d3,a2,a3],20
 mov (FL_POS),d3
 and 1,d3
 movbu (fnl_rk + 4),d0          /* the position they belong to (else the next flip handles it) */
 cmp d3,d0
 bne 9f
 movbu (fnl_pb),d0
 btst 1,d0
 beq 3f
 mov fnl_rk,a0
 add d3,a0
 movbu (a0),d1
 mov 3265,d0
 call fnl_one,[d2,d3,a2,a3],20
 cmp 0,d0
 bne 3f
 movbu (fnl_pb),d0
 and 0xfe,d0
 movbu d0,(fnl_pb)
3:
 movbu (fnl_pb),d0
 btst 2,d0
 beq 9f
 mov fnl_rk + 2,a0
 add d3,a0
 movbu (a0),d1
 mov 1712,d0
 call fnl_one,[d2,d3,a2,a3],20
 cmp 0,d0
 bne 9f
 movbu (fnl_pb),d0
 and 0xfd,d0
 movbu d0,(fnl_pb)
9:
 ret [d2,d3,a2,a3],20

fnl_rd:                            /* `call fnl_rd,[d2,d3,a2,a3],20`: the record from M into fnl_rec, once per power-on
                                   * (none or a bad one: all 0xff = nothing kept; a v1 record of v0.41: its one set
                                   * becomes every mode's, the custom modes' position last seen unknown, so nothing
                                   * changes at the update); then, while no mode is chosen yet, the mode now (cm_gnow)
                                   * and its set into fnl_rk. Reads only. */
 movbu (fnl_rok),d0
 cmp 0,d0
 bne 7f
 mov 1,d0
 movbu d0,(fnl_rok)
 mov -1,d0                        /* every set: nothing kept */
 mov fnl_rec + 12,a0
 mov 9,d1                         /* the sets: 36 B */
1:
 mov d0,(a0)
 add 4,a0
 add -1,d1
 bne 1b
 clr d0                           /* +48: reserved, 0 */
 mov d0,(fnl_rec + FNL_FL)
 mov FNL_C,a3
 mov (a3),d0
 cmp FNL_MAGIC,d0
 bne 7f
 movhu (6,a3),d2                  /* its length: 48 (v2) or 20 (v1) */
 movhu (4,a3),d0
 cmp FNL_VER,d0
 bne 2f
 cmp FNL_LEN,d2
 bne 7f
 bra 3f
2:
 cmp 1,d0
 bne 7f
 cmp FNL_LEN1,d2
 bne 7f
3:
 mov -1,d0
 mov a3,a0
 add 12,a0
 mov d2,d1
 add -12,d1
 call sd_crc,[d2,d3],12
 not d0
 mov (8,a3),d1
 cmp d1,d0
 bne 7f
 cmp FNL_LEN,d2
 bne 4f
 mov fnl_rec,a0
 mov a3,a1
 mov FNL_LEN,d1
 call ub_cpy,[],0
 bra 7f
4:
 clr d2                           /* v1: its +12..16 into each set; C1..C5's position last seen unknown */
5:
 mov d2,d0
 call fnl_sp,[],0
 mov a3,a1
 add 12,a1
 call fnl_c5,[],0
 cmp 5,d2
 beq 6f
 mov 0xff,d0
 movbu d0,(4,a0)
6:
 inc d2
 cmp 6,d2
 bcs 5b
7:
 movbu (fnl_grp),d0               /* #144: no mode chosen yet: the mode now */
 cmp 5,d0
 bls 9f
 call cm_gnow,[],0
 call fnl_lds,[d2,d3,a2,a3],20
9:
 ret [d2,d3,a2,a3],20

fnl_sp:                            /* `call fnl_sp,[],0`: d0 a set (0..4 C1..C5, 5 P / A / S / M / B) -> a0 = its 6 B
                                   * in fnl_rec (uses d1) */
 mov d0,d1
 add d1,d1
 add d0,d1
 add d1,d1
 mov fnl_rec + 12,a0
 add d1,a0
 ret [],0

fnl_c5:                            /* `call fnl_c5,[],0`: 5 B from a1 to a0 (a set: Drive 1 / 2, Subject Detection 1 / 2,
                                   * the position last seen; uses d0, d1) */
 clr d1
1:
 movbu (d1,a1),d0
 movbu d0,(d1,a0)
 inc d1
 cmp 5,d1
 bcs 1b
 ret [],0

fnl_lds:                           /* `call fnl_lds,[d2,d3,a2,a3],20`: d0 a set: it becomes the mode's (fnl_grp) and its
                                   * values the ones in use (fnl_rk); no put back waits any more */
 movbu d0,(fnl_grp)
 call fnl_sp,[],0
 mov a0,a1
 mov fnl_rk,a0
 call fnl_c5,[],0
 clr d0
 movbu d0,(fnl_pb)
 movbu d0,(fnl_pt)
 ret [d2,d3,a2,a3],20

fnl_wr:                            /* `call fnl_wr,[d2,d3,a2,a3],20`: the set in use (fnl_rk) kept as its mode's when that
                                   * mode keeps its changes (P / A / S / M / B always, a custom mode set to Save
                                   * Settings: Hold, cm_hold, as the films' record), and the record written; a custom
                                   * mode on Reset: nothing kept or written (its set comes back at its next entry and
                                   * power-on, as the camera's own settings do) */
 movbu (fnl_grp),d0
 cmp 5,d0
 bhi 9f
 call cm_hold,[d2,d3,a2,a3],20
 cmp 0,d0
 beq 9f
 movbu (fnl_grp),d0
 call fnl_sp,[],0
 mov fnl_rk,a1
 call fnl_c5,[],0
 call fnl_wrr,[d2,d3,a2,a3],20
9:
 ret [d2,d3,a2,a3],20

fnl_wrr:                           /* `call fnl_wrr,[d2,d3,a2,a3],20`: fnl_rec -> M (both aliases), as si_wr writes its
                                   * record; while the camera saves M: fnl_pend, tried again at the next shutter event */
 mov FNL_MAGIC,d0
 mov d0,(fnl_rec)
 mov FNL_VER,d0
 movhu d0,(fnl_rec + 4)
 mov FNL_LEN,d0
 movhu d0,(fnl_rec + 6)
 mov -1,d0
 mov fnl_rec + 12,a0
 mov FNL_LEN - 12,d1
 call sd_crc,[d2,d3],12
 not d0
 mov d0,(fnl_rec + 8)
 clr d0
 call LOCK,[d2],8
 mov d0,d3
 movbu (UB_BUSY),d0
 cmp 0,d0
 bne 8f
 mov FNL_C,a0
 mov fnl_rec,a1
 mov FNL_LEN,d1
 call ub_cpy,[],0
 mov FNL_U,a0
 mov fnl_rec,a1
 mov FNL_LEN,d1
 call ub_cpy,[],0
 mov 1,d0
 movbu d0,(UB_DIRTY)              /* M changed: the camera saves it at the next return to shooting or power-off */
 clr d0
 movbu d0,(fnl_pend)
 mov (fnl_nw),d0
 inc d0
 mov d0,(fnl_nw)
 bra 9f
8:
 mov 1,d0
 movbu d0,(fnl_pend)
9:
 mov d3,d0
 call UNLOCK,[d2],8
 ret [d2,d3,a2,a3],20

fnl_put:                           /* `call fnl_put,[d2,d3,a2],16`: d0 = kind | value << 16 -> the ring, with the position now
                                   * and the debug log's event number (keeps d1, a0, a1; uses d0) */
 mov (FL_POS),d2
 and 255,d2
 asl 8,d2
 or d2,d0
 mov (fnl_i),d2
 mov d2,d3
 inc d3
 mov d3,(fnl_i)
 and 31,d2
 asl 3,d2
 mov fnl_ring,a2
 add d2,a2
 mov d0,(a2)
 mov (lg_n),d2
 mov d2,(4,a2)
 ret [d2,d3,a2],16

fnl_now:                           /* `call fnl_now,[d2,d3,a2],16`: d2 = the id, d3 = &last seen, d1 = kind: a value that
                                   * changed without SetValue -> the ring (uses d0, d1, a0, a1, MDR) */
 mov d1,a2                        /* the kind (sget changes d1, keeps a2) */
 mov d2,d0
 call sget,[],4
 mov d3,a0
 mov (a0),d2
 cmp d2,d0
 beq 1f
 mov d0,(a0)
 asl 16,d0
 mov a2,d1
 or d1,d0
 call fnl_put,[d2,d3,a2],16
1:
 ret [d2,d3,a2],16

fnl_log:                           /* `call fnl_log,[d2,d3,a2,a3],24` from the debug log's summary (uses d0, d1, a0, a1, MDR) */
 mov 3265,d2
 mov fnl_ld,d3
 mov 100,d1
 call fnl_now,[d2,d3,a2],16
 mov 1712,d2
 mov fnl_ls,d3
 mov 115,d1
 call fnl_now,[d2,d3,a2],16
 LGS fnl_t1
 mov 534,d0
 call sget,[],4
 LGD
 LGS fnl_t2
 mov 1326,d0
 call sget,[],4
 LGD
 LGS fnl_t3
 mov (FL_POS),d0
 inc d0
 LGD
 LGS fnl_t4
 mov (fnl_ld),d0
 LGD
 LGS fnl_t5
 mov (fnl_ls),d0
 LGD
 LGS fnl_t6
 mov (fnl_nf),d0
 LGD
 LGS fnl_t16                       /* fl6: ", missed " */
 mov (fnl_nm),d0
 LGD
 LGS fnl_t8                        /* "\r\n#31 kept: drive " */
 movbu (fnl_rk),d0
 LGD
 LGS fnl_t9                        /* " / " */
 movbu (fnl_rk + 1),d0
 LGD
 LGS fnl_t10                       /* ", subject " */
 movbu (fnl_rk + 2),d0
 LGD
 LGS fnl_t9
 movbu (fnl_rk + 3),d0
 LGD
 LGS fnl_t11                       /* ", last pos " */
 movbu (fnl_rk + 4),d0
 cmp 255,d0
 beq 3f
 inc d0
3:
 LGD
 LGS fnl_t12                       /* ", live " */
 movbu (fnl_live),d0
 LGY
 LGS fnl_t13                       /* ", put back " */
 mov (fnl_nk),d0
 LGD
 LGS fnl_t14                       /* ", record writes " */
 mov (fnl_nw),d0
 LGD
 LGS fnl_t15                       /* fl5: ", waiting " 1 Drive, 2 Subject Detection, 3 both; tries */
 movbu (fnl_pb),d0
 LGD
 LGS fnl_t9
 movbu (fnl_pt),d0
 LGD
 LGS fnl_t17                       /* #144: "\r\n#31 modes: now " the mode in use, then each mode's set */
 movbu (fnl_grp),d0
 call fnl_gnm,[],0
 call lg_s,[],0
 clr d2
2:
 LGS fnl_e2                        /* " | " */
 mov d2,d0
 call fnl_gnm,[],0
 call lg_s,[],0
 LGS fnl_e3                        /* " drive " */
 mov d2,d0
 call fnl_sp,[],0
 mov a0,a2
 movbu (a2),d0
 LGD
 LGS fnl_t9
 movbu (1,a2),d0
 LGD
 LGS fnl_t10                       /* ", subject " */
 movbu (2,a2),d0
 LGD
 LGS fnl_t9
 movbu (3,a2),d0
 LGD
 LGS fnl_e4                        /* ", pos " */
 movbu (4,a2),d0
 cmp 255,d0
 beq 6f
 inc d0
6:
 LGD
 inc d2
 cmp 6,d2
 bcs 2b
 LGS fnl_t7
 mov (fnl_i),d3                    /* the events from max(0, fnl_i - FL_NE) to fnl_i - 1 */
 mov d3,d2
 add -FL_NE,d2
 cmp d2,d3
 bcc 1f                           /* fnl_i >= FL_NE: d2 = fnl_i - FL_NE (unsigned, no wrap) */
 clr d2
1:
 cmp d3,d2
 beq 9f
 mov d2,d0
 and 31,d0
 asl 3,d0
 mov fnl_ring,a2
 add d0,a2
 LGS fnl_e0                        /* " | ev" */
 mov (4,a2),d0
 LGD
 movbu (a2),d0
 mov fnl_kinds,a3                 /* {kind, string} pairs, 0 ends: the last string is the fallback */
4:
 mov (a3),d1
 cmp 0,d1
 beq 5f
 cmp d1,d0
 beq 5f
 add 8,a3
 bra 4b
5:
 mov (4,a3),a0
 call lg_s,[],0
 movhu (2,a2),d0
 LGD
 LGS fnl_e1                        /* " pos" */
 movbu (1,a2),d0
 inc d0
 LGD
 inc d2
 bra 1b
9:
 ret [d2,d3,a2,a3],24
 .balign 4
fnl_gnm:                           /* `call fnl_gnm,[],0`: d0 a set -> a0 its name (uses d1) */
 cmp 6,d0
 bcs 1f
 mov 6,d0
1:
 asl2 d0
 mov fnl_gn,a0
 add d0,a0
 mov (a0),a0
 ret [],0
 .balign 4
fnl_gn:
 .long fnl_g0, fnl_g1, fnl_g2, fnl_g3, fnl_g4, fnl_g5, fnl_g6
fnl_kinds:
 .long 70, fnl_kf, 68, fnl_kd, 83, fnl_ks, 100, fnl_kdn, 115, fnl_ksn, 65, fnl_ka, 66, fnl_kb, 88, fnl_kr, 89
 .long fnl_kt, 76, fnl_kl, 75, fnl_kk, 107, fnl_kks, 84, fnl_kn, 85, fnl_kns, 77, fnl_km, 71, fnl_kg, 80, fnl_kp
 .long 78, fnl_kas, 79, fnl_kar, 82, fnl_krc, 0, fnl_kq
fnl_t1:
 .asciz "\r\n#31 lever fn "
fnl_t2:
 .asciz ", movie fn "
fnl_t3:
 .asciz ", pos "
fnl_t4:
 .asciz ", drive "
fnl_t5:
 .asciz ", subject "
fnl_t6:
 .asciz ", flips "
fnl_t7:
 .asciz "\r\n#31 events:"
fnl_t8:
 .asciz "\r\n#31 kept: drive "
fnl_t9:
 .asciz " / "
fnl_t10:
 .asciz ", subject "
fnl_t11:
 .asciz ", last pos "
fnl_t12:
 .asciz ", live "
fnl_t13:
 .asciz ", put back "
fnl_t14:
 .asciz ", record writes "
fnl_t16:
 .asciz ", missed "
fnl_t15:
 .asciz ", waiting "
fnl_e0:
 .asciz " | ev"
fnl_e1:
 .asciz " pos"
fnl_kf:
 .asciz " flip fn "
fnl_kd:
 .asciz " drive set "
fnl_ks:
 .asciz " subject set "
fnl_kdn:
 .asciz " drive now "
fnl_ksn:
 .asciz " subject now "
fnl_ka:
 .asciz " drive put back "
fnl_kb:
 .asciz " subject put back "
fnl_kr:
 .asciz " drive refused "
fnl_kt:
 .asciz " subject refused "
fnl_kl:
 .asciz " live "
fnl_kk:
 .asciz " drive kept for the position left "
fnl_kks:
 .asciz " subject kept for the position left "
fnl_kn:
 .asciz " drive did not take "
fnl_kns:
 .asciz " subject did not take "
fnl_km:
 .asciz " missed flip fn "
fnl_kq:
 .asciz " ? "
fnl_kg:
 .asciz " to C"
fnl_kp:
 .asciz " to P/A/S/M/B "
fnl_kas:
 .asciz " assigned to C"
fnl_kar:
 .asciz " reset C"
fnl_krc:
 .asciz " recalled C"
fnl_t17:
 .asciz "\r\n#31 modes: now "
fnl_e2:
 .asciz " | "
fnl_e3:
 .asciz " drive "
fnl_e4:
 .asciz ", pos "
fnl_g0:
 .asciz "C1"
fnl_g1:
 .asciz "C2"
fnl_g2:
 .asciz "C3"
fnl_g3:
 .asciz "C4"
fnl_g4:
 .asciz "C5"
fnl_g5:
 .asciz "P"
fnl_g6:
 .asciz "-"
 .balign 4
fnl_ld:                            /* Drive as last seen (-1 not yet) */
 .long -1
fnl_ls:                            /* Subject Detection as last seen */
 .long -1
fnl_nf:                            /* flips noted this power-on */
 .long 0
fnl_nm:                            /* fl6: lever moves the hook missed, caught at a release */
 .long 0
fnl_i:                             /* events noted (the ring's next slot = fnl_i & 31) */
 .long 0
fnl_nk:                            /* values put back this power-on */
 .long 0
fnl_nw:                            /* record writes this power-on */
 .long 0
fnl_rec:                           /* the record (fnl_rd / fnl_wrr): every mode's set as kept */
 .space FNL_LEN
fnl_rk:                            /* the set in use, the mode's (fnl_grp): Drive pos 1 / 2, Subject Detection pos 1 / 2,
                                   * the position last seen (a name for the tests' pokes) */
 .space 8
fnl_tmp:                           /* #144: Assign's set being made */
 .space 8
fnl_grp:                           /* #144: the mode whose set is in use (0..4 C1..C5, 5 P / A / S / M / B; 0xff none yet) */
 .byte 0xff
fnl_rq:                            /* #144: a Recall to follow at the next look: the custom mode + 1 (0 none) */
 .byte 0
fnl_live:                          /* 1 from the first release of the shutter button on */
 .byte 0
fnl_fb:                            /* 1: the lever was flipped before it */
 .byte 0
fnl_pre:                           /* bit 0 / 1: Drive / Subject Detection set before it */
 .byte 0
fnl_self:                          /* 1 while our own put back is written */
 .byte 0
fnl_pend:                          /* 1: a record write held back by the camera's own save of M */
 .byte 0
fnl_rok:                           /* 1: fnl_rec read this power-on */
 .byte 0
fnl_pb:                            /* fl5: put backs waiting (bit 0 / 1: Drive / Subject Detection did not take) */
 .byte 0
fnl_pt:                            /* fl5: their tries again since the flip */
 .byte 0
 .balign 4
fnl_ring:                          /* 32 x {u8 kind, u8 position, u16 value, u32 the log's event number lg_n} */
 .space 256
