/* Film ISO: the card file OM3MOD/CODE.BIN, our own code, built by firmware/build.py as Film Rolls' FILMROLL.BIN
 * is (linked at two bases, every moving 32-bit field listed, the firmware's symbols from its own link). The flashed
 * part (isocard.s) loads it at the first shutter event with the films in, checks its tag, calls entry 0 (relocate in
 * place, start), then sends its stubs here. Entries are 8 bytes apart; each keeps the frame its stub documents.
 *
 * What it does: a film sim (FILM 1-20, never COLOR 1-4) may have an ISO of its own, chosen in LookLab and saved to
 * OM3MOD/FILMISO.BIN (below), each tied to its film by the CRC-32 of the film's LOOKS.BIN record (as CURVES.BIN), so
 * it never attaches to another film. While the active film has one, in a photo mode (P / A / S / M, B, the custom
 * modes): ISO is that value, whatever the dial, ISO button, menu or panel ask (the camera's Set(id, value) at
 * 0x603f1ea1 gets this file's hook: its setting 1701, the ISO as picked, is given the film's; the camera makes setting
 * 6 from it), Auto included; no message, no mark. Video / S&Q: free. A film without one, no FILMISO.BIN, or no card:
 * ISO as before, and the ISO from before the hold (Auto or a number, kept in M over power-offs) comes back. A value
 * the camera refuses (its own limits: Bulb, High Res, Live ND, HDR ...) is not written again until the film or the
 * mode changes; a burst of the camera's own re-writes stops the hold the same way.
 *
 * FILMISO.BIN (176 B): +0 'OMPI', +4 u16 version 1, +6 u16 length 176, +8 CRC-32 of 12..175, +12 u16 count 20, +14 u16
 * 0, +16 20 entries of 8 B (film j = COLOR k look v at 5k + v - 1, as LOOKS.BIN): u32 the CRC-32 of LOOKS.BIN record j
 * it was made for, u16 the ISO (setting 6 / 1701's value, Sv x 256; 0 = not set), u16 0. Only the camera's own
 * stills values (pb_isos) are taken: a file with any other value is refused whole. Read at the first shutter event
 * and again when a card comes back after none. card/mkfilmiso.py makes the same bytes. */
 .am33_2
 .include "frsyms.inc"            /* the build's: FV0, NF (from the firmware; the name is from Film Rolls' frblock.s) */
 .set PF_MAGIC, 0x49504d4f        /* "OMPI" */
 .set PF_LEN, 176
 .set PI_C, 0x6295d300            /* the earlier ISO in M (isocard.s) */
 .set PI_U, 0xa295d300
 .set PI_MAGIC, 0x4c504d4f        /* "OMPL" */
 .set PI_X, 0xa5a55a5a
 .set CS_SITE, 0x603f1ea1         /* the camera's Set(d0 id, d1 value) */
 .set HL_NOMED, 2
 .set GUARD_US, 20000             /* the camera's own re-writes: 4 inside 20 ms stop the hold */
 .set USCLK, 0x98900284

 .text
 .global _start
 .macro LGS s
 mov \s,a0
 call lg_s,[],0
 .endm
 .macro LGD
 call lg_d,[d2,d3],12
 .endm
 .macro PVAL miss
 movhu (STATE),d3
 add -1,d3
 cmp HMAX,d3
 bcc \miss
 btst 3,d3
 bne \miss
 mov d3,a2
 add POOL,a2
 mov (a2),d3
 cmp MAGIC,d3
 bne \miss
 .endm
_start:
pb_base:
 jmp pb_reloc                     /* +0  relocate in place and start (`calls` from pi_hp) -> d0 = the block */
 .balign 8
 jmp pb_hp                        /* +8  pi_hp: every shutter event, [d2,d3,a2,a3],24 */
 .balign 8
 jmp pb_fix                       /* +16 pi_fix: rc_go, [d2,d3,a2,a3],24 */
 .balign 8
 jmp pb_pm                        /* +24 pi_pm: gx_map's picture-mode change, [d2,d3,a2,a3],24 */
 .balign 8
 jmp pb_txt                       /* +32 pi_txt: lg_now, [d2,d3,a2,a3],24 */
 .balign 8
 jmp pb_cs                        /* +40 pi_cs: the camera's Set(1701, value), the hook's frame */
 .balign 8
pb_nrel:
 .long 0                          /* +48 relocation count (written by the build) */

 .balign 4
pb_wnt:                           /* the active film's set ISO now, 0 none (pb_apply; pb_cs reads it) */
 .long 0
pb_t0:                            /* pb_cs's guard: when its burst started (us), how many in it */
 .long 0
pb_nq:
 .long 0
pb_rfw:                           /* the refused value and the mode code then */
 .long 0
pb_rfm:
 .long 0
pb_h6:                            /* the earlier ISO (setting 6 + 1, 0 none) and 1701, as M keeps them */
 .long 0
pb_h17:
 .long 0
pb_nput:                          /* counts this power-on, for the debug log */
 .long 0
pb_nhold:
 .long 0
pb_nref:
 .long 0
pb_nback:
 .long 0
pb_nrd:
 .long 0
pb_fok:                           /* FILMISO.BIN: 0 none, 1 valid, 2 bad */
 .byte 0
pb_rd:                            /* 1: read it at the next shutter event with a card */
 .byte 1
pb_ref:                           /* 1: the camera refused the value (or re-wrote it in a burst): no hold */
 .byte 0
pb_mp:                            /* 1: the M record waits (the camera was saving M) */
 .byte 0
pb_hk:                            /* the hook's result: 1 in, 2 stock bytes differ, 3 crosses a cache line */
 .byte 0
 .balign 4
pb_path:
 .asciz "C:\\OM3MOD\\FILMISO.BIN"
 .balign 4
pb_file:
 .space PF_LEN + 4
pb_rec:                           /* the M record being written */
 .space 16
pb_isos:                          /* the values a file may hold: the camera's stills list, L80, L100, ISO 200 .. 102400 */
 .short 1194, 1280, 1536, 1621, 1706, 1792, 1877, 1962, 2048, 2133, 2218, 2304, 2389, 2474, 2560, 2645
 .short 2730, 2816, 2901, 2986, 3072, 3157, 3242, 3328, 3413, 3498, 3584, 3669, 3754, 3840
 .set PB_NISO, 30
 .balign 4

/* pb_hp: `call pb_hp,[d2,d3,a2,a3],24` from pi_hp (every shutter event, HLS_EVENT task) */
pb_hp:
 call dm_ok,[],0
 cmp 0,d1
 beq 9f
 call hl_ok,[a2],16
 cmp HL_NOMED,d0
 bne 1f
 clr d0                           /* no card: no file (the earlier ISO comes back), read it again when one is in */
 movbu d0,(pb_fok)
 mov 1,d0
 movbu d0,(pb_rd)
 bra 3f
1:
 cmp 0,d0
 bne 3f
 movbu (pb_rd),d0
 cmp 0,d0
 beq 3f
 clr d0
 movbu d0,(pb_rd)
 /* (other card features in this block read their own card files here, once, with a card) */
 call pb_read,[d2,d3,a2,a3],24
3:
 call pb_apply,[d2,d3,a2,a3],24
 /* (other card features in this block: their work at each shutter event goes here) */
9:
 ret [d2,d3,a2,a3],24

/* pb_fix / pb_pm: `call ..,[d2,d3,a2,a3],24` from rc_go (a mode change) / gx_map (a picture-mode change closed) */
pb_fix:
pb_pm:
 call dm_ok,[],0
 cmp 0,d1
 beq 9f
 call pb_apply,[d2,d3,a2,a3],24
9:
 ret [d2,d3,a2,a3],24

/* pb_apply: `call pb_apply,[d2,d3,a2,a3],24`: the active film's set ISO (pb_wnt), then, in a photo mode: a held ISO
 * (none set now) back, or the earlier ISO kept and the film's put in (settings 6, then 1701, through the manager, each
 * when it differs). Local (4) the value. */
pb_apply:
 mov (rc_in),a0
 cmp 0,a0
 beq 9f
 call ss_photo,[],0
 cmp 0,d0
 beq 9f                           /* video / S&Q: free, nothing written */
 movbu (pb_mp),d0
 cmp 0,d0
 beq 1f
 call pb_mw,[d2,d3,a2,a3],20      /* a record write the camera's save held back */
1:
 call pb_want,[d2,d3,a2,a3],24
 mov d0,(pb_wnt)
 mov d0,(4,sp)
 movbu (pb_ref),d1                /* a refusal lasts until the value or the mode changes */
 cmp 0,d1
 beq 2f
 mov (pb_rfw),d1
 cmp d1,d0
 bne 11f
 mov (rc_in),a0
 movbu (24,a0),d1
 mov (pb_rfm),d2
 cmp d2,d1
 beq 2f
11:
 clr d1
 movbu d1,(pb_ref)
 mov d1,(pb_nq)
2:
 mov (4,sp),d0
 cmp 0,d0
 bne 5f
 mov (pb_h6),d1                   /* nothing set: the earlier ISO back, if one is kept */
 cmp 0,d1
 beq 9f
 mov (pb_h6),d1                   /* 6, then 1701, as Film Rolls' rl_ibk (camera-tested) */
 add -1,d1
 mov 6,d0
 call pb_put,[d2,d3,a2,a3],24
 mov (pb_h17),d1
 mov 1701,d0
 call pb_put,[d2,d3,a2,a3],24
 clr d0
 mov d0,(pb_h6)
 mov d0,(pb_h17)
 call pb_mw,[d2,d3,a2,a3],20
 mov (pb_nback),d0
 inc d0
 mov d0,(pb_nback)
 bra 9f
5:
 mov (pb_h6),d1                   /* a film's ISO: the one before it kept first (once, until it comes back) */
 cmp 0,d1
 bne 6f
 mov 6,d0
 call sget,[],4
 inc d0
 mov d0,(pb_h6)
 mov 1701,d0
 call sget,[],4
 mov d0,(pb_h17)
 call pb_mw,[d2,d3,a2,a3],20
6:
 movbu (pb_ref),d0
 cmp 0,d0
 bne 9f
 mov 6,d0                         /* 6, then 1701 (the panel's), as Film Rolls' rl_iset (camera-tested) */
 mov (4,sp),d1
 call pb_put,[d2,d3,a2,a3],24
 mov 1701,d0
 mov (4,sp),d1
 call pb_put,[d2,d3,a2,a3],24
 mov 1701,d0                      /* did the camera take it? */
 call sget,[],4
 mov (4,sp),d1
 cmp d1,d0
 beq 9f
 mov 1,d0                         /* no: its own limit. Not again until the value or the mode changes */
 movbu d0,(pb_ref)
 mov d1,(pb_rfw)
 mov (rc_in),a0
 movbu (24,a0),d0
 mov d0,(pb_rfm)
 mov (pb_nref),d0
 inc d0
 mov d0,(pb_nref)
9:
 ret [d2,d3,a2,a3],24

/* pb_put: `call pb_put,[d2,d3,a2,a3],24`, d0 a setting, d1 a value: through the manager when it differs (counted). */
pb_put:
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
 mov (pb_nput),d0
 inc d0
 mov d0,(pb_nput)
9:
 ret [d2,d3,a2,a3],24

/* pb_want: `call pb_want,[d2,d3,a2,a3],24` -> d0 the active film's set ISO: FILM j picked (cm_val), the file valid and
 * its entry j made for film j's LOOKS record now (CRC-32), else 0 */
pb_want:
 movbu (pb_fok),d0
 cmp 1,d0
 bne 8f
 PVAL 8f
 mov (LPTR,a2),d0
 cmp 0,d0
 beq 8f
 call cm_val,[d2,d3,a2,a3],20
 add -FV0,d0
 cmp NF,d0
 bcc 8f                           /* COLOR 1-4 (or no film): never a set ISO */
 mov d0,d2
 mov (LPTR,a2),a0
 mov d2,d0
 asl 6,d0
 add 32,d0
 add d0,a0
 mov -1,d0
 mov 64,d1
 call sd_crc,[d2,d3],12
 not d0
 mov d2,d1
 asl 3,d1
 mov pb_file + 16,a0
 add d1,a0
 mov (a0),d1
 cmp d1,d0
 bne 8f
 movhu (4,a0),d0
 ret [d2,d3,a2,a3],24
8:
 clr d0
 ret [d2,d3,a2,a3],24

/* pb_read: `call pb_read,[d2,d3,a2,a3],24`: FILMISO.BIN into pb_file -> pb_fok 1 valid, 2 there but not valid, 0 none.
 * Local (4) the count read. */
pb_read:
 mov (pb_nrd),d0
 inc d0
 mov d0,(pb_nrd)
 clr d0
 movbu d0,(pb_fok)
 mov pb_path,a0
 mov gd_mode,a1
 call fopen,[],4
 cmp 0,a0
 beq 9f
 mov a0,a3
 mov 2,d0
 movbu d0,(pb_fok)
 mov 1,d0
 mov PF_LEN + 4,d1                /* one more than the size: a longer file is not one */
 mov a3,a1
 mov pb_file,a0
 call fread,[d2,d3,a2,a3],24
 mov d0,(4,sp)
 mov a3,a0
 call fclose,[d2,a2,a3],16
 mov (4,sp),d0
 cmp PF_LEN,d0
 bne 9f
 mov pb_file,a2
 mov (a2),d0
 cmp PF_MAGIC,d0
 bne 9f
 mov (4,a2),d0                    /* u16 1 | u16 176 */
 cmp 0x00b00001,d0
 bne 9f
 mov (12,a2),d0                   /* u16 20 | u16 0 */
 cmp 20,d0
 bne 9f
 mov -1,d0
 mov a2,a0
 add 12,a0
 mov PF_LEN - 12,d1
 call sd_crc,[d2,d3],12
 not d0
 mov (8,a2),d1
 cmp d1,d0
 bne 9f
 mov a2,a3
 add 16,a3
 mov 20,d2
1:
 movhu (6,a3),d0                  /* the pad: 0 */
 cmp 0,d0
 bne 9f
 movhu (4,a3),d0                  /* the ISO: 0, or one of the camera's stills values */
 cmp 0,d0
 beq 3f
 mov pb_isos,a0
 mov PB_NISO,d3
2:
 movhu (a0),d1
 cmp d1,d0
 beq 3f
 add 2,a0
 add -1,d3
 bne 2b
 bra 9f
3:
 add 8,a3
 add -1,d2
 bne 1b
 mov 1,d0
 movbu d0,(pb_fok)
9:
 ret [d2,d3,a2,a3],24

/* pb_mw: `call pb_mw,[d2,d3,a2,a3],20`: pb_h6 / pb_h17 -> the M record (both aliases), as cm_wr writes (only while the
 * camera is not saving M; else pb_mp, again at the next look). Nothing kept: the record cleared. */
pb_mw:
 mov (pb_h6),d0
 cmp 0,d0
 beq 1f
 mov PI_MAGIC,d0
1:
 mov d0,(pb_rec)
 mov (pb_h17),d0
 asl 16,d0
 mov (pb_h6),d1
 exthu d1
 or d1,d0
 mov d0,(pb_rec + 4)
 mov PI_X,d1
 xor d1,d0
 mov d0,(pb_rec + 8)
 clr d0
 mov d0,(pb_rec + 12)
 clr d0
 call LOCK,[d2],8
 mov d0,d3
 movbu (UB_BUSY),d0
 cmp 0,d0
 bne 8f
 mov PI_C,a0
 mov pb_rec,a1
 mov 16,d1
 call ub_cpy,[],0
 mov PI_U,a0
 mov pb_rec,a1
 mov 16,d1
 call ub_cpy,[],0
 mov 1,d0
 movbu d0,(UB_DIRTY)              /* the camera saves M at the next return to shooting or power-off */
 clr d0
 movbu d0,(pb_mp)
 bra 9f
8:
 mov 1,d0
 movbu d0,(pb_mp)
9:
 mov d3,d0
 call UNLOCK,[d2],8
 ret [d2,d3,a2,a3],20

/* pb_ld: the M record -> pb_h6 / pb_h17 (at the start: kept over a power-off) */
pb_ld:
 clr d0
 mov d0,(pb_h6)
 mov d0,(pb_h17)
 mov (PI_C),d0
 cmp PI_MAGIC,d0
 bne 9f
 mov (PI_C + 4),d0
 mov d0,d1
 mov PI_X,a0
 mov a0,d2
 xor d2,d1
 mov (PI_C + 8),d2
 cmp d2,d1
 bne 9f
 mov d0,d1
 exthu d1
 mov d1,(pb_h6)
 lsr 16,d0
 mov d0,(pb_h17)
9:
 ret [d2],8

/* pb_cs <- pi_cs (the camera's Set(1701, d1), the hook's frame; free a0, a1, a2, d2, d3; keep d0): a film's ISO held
 * -> d1 = it, in a photo mode, unless the camera refused it. Four of these inside 20 ms (no hand turns that fast: the
 * camera itself re-writing) stop the hold until the value or the mode changes. Then pi_csr. */
pb_cs:
 mov (pb_wnt),d2
 cmp 0,d2
 beq 9f
 movbu (pb_ref),d3
 cmp 0,d3
 bne 9f
 cmp d2,d1
 beq 9f
 add -12,sp                       /* (0) call slot, (4) d0, (8) d1 */
 mov d0,(4,sp)
 mov d1,(8,sp)
 mov (rc_in),a0
 clr d2
 cmp 0,a0
 beq 1f
 call ss_photo,[],0
 mov d0,d2
1:
 mov (4,sp),d0
 mov (8,sp),d1
 add 12,sp
 cmp 0,d2
 beq 9f                           /* video / S&Q: free */
 mov (USCLK),d3
 mov (pb_t0),d2
 sub d2,d3                        /* now - the burst's start */
 cmp GUARD_US,d3
 bcc 3f
 mov (pb_nq),d2
 inc d2
 mov d2,(pb_nq)
 cmp 4,d2
 bcs 4f
 mov 1,d2                         /* the camera's own burst: stand aside */
 movbu d2,(pb_ref)
 mov (pb_wnt),d2
 mov d2,(pb_rfw)
 mov (rc_in),a0
 movbu (24,a0),d2
 mov d2,(pb_rfm)
 mov (pb_nref),d2
 inc d2
 mov d2,(pb_nref)
 bra 9f
3:
 mov (USCLK),d3
 mov d3,(pb_t0)
 mov 1,d2
 mov d2,(pb_nq)
4:
 mov (pb_wnt),d1
 mov (pb_nhold),d2
 inc d2
 mov d2,(pb_nhold)
9:
 jmp pi_csr

/* pb_txt: `call pb_txt,[d2,d3,a2,a3],24` from pi_txt (after "Film ISO: code file 1") */
pb_txt:
 LGS pb_s1
 movbu (pb_fok),d0
 LGD
 LGS pb_s2
 mov (pb_wnt),d0
 cmp 0,d0
 bne 1f
 LGS pb_sn
 bra 2f
1:
 call lg_iso,[d2,d3],12
2:
 LGS pb_s3
 mov (pb_nput),d0
 LGD
 LGS pb_s4
 mov (pb_nhold),d0
 LGD
 LGS pb_s5
 mov (pb_nref),d0
 LGD
 LGS pb_s6
 mov (pb_h6),d0
 cmp 0,d0
 bne 3f
 LGS pb_sn
 bra 4f
3:
 add -1,d0
 call lg_iso,[d2,d3],12
4:
 LGS pb_s7
 mov (pb_nback),d0
 LGD
 LGS pb_s8
 movbu (pb_hk),d0
 LGD
 LGS pb_s9
 mov (pb_nrd),d0
 LGD
 /* (other card features in this block: their debug-log lines go here) */
 ret [d2,d3,a2,a3],24
pb_s1:
 .asciz "; film ISO file (1 valid, 2 bad, 0 none) "
pb_s2:
 .asciz "; this film's set ISO: "
pb_sn:
 .asciz "none"
pb_s3:
 .asciz "; ISO put back "
pb_s4:
 .asciz ", held "
pb_s5:
 .asciz ", refused "
pb_s6:
 .asciz "; earlier ISO kept: "
pb_s7:
 .asciz " (given back "
pb_s8:
 .asciz "); hook "
pb_s9:
 .asciz ", file reads "
 .balign 4

/* pb_reloc: entry 0, `calls` from pi_hp: every listed field + or - the delta, then pb_init; d0 = the block. Runs
 * before its own fields are right: PC-relative and constants only, until 4. (as frblock.s fb_reloc) */
pb_reloc:
 add -4,sp
 call 1f,[],0
1:
 mov mdr,d0
 add 4,sp
 add pb_base-1b,d0
 movm [d2,d3,a2,a3],(sp)
 mov d0,a2
 mov d0,d3
 add -FB_LINK,d3
 mov a2,a3
 add fb_end-pb_base,a3
 mov a2,a0
 add pb_nrel-pb_base,a0
 mov (a0),d2
2:
 cmp 0,d2
 beq 4f
 mov (a3),d1
 mov d1,d0
 and 0x7fffffff,d0
 mov a2,a0
 add d0,a0
 mov d3,a1
 cmp 0,d1
 blt 3f
 clr d0
 sub d3,d0
 mov d0,a1
3:
 movbu (3,a0),d0
 asl 8,d0
 movbu (2,a0),d1
 or d1,d0
 asl 8,d0
 movbu (1,a0),d1
 or d1,d0
 asl 8,d0
 movbu (a0),d1
 or d1,d0
 mov a1,d1
 add d1,d0
 movbu d0,(a0)
 lsr 8,d0
 movbu d0,(1,a0)
 lsr 8,d0
 movbu d0,(2,a0)
 lsr 8,d0
 movbu d0,(3,a0)
 add 4,a3
 add -1,d2
 bra 2b
4:
 call pb_init,[d2,d3,a2,a3],24
 mov a2,d0
 movm (sp),[d2,d3,a2,a3]
 rets

/* pb_init: `call pb_init,[d2,d3,a2,a3],24`: the earlier ISO from M, then the hook in the camera's Set (as Film Rolls'
 * fb_hook: through the uncached view, under LOCK, the 5 stock bytes checked first, the opcode last, inside one 16-byte
 * cache line). Local (4) LOCK's token. */
pb_init:
 call pb_ld,[d2],8
 mov CS_SITE + 0x40000000,a2
 clr d0
 call LOCK,[d2],8
 mov d0,(4,sp)
 mov pb_stock,a1
 clr d1
1:
 mov a2,a0
 add d1,a0
 movbu (a0),d0
 mov a1,a0
 add d1,a0
 movbu (a0),d3
 cmp d3,d0
 bne 7f
 inc d1
 cmp 5,d1
 bcs 1b
 mov pi_cs,d0                     /* jmp (d32,pc): target - site */
 add -CS_SITE,d0
 movbu d0,(1,a2)
 lsr 8,d0
 movbu d0,(2,a2)
 lsr 8,d0
 movbu d0,(3,a2)
 lsr 8,d0
 movbu d0,(4,a2)
 mov 0xdc,d0
 movbu d0,(a2)
 mov 1,d0
 bra 8f
7:
 mov 2,d0
8:
 movbu d0,(pb_hk)
 mov (4,sp),d0
 call UNLOCK,[d2],8
 ret [d2,d3,a2,a3],24
pb_stock:                         /* 0x603f1ea1 as stock: mov d1,a2; mov d0,d3; exthu d3; mov d3,d0 */
 .byte 0xf1, 0xe6, 0x83, 0x1f, 0x8c
 .balign 4
 /* (other card features in this block: their code is included here, before fb_end) */
fb_end:
