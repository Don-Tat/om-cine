/* Caduceus from the SD card, sl2: v0.41 from the card. The CORE.BIN body (loader ABI 1, firmware/sdcard/loader.s):
 * it puts the released v0.41 build into the camera's memory from OM3MOD/CADUCEUS.BIN (made by build_sd.py from
 * v0.41's own main block: the same bytes the flashed v0.41 has, as a list of what differs from stock 1.1).
 *
 * CADUCEUS.BIN: +0 'OM3K', +4 1, +8 0x01471100, +12 block count (1..4), +16 the patch list's offset, +20 its length,
 * +24 the sum of its words, +28 the file's length, +32 the sum of the block table's words, +36 a label; +64 the block
 * table {address, length, sum of its words, 0} x count, then the blocks' bytes, then the patch list: records {u32
 * address, u16 length, u8 kind, u8 0, the new bytes, kind 3: the bytes the camera must have there now}, each padded
 * to 4 bytes, the last with address 0. Blocks = the memory v0.41 has its section 4 and section 6 loaded to, past
 * stock's ends (GX2..GX5-proven, camera: the stock firmware never touches it), whole, with v0.41's FF and zero bytes.
 * Kind 2 = a section tail (written whatever is there: the loader's own code and record are in .ext1 / .ext4), kind 3
 * = a change to the firmware's own bytes (a hook, a table, a call), checked first.
 *
 * Two modes:
 *  - load (no OM3MOD/SDFULL.BIN): the blocks only, into memory nothing else uses, then their sums read back; the
 *    camera stays stock. The task stays as a memory test: every 10 s the blocks' sums again, a line at checks 1, 6,
 *    30, then every 30 (5 min), and at once when a block changed.
 *  - full (OM3MOD/SDFULL.BIN on the card): the blocks, then every kind-3 record's bytes checked against the camera's
 *    memory (any one different: nothing more is written), then the tails, then under the firmware lock the kind-3
 *    records (each one's first byte last), this CPU's instruction cache emptied (the camera's own start-up way:
 *    cache control 0x8070, bit 0x10, the cache off and on again), the data cache written back (FLUSH, before and
 *    after). Its first record puts FastEndCb's 5 stock bytes back (the loader's hook), as .ext1 then holds v0.41's
 *    code. Then the task ends itself (sdl_ext_tsk): never back into the loader, whose code is gone.
 * Every write to the firmware's memory goes through the uncached view (+0x40000000), as Film Rolls' card hooks
 * (frblock.s fb_hook, camera-proven) and OMKit's: the firmware guards its code through the cached view.
 *
 * With OM3MOD/DEBUG.TXT on the card (the debug log's switch; owner, 2026-12-12), one line per start in OM3MOD/SDLOAD.TXT: "Caduceus SD RELEASE (MODE), start N: hook at A ms; all sections at B ms;
 * CORE.BIN opened at C ms (try K); CADUCEUS.BIN opened at D ms; E blocks, F bytes in by G ms (H ms); patch list I
 * bytes; RESULT; done at J ms". Times from power-on (the microsecond counter). Starts are counted by the lines that
 * begin with "C". Over SL_KEEP bytes the file starts again.
 *
 * Linked at two bases by build_sd.py; entry at +0, `calls` with d0 = body length, d1 = body address, a1 = sl_info. */
 .am33_2
 .set USCLK, 0x98900284
 .set UNC, 0x40000000
 .set CCR2, 0x98100008             /* CPU 0's second cache control word (the others' 0x400 / 0x800 / 0x1000 on) */
 .set CCR, 0x8070                  /* cache control: bit 0 instructions on, 1 data on, 0x10 / 0x20 empties them */
 .set KB_BUF, 8192                 /* the log text */
 .set KB_KEEP, 6000
 .set K_CHUNK, 65536               /* one fread */
 .set K_SLOW, 16384                /* the memory test reads this much, then waits 2 ms */
 .set K_NBMAX, 4
 .set K_QUIET, 300                 /* the shutter button released this long (ms) before the hooks go in */
 .set K_WAITMAX, 60000             /* held longer: no hooks this power-on (stock) */
 .set KEY_S1, 0x100                /* key codes for key_state (0x601780e5: 1 released, 0 held): half-press, full */
 .set KEY_S2, 0x101
 .set K_GWAITMAX, 1000             /* the GUI task busy longer (ms): the hooks go in all the same */
 .set KCBS, 0x97f00004             /* the kernel's block of each CPU; +204 its task table (id 1 first) */
 .set CPUID, 0x8050
 .set GUI_TID, 168
 .set GUI_ENTRY, 0x6119a095
 .set GUI_STATE, 0x603713bc        /* the GUI state after the last event */
 .set GUI_PM, 0x0418               /* Picture Mode */
 .set EV_OKUP, 0x900d              /* the GUI event of OK's release (nothing to do with no press before it) */
 .set GUI_IDLE, 704                /* its stack in use at its main loop's wait (its drawing waits are deeper: 1612) */
 .set K_FAST, 0x60fe0000           /* three small routines and the nops, written here (uncached) and run through the
                                    * cached view (our own code runs from the heap, uncached: ~50 times slower): +0
                                    * kf_apply (the word table into memory), +0x40 kf_sum, +0x80 kf_refile, +0x180 K_SLEDLEN bytes of nops
                                    * and `rets` (run right after the switch-over: every instruction-cache line of this
                                    * CPU replaced). Scratch RAM past section 6, above the patch list, below 0x6103f000;
                                    * v0.41's own scratch use comes later */
 .set K_SLED, K_FAST + 0x180
 .set K_SLEDLEN, 0x8000
 .set BC, 0xa103ef00               /* breadcrumbs (uncached, 32 B): past v0.41.1's last scratch (dg_rix to ~0x6103e344),
                                    * before 0x6103f000 (the proven end); not loaded or cleared at start-up, so the
                                    * next start finds them: +0 'SDB1', +4 start count, +8 step, +12 records written,
                                    * +16 the step's time, +20 heartbeats after the switch-over, +24 the last one's time.
                                    * +28 how long the lock was held (us).
                                    * Steps: 1 started, 2 loaded and checked, 5 routines made, 6 tails written, 3 the
                                    * shutter button quiet, 7 locked, 8 words written, 9 icache, 10 nops run, 11
                                    * unlocked, 12 heartbeats running (one every 250 ms for 30 s) */
 .set K_HBN, 120
 .set K_SPMAX, 131072              /* the patch list's most */
 .set K_S6END, 0x6103f000          /* the patch list is read just past the release's section-6 block (its scratch RAM,
                                    * to here, GX2..GX4-proven unused by the stock firmware), uncached; free until the
                                    * hooks are in (the camera's malloc gives at most ~16 KiB) */

 .macro NOW reg
 mov (USCLK),\reg
 not \reg
 and 0x7fffffff,\reg
 .endm
 .macro S str
 mov \str,a0
 call k_s,[a2],8
 .endm
 .macro D
 call k_d,[d2,d3,a2],32
 .endm
 .macro MSI off                    /* the loader's record (copied) at \off, microseconds, as milliseconds */
 mov (k_li + \off),d0
 call k_ms,[d2,d3,a2],32
 .endm
 .macro STEP n
 mov \n,d0
 mov d0,(BC + 8)
 mov (USCLK),d0
 not d0
 and 0x7fffffff,d0
 mov d0,(BC + 16)
 .endm
 .macro MSV var
 mov (\var),d0
 call k_ms,[d2,d3,a2],32
 .endm

 .text
 .global _start
_start:
 jmp k_reloc
 .balign 8
k_nrel:
 .long 0                           /* +8 relocation count (the build writes it) */
k_ncode:
 .long 0                           /* +12 the code's length */

/* k_reloc: as probe.s pr_reloc */
k_reloc:
 movm [d2,d3,a2,a3],(sp)
 add -8,sp
 mov a1,(4,sp)
 mov d1,a2
 mov d1,d3
 add -FB_LINK,d3
 mov a2,a0
 mov (8,a0),d2
 mov (12,a0),d0
 mov a2,a3
 add d0,a3
1:
 cmp 0,d2
 beq 4f
 mov (a3),d1
 mov d1,d0
 and 0x7fffffff,d0
 mov a2,a0
 add d0,a0
 mov d3,a1
 cmp 0,d1
 blt 2f
 clr d0
 sub d3,d0
 mov d0,a1
2:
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
 bra 1b
4:
 mov (4,sp),a1
 call k_main,[d2,d3,a2,a3],40
 add 8,sp
 movm (sp),[d2,d3,a2,a3]
 rets

/* k_main: `call k_main,[d2,d3,a2,a3],40`, a1 = sl_info. Returns only when nothing of the firmware's own was written
 * (load mode never returns: it stays as the memory test). */
k_main:
 mov a1,(k_info)
 mov a1,a0                         /* the loader's record, copied: .ext4 is v0.41's in full mode */
 mov k_li,a1
 mov 15,d1
1:
 mov (a0),d0
 mov d0,(a1)
 add 4,a0
 add 4,a1
 add -1,d1
 bne 1b
 mov k_ids,a2                      /* {address, first 8 bytes in 1.1} until 0: any other firmware, nothing */
2:
 mov (a2),a0
 cmp 0,a0
 beq 3f
 mov a2,a1
 add 4,a1
 mov 8,d2
21:
 movbu (a0),d0
 movbu (a1),d1
 cmp d0,d1
 bne 29f
 inc a0
 inc a1
 add -1,d2
 bne 21b
 add 12,a2
 bra 2b
29:
 jmp k_ret                         /* (no buffer yet: nothing to log) */
3:
 mov KB_BUF,d0
 call malloc,[],4
 cmp 0,a0
 bne 31f
 jmp k_ret
31:
 mov a0,(k_buf)
 mov BC,a0                         /* the previous start's breadcrumbs, then this start's */
 mov k_prev,a1
 mov 8,d1
311:
 mov (a0),d0
 mov d0,(a1)
 add 4,a0
 add 4,a1
 add -1,d1
 bne 311b
 mov (k_prev),d0
 cmp 0x31424453,d0                 /* 'SDB1' */
 beq 312f
 clr d0
 mov d0,(k_prev + 4)
312:
 mov 0x31424453,d0
 mov d0,(BC)
 mov (k_prev + 4),d0
 inc d0
 mov d0,(BC + 4)
 clr d0
 mov d0,(BC + 12)
 mov d0,(BC + 20)
 mov d0,(BC + 24)
 STEP 1
 /* test 11 (the eleven camera rounds read together): the switch-over is safe early in the camera's start-up and
  * restarts it once the camera is fully up (from ~5 s: every cold start), so everything before it is kept short:
  * CADUCEUS.BIN first, the log and DEBUG.TXT only afterwards, the sums and the word table run from cached memory. */
 NOW d0
 mov d0,(k_t0)
 mov (BC + 28),d0
 clr d0
 mov d0,(BC + 28)
 call k_poll,[d2,d3,a2,a3],24
 mov k_pdat,a0
 mov k_rmode,a1
 call OS_FOPEN,[],4
 cmp 0,a0
 bne 5f
 mov 1,d0                          /* no CADUCEUS.BIN */
 jmp k_fail
5:
 mov a0,(k_fh)
 NOW d0
 mov d0,(k_t1)
 mov k_hdr,a0
 mov 64,d1
 call k_rd,[d2,d3,a2,a3],24
 cmp 0,d0
 beq 51f
 mov 2,d0
 jmp k_failc
51:
 mov 3,d0                          /* not a v0.41 card file for firmware 1.1 */
 mov (k_hdr),d1
 cmp 0x4b334d4f,d1                 /* 'OM3K' */
 beq 52f
 jmp k_failc
52:
 mov (k_hdr + 4),d1
 cmp 2,d1                          /* format 2: the word table after the records */
 beq 53f
 jmp k_failc
53:
 mov (k_hdr + 8),d1
 cmp 0x01471100,d1
 beq 54f
 jmp k_failc
54:
 mov 4,d0                          /* the block table */
 mov (k_hdr + 12),d1
 cmp 0,d1
 bne 55f
 jmp k_failc
55:
 cmp K_NBMAX,d1
 bls 56f
 jmp k_failc
56:
 mov d1,(k_nb)
 asl 4,d1
 mov k_tab,a0
 call k_rd,[d2,d3,a2,a3],24
 cmp 0,d0
 beq 57f
 mov 2,d0
 jmp k_failc
57:
 mov k_tab,a0
 mov (k_nb),d1
 asl 4,d1
 call k_sum,[d2,d3,a2,a3],24
 mov (k_hdr + 32),d1
 cmp d1,d0
 beq 58f
 mov 4,d0
 jmp k_failc
58:
 mov k_tab,a2                      /* each block: 4-aligned, in a proven window (s4 0x60a8f800..0x60ad8000, s6 */
 mov (k_nb),d3                     /* 0x60f49800..0x6103f000) */
6:
 mov (a2),d0
 mov (4,a2),d1
 mov d0,d2
 or d1,d2
 and 3,d2
 bne 69f
 cmp 0,d1
 beq 69f
 add d0,d1                         /* d1 = end */
 cmp d0,d1
 bls 69f
 cmp 0x60a8f800,d0
 bcs 69f
 cmp 0x60ad8000,d1
 bls 61f
 cmp 0x60f49800,d0
 bcs 69f
 cmp 0x6103f000,d1
 bhi 69f
61:
 add 16,a2
 add -1,d3
 bne 6b
 bra 7f
69:
 mov 4,d0
 jmp k_failc
7:
 mov k_tab,a2                      /* the blocks: straight into place, through the uncached view */
 mov (k_nb),d3
71:
 mov (a2),a0
 add UNC,a0
 mov (4,a2),d1
 call k_rdn,[d2,d3,a2,a3],32
 cmp 0,d0
 beq 72f
 mov 5,d0
 jmp k_failc
72:
 mov (4,a2),d0
 mov (k_nbytes),d1
 add d0,d1
 mov d1,(k_nbytes)
 add 16,a2
 add -1,d3
 bne 71b
 NOW d0
 mov d0,(k_t2)
 call k_mkfast,[d2,d3,a2,a3],24    /* the cached routines and the nops */
 STEP 5
 mov k_tab,a2                      /* their sums, read back from memory (kf_sum, through the cached view) */
 mov (k_nb),d3
73:
 mov (a2),a0
 mov (4,a2),d1
 lsr 2,d1
 mov K_FAST + 0x40,a1
 calls (a1)
 mov (8,a2),d1
 cmp d1,d0
 beq 74f
 mov (a2),d0
 mov d0,(k_where)
 mov 6,d0
 jmp k_failc
74:
 add 16,a2
 add -1,d3
 bne 73b
 NOW d0
 mov d0,(k_t3)
 mov (k_hdr + 20),d0               /* the patch list */
 mov d0,d1
 and 3,d1
 bne 75f
 cmp 8,d0
 bcs 75f
 cmp K_SPMAX,d0
 bls 76f
75:
 mov 8,d0
 jmp k_failc
76:
 mov 0x60f49800,d2                 /* where: the end of the block in the section-6 window, 16-aligned */
 mov k_tab,a2
 mov (k_nb),d3
761:
 mov (a2),d0
 cmp 0x60f49800,d0
 bcs 762f
 mov (4,a2),d1
 add d1,d0
 cmp d2,d0
 bls 762f
 mov d0,d2
762:
 add 16,a2
 add -1,d3
 bne 761b
 add 15,d2
 and 0xfffffff0,d2
 mov d2,d0
 mov (k_hdr + 20),d1
 add d1,d0
 cmp K_FAST,d0                     /* and it ends before the cached routines (well inside the proven space) */
 bls 763f
 mov 8,d0
 jmp k_failc
763:
 mov d2,a0
 add UNC,a0
 mov a0,(k_sp)
 mov (k_hdr + 20),d1
 call k_rdn,[d2,d3,a2,a3],32
 cmp 0,d0
 beq 78f
 mov 2,d0
 jmp k_failc
78:
 mov (k_fh),a0
 call OS_FCLOSE,[d2,a2,a3],16
 clr d0
 mov d0,(k_fh)
 mov (k_sp),a0                     /* (kf_sum, the list's cached view) */
 add -UNC,a0
 mov (k_hdr + 20),d1
 lsr 2,d1
 mov K_FAST + 0x40,a1
 calls (a1)
 mov (k_hdr + 24),d1
 cmp d1,d0
 beq 79f
 mov 8,d0
 jmp k_failc
79:
 call k_walk,[d2,d3,a2,a3],24      /* the records end inside the list; d0 0 = good */
 cmp 0,d0
 beq 8f
 mov 8,d0
 jmp k_failc
8:
 STEP 2
 call k_mode,[d2,d3,a2,a3],24      /* SDFULL.BIN on the card = full */
 mov (k_full),d0
 cmp 0,d0
 bne 81f
 jmp k_load
81:
 /* full: every kind-3 record's bytes as expected, or nothing more */
 call k_check,[d2,d3,a2,a3],24
 cmp 0,d0
 beq 82f
 mov d0,(k_where)
 mov 9,d0
 jmp k_fail
82:
 STEP 6
 /* the shutter button released for K_QUIET ms (it was looked at all through the load: no wait when untouched);
  * held for K_WAITMAX: no hooks this power-on (stock) */
 call k_quiet,[d2,d3,a2,a3],24
 cmp 0,d0
 beq 83f
 mov 12,d0
 jmp k_fail
83:
 STEP 3
 NOW d0
 mov d0,(k_tl0)
 clr d0
 call LOCK,[d2],8
 mov d0,(k_tok)
 /* never while the GUI task is inside a page's drawing (a menu opened right after power-on): it would go on through
  * our hooks from the middle of the camera's own code. Looked at in the lock: it cannot start in between */
 call k_gidle,[],0
 cmp 0,d0
 beq 84f
 mov (k_gwait),d0
 cmp K_GWAITMAX,d0
 bcc 84f
 add 10,d0
 mov d0,(k_gwait)
 mov (k_tok),d0
 call UNLOCK,[d2],8
 mov 10,d0
 call sdl_dly_tsk,[d2,a2,a3],16
 jmp 82b
84:
 call FLUSH,[d2,d3],16             /* inside the lock (LOCK nests): nothing cached between it and the words */
 STEP 7
 mov (k_wt),a1                     /* the word table {uncached address, word} x n (the tails' words, then each
                                    * record's, its first word last), read through its cached view. Nothing of the
                                    * camera's is written before this: until here a failure goes back to the loader */
 mov (a1),d1
 mov d1,(BC + 12)
 add 4 - UNC,a1
 mov K_FAST,a0
 calls (a0)
 call k_refile,[d2,d3,a2,a3],24   /* (still locked) the settings' lookup table follows the renamed records */
 STEP 8
 call FLUSH,[d2,d3],16             /* (locked) the words' old lines out of the second cache too, before any other task runs */
 mov (CPUID),d0                    /* and this CPU's word at 0x98100008, as its start-up code writes it (0x60021046) */
 cmp 0,d0                          /* after emptying the caches. Its meaning is not known; nothing is unwritten now */
 bne 87f
 mov CCR2,a0
 mov 16,d0
 mov d0,(a0)
 nop
 nop
87:
 call k_icinv,[d2],8
 STEP 9
 mov K_SLED,a0                     /* the nops: no instruction-cache line from before the switch-over stays */
 calls (a0)
 STEP 10
 mov (k_tok),d0
 call UNLOCK,[d2],8
 NOW d0
 mov d0,(k_t4)
 mov (k_tl0),d1
 sub d1,d0
 mov d0,(BC + 28)                  /* how long the lock was held */
 mov d0,(k_lock)
 STEP 11
 call k_wake,[d2,d3,a2,a3],80
 STEP 12
 mov K_HBN,d2                      /* heartbeats: how long the camera kept going after the switch-over */
85:
 mov 250,d0
 call sdl_dly_tsk,[d2,a2,a3],16
 mov (BC + 20),d0
 inc d0
 mov d0,(BC + 20)
 NOW d0
 mov d0,(BC + 24)
 cmp K_HBN - 8,d2                  /* 2 s after the switch-over: the start's line (with DEBUG.TXT on the card) */
 bne 86f
 clr d0
 mov d0,(k_res)
 call k_logstart,[d2,d3,a2,a3],24
 call k_line,[d2,d3,a2,a3],24
 call k_wlog,[d2,d3,a2,a3],24
86:
 add -1,d2
 bne 85b
 call sdl_ext_tsk,[a2],8           /* the task ends here: its caller's code (.ext1) is v0.41's now */
9:
 bra 9b

/* load mode: the blocks are in; the camera stays stock. The task stays: the memory test. */
k_load:
 NOW d0
 mov d0,(k_t4)
 mov 11,d0
 mov d0,(k_res)
 call k_logstart,[d2,d3,a2,a3],24
 call k_line,[d2,d3,a2,a3],24
 call k_wlog,[d2,d3,a2,a3],24
1:
 mov 10000,d0
 call sdl_dly_tsk,[d2,a2,a3],16
 mov (k_nchk),d0
 inc d0
 mov d0,(k_nchk)
 clr d0
 mov d0,(k_new)
 mov k_tab,a2
 mov (k_nb),d3
2:
 mov (12,a2),d0                    /* (+12: 1 once this block was seen changed) */
 cmp 0,d0
 bne 3f
 mov (a2),a0
 add UNC,a0
 mov (4,a2),d1
 call k_slow,[d2,d3,a2,a3],24
 mov (8,a2),d1
 cmp d1,d0
 beq 3f
 mov 1,d0
 mov d0,(12,a2)
 mov d0,(k_new)
 mov (a2),d0
 mov d0,(k_where)
 mov (k_nbad),d0
 inc d0
 mov d0,(k_nbad)
3:
 add 16,a2
 add -1,d3
 bne 2b
 mov (k_new),d0                    /* a line at checks 1, 6, 30, every 30th, and at once on a change */
 cmp 0,d0
 bne 5f
 mov (k_nchk),d0
 cmp 1,d0
 beq 5f
 cmp 6,d0
 beq 5f
 clr d1
 mov d1,mdr
 mov 30,d1
 divu d1,d0
 mov mdr,d1
 cmp 0,d1
 bne 1b
5:
 call k_cline,[d2,d3,a2,a3],24
 call k_wlog,[d2,d3,a2,a3],24
 bra 1b

/* k_failc: d0 = the result, the file still open; k_fail: closed. A line, the buffers freed, back to the loader
 * (nothing of the firmware's own was written: the loader's code is still there). */
k_failc:
 mov d0,(k_res)
 mov (k_fh),a0
 cmp 0,a0
 beq 1f
 call OS_FCLOSE,[d2,a2,a3],16
 bra 1f
k_fail:
 mov d0,(k_res)
1:
 NOW d0
 mov d0,(k_t4)
 call k_mode,[d2,d3,a2,a3],24      /* (for the line, when the failure came before the mode was looked at) */
 call k_logstart,[d2,d3,a2,a3],24
 call k_line,[d2,d3,a2,a3],24
 call k_wlog,[d2,d3,a2,a3],24
 mov (k_buf),a0
 call free,[],4
k_ret:
 ret [d2,d3,a2,a3],40

/* k_poll: `call k_poll,[d2,d3,a2,a3],24`: the shutter button now (S1, S2 through key_state: 0 = held): held ->
 * k_lastheld = now (never 0), k_nheld + 1. Called all through the load. */
k_poll:
 mov KEY_S1,d0
 call key_state,[d2,d3,a2,a3],24
 extbu d0
 cmp 0,d0
 beq 2f
 mov KEY_S2,d0
 call key_state,[d2,d3,a2,a3],24
 extbu d0
 cmp 0,d0
 bne 9f
2:
 NOW d0
 or 1,d0
 mov d0,(k_lastheld)
 mov (k_nheld),d0
 inc d0
 mov d0,(k_nheld)
9:
 ret [d2,d3,a2,a3],24

/* k_quiet: `call k_quiet,[d2,d3,a2,a3],24` -> d0 0 = the shutter button not seen held for the last K_QUIET ms (at
 * once when it never was); 1 = still held after K_WAITMAX. 20 ms steps; k_qwait = the ms it waited. */
k_quiet:
 clr d0
 mov d0,(k_qwait)
1:
 call k_poll,[d2,d3,a2,a3],24
 mov (k_lastheld),d0
 cmp 0,d0
 beq 8f
 NOW d1
 sub d0,d1
 cmp K_QUIET * 1000,d1
 bcc 8f
 mov (k_qwait),d0
 cmp K_WAITMAX,d0
 bcc 9f
 add 20,d0
 mov d0,(k_qwait)
 mov 20,d0
 call sdl_dly_tsk,[d2,a2,a3],16
 bra 1b
8:
 clr d0
 bra 7f
9:
 mov 1,d0
7:
 ret [d2,d3,a2,a3],24

/* k_wake: `call k_wake,[d2,d3,a2,a3],80`: Picture Mode open already: a GUI event, so the GUI runs through our hooks now
 * and cv_gx opens the page again with the films (with no key pressed the camera sends none). As the camera's own post at
 * 0x6119a063: the message (7 words) built at (36,sp), then passed at (4,sp). */
k_wake:
 mov (GUI_STATE),d0
 cmp GUI_PM,d0
 bne 9f
 mov sp,a2
 add 36,a2
 mov a2,(4,sp)
 mov EV_OKUP,d0
 clr d1
 mov 0,a0
 mov a0,a1
 call gp_build,[d2,d3,a2,a3],44
 mov (4,sp),a0
 mov sp,a1
 add 4,a1
 mov 7,d1
1:
 mov (a0),d0
 mov d0,(a1)
 add 4,a0
 add 4,a1
 add -1,d1
 bne 1b
 clr d0
 call gp_send,[d2,d3,a2,a3],24
9:
 ret [d2,d3,a2,a3],80

/* k_gidle: `call k_gidle,[],0` -> d0 0 = the GUI task waits in its main loop (or is not where it should be: no wait
 * for it), else its stack in use (kept in k_gdep). Task block: +12 state (4 waits), +14 for what (8 an event flag),
 * +24 its stack pointer, +76 entry, +84 stack size, +88 stack. Uses d1, a0. */
k_gidle:
 mov (CPUID),d0
 asl2 d0
 mov KCBS,a0
 mov (d0,a0),a0
 mov (204,a0),a0
 cmp 0,a0
 beq 8f
 mov (4 * (GUI_TID - 1),a0),a0
 cmp 0,a0
 beq 8f
 mov (76,a0),d0
 cmp GUI_ENTRY,d0
 bne 8f
 mov (84,a0),d0
 mov (88,a0),d1
 add d1,d0
 mov (24,a0),d1
 sub d1,d0
 cmp GUI_IDLE,d0
 bhi 7f
 mov (12,a0),d1
 cmp 0x80004,d1
 beq 8f
7:
 mov d0,(k_gdep)
 retf [],0
8:
 clr d0
 retf [],0

/* k_mode: `call k_mode,[d2,d3,a2,a3],24`: once: OM3MOD/SDFULL.BIN on the card -> k_full 1. Local (4) the file. */
k_mode:
 mov (k_md),d0
 cmp 0,d0
 bne 9f
 mov 1,d0
 mov d0,(k_md)
 mov k_pfull,a0
 mov k_rmode,a1
 call OS_FOPEN,[],4
 cmp 0,a0
 beq 9f
 mov a0,(4,sp)
 mov 1,d0
 mov d0,(k_full)
 mov (4,sp),a0
 call OS_FCLOSE,[d2,a2,a3],16
9:
 ret [d2,d3,a2,a3],24

/* k_logstart: `call k_logstart,[d2,d3,a2,a3],24`: once: DEBUG.TXT on the card -> k_dbg 1 and SDLOAD.TXT read (the
 * log only with it: owner, 2026-12-12). After the switch-over or a failure, never before. Local (4) the file. */
k_logstart:
 mov (k_lgs),d0
 cmp 0,d0
 bne 9f
 mov 1,d0
 mov d0,(k_lgs)
 mov k_pdbg,a0
 mov k_rmode,a1
 call OS_FOPEN,[],4
 cmp 0,a0
 beq 9f
 mov a0,(4,sp)
 mov 1,d0
 mov d0,(k_dbg)
 mov (4,sp),a0
 call OS_FCLOSE,[d2,a2,a3],16
 mov 3,d2                          /* test 11 (camera): the old text could not be read while v0.41 used the card (a
                                    * first half-press), and the start count began again: three tries, 1 s apart */
1:
 call k_rdlog,[d2,d3,a2,a3],24
 mov (k_rok),d0
 cmp 0,d0
 bne 9f
 add -1,d2
 beq 9f
 mov 1000,d0
 call sdl_dly_tsk,[d2,a2,a3],16
 bra 1b
9:
 ret [d2,d3,a2,a3],24

/* k_refile: `call k_refile,[d2,d3,a2,a3],24`, locked, right after the words: kf_refile (K_FAST + 0x80) -> k_nrf.
 * The camera files its 1712 setting records (validator, VAL) by sid & 127 at start-up (0x60405865: 128 buckets at
 * VH, a node {record, next} per record at VN; looked up by 0x604058bc / 0x604058e6), before this loader runs. v0.41's
 * arrow pass gives ▲ (50) and ◀ (52) the records of sids 1957 / 572 (firmware/build.py): flashed, the camera files
 * them as 50 / 52; put in from the card they stay filed under 1957 / 572, so 50 / 52 are not found and their Button
 * Function pickers open blank (camera, 2026-12-13, #137). kf_refile moves every node whose record's sid is filed in
 * another bucket to the front of its own bucket (stock: none; v0.41: 3, as 571 has 1967's record too). */
 .set VAL, 0x6061912c              /* the validator, 1712 x 20 B {u16 sid, ...} */
 .set VN_N, 1712
 .set VH, 0x62a84970               /* its 128 buckets (RAM), then the nodes */
 .set VN, 0x62a84b70
k_refile:
 mov K_FAST + 0x80,a0
 calls (a0)
 mov d0,(k_nrf)
 ret [d2,d3,a2,a3],24

/* k_mkfast: `call k_mkfast,[d2,d3,a2,a3],24`: kf_apply, kf_sum (64 bytes each), kf_refile (256) and K_SLEDLEN bytes
 * of nops ending in `rets`, written at K_FAST through the uncached view */
k_mkfast:
 mov kf_apply,a0
 mov K_FAST + UNC,a1
 mov 96,d1                         /* 2 x 64 + 256 bytes */
1:
 mov (a0),d0
 mov d0,(a1)
 add 4,a0
 add 4,a1
 add -1,d1
 bne 1b
 mov K_SLED + UNC,a0
 mov K_SLEDLEN / 4 - 1,d1
 mov 0xcbcbcbcb,d0
2:
 mov d0,(a0)
 add 4,a0
 add -1,d1
 bne 2b
 mov 0xcbcbfcf0,d0                 /* f0 fc = rets */
 mov d0,(a0)
 ret [d2,d3,a2,a3],24

/* The two routines k_mkfast copies (position independent; `calls`, so (0,sp) is the return word: no stack use).
 * kf_apply: a1 = the table {address, word}, d1 = its count: each word stored. kf_sum: a0 = 4-aligned, d1 = words ->
 * d0 = their sum (uses a1). */
 .balign 4
kf_apply:
1:
 mov (a1),a0
 mov (4,a1),d0
 mov d0,(a0)
 add 8,a1
 add -1,d1
 bne 1b
 rets
 .space 64 - (. - kf_apply)        /* (not .balign: the block is linked at two bases) */
kf_sum:
 clr d0
1:
 mov (a0),a1
 add a1,d0
 add 4,a0
 add -1,d1
 bne 1b
 rets
 .space 128 - (. - kf_apply)
/* kf_refile (k_refile): through the uncached view, as the words (the data cache was emptied by FLUSH in the lock);
 * every pointer checked against the table's bounds, at most 4096 steps: anything unexpected stops it. d0 <- the nodes
 * moved, or 9999 if stopped. Uses d0..d3, a0..a3. */
kf_refile:
 clr d2                            /* the bucket */
 mov 4096,d3
 mov 0,a3
1:
 mov d2,d0
 asl2 d0
 mov d0,a2
 add VH + UNC,a2                   /* a2 = the link word to follow (the bucket, then each node's next) */
2:
 mov (a2),a1
 cmp 0,a1
 beq 5f
 add -1,d3
 beq 9f
 cmp VN,a1
 bcs 9f
 cmp VN + 8 * VN_N,a1
 bcc 9f
 add UNC,a1
 mov (a1),a0                       /* its record */
 cmp VAL,a0
 bcs 9f
 cmp VAL + 20 * VN_N,a0
 bcc 9f
 add UNC,a0
 movhu (a0),d0
 and 127,d0
 cmp d2,d0
 bne 3f
 mov a1,a2
 add 4,a2
 bra 2b
3:                                 /* filed in the wrong bucket: out of this chain, to the front of bucket d0 */
 mov (4,a1),d1
 mov d1,(a2)
 asl2 d0
 mov d0,a0
 add VH + UNC,a0
 mov (a0),d1
 mov d1,(4,a1)
 mov a1,d1
 add -UNC,d1
 mov d1,(a0)
 inc a3
 bra 2b
5:
 inc d2
 cmp 128,d2
 bcs 1b
 mov a3,d0
 rets
9:
 mov 9999,d0
 rets
 .space 384 - (. - kf_apply)

/* k_rd: `call k_rd,[d2,d3,a2,a3],24`, a0 = where, d1 = bytes -> d0 0 = all read */
k_rd:
 mov d1,d3
 mov (k_fh),a1
 mov 1,d0
 call OS_FREAD,[d2,d3,a2,a3],24
 cmp d3,d0
 beq 1f
 mov 1,d0
 bra 2f
1:
 clr d0
2:
 ret [d2,d3,a2,a3],24

/* k_rdn: `call k_rdn,[d2,d3,a2,a3],32`, a0 = where, d1 = bytes: in K_CHUNK reads -> d0 0 = all read */
k_rdn:
 mov a0,a2
 mov d1,d2
1:
 cmp 0,d2
 beq 3f
 mov d2,d1
 cmp K_CHUNK,d1
 bls 2f
 mov K_CHUNK,d1
2:
 mov d1,(4,sp)
 mov a2,a0
 call k_rd,[d2,d3,a2,a3],24
 cmp 0,d0
 bne 4f
 call k_poll,[d2,d3,a2,a3],24
 mov (4,sp),d1
 add d1,a2
 sub d1,d2
 bra 1b
3:
 clr d0
4:
 ret [d2,d3,a2,a3],32

/* k_sum: `call k_sum,[d2,d3,a2,a3],24`, a0 = 4-aligned, d1 = bytes (a multiple of 4) -> d0 = the sum of the words */
k_sum:
 clr d0
 lsr 2,d1
1:
 cmp 0,d1
 beq 2f
 mov (a0),d2
 add d2,d0
 add 4,a0
 add -1,d1
 bra 1b
2:
 ret [d2,d3,a2,a3],24

/* k_slow: as k_sum, K_SLOW bytes at a time with 2 ms waits (the memory test: never long on the CPU) */
k_slow:
 mov a0,a2
 mov d1,d3
 clr d2
1:
 cmp 0,d3
 beq 3f
 mov d3,d1
 cmp K_SLOW,d1
 bls 2f
 mov K_SLOW,d1
2:
 mov d1,(4,sp)
 mov a2,a0
 call k_sum,[d2,d3,a2,a3],24
 add d0,d2
 mov (4,sp),d1
 add d1,a2
 sub d1,d3
 mov 2,d0
 call sdl_dly_tsk,[d2,a2,a3],16
 bra 1b
3:
 mov d2,d0
 ret [d2,d3,a2,a3],24

/* k_next: `call k_next,[],0`... inline: a2 = a record -> a2 = the next (kind 3: two copies of the bytes) */
 .macro NEXT
 movhu (4,a2),d0
 movbu (6,a2),d1
 cmp 3,d1
 bne 91f
 add d0,d0
91:
 add 11,d0
 and 0xfffffffc,d0
 add d0,a2
 .endm

/* k_walk: every record's kind 2 or 3, length 1.., address in the main image; the list ends inside its length ->
 * d0 0 good / 1 not */
k_walk:
 mov (k_sp),a2
 mov (k_hdr + 20),d3
 add a2,d3                         /* d3 = its end */
1:
 mov a2,d0
 add 8,d0
 cmp d3,d0
 bhi 8f
 mov (a2),d0
 cmp 0,d0
 beq 7f
 cmp 0x60021020,d0
 bcs 8f
 cmp 0x62000000,d0
 bcc 8f
 movhu (4,a2),d0
 cmp 0,d0
 beq 8f
 movbu (6,a2),d1
 cmp 2,d1
 beq 2f
 cmp 3,d1
 bne 8f
2:
 NEXT
 cmp d3,a2
 bhi 8f
 bra 1b
7:
 add 8,a2                          /* the word table: u32 n, n x {address, word}, inside the list */
 mov a2,(k_wt)
 mov a2,d0
 add 4,d0
 cmp d3,d0
 bhi 8f
 mov (a2),d1
 cmp 0,d1
 beq 8f
 cmp 16384,d1
 bhi 8f
 asl 3,d1
 add d1,d0
 cmp d3,d0
 bhi 8f
 clr d0
 bra 9f
8:
 mov 1,d0
9:
 ret [d2,d3,a2,a3],24

/* k_check: every kind-3 record's expected bytes against memory (uncached view) -> d0 0, or the first address that
 * differs */
k_check:
 mov (k_sp),a2
1:
 mov (a2),d0
 cmp 0,d0
 beq 7f
 movbu (6,a2),d1
 cmp 3,d1
 bne 4f
 movhu (4,a2),d2                   /* d2 = n */
 mov (a2),a0
 add UNC,a0                        /* the camera's bytes */
 mov a2,a1
 add 8,a1
 add d2,a1                         /* the expected bytes */
 clr d3
2:
 movbu (a0),d0
 movbu (a1),d1
 cmp d0,d1
 bne 3f
 inc a0
 inc a1
 inc d3
 cmp d2,d3
 bcs 2b
 bra 4f
3:
 mov (a2),d0
 add d3,d0
 bra 9f
4:
 NEXT
 bra 1b
7:
 clr d0
9:
 ret [d2,d3,a2,a3],24

/* k_icinv: `call k_icinv,[d2],8`: this CPU's instruction cache emptied. No stock routine does it while the camera runs;
 * the steps are FLUSH's for the data cache (0x60070e69): off, wait until it is idle, empty it, on again */
k_icinv:
 mov CCR,a0
 movhu (a0),d2
 and 0xffce,d2                     /* instructions off; the two "empty" bits never written back */
 movhu d2,(a0)
 nop
 setlb
 movhu (a0),d0
 btst 4,d0                         /* busy */
 lne
 mov d2,d0
 or 0x10,d0                        /* emptied */
 movhu d0,(a0)
 nop
 nop
 nop
 nop
 or 1,d2                           /* on again */
 movhu d2,(a0)
 nop
 nop
 ret [d2],8

/* k_rdlog: `call k_rdlog,[d2,d3,a2,a3],24`: SDLOAD.TXT into k_buf (its size first, then exactly that), k_len,
 * k_n = the lines beginning with 'C' (the starts so far). Local (4) the file. */
k_rdlog:
 clr d0
 mov d0,(k_len)
 mov d0,(k_rok)                    /* k_rok 1: the file was opened and taken whole (or is empty / too long) */
 mov k_plog,a0
 mov k_rmode,a1
 call OS_FOPEN,[],4
 cmp 0,a0
 beq 5f
 mov a0,(4,sp)
 clr d0
 mov 1,d1
 call OS_FSEEK,[d2,d3,a2,a3],20
 mov (4,sp),a0
 call OS_FTELL,[d2,a2,a3],16
 mov d0,d2
 mov (4,sp),a0
 clr d0
 mov 2,d1
 call OS_FSEEK,[d2,d3,a2,a3],20
 mov d2,(k_fsz)
 cmp 0,d2
 beq 31f
 cmp KB_BUF,d2
 bhi 31f
 mov (4,sp),a1
 mov (k_buf),a0
 mov 1,d0
 mov d2,d1
 call OS_FREAD,[d2,d3,a2,a3],24
 cmp d2,d0
 bne 3f
 mov (k_buf),a0                    /* without the empty lines k_wlog put after a shorter text */
 add d0,a0
32:
 cmp 2,d0
 bcs 33f
 add -1,a0
 movbu (a0),d1
 cmp 10,d1
 bne 33f
 mov a0,a1
 add -1,a1
 movbu (a1),d1
 cmp 10,d1
 bne 33f
 add -1,d0
 bra 32b
33:
 cmp KB_KEEP,d0                    /* too long: the file starts again */
 bls 34f
 clr d0
34:
 mov d0,(k_len)
31:
 mov 1,d0
 mov d0,(k_rok)
3:
 mov (4,sp),a0
 call OS_FCLOSE,[d2,a2,a3],16
5:
 mov (k_buf),a0
 mov (k_len),d1
 add a0,d1
 clr d2
 mov 10,d3                         /* the byte before: as after a newline */
6:
 cmp d1,a0
 bcc 7f
 movbu (a0),d0
 cmp 10,d3
 bne 61f
 cmp 67,d0                         /* 'C' */
 bne 61f
 inc d2
61:
 mov d0,d3
 inc a0
 bra 6b
7:
 mov d2,(k_n)
 ret [d2,d3,a2,a3],24

/* k_wlog: `call k_wlog,[d2,d3,a2,a3],24`: k_buf (k_len bytes) as SDLOAD.TXT. The camera's "w" does not cut a longer
 * file: empty lines over what is left of it (until then every start after a full file was "start 1", its line lost at
 * the next one). Local (4) the file. */
k_wlog:
 mov (k_dbg),d0                    /* no DEBUG.TXT: nothing written */
 cmp 0,d0
 beq 9f
 mov k_plog,a0
 mov k_wmode,a1
 call OS_FOPEN,[],4
 cmp 0,a0
 beq 9f
 mov a0,(4,sp)
 mov a0,a1
 mov (k_len),d1
 mov (k_buf),a0
 add d1,a0
 mov (k_fsz),d2
 cmp KB_BUF,d2
 bls 1f
 mov KB_BUF,d2
1:
 cmp d2,d1
 bcc 2f
 mov 10,d0
 movbu d0,(a0)
 inc a0
 inc d1
 bra 1b
2:
 mov (k_buf),a0
 mov 1,d0
 call fwrite,[d2,d3,a2,a3],24
 mov (4,sp),a0
 call OS_FCLOSE,[d2,a2,a3],16
9:
 ret [d2,d3,a2,a3],24

/* k_begin: the write point after the old text (none if over KB_KEEP) */
k_begin:
 mov (k_len),d0
 cmp KB_KEEP,d0
 bls 1f
 clr d0
 mov d0,(k_len)
1:
 mov (k_buf),a0
 add d0,a0
 mov a0,(k_wp)
 ret [],4
k_end:
 mov (k_wp),a0
 mov (k_buf),a1
 sub a1,a0
 mov a0,(k_len)
 ret [],4

/* k_line: `call k_line,[d2,d3,a2,a3],24`: this start's line */
k_line:
 call k_begin,[],4
 S k_s1
 clr d0                            /* the release's own name from CADUCEUS.BIN (+36, e.g. "v0.41.1 c86e0dfb") */
 movbu d0,(k_hdr + 63)
 S k_hdr + 36
 S k_s1b
 mov (k_full),d0
 cmp 0,d0
 beq 1f
 S k_sfull
 bra 2f
1:
 S k_sload
2:
 S k_s2
 mov (k_n),d0
 inc d0
 D
 mov (k_prev + 4),d0               /* the previous start's breadcrumbs */
 cmp 0,d0
 beq 21f
 S k_p1
 mov (k_prev + 8),d0
 D
 S k_p2
 mov (k_prev + 12),d0
 D
 S k_p3
 MSV k_prev + 16
 S k_p4
 mov (k_prev + 20),d0
 D
 S k_p5
 MSV k_prev + 24
 S k_p7
 mov (k_prev + 28),d0
 D
 S k_p6
21:
 S k_s3
 MSI 16
 S k_s4
 MSI 20
 S k_s5
 MSI 24
 S k_s6
 mov (k_li + 32),d0
 D
 S k_s7
 MSV k_t1
 S k_s8
 mov (k_nb),d0
 D
 S k_s9
 mov (k_nbytes),d0
 D
 S k_s10
 MSV k_t2
 S k_s11
 mov (k_t2),d0
 mov (k_t1),d1
 sub d1,d0
 call k_ms,[d2,d3,a2],32
 S k_s12
 mov (k_hdr + 20),d0
 D
 S k_s13
 mov (k_nheld),d0                  /* the shutter button seen held while waiting to put the hooks in */
 cmp 0,d0
 beq 31f
 S k_s15
 mov (k_qwait),d0
 D
 S k_s16
31:
 mov (k_gwait),d0                  /* the hooks held back while the GUI task was drawing */
 cmp 0,d0
 beq 32f
 S k_s15
 mov (k_gwait),d0
 D
 S k_s17
 mov (k_gdep),d0
 D
 S k_s18
32:
 mov (k_res),d0                    /* the result's text */
 cmp 13,d0
 bls 3f
 mov 13,d0
3:
 asl 2,d0
 mov k_rtab,a0
 add d0,a0
 mov (a0),a0
 call k_s,[a2],8
 mov (k_res),d0
 cmp 0,d0
 bne 41f
 S k_lk1
 mov (k_lock),d0
 D
 S k_lk2
 mov (k_nrf),d0
 D
 S k_lk3
41:
 mov (k_res),d0
 cmp 6,d0
 beq 4f
 cmp 9,d0
 beq 4f
 bra 5f
4:
 mov (k_where),d0
 call k_x8,[d2,d3,a2],24
5:
 S k_s14
 MSV k_t4
 S k_crlf
 call k_end,[],4
 ret [d2,d3,a2,a3],24

/* k_cline: a memory test line: "  check N at T s: the blocks unchanged" or ": block at 0xA changed" */
k_cline:
 call k_begin,[],4
 S k_c1
 mov (k_nchk),d0
 D
 S k_c2
 NOW d0
 clr d1
 mov d1,mdr
 mov 1000000,d1
 divu d1,d0
 D
 S k_c3
 mov (k_new),d0
 cmp 0,d0
 bne 1f
 mov (k_nbad),d0
 cmp 0,d0
 bne 2f
 S k_c4
 bra 3f
2:
 S k_c6
 mov (k_nbad),d0
 D
 S k_c7
 bra 3f
1:
 S k_c5
 mov (k_where),d0
 call k_x8,[d2,d3,a2],24
 S k_c8
3:
 S k_eol
 call k_end,[],4
 ret [d2,d3,a2,a3],24

/* k_s: `call k_s,[a2],8`: append the string at a0 */
k_s:
 mov (k_wp),a1
1:
 movbu (a0),d0
 cmp 0,d0
 beq 2f
 movbu d0,(a1)
 inc a0
 inc a1
 bra 1b
2:
 mov a1,(k_wp)
 ret [a2],8

/* k_ms: `call k_ms,[d2,d3,a2],32`: d0 microseconds -> milliseconds; k_d: d0 in decimal */
k_ms:
 clr d1
 mov d1,mdr
 mov 1000,d1
 divu d1,d0
 jmp k_d0
k_d:
k_d0:
 mov sp,a2
 add 4,a2
 clr d3
1:
 clr d1
 mov d1,mdr
 mov 10,d1
 divu d1,d0
 mov mdr,d1
 add 48,d1
 movbu d1,(a2)
 inc a2
 inc d3
 cmp 0,d0
 bne 1b
 mov (k_wp),a1
2:
 add -1,a2
 movbu (a2),d0
 movbu d0,(a1)
 inc a1
 add -1,d3
 bne 2b
 mov a1,(k_wp)
 ret [d2,d3,a2],32

/* k_x8: `call k_x8,[d2,d3,a2],24`: d0 as 0xHHHHHHHH */
k_x8:
 mov (k_wp),a1
 mov 48,d1
 movbu d1,(a1)
 mov 120,d1
 movbu d1,(1,a1)
 add 2,a1
 mov 28,d3
1:
 mov d0,d1
 lsr d3,d1
 and 15,d1
 cmp 10,d1
 bcs 2f
 add 39,d1
2:
 add 48,d1
 movbu d1,(a1)
 inc a1
 add -4,d3
 bge 1b
 mov a1,(k_wp)
 ret [d2,d3,a2],24

 .balign 4
k_ids:                             /* {address, first 8 bytes in firmware 1.1} until 0: build_sd.py fills the bytes */
 .long OS_FOPEN, 0, 0
 .long OS_FREAD, 0, 0
 .long OS_FCLOSE, 0, 0
 .long fwrite, 0, 0
 .long OS_FSEEK, 0, 0
 .long OS_FTELL, 0, 0
 .long malloc, 0, 0
 .long key_state, 0, 0
 .long gp_build, 0, 0
 .long gp_send, 0, 0
 .long free, 0, 0
 .long LOCK, 0, 0
 .long UNLOCK, 0, 0
 .long FLUSH, 0, 0
 .long sdl_dly_tsk, 0, 0
 .long sdl_ext_tsk, 0, 0
 .long 0
k_rtab:                            /* k_res -> its text */
 .long k_r0, k_r1, k_r2, k_r3, k_r4, k_r5, k_r6, k_r7, k_r8, k_r9, k_r10, k_r11, k_r12, k_r13
k_info:
 .long 0
k_li:                              /* the loader's record, copied (sl_info, 60 bytes) */
 .space 60
k_hdr:
 .space 64
k_tab:                             /* {address, length, sum, seen changed} x K_NBMAX */
 .space 16 * K_NBMAX
k_buf:
 .long 0
k_len:
 .long 0
k_wp:
 .long 0
k_n:
 .long 0
k_fh:
 .long 0
k_sp:
 .long 0
k_full:
 .long 0
k_nb:
 .long 0
k_nbytes:
 .long 0
k_res:
 .long 0
k_where:
 .long 0
k_kind:
 .long 0
k_tok:
 .long 0
k_nchk:
 .long 0
k_new:
 .long 0
k_nbad:
 .long 0
k_qms:
 .long 0
k_lastheld:
 .long 0
k_tl0:
 .long 0
k_lock:
 .long 0
k_nrf:
 .long 0
k_wt:
 .long 0
k_lgs:
 .long 0
k_rok:
 .long 0
k_md:
 .long 0
k_rp:
 .long 0
k_rs:
 .long 0
k_re:
 .long 0
k_wa:
 .long 0
k_prev:
 .space 32
k_qwait:
 .long 0
k_nheld:
 .long 0
k_gwait:
 .long 0
k_gdep:
 .long 0
k_fsz:
 .long 0
k_t0:
 .long 0
k_t1:
 .long 0
k_t2:
 .long 0
k_t3:
 .long 0
k_t4:
 .long 0
k_dbg:
 .long 0
k_pdbg:
 .asciz "C:\\OM3MOD\\DEBUG.TXT"
k_plog:
 .asciz "C:\\OM3MOD\\SDLOAD.TXT"
k_pdat:
 .asciz "C:\\OM3MOD\\CADUCEUS.BIN"
k_pfull:
 .asciz "C:\\OM3MOD\\SDFULL.BIN"
k_rmode:
 .asciz "r"
k_wmode:
 .asciz "w"
k_s1:
 .asciz "Caduceus SD "
k_s1b:
 .asciz " ("
k_sfull:
 .asciz "full"
k_sload:
 .asciz "load only"
k_s2:
 .asciz "), start "
k_s3:
 .asciz ": hook at "
k_s4:
 .asciz " ms; all sections at "
k_s5:
 .asciz " ms; CORE.BIN opened at "
k_s6:
 .asciz " ms (try "
k_s7:
 .asciz "); CADUCEUS.BIN opened at "
k_s8:
 .asciz " ms; "
k_s9:
 .asciz " blocks, "
k_s10:
 .asciz " bytes in by "
k_s11:
 .asciz " ms ("
k_s12:
 .asciz " ms); patch list "
k_s13:
 .asciz " bytes; "
k_s14:
 .asciz "; done at "
k_s15:
 .asciz "waited "
k_s16:
 .asciz " ms for the shutter button to be released; "
k_s17:
 .asciz " ms for the GUI (stack "
k_s18:
 .asciz "); "
k_crlf:
 .asciz " ms\r\n"
k_eol:
 .asciz "\r\n"
k_r0:
 .asciz "hooks in"
k_r1:
 .asciz "no CADUCEUS.BIN: stock"
k_r2:
 .asciz "CADUCEUS.BIN too short: stock"
k_r3:
 .asciz "not a Caduceus file for firmware 1.1: stock"
k_r4:
 .asciz "bad block table: stock"
k_r5:
 .asciz "a block read short: stock"
k_r6:
 .asciz "a block's sum wrong after loading, block at "
k_r7:
 .asciz "no memory for the patch list: stock"
k_r8:
 .asciz "bad patch list: stock"
k_r9:
 .asciz "a camera byte is not stock 1.1, nothing written: stock; at "
k_r10:
 .asciz "?"
k_r11:
 .asciz "blocks in and checked, hooks not put in (load only): stock; memory test every 10 s"
k_r12:
 .asciz "the shutter button held for 60 s: hooks not put in, stock"
k_r13:
 .asciz "putting the hooks in (no \"hooks in\" line after this: the camera restarted then)"
k_hin:
 .asciz "  hooks in at "
k_p1:
 .asciz " (the start before: step "
k_p2:
 .asciz ", words "
k_p3:
 .asciz ", at "
k_p4:
 .asciz " ms; heartbeats "
k_p5:
 .asciz ", the last at "
k_p6:
 .asciz " us)"
k_p7:
 .asciz " ms; locked "
k_lk1:
 .asciz " (locked "
k_lk2:
 .asciz " us; settings re-filed "
k_lk3:
 .asciz ")"
k_c1:
 .asciz "  check "
k_c2:
 .asciz " at "
k_c3:
 .asciz " s: "
k_c4:
 .asciz "the blocks unchanged"
k_c5:
 .asciz "CHANGED: block at "
k_c6:
 .asciz "blocks changed so far: "
k_c7:
 .asciz ""
k_c8:
 .asciz ""
 .balign 4
fb_end:
