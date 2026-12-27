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
    .global tramp_v24_osd_qr
    .type   tramp_v24_osd_qr, %function
    .global tramp_v24_play_ok
    .type   tramp_v24_play_ok, %function
    .global tramp_v24_play_ok2
    .type   tramp_v24_play_ok2, %function
    .global tramp_v24_dpof_tok
    .type   tramp_v24_dpof_tok, %function
    .global tramp_v24_dpof_saved
    .type   tramp_v24_dpof_saved, %function
    .global tramp_v24_dpof_exit
    .type   tramp_v24_dpof_exit, %function
    .global tramp_v24_menu_ok_fd
    .type   tramp_v24_menu_ok_fd, %function

    .extern zqv24_rtos_on_ap_start
    .extern zqv24_rtos_on_ap_stop
    .extern zqv24_rtos_handle_msg
    .extern zqv24_osd_draw_qr
    .extern zqv24_clear_send_after_dpof
    .extern zqv24_on_send_via_wifi_selected
    .extern zqv24_on_dpof_saved
    .extern zqv24_on_dpof_exit
    .extern g_v24_qr_ready
    .extern g_v24_send_after_dpof

/* --------------------------------------------------------------------------
 * Hook 14: 0x029F0260 (ServerStart epilogue after tfDhcpdStart)
 * Displaced 2 words:
 *   0x029F0260: 0xE24BD010  sub sp, fp, #16
 *   0x029F0264: 0xE8BD8870  pop {r4, r5, r6, fp, pc}
 * When r0 == 0 (DHCPD + SoftAP 192.168.0.1 live): open HTTP :80 + encode QR.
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
 * Cleanly closes HTTP :80 and clears QR overlay before DHCPD stops.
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

/* --------------------------------------------------------------------------
 * Hook 17: 0x00CAA900 (OpenVG OSD frame renderer before vgFinish)
 * Displaced 1 word:
 *   0x00CAA900: 0xEB021039  bl 0x00D2E9EC (vgFinish)
 * At this site, r9 = surface width, r7 = surface height, OpenVG context active.
 * Draws SEND VIA WI-FI picker header/footer OR QR + 192.168.0.1 card.
 * -------------------------------------------------------------------------- */
tramp_v24_osd_qr:
    ldr     ip, .Lptr_qr_ready
    ldrb    ip, [ip]
    cmp     ip, #0
    bne     .Losd_qr_draw
    ldr     ip, .Lptr_send_after
    ldrb    ip, [ip]
    cmp     ip, #0
    beq     .Losd_qr_finish
.Losd_qr_draw:
    push    {r0-r3, ip, lr}         /* 6 words = 24 B -> 8-byte aligned */
    mov     r0, r9                  /* arg0: surface width */
    mov     r1, r7                  /* arg1: surface height */
    bl      zqv24_osd_draw_qr
    pop     {r0-r3, ip, lr}
.Losd_qr_finish:
    ldr     ip, .Lfn_vgFinish
    blx     ip
    ldr     pc, .Lret_caa904

/* --------------------------------------------------------------------------
 * Hook 18: 0x013AB5FC (Playback Menu OK handler; displaced: cmp r0, #0xb9)
 * If token == 0x00FD (SEND VIA WI-FI): arm DPOF->Wi-Fi and enter DPOF picker.
 * If token == 0x00B9 (stock DPOF): clear any stale SEND VIA WI-FI flag.
 * -------------------------------------------------------------------------- */
tramp_v24_play_ok:
    cmp     r0, #0xFD
    bne     .Lplay_ok_chk_b9
    push    {r0-r3, ip, lr}
    bl      zqv24_on_send_via_wifi_selected
    pop     {r0-r3, ip, lr}
    ldr     pc, .Lret_13ab614
.Lplay_ok_chk_b9:
    cmp     r0, #0xB9
    bne     .Lplay_ok_stock
    push    {r0-r3, ip, lr}
    bl      zqv24_clear_send_after_dpof
    pop     {r0-r3, ip, lr}
.Lplay_ok_stock:
    cmp     r0, #0xB9
    ldr     pc, .Lret_13ab600

/* --------------------------------------------------------------------------
 * Hook 18b: 0x013B3518 (Playback Menu alt OK/Right handler; displaced: cmp r0, #0xb9)
 * -------------------------------------------------------------------------- */
tramp_v24_play_ok2:
    cmp     r0, #0xFD
    bne     .Lplay_ok2_chk_b9
    push    {r0-r3, ip, lr}
    bl      zqv24_on_send_via_wifi_selected
    pop     {r0-r3, ip, lr}
    ldr     pc, .Lret_13b3530
.Lplay_ok2_chk_b9:
    cmp     r0, #0xB9
    bne     .Lplay_ok2_stock
    push    {r0-r3, ip, lr}
    bl      zqv24_clear_send_after_dpof
    pop     {r0-r3, ip, lr}
.Lplay_ok2_stock:
    cmp     r0, #0xB9
    ldr     pc, .Lret_13b351c

/* --------------------------------------------------------------------------
 * Hook 19: 0x0141AD58 (DPOF SET_START token check; displaced: cmp r0, #1)
 * Accept token 0x00FD (SEND VIA WI-FI) as WITHOUT DATE (1) to open D-pad Up picker.
 * For stock tokens (0/1), clear stale SEND VIA WI-FI flag before stock cmp.
 * -------------------------------------------------------------------------- */
tramp_v24_dpof_tok:
    cmp     r0, #0xFD
    beq     .Ldpof_tok_match
    push    {r0-r3, ip, lr}
    bl      zqv24_clear_send_after_dpof
    pop     {r0-r3, ip, lr}
    cmp     r0, #1
.Ldpof_tok_match:
    ldr     pc, .Lret_141ad5c

/* --------------------------------------------------------------------------
 * Hook 20: 0x013B8A04 (DPOF MENU/OK save ev=0 st=1; displaced: push {r3,r4,fp,lr})
 * Marks g_v24_dpof_saved = 1 when user confirms photo selection with MENU/OK
 * (does NOT fire on BACK cancel at 0x013B8B30).
 * -------------------------------------------------------------------------- */
tramp_v24_dpof_saved:
    push    {r0-r3, ip, lr}
    bl      zqv24_on_dpof_saved
    pop     {r0-r3, ip, lr}
    push    {r3, r4, fp, lr}
    ldr     pc, .Lret_13b8a08

/* --------------------------------------------------------------------------
 * Hook 21: 0x013AAEE4 (Playback State 14 DPOF exit epilogue; displaced: mov r0, r4)
 * When r4 == -1 (DPOF exited cleanly back to Playback), launches Wi-Fi AP if armed.
 * -------------------------------------------------------------------------- */
tramp_v24_dpof_exit:
    cmn     r4, #1
    bne     .Ldpof_exit_ret
    push    {r0-r3, ip, lr}
    bl      zqv24_on_dpof_exit
    cmp     r0, #0
    pop     {r0-r3, ip, lr}
    movne   r0, #1
    popne   {r3, r4, fp, pc}
.Ldpof_exit_ret:
    mov     r0, r4
    pop     {r3, r4, fp, pc}

/* --------------------------------------------------------------------------
 * Hook 22: 0x013BDC34 (FSM 62 Playback Menu OK; displaced: cmp r0, #0xba)
 * Accept token 0x00FD (SEND VIA WI-FI) so FSM 62 cleanly closes the menu
 * and returns 0x52 to 0x013AB164 -> Hook 18 (0x013AB5FC) -> DPOF picker!
 * -------------------------------------------------------------------------- */
tramp_v24_menu_ok_fd:
    cmp     r0, #0xFD
    beq     .Lmenu_ok_fd_match
    cmp     r0, #0xBA
.Lmenu_ok_fd_match:
    ldr     pc, .Lret_13bdc38

    .align 2
.Lret_29f0270:      .word 0x029F0270
.Lret_29eb628:      .word 0x029EB628
.Lret_29eb654:      .word 0x029EB654
.Lptr_qr_ready:     .word g_v24_qr_ready
.Lptr_send_after:   .word g_v24_send_after_dpof
.Lfn_vgFinish:      .word 0x00D2E9EC
.Lret_caa904:       .word 0x00CAA904
.Lret_13ab600:      .word 0x013AB600
.Lret_13ab614:      .word 0x013AB614
.Lret_13b351c:      .word 0x013B351C
.Lret_13b3530:      .word 0x013B3530
.Lret_141ad5c:      .word 0x0141AD5C
.Lret_13b8a08:      .word 0x013B8A08
.Lret_13bdc38:      .word 0x013BDC38

    .section .note.GNU-stack, "", %progbits
