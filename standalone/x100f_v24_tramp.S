/* Pure ARM32 AAPCS-safe trampolines for ZiQuiKaAt X100F Custom v2.4
 * Wi-Fi Web Photo Share (HTTP Port 80) + Captive Portal DNS (UDP Port 53).
 *
 * Placed in Region C (0x000F0000..0x00100000, L2-excluded RWX DRAM).
 * Zero NOR Flash writes. Zero NVRAM writes. Zero impact on stock Wi-Fi port 55740.
 */

    .syntax unified
    .arm
    .section .text.zqv24_tramp, "ax", %progbits
    .align 2

    .global tramp_v24_ap_start
    .type   tramp_v24_ap_start, %function
    .global tramp_v24_ap_stop
    .type   tramp_v24_ap_stop, %function
    .global tramp_v24_t66_msg
    .type   tramp_v24_t66_msg, %function

    .extern zqv24_rtos_on_ap_start
    .extern zqv24_rtos_on_ap_stop
    .extern zqv24_rtos_handle_msg

/* --------------------------------------------------------------------------
 * Hook 14: 0x029F0260 (ServerStart epilogue after tfDhcpdStart)
 * Displaced 2 words:
 *   0x029F0260: 0xE24BD010  sub sp, fp, #16
 *   0x029F0264: 0xE8BD8870  pop {r4, r5, r6, fp, pc}
 * When r0 == 0 (DHCPD + SoftAP 192.168.0.1 live): open HTTP :80 + DNS :53.
 * -------------------------------------------------------------------------- */
tramp_v24_ap_start:
    cmp     r0, #0
    bne     .Lap_start_ret
    push    {r0-r3, ip, lr}         /* 6 words = 24 B -> 8-byte aligned */
    bl      zqv24_rtos_on_ap_start
    pop     {r0-r3, ip, lr}
.Lap_start_ret:
    sub     sp, fp, #16
    pop     {r4, r5, r6, fp, pc}

/* --------------------------------------------------------------------------
 * Hook 15: 0x029F0268 (ServerStop entry before tfDhcpdStop)
 * Displaced 2 words:
 *   0x029F0268: 0xE92D4800  push {fp, lr}
 *   0x029F026C: 0xE28DB004  add  fp, sp, #4
 * Cleanly closes HTTP :80 and DNS :53 sockets before DHCPD stops.
 * -------------------------------------------------------------------------- */
tramp_v24_ap_stop:
    push    {r0-r3, ip, lr}
    bl      zqv24_rtos_on_ap_stop
    pop     {r0-r3, ip, lr}
    push    {fp, lr}
    add     fp, sp, #4
    ldr     pc, .Lret_29f0270

/* --------------------------------------------------------------------------
 * Hook 16: 0x029EB64C (Wi-Fi Task 0x66 message dispatcher)
 * Displaced 2 words:
 *   0x029EB64C: 0xE1D400B4  ldrh r0, [r4, #4]
 *   0x029EB650: 0xE30137F1  movw r3, #0x17F1
 * Intercepts custom msg_id 0x17FE (HTTP accept) & 0x17FF (DNS UDP recv)
 * on Task 0x66's own stack outside the Treck TCP/IP lock!
 * -------------------------------------------------------------------------- */
tramp_v24_t66_msg:
    ldrh    r0, [r4, #4]
    movw    ip, #0x17FE
    cmp     r0, ip
    beq     .Lt66_custom
    movw    ip, #0x17FF
    cmp     r0, ip
    bne     .Lt66_stock
.Lt66_custom:
    push    {r0-r3, ip, lr}         /* 6 words = 24 B -> 8-byte aligned */
    bl      zqv24_rtos_handle_msg   /* arg0 = msg_id (0x17FE or 0x17FF) */
    pop     {r0-r3, ip, lr}
    ldr     pc, .Lret_29eb628
.Lt66_stock:
    movw    r3, #0x17F1
    ldr     pc, .Lret_29eb654

    .align 2
.Lret_29f0270:      .word 0x029F0270
.Lret_29eb628:      .word 0x029EB628
.Lret_29eb654:      .word 0x029EB654

    .section .note.GNU-stack, "", %progbits
