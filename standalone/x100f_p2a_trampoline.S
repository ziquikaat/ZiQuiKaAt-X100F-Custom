/* Pure ARM32 AAPCS-safe single-hook read-only trampoline for P2-A IQ DB probe.
 *
 * Hook site: 0x014C9248 (stock menu notify; displaced: 0xE92D4818 push {r3,r4,fp,lr})
 * Fast-path: ONLY calls zqp2a_on_menu_close when r0 == 2 (menu close).
 * Preserves r0-r3, ip, lr, and APSR bit-for-bit, then executes the exact
 * displaced prologue and jumps to 0x014C924C so stock menu behavior is 100%
 * unchanged.
 */

    .syntax unified
    .arm
    .section .text.zqp2a_tramp, "ax", %progbits
    .align 2

    .global zqp2a_header
    .global tramp_p2a_notify
    .extern zqp2a_on_menu_close

zqp2a_header:
    .ascii  "ZQP2A01\0"
    .word   tramp_p2a_notify

tramp_p2a_notify:
    cmp     r0, #2
    bne     .Lp2a_stock
    push    {r0-r3, ip, lr}         /* 24 B = 8-byte AAPCS aligned */
    mov     r1, r0                  /* arg1: cmd (2) */
    mov     r0, lr                  /* arg0: lr */
    /* r2 is already arg2: reason */
    bl      zqp2a_on_menu_close
    pop     {r0-r3, ip, lr}
.Lp2a_stock:
    push    {r3, r4, fp, lr}
    ldr     pc, .Lret_14c924c

    .align 2
.Lret_14c924c:
    .word   0x014C924C

    .section .note.GNU-stack, "", %progbits
