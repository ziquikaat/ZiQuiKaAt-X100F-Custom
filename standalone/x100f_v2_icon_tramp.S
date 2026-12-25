/* Pure ARM32 leaf hook for 0x025DAD9C (get_icon_ptr) in section-7.
 * Displaced 2 words: 0xE52DB004 (push {fp}); 0xE28DB000 (add fp, sp, #0).
 *
 * Maps 5 unused 36x36 fmt=1 icon IDs (0xFF0007F1..0xFF0007F5) to custom
 * open-source OpenVG GVFF canister icons (NC, E, EB, NN, RA).
 * Zero stack, 6 instructions on fast-path, 100% stock for all other icons.
 */

    .syntax unified
    .arm
    .section .text.zqv2_icon_tramp, "ax", %progbits
    .align 2

    .global tramp_get_icon_ptr
    .type   tramp_get_icon_ptr, %function
    .extern g_zqp2_custom_icon_ptrs

tramp_get_icon_ptr:
    ldr     ip, .Lconst_icon_base
    sub     ip, r0, ip
    cmp     ip, #5
    ldrlo   r0, .Lconst_icon_ptrs
    ldrlo   r0, [r0, ip, lsl #2]
    bxlo    lr
    push    {fp}
    add     fp, sp, #0
    ldr     pc, .Lret_25dada4

    .align 2
.Lconst_icon_base:      .word 0xFF0007F1
.Lconst_icon_ptrs:      .word g_zqp2_custom_icon_ptrs
.Lret_25dada4:          .word 0x025DADA4

    .section .note.GNU-stack, "", %progbits
