/* ================================================================== full-colour bars (feature/hsl-swatches)
 * The H / S / L and Split toning bars' sliders, each a gradient through its 11 steps' colours (each at its step's
 * middle; owner: "more in line with Lightroom"), painted by the camera's graphics engine (OpenVG) on Picture Mode's
 * view (the 928 x 600 surface the colour wheel is drawn on), under the guide's band: the bars' pictures (card/mkhbar.py)
 * leave a window (index 127, see-through) over each slider. The swatch is palette 62's entry HB_SLOT0 (hv_sw), so it
 * changes with the picture: INFO on the Split toning row sends the view no redraw (om-emu, 2026-12-14). The colours:
 * LookLab's camera model (card/mkhbar.py hsl_colours), Lightroom's split toning sliders (card/mkstwheel.py
 * split_colours); the tables hv_* in bars.inc.
 *
 * CPU 0 (hb_rd, st_rd; om-emu: before the camera sends the view's UPDATE, on every step) writes the stops into the
 * array not published (hv_sa / hv_sb; 3 sliders x 11 x {offset, R, G, B, A}, floats; mkhbar.hv_body), then publishes
 * through the uncached alias: +8 the array, +4 the stream buffer it goes with, +0 the kind (0 nothing, 1 H / S / L, 2
 * Split toning, 3 its Balance step; pg_rd's pages 0). CPU 1 (C3D_MAIN) paints them at the end of command 13's renderer, before its frame
 * swap, when the guide shows that buffer. */
.section .ext15,"ax"
 .set HV_UC, 0x40000000           /* cached -> uncached alias */
 .equ HV_DIM, 0x3ecccccd          /* 0.4: the wheel's alpha on Balance */
 .set HV_SLEN, 4 * 5 * HV_NB      /* a slider's stops */
 .balign 4
hv_buf:
 .long 0, 0, 0
hv_style:                         /* bz_evq's answer at the bar's last new picture (hv_pub): 1 = viewfinder Styles 1 / 2, */
 .long 0                          /* whose windows are at the rear screen's places on the view (camera, 2026-12-15) */
hv_sa:
 .space 3 * HV_SLEN
hv_sb:
 .space 3 * HV_SLEN
hv_seg:                           /* a rectangle: MOVE_TO_ABS, 3 x LINE_TO_ABS, CLOSE_PATH */
 .byte 2, 4, 4, 4, 0
 .balign 2

/* HV_NEXT: the stops' array not published (uncached) -> (4,sp) where and (28,sp) its start. Uses d0, d1. */
 .macro HV_NEXT
 mov (hv_buf + 8 + HV_UC),d1
 mov hv_sa + HV_UC,d0
 cmp d0,d1
 bne 81f
 mov hv_sb + HV_UC,d0
81:
 mov d0,(4,sp)
 mov d0,(28,sp)
 .endm

/* HV_PUT: d0 = a step's colour, (8,sp) the step -> its stop at (4,sp), which moves on. Uses d1, a0, a1. */
 .macro HV_PUT
 mov (4,sp),a0
 mov (8,sp),d1
 call hv_put,[d2],8
 mov a0,(4,sp)
 .endm

/* hv_put: `call hv_put,[d2],8`, d0 = RGBA, d1 = the step (0..10), a0 = where -> {offset, R, G, B, 1.0} as floats
 * there, a0 past them. Uses d1, a1. */
 .macro HV_CH sh, at
 mov d2,d1
 lsr \sh,d1
 and 255,d1
 asl 2,d1
 add hv_f255,d1
 mov d1,a1
 mov (a1),d1
 mov d1,(\at,a0)
 .endm
hv_put:
 mov d0,d2
 asl 2,d1
 add hv_stop,d1
 mov d1,a1
 mov (a1),d1
 mov d1,(a0)
 HV_CH 24, 4
 HV_CH 16, 8
 HV_CH 8, 12
 mov 0x3f800000,d1
 mov d1,(16,a0)
 add 20,a0
 ret [d2],8

/* d1 = the Saturation index of hv_hsl's frame, HV_SMIN or more (card/mkhbar.py S_SHOWN_MIN) */
.macro HV_SHOWN_S
 mov (16,sp),d1
 cmp HV_SMIN,d1
 bge 99f
 mov HV_SMIN,d1
99:
.endm

/* hv_hsl: `call hv_hsl,[d2,d3,a2,a3],48` after hb_rd's join: hb_val's colours (the swatch, then H, S, L's steps) ->
 * hv_sw, hv_buf, kind 1. Locals: (4) where, (8) the step, (12) h + 5, (16) s + 5, (20) l + 5, (24) the slice, (28) the
 * array. */
hv_hsl:
 HV_NEXT
 movbu (hb_val),d0
 extb d0
 add 5,d0
 mov d0,(12,sp)
 movbu (hb_val + 1),d0
 extb d0
 add 5,d0
 mov d0,(16,sp)
 movbu (hb_val + 2),d0
 extb d0
 add 5,d0
 mov d0,(20,sp)
 movbu (hb_val + 4),d0
 mov d0,(24,sp)
 mov (12,sp),d0                   /* the swatch */
 mov (16,sp),d1
 mov (20,sp),a0
 mov (24,sp),a1
 call hv_pix,[d2,d3],12
 call hv_sw,[d2,d3,a2,a3],20
 clr d0
1:                                /* H: v, s, l */
 mov d0,(8,sp)
 HV_SHOWN_S
 mov (20,sp),a0
 mov (24,sp),a1
 call hv_pix,[d2,d3],12
 HV_PUT
 mov (8,sp),d0
 inc d0
 cmp 11,d0
 bne 1b
 clr d0
2:                                /* S: h, v, l */
 mov d0,(8,sp)
 mov d0,d1
 mov (12,sp),d0
 mov (20,sp),a0
 mov (24,sp),a1
 call hv_pix,[d2,d3],12
 HV_PUT
 mov (8,sp),d0
 inc d0
 cmp 11,d0
 bne 2b
 clr d0
3:                                /* L: h, s, v */
 mov d0,(8,sp)
 mov d0,a0
 mov (12,sp),d0
 HV_SHOWN_S
 mov (24,sp),a1
 call hv_pix,[d2,d3],12
 HV_PUT
 mov (8,sp),d0
 inc d0
 cmp 11,d0
 bne 3b
 mov 1,d1
 bra hv_pub

/* hv_pub: d1 = the kind (hv_hsl / hv_split's end, their frame): the array ((28,sp)), hb_cur, then the kind */
hv_pub:
 mov d1,d3                        /* d3 is restored by the ret */
 calls bz_evq
 mov d0,(hv_style + HV_UC)
 mov (28,sp),d0
 mov d0,(hv_buf + 8 + HV_UC)
 mov (hb_cur),d0
 mov d0,(hv_buf + 4 + HV_UC)
 mov d3,(hv_buf + HV_UC)
 ret [d2,d3,a2,a3],48

/* hv_sw: `call hv_sw,[d2,d3,a2,a3],20`, d0 = RGBA: the swatch's colour into palette 62's entry HB_SLOT0, in its table
 * (0x614a67f0, so the camera's own palette loads keep it) and on the screen through GPISetPalette (the call every GUI
 * palette load ends in: calls; a0 = a GUI layer, its (72) -> the layer number 1; d0 = the first entry, d1 = how many,
 * a1 = the colours), as rowpages.s pg_spal. Uses d0, d1, a0, a1, mdr. */
hv_sw:
 lsr 8,d0
 or 0xff000000,d0
 mov d0,(HB_PALT)
 mov HB_SLOT0,d0
 mov 1,d1
 mov hb_lobj,a0
 mov HB_PALT,a1
 calls gpi_setpal
 mov 1,d0                         /* the swatch beside "Color" in the same entry */
 call hv_top,[d2,d3,a2],16
 ret [d2,d3,a2,a3],20

/* hv_top: `call hv_top,[d2,d3,a2],16`, d0 = 1: our picture (wl_tab's XL_SW, mkhbar.top_swatch: the colour is entry
 * HB_SLOT0) in the camera's 6 pictures of the swatch beside "Color" (one per two colours, so never the bar's colour), 0:
 * the camera's back. As sp_mark: only a descriptor of that kind and size that holds the camera's picture or ours, and
 * our pictures in the heap. From hv_sw (each new bar) and hb_gsel (every page change, the editor's opening, ed_trig).
 * Uses d0, d1, a0, a1. */
.set TSW_D, 0xa4cf6ac4            /* the first descriptor; each one's stream is the TSW_S bytes before it */
.set TSW_S, 260
.set TSW_N, 6
hv_top:
 mov d0,d3
 mov (wl_blk),a1
 cmp 0,a1
 beq 9f
 mov TSW_D,a2
 mov TSW_N,d2
1:
 mov (a2),d0                      /* kind 14, width 30 */
 cmp 0x001e000e,d0
 bne 3f
 mov (4,a2),d0                    /* height 30, 8 */
 cmp 0x0008001e,d0
 bne 3f
 mov (XL_SW,a1),d1                /* ours */
 add a1,d1
 mov a2,a0                        /* the camera's */
 add -TSW_S,a0
 mov (16,a2),d0
 cmp d1,d0
 beq 2f
 cmp a0,d0
 bne 3f
2:
 mov TSW_S,d0
 cmp 0,d3
 beq 4f
 mov (XL_SW + 4,a1),d0
 mov d1,a0
4:
 mov d0,(12,a2)
 mov a0,(16,a2)
3:
 add TSW_S + 24,a2
 add -1,d2
 bne 1b
9:
 ret [d2,d3,a2],16

/* hv_pix: `call hv_pix,[d2,d3],12`, d0 = h + 5, d1 = s + 5, a0 = l + 5, a1 = the slice -> d0 = the colour, RGBA:
 * hv_s[slice][h][s] + hv_dy[slice][l] per channel, 0..255 (mkhbar.rgba). Uses d1, a0, a1, mdr. */
hv_pix:
 mov a1,d2
 mov 121,d3
 mul d3,d2
 mov 11,d3
 mul d3,d0
 add d0,d2
 add d1,d2                        /* d2 = slice * 121 + h * 11 + s */
 mov a1,d1
 mov 11,d3
 mul d3,d1
 add a0,d1
 asl 1,d1
 add hv_dy,d1
 mov d1,a0
 movhu (a0),d3
 exth d3                          /* d3 = the Luminance change */
 mov d2,d0
 asl 1,d0
 mov d0,d1
 asl 1,d1
 add d1,d0
 add hv_s,d0
 mov d0,a0
 clr d1
 mov 3,d2
1:
 movhu (a0),d0
 exth d0
 add d3,d0
 cmp 0,d0
 bge 2f
 clr d0
2:
 cmp 255,d0
 ble 3f
 mov 255,d0
3:
 asl 8,d1
 or d0,d1
 add 2,a0
 add -1,d2
 bne 1b
 asl 8,d1
 or 0xff,d1
 mov d1,d0
 ret [d2,d3],12

/* hv_split: `call hv_split,[d2,d3,a2,a3],48` after st_rd's join: the Split toning bar's colours (mkstwheel.split_colours:
 * the swatch the colour the dials are on, S grey -> the Shadows tint, B the Shadows tint -> the Highlights tint, H grey -> the
 * Highlights tint; st_v's colours, ST_NONE grey) -> hv_sw, hv_buf, kind 2. Locals: (4) where, (8) the step, (12) /
 * (16) the Shadows / Highlights tint, (20) grey, (24) the swatch, (28) the array. */
 .macro HV_TINT at                /* d0 = a colour (0..ST_NONE; anything else: ST_NONE) -> its tint at (at,sp) */
 cmp ST_NONE,d0
 bls 82f
 mov ST_NONE,d0
82:
 asl 2,d0
 add hv_tint,d0
 mov d0,a0
 mov (a0),d0
 mov d0,(\at,sp)
 .endm
hv_split:
 HV_NEXT
 movbu (st_v),d0
 HV_TINT 12
 movbu (st_v + 1),d0
 HV_TINT 16
 mov ST_NONE,d0
 HV_TINT 20
 mov (20,sp),d0                   /* the swatch: the colour the dials are on (Balance: grey) */
 movbu (st_v + 2),d1
 cmp 2,d1
 beq 1f
 movbu (st_v + 3),d0
 HV_TINT 24
1:
 call hv_sw,[d2,d3,a2,a3],20
 clr d0
1:                                /* S: grey -> the Shadows tint */
 mov d0,(8,sp)
 mov d0,a0
 mov (20,sp),d0
 mov (12,sp),d1
 call hv_mix,[d2,d3],24
 HV_PUT
 mov (8,sp),d0
 inc d0
 cmp 11,d0
 bne 1b
 clr d0
2:                                /* B: the Shadows tint -> the Highlights tint */
 mov d0,(8,sp)
 mov d0,a0
 mov (12,sp),d0
 mov (16,sp),d1
 call hv_mix,[d2,d3],24
 HV_PUT
 mov (8,sp),d0
 inc d0
 cmp 11,d0
 bne 2b
 clr d0
3:                                /* H: grey -> the Highlights tint */
 mov d0,(8,sp)
 mov d0,a0
 mov (20,sp),d0
 mov (16,sp),d1
 call hv_mix,[d2,d3],24
 HV_PUT
 mov (8,sp),d0
 inc d0
 cmp 11,d0
 bne 3b
 mov 2,d1
 movbu (st_v + 2),d0
 cmp 2,d0
 bne 4f
 mov 3,d1                         /* Balance: the wheel dimmed (hv_bg) */
4:
 bra hv_pub

/* hv_mix: `call hv_mix,[d2,d3],24`, d0 = RGBA a, d1 = RGBA b, a0 = the step n (0..10) -> d0 = a + (b - a) n / 10 per
 * channel, RGBA (mkstwheel.mix). Locals: (4) n, (8) the colour, (12) a's channel. Uses d1, a0, mdr. */
 .macro HV_MX sh
 mov d2,d0
 lsr \sh,d0
 and 255,d0
 mov d0,(12,sp)
 mov d3,d1
 lsr \sh,d1
 and 255,d1
 sub d0,d1
 mov (4,sp),d0
 mul d0,d1
 mov HV_TENTH,d0
 mul d0,d1
 add 32768,d1
 asr 16,d1
 mov (12,sp),d0
 add d1,d0
 mov (8,sp),d1
 asl 8,d1
 or d0,d1
 mov d1,(8,sp)
 .endm
hv_mix:
 mov d0,d2
 mov d1,d3
 mov a0,(4,sp)
 clr d0
 mov d0,(8,sp)
 HV_MX 24
 HV_MX 16
 HV_MX 8
 mov (8,sp),d0
 asl 8,d0
 or 0xff,d0
 ret [d2,d3],24

/* hv_off: `call hv_off,[],0`: nothing to paint (pg_rd's page). Uses d0. */
hv_off:
 clr d0
 mov d0,(hv_buf + HV_UC)
 retf [],0

/* hv_c13 <- the hook at 0x61050bbb: command 13's renderer (CPU 1, C3D_MAIN; the colour wheel), after all of its
 * drawing, just before its frame swap (stock: call 0x610502fc,[],16, then ret [a2,a3],28 at 0x61050bc0). The sliders'
 * gradients when the guide shows the buffer they were published with, then the swap and the stock return. d0..a1 are
 * not read after the swap. The renderer sets its own state at each frame's start (0x61050b66..: the clear colour,
 * vgClear, MATRIX_MODE). */
hv_c13:
 mov (hv_buf + HV_UC),d0
 cmp 0,d0
 beq 9f
 mov (hv_buf + 4 + HV_UC),d0
 mov (GDESC + 16),d1
 cmp d0,d1
 bne 9f
 call hv_draw,[d2,d3,a2,a3],20
9:
 call cc_swap,[],16
 ret [a2,a3],28

/* hv_draw: `call hv_draw,[d2,d3,a2,a3],20` (CPU 1): each slider's rectangle (hv_xy) filled with its gradient (hv_grad,
 * the published stops, read once). VG_MATRIX_MODE 0x1100: FILL_PAINT_TO_USER 0x1402 and PATH_USER_TO_SURFACE 0x1400,
 * both identity (the surface's pixels). d2 the stops, d3 the rectangle, a2 the gradient. */
hv_draw:
 mov 0x1100,d0
 mov 0x1402,d1
 call vg_seti,[d2,d3],12
 call vg_ident,[],4
 mov 0x1100,d0
 mov 0x1400,d1
 call vg_seti,[d2,d3],12
 call vg_ident,[],4
 mov (hv_buf + 8 + HV_UC),d2
 call hv_view,[],0
 mov HV_N,a3
1:
 mov d2,d0
 mov a2,d1
 mov d3,a1
 call hv_grd,[d2,d3,a2,a3],56
 add HV_SLEN,d2
 add 16,d3
 add 16,a2
 add -1,a3
 bne 1b
 ret [d2,d3,a2,a3],20

/* hv_view: `call hv_view,[],0` -> d3 = the rectangles, a2 = the gradients' ends, for the display being drawn: the
 * viewfinder's picture sits 50 px left of the rear screen's (mkhbar.VIEW_XF), its tables after the rear's; at Styles
 * 1 / 2 (hv_style) the rear's. Uses d0. */
hv_view:
 mov hv_xy,d3
 mov hv_grad,a2
 mov (DISP_DEVS),d0
 and DISP_EVF,d0
 beq 9f
 mov (hv_style + HV_UC),d0
 cmp 1,d0
 beq 9f                           /* Styles 1 / 2: the rear screen's */
 add 16 * HV_N,d3
 add 16 * HV_N,a2
9:
 retf [],0

/* hv_grd: `call hv_grd,[d2,d3,a2,a3],56` (CPU 1; as frblock.s fb_one): d0 the stops (HV_NB x 5 floats), d1 the
 * gradient's x0, y0, x1, y1 (floats), a1 the rectangle (hv_seg's 5 segments, S_16 quarter pixels): a path and a paint,
 * filled, destroyed (a failed create: nothing drawn). Arguments as the firmware's own calls (0x61051715 / 24): whole numbers d0, d1, pointers a0, a1,
 * then the free registers. VG_PAINT_TYPE 0x1a00 = LINEAR_GRADIENT 0x1b01, VG_PAINT_LINEAR_GRADIENT 0x1a04 (4 floats),
 * VG_PAINT_COLOR_RAMP_STOPS 0x1a03 (5 floats a stop); spread PAD (the default). Locals (4..12) vgCreatePath's stack
 * arguments, (16) the stops, (20) the gradient, (28) the rectangle, (32) the path, (36) the paint */
hv_grd:
 mov d0,(16,sp)
 mov d1,(20,sp)
 mov a1,(28,sp)
 clr d0
 mov d0,(4,sp)
 mov d0,(8,sp)
 mov 0xfff,d0                     /* VG_PATH_CAPABILITY_ALL */
 mov d0,(12,sp)
 clr d0
 mov 1,d1                         /* VG_PATH_DATATYPE_S_16, scale 0.25 */
 mov 0x3e800000,a0
 mov 0,a1
 call vg_cpath,[d2,d3,a2,a3],40
 cmp 0,d0                         /* VG_INVALID_HANDLE (out of memory): nothing */
 beq 9f
 mov d0,(32,sp)
 mov 5,d1
 mov hv_seg,a0
 mov (28,sp),a1
 call vg_append,[d2,d3,a2,a3],28
 call vg_cpaint,[d2],8
 cmp 0,d0
 beq 8f
 mov d0,(36,sp)
 mov 0x1a00,d1
 mov 0x1b01,a0
 call vg_setpi,[d2,d3,a2],28
 mov (36,sp),d0
 mov 0x1a04,d1
 mov (20,sp),a0
 mov 4,a1
 call vg_setpfv,[d2,d3,a2,a3],32
 mov (36,sp),d0
 mov 0x1a03,d1
 mov (16,sp),a0
 mov 5 * HV_NB,a1
 call vg_setpfv,[d2,d3,a2,a3],32
 mov (36,sp),d0
 mov 2,d1                         /* VG_FILL_PATH */
 call vg_setpaint,[d2,d3],12
 mov (32,sp),d0
 mov 2,d1
 call vg_draw,[d2,d3,a2],20
 mov (36,sp),d0
 call vg_dpaint,[d2],8
8:
 mov (32,sp),d0
 call vg_dpath,[d2,d3,a2,a3],28
9:
 ret [d2,d3,a2,a3],56

/* hv_bg <- command 13's wheel drawing (0x61050dcf, `call vg_seti,[d2,d3],12`: the first call after the wheel's
 * background picture, sprite 350; d0, d1 vgSeti's). Split toning's Balance step: the background alone, at HV_DIM
 * (VG_BLEND_MODE 0x1104 = DST_IN 0x2004 over the whole 928 x 600 surface, then SRC_OVER 0x2001 again), and on to the
 * drawing's epilogue (0x61051122), past the colours' shape, dots and lines. Else vgSeti, as stock. */
hv_bg:
 mov (hv_buf + HV_UC),d2
 cmp 3,d2
 bne 9f
 mov (hv_buf + 4 + HV_UC),d2
 mov (GDESC + 16),d3
 cmp d2,d3
 bne 9f
 add 12,sp                        /* this call's frame: the renderer's own from here */
 mov 0x1100,d0
 mov 0x1402,d1
 call vg_seti,[d2,d3],12
 call vg_ident,[],4
 mov 0x1100,d0
 mov 0x1400,d1
 call vg_seti,[d2,d3],12
 call vg_ident,[],4
 mov 0x1104,d0
 mov 0x2004,d1
 call vg_seti,[d2,d3],12
 mov hv_dim,d0
 mov hv_grad,d1
 mov hv_all,a1
 call hv_grd,[d2,d3,a2,a3],56
 mov 0x1104,d0
 mov 0x2001,d1
 call vg_seti,[d2,d3],12
 jmp c3d_wheel_end
9:
 jmp vg_seti

hv_all:                           /* 0, 0 .. 928, 600 in S_16 quarter pixels, as hv_xy's rectangles */
 .short 0, 0, 3712, 0, 3712, 2400, 0, 2400
 .balign 4
hv_dim:                           /* HV_NB stops, all one alpha */
 .irp at, 0.0, 0.1, 0.2, 0.3, 0.4, 0.5, 0.6, 0.7, 0.8, 0.9, 1.0
 .float \at, 0.0, 0.0, 0.0
 .long HV_DIM
 .endr

.section .hook_hvb,"ax"
 call hv_bg,[d2,d3],12            /* stock 0x61050dcf: call vg_seti,[d2,d3],12 (7 B) */
.section .hook_hv,"ax"
 jmp hv_c13                       /* stock 0x61050bbb: call 0x610502fc,[],16 (5 B) */
