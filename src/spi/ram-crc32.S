/* SPDX-License-Identifier: GPL-2.0-or-later */
/* Returning AArch64 diagnostic for the vendor console without crc32/hash.
 * Disable caches/MMU in U-Boot before running. No stack or peripheral access.
 * Parameters at 0x22010000: result (u32), source address (u32), size (u32).
 * Uses only caller-saved x0-x7; preserves x18 (U-Boot gd), x19-x30 and SP.
 * Reflected IEEE CRC32, initial/final XOR 0xffffffff; no CPU extensions needed.
 */
.text
.globl _start
_start:
    mov x7, #0x22010000
    ldr w0, [x7, #4]
    ldr w1, [x7, #8]
    mov w2, #-1
    movz w3, #0x8320
    movk w3, #0xedb8, lsl #16
    cbz w1, 4f
1:  ldrb w4, [x0], #1
    eor w2, w2, w4
    mov w5, #8
2:  and w6, w2, #1
    lsr w2, w2, #1
    cbz w6, 3f
    eor w2, w2, w3
3:  subs w5, w5, #1
    b.ne 2b
    subs w1, w1, #1
    b.ne 1b
4:  mvn w2, w2
    str w2, [x7]
    mov x0, #0
    ret
