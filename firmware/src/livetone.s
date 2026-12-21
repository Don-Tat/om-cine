/* ------------------------------------------------------------------ live tone (#216): our tone tables through the
 * camera's own copier. The RGB gamma stage 0x60516ad9 copies the picture mode's curve into the job (0x605169a4, from
 * 0x60516c8d) only when the curve or the pass's mask C+60 changed; else the job keeps its tables. Two things here:
 * - The mark: .hook_gs runs only where the stage copies. It leaves the copied curve's address in the development
 *   function's frame (20,sp): that slot holds R+1941 (a byte, stored at 0x605196f4 each pass) and is never read. st_run
 *   bends the tables only with the mark there, so each copy is bent once and kept tables never again.
 * - The kept set: a live view build stores its finished tables per CPU, laid out as the camera's curve objects. The
 *   next copy of the same curve with the same look hands the copier those instead: the stock's own work, no bend.
 * Per CPU (0x8050), so no line is shared between the CPUs' caches: gs_hd + 128 cpu, and for CPUs 0 and 1 the data in
 * scratch RAM (GS_DATA, not loaded: written before gs_hd says valid). Others, and a build met halfway by another task,
 * take the plain way (copy, then st_run).
 *   gs_hd: +0 valid, +4 generation, +8 busy (bset), +12 the base curve, +16 its look (gs_look), +40 hits, +44 builds,
 *   +64 this pass's output O (lv_ref; gs_c clears it), +68 its look does something, +72 the look. */
 .set GS_RET, 0x60519702           /* the stage's return in the development function (its only caller) */
 .set GS_FRAME, 260 + 16           /* the stage's frame and its call's: (GS_FRAME,sp) its return address */
 .set GS_MARK, GS_FRAME + 20
 .set GS_MINB, 0x10000             /* a mark is an address, R+1941 a byte */
 .set GS_NCPU, 2
 .set GS_LOOK, 24                  /* a look's bytes */
 .set GS_HEAD, 640                 /* the second object's 16 B header: the copier reads its parameters (O+188, +192, +452) */
 .set GS_TABS, 3 * 640 + 16
 .set GS_CV, GS_TABS               /* after the set: the curves' work area (cv_set): blocks 192, pointers 12, look 24 */
 .set GS_CVPP, 192
 .set GS_CVLK, 204
 .set GS_STEP, GS_CV + 240
 .set GS_DATA, 0x6103ddc0          /* scratch RAM after dg_rix; build.py checks the place */
 .set GS_END, GS_DATA + GS_NCPU * GS_STEP

.section .hook_gs,"ax"
 jmp gs_g                          /* stock 0x60516c89: mov (16,sp),d0; mov (8,sp),d1; call 0x605169a4,[d2,d3,a2,a3],32 */
 .byte 0xcb,0xcb,0xcb,0xcb

.section .ext1,"ax"
gs_g:                              /* G8: jmp from .hook_gs (section 2), in the gamma stage's frame; gs_c is section 6 */
 mov (SEC_READY),d0
 and 0x20,d0
 beq 1f
 jmp gs_c
1:
 mov (16,sp),d0                    /* the stock instructions */
 mov (8,sp),d1
 call GS_COPY,[d2,d3,a2,a3],32
 jmp GS_BACK

.section .ext15,"ax"
/* gs_c <- gs_g: the stage's locals (8) / (12) / (16) the B / R / G curve, (20) R, (36) O, (44) C. Uses d0, d1, a0, a1;
 * past the key check also d2, a2, a3, which the stage's way for a COLOR job writes before it reads them (0x6051742a). */
gs_c:
 mov (12,sp),d1
 mov (16,sp),d0
 cmp d0,d1
 bne 8f                            /* not one curve three times: never ours */
 mov (8,sp),d0
 cmp d0,d1
 bne 8f
 mov (GS_FRAME,sp),d0
 cmp GS_RET,d0
 bne 8f
 mov d1,(GS_MARK,sp)
 mov (44,sp),a0
 mov (48,a0),d0
 cmp 11,d0
 beq 1f
 cmp 12,d0
 bne 8f
1:
 mov (20,sp),a1
 movhu (14,a1),d0                  /* a still: st_run builds it */
 cmp 0x1000,d0
 beq 8f
 movhu (10,a1),d0                  /* st_run's gates */
 cmp 11,d0
 beq 2f
 cmp 12,d0
 bne 8f
 movbu (1731,a1),d0
 cmp 0,d0
 bne 8f
2:
 call mx_photo,[],0
 cmp 0,d0
 beq 8f
 mov (0x8050),d0
 cmp GS_NCPU,d0
 bcc 8f
 mov d0,d2
 asl 7,d0
 mov gs_hd,a2
 add d0,a2
 mov (64,a2),d0                    /* lv_ref's look is this pass's? */
 mov (36,sp),d1
 cmp d1,d0
 bne 8f
 clr d0                            /* good for one pass: a pass lv_ref does not see must not find this look */
 mov d0,(64,a2)
 mov (68,a2),d0
 cmp 0,d0
 bne 3f
 mov d0,(GS_MARK,sp)               /* a look without a tone: the camera's curve as it is */
 bra 8f
3:
 mov (a2),d0
 cmp 0,d0
 beq 8f
 mov (4,a2),a3                     /* the generation, read before the key */
 mov (12,sp),d0
 mov (12,a2),d1
 cmp d1,d0
 bne 8f
 .irp o, 0, 4, 8, 12, 16, 20
 mov (72 + \o,a2),d0
 mov (16 + \o,a2),d1
 cmp d1,d0
 bne 8f
 .endr
 mov d2,d1
 mov GS_STEP,d0
 mul d0,d1
 add GS_DATA - 16,d1               /* a curve object: 64 fine entries at +16, 256 at +144 */
 mov d1,a1
 mov d1,d0
 add 16 + GS_HEAD,d0               /* its tables at 656, the third's at 1296 */
 add 16 + 1280,d1
 mov (36,sp),a0
 call GS_COPY,[d2,d3,a2,a3],32
 mov (a2),d0                       /* rewritten meanwhile by another task on this CPU: again, the plain way */
 cmp 0,d0
 beq 8f
 mov (4,a2),d0
 mov a3,d1
 cmp d1,d0
 bne 8f
 mov (0x8050),d0
 cmp d2,d0
 bne 8f
 clr d0
 mov d0,(GS_MARK,sp)
 mov (40,a2),d0
 inc d0
 mov d0,(40,a2)
 jmp GS_BACK
8:
 mov (36,sp),a0
 mov (12,sp),a1
 mov (16,sp),d0
 mov (8,sp),d1
 call GS_COPY,[d2,d3,a2,a3],32
 jmp GS_BACK

/* gs_look: `call gs_look,[d2,d3,a2,a3],20`, a2 = P, d0 = COLOR k (0..3), a1 = where to -> COLOR k's tone inputs in six
 * words (Tone Balance and the last curve value pair; split toning; the curves' other 16 bytes), d0 != 0 when a
 * strength or a curve point is set. The slot read in whole words (P is uncached). Uses d0, d1, a0. */
gs_look:
 mov a1,a3
 mov d0,d1
 asl 6,d1
 add d1,a2
 mov CV_ESZ,d1
 mul d1,d0
 mov cv_ram + CV_LV,a0
 add d0,a0
 mov (64,a2),d0                    /* slot +33 */
 lsr 8,d0
 and 0xff,d0
 movhu (16,a0),d2
 mov d2,d1
 asl 16,d1
 or d1,d0
 mov d0,(a3)
 mov (84,a2),d0                    /* slot +55 .. +58 */
 lsr 24,d0
 mov (88,a2),d1
 asl 8,d1
 or d1,d0
 mov d0,(4,a3)
 and 0xff00ff00,d0                 /* the two strengths */
 or d0,d2
 .irp o, 0, 4, 8, 12
 movhu (\o + 2,a0),d1
 asl 16,d1
 movhu (\o,a0),d0
 or d1,d0
 mov d0,(8 + \o,a3)
 or d0,d2
 .endr
 mov d2,d0
 ret [d2,d3,a2,a3],20

/* gs_own: `call gs_own,[d2],8` -> a0 = a work area for cv_set (GS_CV's layout), d0 = its gs_hd, held until
 * `clr d0; movbu d0,(8,hd)`; d0 0: the shared cv_pb (CPU 2 / 3, or this CPU's is held by a task we came in between). */
gs_own:
 mov (0x8050),d0
 cmp GS_NCPU,d0
 bcc 8f
 mov d0,d2
 asl 7,d0
 mov gs_hd,a0
 add d0,a0
 mov a0,d1
 add 8,a0
 mov 1,d0
 bset d0,(a0)
 bne 8f
 mov GS_STEP,d0
 mul d0,d2
 add GS_DATA + GS_CV,d2
 mov d2,a0
 mov d1,d0
 ret [d2],8
8:
 mov cv_pb,a0
 clr d0
 ret [d2],8

/* gs_put: `call gs_put,[d2,d3,a2,a3],28` (st_run, its area held), a0 = st_run's frame, a3 = O: O's finished tables are
 * this CPU's set now, when the look is still the one st_run read first. Locals (4) k, (8) P. Uses d0, d1, a0, a1. */
gs_put:
 mov (72,a0),a2                    /* gs_hd */
 mov (60,a0),d0
 mov d0,(4,sp)
 mov (88,a0),d0
 mov d0,(8,sp)
 mov (92,a0),d2                    /* the base curve: one of the firmware's own (a RAM one may change) */
 mov d2,d0
 and 3,d0
 bne 9f
 mov d2,d0
 add -0x60000000,d0
 cmp 0x00a00000,d0
 bcc 9f
 mov (68,a0),d3                    /* the area */
 clr d0
 mov d0,(a2)
 mov (4,a2),d0
 inc d0
 mov d0,(4,a2)
 mov d2,(12,a2)
 mov d3,a1
 add -GS_CV,a1                     /* the set: per channel 64 fine entries, then the 256 */
 mov a3,a0
 add 1252,a0
 mov 3,d2
1:
 add 512,a0
 mov 8,d1
2:
 .irp o, 0, 4, 8, 12
 mov (\o,a0),d0
 mov d0,(\o,a1)
 .endr
 add 16,a0
 add 16,a1
 add -1,d1
 bne 2b
 add -640,a0
 mov 32,d1
3:
 .irp o, 0, 4, 8, 12
 mov (\o,a0),d0
 mov d0,(\o,a1)
 .endr
 add 16,a0
 add 16,a1
 add -1,d1
 bne 3b
 add 128,a0
 cmp 3,d2
 bne 4f
 add 16,a1                        /* room for the second object's header */
4:
 add -1,d2
 bne 1b
 mov (12,a2),a0                   /* the base curve's header */
 mov d3,a1
 add GS_HEAD - GS_CV,a1
 .irp o, 0, 4, 8, 12
 mov (\o,a0),d0
 mov d0,(\o,a1)
 .endr
 mov a2,a3
 mov a3,a1
 add 16,a1
 mov (4,sp),d0
 mov (8,sp),a2
 call gs_look,[d2,d3,a2,a3],20
 mov d3,a0
 add GS_CVLK,a0
 .irp o, 0, 4, 8, 12, 16, 20
 mov (\o,a0),d0
 mov (16 + \o,a3),d1
 cmp d1,d0
 bne 9f                            /* changed while st_run worked: no set (the next pass builds again) */
 .endr
 mov (0x8050),d0
 asl 7,d0
 add gs_hd,d0
 mov a3,d1
 cmp d1,d0
 bne 9f
 mov (44,a3),d0
 inc d0
 mov d0,(44,a3)
 mov 1,d0
 mov d0,(a3)
9:
 ret [d2,d3,a2,a3],28

/* tw_go <- tone (section 5; behind tn_g's gate), in its frame ((32) lo, (36) cB, (40) cW, (44) K), a3 = O: the luminance
 * table with Blacks / Whites in O+3832, then t9. Each CPU keeps the last one it made: with the same four values and the
 * same 256 entries from the camera it is copied, else worked out. A table held by a task we came in between, CPU 2 / 3,
 * or an odd address: worked out, not kept. Uses d0..d3, a0..a3 (tone has them saved).
 *   tw_tab + 1088 cpu: +0 busy (bset), +4 valid, +8 the four values, +24 copies made, +32 the camera's table, +544 ours */
 .set TWT_STEP, 1088
 .set TWT_SRC, 32
 .set TWT_LEN, 512
tw_go:
 mov (3828,a3),a1
 mov a3,a0
 add 3832,a0
 mov a0,(3828,a3)                 /* O+3828 = O+3832 */
 mov (a3),d0
 and -65537,d0                    /* clear O+0 bit 16, as the stock tone step does */
 mov d0,(a3)
 mov 0,a2
 mov a0,d0
 mov a1,d1
 or d1,d0
 and 3,d0
 bne 3f
 mov (0x8050),d0
 cmp GS_NCPU,d0
 bcc 3f
 mov d0,d1
 asl 10,d0
 asl 6,d1
 add d1,d0
 add tw_tab,d0
 mov d0,a2
 mov 1,d0
 bset d0,(a2)
 beq 1f
 mov 0,a2
 bra 3f
1:
 mov a1,d3                        /* d3 = the camera's table */
 mov (4,a2),d0
 cmp 0,d0
 beq 2f
 .irp o, 0, 4, 8, 12
 mov (32 + \o,sp),d0
 mov (8 + \o,a2),d1
 cmp d1,d0
 bne 2f
 .endr
 mov a2,a3
 add TWT_SRC,a3
 mov TWT_LEN / 16,d2
11:
 .irp o, 0, 4, 8, 12
 mov (\o,a1),d0
 mov (\o,a3),d1
 cmp d1,d0
 bne 2f
 .endr
 add 16,a1
 add 16,a3
 add -1,d2
 bne 11b
 mov TWT_LEN / 16,d2               /* a3 = ours */
12:
 .irp o, 0, 4, 8, 12
 mov (\o,a3),d0
 mov d0,(\o,a0)
 .endr
 add 16,a0
 add 16,a3
 add -1,d2
 bne 12b
 mov (24,a2),d0
 inc d0
 mov d0,(24,a2)
 bra 8f
2:                                /* not this one: the camera's table to O and to the kept copy */
 clr d0
 mov d0,(4,a2)
 mov d3,a1
 mov a2,a3
 add TWT_SRC,a3
 mov TWT_LEN / 16,d2
21:
 .irp o, 0, 4, 8, 12
 mov (\o,a1),d0
 mov d0,(\o,a0)
 mov d0,(\o,a3)
 .endr
 add 16,a0
 add 16,a1
 add 16,a3
 add -1,d2
 bne 21b
 add -TWT_LEN,a0
 bra 5f
3:
 cmp a0,a1
 beq 5f
 clr d1
4:
 movhu (d1,a1),d0
 movhu d0,(d1,a0)
 add 2,d1
 cmp TWT_LEN,d1
 bne 4b
5:
 mov a0,a1
 add TWT_LEN,a1
 clr d3                           /* running max */
10:
 movhu (a0),d0
 cmp 1023,d0
 bls 11f
 mov 1023,d0
11:
 mov 1023,d1                      /* toe crush: y -= cB * ((t*t>>10)*t>>10) >> 10, t = 1023 - y */
 sub d0,d1
 mov d1,d2
 mul d1,d2
 lsr 10,d2
 mul d1,d2
 lsr 10,d2
 mov (36,sp),d1
 mul d1,d2
 lsr 10,d2
 sub d2,d0
 bge 12f
 clr d0
12:
 mov d0,d2                        /* shoulder push: y += cW * ((y*y>>10)*y>>10) >> 10 */
 mul d0,d2
 lsr 10,d2
 mul d0,d2
 lsr 10,d2
 mov (40,sp),d1
 mul d1,d2
 lsr 10,d2
 add d2,d0
 cmp 1023,d0
 bls 13f
 mov 1023,d0
13:
 mov (44,sp),d1                   /* y = lo + (y*K + 0xFFFFF) >> 20 */
 mul d1,d0
 add 1048575,d0
 lsr 20,d0
 mov (32,sp),d1
 add d1,d0
 cmp d3,d0                        /* running max */
 bcc 14f
 mov d3,d0
14:
 mov d0,d3
 movhu d0,(a0)
 add 2,a0
 cmp a1,a0
 bne 10b
 cmp 0,a2
 beq 9f
 add -TWT_LEN,a0                   /* keep it (a3 = the kept one's place) */
 mov TWT_LEN / 16,d2
7:
 .irp o, 0, 4, 8, 12
 mov (\o,a0),d0
 mov d0,(\o,a3)
 .endr
 add 16,a0
 add 16,a3
 add -1,d2
 bne 7b
 .irp o, 0, 4, 8, 12
 mov (32 + \o,sp),d0
 mov d0,(8 + \o,a2)
 .endr
 mov 1,d0
 mov d0,(4,a2)
8:
 clr d0
 movbu d0,(a2)
9:
 jmp t9

 .balign 64                       /* lv_ref's (colourmix.inc), only through the uncached alias: lines of their own */
lv_tab:                           /* LV_N x {output O, its fingerprint} */
 .space 8 * LV_N
lv_n:                             /* passes given the tone bit (a count, for om-emu) */
 .long 0
lv_rr:                            /* the entry a new output takes */
 .byte 0
 .balign 64
tw_tab:
 .space GS_NCPU * TWT_STEP
gs_hd:
 .space 4 * 128
