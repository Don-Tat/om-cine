/* E147 1.1 emulator experiment. Link .dial_site at 0x6109355f and
 * .dial_code in verified code space. Resolve the stock continuations and
 * Caduceus symbols against the exact image used in the experiment. */

.section .dial_site,"ax"
 jmp dial_reapply
 nop
 nop
 nop

.section .dial_code,"ax"
dial_reapply:
 add -24,sp
 mov d0,(4,sp)
 mov d1,(8,sp)
 mov d3,(12,sp)
 mov a0,(16,sp)
 mov a1,(20,sp)
 movbu (movie_switch),d1
 cmp 1,d1
 bne write_family
 cmp 898,d2
 bne color_family
 cmp d2,d0
 beq keep_family
 bra write_family

color_family:
 /* Same physical position, with COLOR active and still assigned there. */
 cmp 901,d0
 bne write_family
 movbu (cad_position),d3
 cmp 4,d3
 bcc write_family
 mov cad_families,a0
 mov d3,d1
 asl2 d1
 add d1,a0
 mov (a0),d1
 cmp d2,d1
 bne write_family
 call cad_mode,[d2,d3],12
 cmp 2,d0
 beq keep_family

write_family:
 mov (4,sp),d0
 mov (8,sp),d1
 mov (12,sp),d3
 mov (16,sp),a0
 mov (20,sp),a1
 add 24,sp
 cmp d2,d0
 call stock_dial_check,[d2,d3,a2],40
 jmp stock_after_check

keep_family:
 mov (4,sp),d0
 mov (8,sp),d1
 mov (12,sp),d3
 mov (16,sp),a0
 mov (20,sp),a1
 add 24,sp
 cmp d2,d0
 jmp stock_same_family
