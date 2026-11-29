/* SPDX-License-Identifier: GPL-2.0-or-later */
/* Diagnostic RAM trampoline: caches/MMU must be disabled by the old U-Boot.
 * No stack, peripherals or flash accesses. The running vendor loader stays
 * intact until the CPU has entered this trampoline at 0x21000000.
 * payload_size comes from the verified u-boot.bin; no rounded-up copy.
 */
.text
.globl _start
_start:
    msr daifset, #15
    mov x0, #0x20000000
    mov x1, #0x00100000
    movz x2, #(payload_size & 0xffff)
    movk x2, #((payload_size >> 16) & 0xffff), lsl #16
1:  ldrb w3, [x0], #1
    strb w3, [x1], #1
    subs x2, x2, #1
    b.ne 1b
    dsb sy
    ic iallu
    dsb sy
    isb
    mov x4, #0x00100000
    mov x0, xzr
    mov x1, xzr
    mov x2, xzr
    mov x3, xzr
    br x4
