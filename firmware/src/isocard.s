/* Film ISO: a film sim can carry its own ISO. The flashed part (the card code is isoblock.s -> OM3MOD/CODE.BIN).
 *
 * A film sim (FILM 1-20) may have an ISO of its own, chosen in LookLab and saved to the card as OM3MOD/FILMISO.BIN
 * (format in isoblock.s; card/mkfilmiso.py makes the same bytes). While the active film has one, ISO stays at it in
 * the photo modes; a film without one, video / S&Q, or no file: ISO as before, and the ISO from before the hold comes
 * back. The code is on the card (OM3MOD/CODE.BIN, built from isoblock.s by firmware/build.py, tied to this exact
 * firmware build by its tag), loaded at the first shutter event with the films in (never at start-up), as Film Rolls'
 * FILMROLL.BIN was (frcard.s, removed 2026-12-21). Flashed here: the loader, four stubs (each "loaded? its code, else stock"), the filter
 * for the card file's own hook in the camera's Set(id, value), and the fallback that gives the earlier ISO back when
 * the card has no CODE.BIN. Without CODE.BIN and with no earlier ISO kept, nothing here changes a setting.
 *
 * Calls in editor.s: lg_pr -> pi_fchp (pk_hp, then pi_hp: every shutter event), rc_go -> pi_fix (a mode change
 * with the films in), gx_map -> pi_pm (a picture-mode change, once its screen closes), lg_now -> pi_txt (the debug
 * log). The card file adds one hook itself at load: the camera's Set(id, value) 0x603f1ea1 -> pi_cs. Research
 * notes: research/NOTES.md "Film ISO". */
 .set PB_HP, 8                     /* the block's entries (isoblock.s, 8 bytes apart) */
 .set PB_FIX, 16
 .set PB_PM, 24
 .set PB_TXT, 32
 .set PB_CS, 40
 .set PI_C, 0x6295d300             /* the earlier ISO, kept in M (image 0x62920700 + 0x3CC00, the unused tail; */
 .set PI_U, 0xa295d300             /* before 'OM3S' at + 0x3D000): +0 'OMPL', +4 u16 setting 6 + 1 (0 none), +6 u16 */
 .set PI_MAGIC, 0x4c504d4f         /* 1701, +8 the word at +4 ^ PI_X, +12 0 */
 .set PI_X, 0xa5a55a5a
 .set PITAG, 0x49000000            /* 'I' + 3 bytes of the image's SHA-256, written by build.py at pi_tagref */

 .macro PIJ name, off, reg         /* the block loaded: on to its entry \off, same frame; else on after the macro */
\name:
 mov (pi_tab),\reg
 cmp 0,\reg
 beq 8f
 add \off,\reg
 jmp (\reg)
8:
 .endm

 .section .ext11,"ax"
 .balign 4
pi_tab:                           /* the loaded block, 0: none */
 .long 0
pi_nfb:                           /* the earlier ISO given back by pi_rst (no card file) this power-on */
 .long 0
pi_did:                           /* 1 once the card was looked at this power-on */
 .byte 0
pi_st:                            /* 0 not looked, 1 loaded, 2 no file, 3 bad size, 4 no memory, 5 short read, 6 another
                                   * firmware's */
 .byte 0
pi_path:
 .asciz "C:\\OM3MOD\\CODE.BIN"
pi_l1:
 .asciz "\r\nFilm ISO: code file "
pi_l2:
 .asciz ", earlier ISO back without it "
 .balign 4

/* pi_cs <- the card file's hook at 0x603f1ea1, the camera's Set(d0 id, d1 value) (all of the panel's and the ISO
 * screen's ISO steps reach it as 1701, om-emu 2026-12-01), before its first 5 bytes (`mov d1,a2; mov d0,d3; exthu d3;
 * mov d3,d0`). 1701: the block's pb_cs (may change d1). Anything else at once back. Free here: a0, a1, a2, d2, d3. */
pi_cs:
 cmp 1701,d0                      /* only the ISO as picked: the camera makes 6 from it */
 bne pi_csr
 PIJ pi_cs1, PB_CS, a2
pi_csr:                           /* the 5 bytes the hook replaced, then on in the camera's function */
 mov d1,a2
 mov d0,d3
 exthu d3
 mov d3,d0
 mov 0x603f1ea6,a0
 jmp (a0)

/* pi_fchp: `call pi_fchp,[d2,d3,a2,a3],24` from lg_pr (no room in .ext13 for a call more; the name is from when Film
 * Rolls' fc_hp came first): peaking from the menu's pk_hp (peakmenu.s), then pi_hp in this frame */
pi_fchp:
 call pk_hp,[d2,d3,a2,a3],24      /* peaking from the menu: its rows, its hooks (peakmenu.s) */
 jmp pi_hp

/* pi_fix: `call pi_fix,[d2,d3,a2,a3],24` from rc_go after cm_go (a2 = P) */
 PIJ pi_fix, PB_FIX, a3
 ret [d2,d3,a2,a3],24
/* pi_pm: `call pi_pm,[d2,d3,a2,a3],24` from gx_map after cm_hp (GUI task) */
 PIJ pi_pm, PB_PM, a3
 ret [d2,d3,a2,a3],24
/* pi_txt: `call pi_txt,[d2,d3,a2,a3],24` from lg_now: the load, then the block's lines (or the fallback's count) */
pi_txt:
 call pk_txt,[d2,d3,a2,a3],24     /* peaking from the menu: its line (peakhooks.s) */
 LGS pi_l1
 movbu (pi_st),d0
 LGD
 PIJ pi_txt1, PB_TXT, a3
 LGS pi_l2                        /* no block: the fallback's count */
 mov (pi_nfb),d0
 LGD
 ret [d2,d3,a2,a3],24

/* pi_hp: `call pi_hp,[d2,d3,a2,a3],24` from lg_pr (every shutter event, HLS_EVENT task). The block's pb_hp, or the
 * loader (once a power-on, with the films in and the card readable), or without a block the fallback. */
 PIJ pi_hp, PB_HP, a3
 call dm_ok,[],0                  /* nothing before the films are in (the first look) */
 cmp 0,d1
 beq 9f
 movbu (pi_did),d0
 cmp 0,d0
 bne 6f
 call hl_ok,[a2],16               /* every section in, this task may read the card, a medium is there */
 cmp HL_NOMED,d0
 beq 6f                           /* no card: no code, so the fallback (the earlier ISO back); load when one is in */
 cmp 0,d0
 bne 9f
 mov 1,d0
 movbu d0,(pi_did)
pi_open:                          /* past the gates: the card is looked at now (tools/test watches it) */
 mov 2,d0
 movbu d0,(pi_st)
 mov pi_path,a0
 mov gd_mode,a1
 call fopen,[],4
 cmp 0,a0
 beq 6f
 mov a0,a3
 mov 3,d0
 movbu d0,(pi_st)
 clr d0
 mov 1,d1                         /* END */
 call fseek,[d2,d3,a2,a3],20
 cmp 0,d0
 bne 8f
 mov a3,a0
 call ftell,[d2,a2,a3],16
 mov d0,d2
 cmp 64,d2
 bcs 8f
 cmp 8193,d2
 bcc 8f
 mov a3,a0
 clr d0
 mov 2,d1                         /* SET */
 call fseek,[d2,d3,a2,a3],20
 cmp 0,d0
 bne 8f
 mov 4,d0
 movbu d0,(pi_st)
 mov d2,d0
 call malloc,[],4
 cmp 0,a0
 beq 8f
 mov a0,d3
 mov 5,d0
 movbu d0,(pi_st)
 mov 1,d0
 mov d2,d1
 mov a3,a1
 call fread,[d2,d3,a2,a3],24
 mov d0,(4,sp)
 mov a3,a0
 call fclose,[d2,a2,a3],16
 mov (4,sp),d0
 cmp d2,d0
 bne 7f
 mov 6,d0
 movbu d0,(pi_st)
 mov d3,a0
 add d2,a0                        /* the end */
 mov (-16,a0),d0
pi_tagref:
 cmp PITAG,d0                     /* the build writes this firmware's tag here (build.py) */
 bne 7f
 mov (-12,a0),d0
 sub d0,a0                        /* the code */
 cmp d3,a0
 bne 7f
 calls (a0)                       /* entry 0: relocate in place and start -> d0 = the block */
 mov 1,d1
 movbu d1,(pi_st)
 mov d0,(pi_tab)                  /* published last */
 mov d0,a3
 add PB_HP,a3
 jmp (a3)                         /* and this event's pb_hp, in this frame */
7:
 mov d3,a0
 call free,[],4
 bra 6f
8:
 mov a3,a0
 call fclose,[d2,a2,a3],16
6:
 jmp pi_rst
9:
 ret [d2,d3,a2,a3],24

 .section .ext12,"ax"             /* (.ext11 is full: section 6 too, called only from pi_hp) */
/* pi_rst: no block this power-on (no CODE.BIN, or refused): an earlier ISO kept in M comes back (settings 6 and
 * 1701 through the manager, each when it differs), in a photo mode, and M forgets it. Same frame as pi_hp. */
pi_rst:
 mov (PI_C),d0
 cmp PI_MAGIC,d0
 bne 9f
 mov (PI_C + 4),d0
 mov d0,d2
 mov PI_X,d1
 xor d1,d2
 mov (PI_C + 8),d1
 cmp d1,d2
 bne 9f
 exthu d0
 cmp 0,d0
 beq 9f
 mov (rc_in),a0
 cmp 0,a0
 beq 9f
 call ss_photo,[],0
 cmp 0,d0
 beq 9f
 movhu (PI_C + 4),d1
 add -1,d1
 mov 6,d0
 call pi_put,[d2,d3,a2,a3],24
 movhu (PI_C + 6),d1
 mov 1701,d0
 call pi_put,[d2,d3,a2,a3],24
 clr d0
 call LOCK,[d2],8
 mov d0,d2
 movbu (UB_BUSY),d0
 cmp 0,d0
 bne 1f                           /* the camera is saving M: again at the next shutter event */
 clr d0
 mov d0,(PI_C)
 mov d0,(PI_U)
 mov 1,d0
 movbu d0,(UB_DIRTY)
 mov (pi_nfb),d0
 inc d0
 mov d0,(pi_nfb)
1:
 mov d2,d0
 call UNLOCK,[d2],8
9:
 ret [d2,d3,a2,a3],24

 .section .ext11,"ax"             /* (.ext12 is full too) */
/* pi_put: `call pi_put,[d2,d3,a2,a3],24`, d0 a setting, d1 a value: through the manager when it differs. Local (4). */
pi_put:
 mov d0,d2
 mov d1,(4,sp)
 call sget,[],4
 mov (4,sp),d1
 cmp d1,d0
 beq 9f
 mov d2,d0
 mov (rc_in),a0
 mov 0,a1
 call manager,[d2,d3,a2,a3],68
9:
 ret [d2,d3,a2,a3],24
