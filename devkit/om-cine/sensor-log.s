/* E147 1.1 sensor lookup and pinned Caduceus CADLOG writer. */
.set RING_SLOTS, 16
.set RING_MASK, RING_SLOTS - 1
.set LINE_BYTES, 40
.set REPORT_BYTES, 9216
.set SECTION_READY, 0xa32de58c
.set ring_uncached, sensor_ring + 0x40000000

.section .sensor_site,"ax"
 jmp sensor_publish
 nop

.section .sensor_entry,"ax"
sensor_publish:
 mov d0,(60,a0)                   /* the stock result store */
 mov psw,d3
 mov d1,d2
 mov (SECTION_READY),d1
 btst 32,d1                      /* the ring is in section 6 */
 beq sensor_return
 add -8,sp
 mov a1,(4,sp)
 mov (a3),a1
 mov (a1),a3                     /* primary may be absent */
 mov ring_uncached,a2
 mov (a2),d1
 inc d1
 mov d1,(0,sp)
 and RING_MASK,d1
 asl 4,d1
 add d1,a2
 add 64,a2
 clr d1
 mov d1,(a2)                     /* invalidate before replacing the payload */
 mov (a0),d1
 mov d1,(4,a2)
 movhu (20,a0),d1
 movhu d1,(8,a2)
 cmp 0,a3
 beq sensor_no_primary
 movhu (44,a3),d1
 bra sensor_flag
sensor_no_primary:
 mov 65535,d1
sensor_flag:
 movhu d1,(10,a2)
 mov d0,(12,a2)
 mov (0,sp),d1
 asl 1,d1
 or 1,d1
 mov d1,(a2)
 mov (0,sp),d1
 mov d1,(ring_uncached)
 mov (4,sp),a1
 add 8,sp
sensor_return:
 mov d2,d1
 mov d3,psw
 ret [d2,d3,a2,a3],20

/* Number of bytes allocated for the CADLOG worker's private copy. */
.section .sensor_alloc,"ax"
 .long REPORT_BYTES + RING_SLOTS * LINE_BYTES

.section .sensor_writer_site,"ax"
 call sensor_append,[d2,d3,a2,a3],40

.section .sensor_writer,"ax"
sensor_append:
 mov a0,(4,sp)                   /* report base */
 mov a1,(8,sp)                   /* file handle */
 mov a0,a3
 add REPORT_BYTES,a3
 mov (ring_uncached),d2
 add -RING_MASK,d2               /* oldest possible sequence */
 mov RING_SLOTS,d3
sensor_read:
 mov d2,d0
 and RING_MASK,d0
 asl 4,d0
 mov ring_uncached + 64,a2
 add d0,a2
 mov d2,d1
 asl 1,d1
 or 1,d1
 mov (a2),d0
 cmp d1,d0
 bne sensor_next
 mov (4,a2),d0
 mov d0,(12,sp)
 mov (8,a2),d0
 mov d0,(16,sp)
 mov (12,a2),d0
 mov d0,(20,sp)
 mov (a2),d0
 cmp d1,d0
 bne sensor_next
 mov 'S',d0
 movbu d0,(a3)
 inc a3
 call sensor_space,[],0
 mov d2,d0
 mov 8,d1
 call sensor_hex,[],0
 call sensor_space,[],0
 mov (12,sp),d0
 mov 8,d1
 call sensor_hex,[],0
 call sensor_space,[],0
 mov (16,sp),d0
 asl 16,d0
 mov 4,d1
 call sensor_hex,[],0
 call sensor_space,[],0
 mov (16,sp),d0
 and 0xffff0000,d0
 mov 4,d1
 call sensor_hex,[],0
 call sensor_space,[],0
 mov (20,sp),d0
 mov 8,d1
 call sensor_hex,[],0
 mov 13,d0
 movbu d0,(a3)
 mov 10,d0
 movbu d0,(1,a3)
 add 2,a3
sensor_next:
 inc d2
 add -1,d3
 bne sensor_read
 /* Stock fopen("w") can leave a longer file's tail. Always rewrite this
  * build's full report, including the unused part of the extra space. */
 mov (4,sp),a0
 mov a0,a2
 add REPORT_BYTES + RING_SLOTS * LINE_BYTES,a2
 mov ' ',d0
sensor_pad:
 cmp a2,a3
 beq sensor_write
 movbu d0,(a3)
 inc a3
 bra sensor_pad
sensor_write:
 mov (8,sp),a1
 mov REPORT_BYTES + RING_SLOTS * LINE_BYTES,d1
 mov 1,d0
 call stock_fwrite,[d2,d3,a2,a3],24
 ret [d2,d3,a2,a3],40

sensor_hex:
 mov d1,a1
sensor_digit:
 mov d0,d1
 lsr 28,d1
 add '0',d1
 cmp '9',d1
 bls sensor_decimal
 add 7,d1
sensor_decimal:
 movbu d1,(a3)
 inc a3
 asl 4,d0
 add -1,a1
 bne sensor_digit
 retf [],0

sensor_space:
 mov ' ',d0
 movbu d0,(a3)
 inc a3
 retf [],0

/* Whole cache lines, accessed only through their uncached addresses. */
.section .sensor_ring,"aw"
sensor_ring:
 .space 64 + RING_SLOTS * 16, 0
