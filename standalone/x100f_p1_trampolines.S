/* Pure ARM32 AAPCS-safe trampolines for ZiQuiKaAt FujiOS P1+P2-B
 * on Fujifilm X100F firmware 2.12.
 *
 * Features:
 *  - Native Film Simulation menu (Fn3 0x00E85E94 & I.Q. 0x00E69F1C):
 *    9 stock FilmSims + 5 genuine X-Processor Pro hardware ISP FilmSims
 *    (Classic Negative, ETERNA/Cinema, ETERNA Bleach Bypass, Nostalgic Neg.,
 *     REALA ACE) via Hook 9 at 0x014D81A0 (single exit of 0x014D7860).
 *  - Dedicated I.Q. -> Page 3 -> [17] RECIPE LIBRARY: 50 resident recipes.
 *
 * Zero NOR Flash writes. Zero NVRAM writes. Zero ZQP2IQ.BIN mutation.
 */

    .syntax unified
    .arm
    .section .text.zqp1_trampolines, "ax", %progbits
    .align 2

    .global zqp1_header
    .global tramp_avail
    .type   tramp_avail, %function
    .global tramp_cur_tok
    .type   tramp_cur_tok, %function
    .global tramp_notify
    .type   tramp_notify, %function
    .global tramp_get_string
    .type   tramp_get_string, %function
    .global tramp_prop_apply
    .type   tramp_prop_apply, %function
    .global tramp_guard_bb650c
    .type   tramp_guard_bb650c, %function
    .global tramp_guard_bb639c
    .type   tramp_guard_bb639c, %function
    .global tramp_back_key
    .type   tramp_back_key, %function
    .global tramp_isp_post
    .type   tramp_isp_post, %function
    .global tramp_prop_check
    .type   tramp_prop_check, %function
    .global tramp_t3_fs_diff
    .type   tramp_t3_fs_diff, %function
    .global tramp_lv_upload
    .type   tramp_lv_upload, %function

    .extern zqp1_hook_availability
    .extern zqp1_hook_current_token
    .extern zqp1_hook_notify
    .extern zqp1_hook_prop_apply
    .extern zqp1_hook_filmsim_apply
    .extern zqp2_apply_still_isp
    .extern zqp2_apply_lv_isp
    .extern g_zqp1_ui_open
    .extern g_zqp1_overlay_active
    .extern g_zqp1_back_pressed
    .extern g_zqp2_custom_sim
    .extern g_zqp2_lv_dirty
    .extern g_zqp2_chrome_blue
    .extern g_zqp2_chrome_red
    .extern g_zqv2_user_touched_fs
    .extern g_zqp1_utf16_ptrs
    .extern g_zqp2_fs_utf16_ptrs
    .extern g_zqp1_iq_label_utf16

/* 56-byte header / entry directory at start of Region B (0x00103200) */
zqp1_header:
    .ascii "ZQP2FS5\0"          /* +0x00 magic */
    .word tramp_avail           /* +0x08 Hook 1:  0x014CA15C */
    .word tramp_cur_tok         /* +0x0C Hook 2:  0x014C8348 */
    .word tramp_notify          /* +0x10 Hook 3:  0x014C9248 */
    .word tramp_get_string      /* +0x14 Hook 4:  0x025D5F94 */
    .word tramp_prop_apply      /* +0x18 Hook 5:  0x014BE8EC */
    .word tramp_guard_bb650c    /* +0x1C Hook 6:  0x00BB650C (leaf) */
    .word tramp_guard_bb639c    /* +0x20 Hook 7:  0x00BB639C (leaf) */
    .word tramp_back_key        /* +0x24 Hook 8:  0x013F78F4 (DISP/BACK) */
    .word tramp_isp_post        /* +0x28 Hook 9:  0x014D81A0 (Still 0x014D7860 exit) */
    .word tramp_prop_check      /* +0x2C Hook 10: 0x014C448C (prop check) */
    .word tramp_t3_fs_diff      /* +0x30 Hook 11: 0x0165F5C0 (Task 3 LV diff) */
    .word tramp_lv_upload       /* +0x34 Hook 12: 0x014D859C (LV ISP upload) */

/* --------------------------------------------------------------------------
 * Hook 1: 0x014CA15C (Row availability; displaced: 0xE92D4FF0 push {r4-sl,fp,lr})
 * Fast-path:
 *  - (r0==0x01D6 && 0x20 <= r1 < 0x25): 5 P2-B hardware FilmSims in Fn3 / I.Q.
 *  - (r0==0x0006 && r1==0x01F0): I.Q. row [17] RECIPE LIBRARY availability
 *  - (r0==0x07FE && 0x100 <= r1 < 0x132): 50 recipe rows inside submenu
 * -------------------------------------------------------------------------- */
tramp_avail:
    movw    ip, #0x01D6
    cmp     r0, ip
    bne     .Lavail_chk_iq
    sub     ip, r1, #0x20
    cmp     ip, #10
    blo     .Lavail_enter
    b       .Lavail_stock
.Lavail_chk_iq:
    cmp     r0, #0x0006
    bne     .Lavail_chk_lib
    cmp     r1, #0x01F0
    beq     .Lavail_enter
    cmp     r1, #0x00FD         /* Playback Menu row [0]: SEND VIA WI-FI */
    moveq   r0, #0
    bxeq    lr
    b       .Lavail_stock
.Lavail_chk_lib:
    ldr     ip, .Lconst_prop_lib
    cmp     r0, ip
    bne     .Lavail_stock
    sub     ip, r1, #0x100
    cmp     ip, #50
    bhs     .Lavail_stock
.Lavail_enter:
    push    {r0-r3, ip, lr}     /* 6 words = 24 B (strict 8-byte AAPCS aligned) */
    mov     r2, r1              /* arg2: token */
    mov     r1, r0              /* arg1: prop_id */
    mov     r0, lr              /* arg0: lr */
    bl      zqp1_hook_availability
    cmn     r0, #1              /* ZQP1_PASSTHROUGH_U32 == 0xFFFFFFFF */
    beq     .Lavail_restore
    add     sp, sp, #4          /* discard saved r0; keep new r0 return value */
    pop     {r1-r3, ip, pc}
.Lavail_restore:
    pop     {r0-r3, ip, lr}
.Lavail_stock:
    push    {r4-sl, fp, lr}
    ldr     pc, .Lret_14ca160

/* --------------------------------------------------------------------------
 * Hook 2: 0x014C8348 (Current token; displaced: 0xE92D4870 push {r4-r6,fp,lr})
 * Fast-path: intercept r3==0x07FE (Recipe Library) OR r3==0x01D6 (FilmSim)
 * when LR==0x01366BA8 (submenu cursor) or LR==0x01362FC8 (I.Q. row badge).
 * -------------------------------------------------------------------------- */
tramp_cur_tok:
    ldr     ip, .Lconst_prop_lib
    cmp     r3, ip
    beq     .Lcur_tok_chk_lr
    movw    ip, #0x01D6
    cmp     r3, ip
    bne     .Lcur_tok_stock
.Lcur_tok_chk_lr:
    ldr     ip, .Lconst_lr_cur_tok
    cmp     lr, ip
    beq     .Lcur_tok_enter
    ldr     ip, .Lconst_lr_cur_tok2
    cmp     lr, ip
    bne     .Lcur_tok_stock
.Lcur_tok_enter:
    push    {r0-r3, ip, lr}     /* 6 words -> 8-byte aligned stack */
    sub     sp, sp, #8          /* 8-byte aligned scratch for 5th arg */
    str     r3, [sp]            /* arg4 (stack): prop_id */
    mov     r3, r2              /* arg3: req_id */
    mov     r2, r1              /* arg2: arg1 */
    mov     r1, r0              /* arg1: arg0 */
    mov     r0, lr              /* arg0: lr */
    bl      zqp1_hook_current_token
    add     sp, sp, #8
    cmn     r0, #1
    beq     .Lcur_tok_restore
    add     sp, sp, #4          /* discard saved r0; return r0 token */
    pop     {r1-r3, ip, pc}
.Lcur_tok_restore:
    pop     {r0-r3, ip, lr}
.Lcur_tok_stock:
    push    {r4-r6, fp, lr}
    ldr     pc, .Lret_14c834c

/* --------------------------------------------------------------------------
 * Hook 3: 0x014C9248 (Menu notify; displaced: 0xE92D4818 push {r3,r4,fp,lr})
 * Fast-path:
 *  - r3==0x07FE (Recipe Library preview/exit)
 *  - r3==0x01D6 (I.Q. FilmSim exit rollback)
 *  - r0==22 && r3==0x0006 (entering an I.Q. submenu)
 * -------------------------------------------------------------------------- */
tramp_notify:
    ldr     ip, .Lconst_prop_lib
    cmp     r3, ip
    beq     .Lnotify_enter
    movw    ip, #0x01D6
    cmp     r3, ip
    beq     .Lnotify_enter
    cmp     r0, #22
    cmpeq   r3, #0x0006
    bne     .Lnotify_stock
.Lnotify_enter:
    push    {r0-r3, ip, lr}     /* 6 words -> 8-byte aligned stack */
    sub     sp, sp, #8          /* 8-byte aligned scratch for 5th arg */
    str     r3, [sp]            /* arg4 (stack): prop_id */
    mov     r3, r2              /* arg3: reason (r2) */
    mov     r2, r1              /* arg2: req_id (r1) */
    mov     r1, r0              /* arg1: cmd (r0) */
    mov     r0, lr              /* arg0: lr */
    bl      zqp1_hook_notify
    add     sp, sp, #8
    cmp     r0, #0
    popne   {r0-r3, ip, pc}     /* handled: return directly (void) */
    pop     {r0-r3, ip, lr}
.Lnotify_stock:
    push    {r3, r4, fp, lr}
    ldr     pc, .Lret_14c924c

/* --------------------------------------------------------------------------
 * Hook 4: 0x025D5F94 (GetString wrapper; displaced 2 words: push {fp,lr}; add fp,sp,#4)
 * - ALWAYS maps 0x04F9 -> UTF-16LE "RECIPE LIBRARY" (I.Q. row [17]; 0 stock refs).
 * - ALWAYS maps 0x0A47..0x0A50 -> 5 P2-B FilmSim names + 5 descriptions
 *   (all 10 verified empty (0,0,30,36,48) in 0x001E0000 with 0 menu/GUI refs).
 *   Unconditional mapping prevents NULL fallthrough at 0x025D4458 when MENU/OK
 *   opens Main Menu Root (0x00E9FFAC) or other tabs while a custom FilmSim is active.
 * - ONLY while g_zqp1_ui_open != 0, maps 0x0475..0x04D8 -> 50 recipe names/descs.
 * -------------------------------------------------------------------------- */
tramp_get_string:
    movw    ip, #0x04F9
    cmp     r0, ip
    ldreq   r0, .Lconst_iq_label
    bxeq    lr
    movw    ip, #0x0998
    cmp     r0, ip
    ldreq   r0, .Lconst_send_wifi_label
    bxeq    lr
    movw    ip, #0x0907         /* Stock "PRINT ORDER (DPOF)" -> "SEND VIA WI-FI" while in SEND VIA WI-FI picker */
    cmp     r0, ip
    bne     .Lget_string_fs
    ldr     ip, .Lconst_v24_send_dpof
    ldrb    ip, [ip]
    cmp     ip, #0
    ldrne   r0, .Lconst_send_wifi_label
    bxne    lr
.Lget_string_fs:
    movw    ip, #0x0984
    sub     ip, r0, ip
    cmp     ip, #20
    ldrlo   r0, .Lconst_fs_utf16_ptrs
    ldrlo   r0, [r0, ip, lsl #2]
    bxlo    lr
    ldr     ip, .Lconst_ui_open
    ldrb    ip, [ip]
    cmp     ip, #0
    beq     .Lget_string_stock
    movw    ip, #0x0475
    sub     ip, r0, ip
    cmp     ip, #100
    bhs     .Lget_string_stock
    ldr     r0, .Lconst_utf16_ptrs
    ldr     r0, [r0, ip, lsl #2]
    bx      lr
.Lget_string_stock:
    push    {fp, lr}
    add     fp, sp, #4
    ldr     pc, .Lret_25d5f9c

/* --------------------------------------------------------------------------
 * Hook 5: 0x014BE8EC (Stock UI property apply/preview; displaced: push {r4-sl,fp,lr})
 * Fast-path:
 *  - r0==0x01D6 (FilmSim): routes to zqp1_hook_filmsim_apply(token).
 *    Returns 1 (handled custom 0x20..0x24) -> skip stock; 0 -> passthrough stock.
 *  - r0==0x07FE && 0x100 <= r1 < 0x132: Recipe Library apply.
 * -------------------------------------------------------------------------- */
tramp_prop_apply:
    movw    ip, #0x01D6
    sub     ip, r0, ip
    cmp     ip, #0
    bne     .Lprop_apply_chk_mono
    push    {r0-r3, ip, lr}         /* 6 words = 24 B (8-byte aligned) */
    mov     r0, r1                  /* arg0: token */
    bl      zqp1_hook_filmsim_apply /* -> 1=skip stock, 0=passthrough */
    cmp     r0, #0
    popne   {r0-r3, ip, pc}
    pop     {r0-r3, ip, lr}
    b       .Lprop_apply_stock
.Lprop_apply_chk_mono:
    cmp     ip, #3                  /* 0x01D7 (ACROS) or 0x01D8 (MONOCHROME) */
    bhs     .Lprop_apply_chk_lib
    push    {r0}
    mov     r0, #1
    ldr     ip, .Lconst_user_touched_fs
    strb    r0, [ip]
    ldr     ip, .Lconst_custom_sim
    ldrb    r0, [ip]
    cmp     r0, #0
    beq     .Lprop_apply_mono_done
    mov     r0, #0
    strb    r0, [ip]
    mov     r0, #1
    ldr     ip, .Lconst_lv_dirty
    strb    r0, [ip]
.Lprop_apply_mono_done:
    pop     {r0}
    b       .Lprop_apply_stock
.Lprop_apply_chk_lib:
    ldr     ip, .Lconst_prop_lib
    cmp     r0, ip
    bne     .Lprop_apply_stock
    sub     ip, r1, #0x100
    cmp     ip, #50
    bhs     .Lprop_apply_stock
    push    {r0-r3, ip, lr}         /* 6 words = 24 B (8-byte aligned) */
    bl      zqp1_hook_prop_apply    /* (r0=prop_id, r1=token) -> void */
    pop     {r0-r3, ip, pc}         /* return directly (void) */
.Lprop_apply_stock:
    push    {r4-sl, fp, lr}
    ldr     pc, .Lret_14be8f0

/* --------------------------------------------------------------------------
 * Hook 6: 0x00BB650C (Bank0 EEPROM reload; displaced: 0xE92D4810 push {r4,fp,lr})
 * Hook 7: 0x00BB639C (Bank0 EEPROM flush;  displaced: 0xE92D4810 push {r4,fp,lr})
 * Active while g_zqp1_overlay_active != 0 OR g_zqp2_custom_sim != 0:
 *   - 0x00BB650C never overwrites Bank0 RAM from EEPROM!
 *   - 0x00BB639C never flushes RAM-only recipes/FilmSims to EEPROM (0 NVRAM writes)!
 * On SD boot (g_zqv2_user_touched_fs == 0), forces Bank0[0x1D6] (0x01122E3C+0x112)
 * to PROVIA (0) in DRAM after EEPROM reload so boot never defaults to SEPIA.
 * -------------------------------------------------------------------------- */
tramp_guard_bb650c:
    ldr     ip, .Lconst_overlay_active
    ldrb    ip, [ip]
    cmp     ip, #0
    bne     .Lguard_ret0
    ldr     ip, .Lconst_custom_sim
    ldrb    ip, [ip]
    cmp     ip, #0
    bne     .Lguard_ret0
    ldr     ip, .Lconst_user_touched_fs
    ldrb    ip, [ip]
    cmp     ip, #0
    bne     .Lbb650c_stock
    ldr     ip, .Lconst_bank0_ram
    cmp     r0, ip
    bne     .Lbb650c_stock
    push    {r0, lr}                /* 2 words = 8 B -> strict 8-byte aligned */
    adr     lr, .Lbb650c_post_provia
    push    {r4, fp, lr}
    ldr     pc, .Lret_bb6510
.Lbb650c_post_provia:
    pop     {r1, lr}                /* r1 = 0x01122E3C, lr = orig_lr; r0 preserved */
    mov     ip, #0
    strb    ip, [r1, #0x112]        /* Bank0[0x1D6] @ 0x01122F4E = PROVIA (0) */
    bx      lr
.Lbb650c_stock:
    push    {r4, fp, lr}
    ldr     pc, .Lret_bb6510

tramp_guard_bb639c:
    ldr     ip, .Lconst_overlay_active
    ldrb    ip, [ip]
    cmp     ip, #0
    bne     .Lguard_ret0
    ldr     ip, .Lconst_custom_sim
    ldrb    ip, [ip]
    cmp     ip, #0
    bne     .Lguard_ret0
    push    {r4, fp, lr}
    ldr     pc, .Lret_bb63a0

.Lguard_ret0:
    mov     r0, #0
    bx      lr

/* --------------------------------------------------------------------------
 * Hook 8: 0x013F78F4 (DISP/BACK key handler; displaced: 0xE92D4818 push {r3,r4,fp,lr})
 * -------------------------------------------------------------------------- */
tramp_back_key:
    ldr     ip, .Lconst_ui_open
    ldrb    ip, [ip]
    cmp     ip, #0
    beq     .Lback_key_stock
    push    {r0}
    mov     r0, #1
    ldr     ip, .Lconst_back_pressed
    strb    r0, [ip]
    pop     {r0}
.Lback_key_stock:
    push    {r3, r4, fp, lr}
    ldr     pc, .Lret_13f78f8

/* --------------------------------------------------------------------------
 * Hook 9: 0x014D81A0 (Single epilogue exit of master ISP compiler 0x014D7860)
 * Displaced word: 0xE8BD89F0 (pop {r4, r5, r6, r7, r8, fp, pc})
 * At entry: sp == orig_sp - 28 (4 mod 8), r5 == out_isp_regs, r4 == in_params.
 * Pushing 5 words ({r0-r3, lr} = 20 B) restores strict 8-byte AAPCS alignment
 * (orig_sp - 48) before calling zqp2_apply_isp_profile(r5, r4).
 * When g_zqp2_custom_sim == 0: 4 instructions, 0 stack, 100% stock output.
 * -------------------------------------------------------------------------- */
tramp_isp_post:
    ldr     ip, .Lconst_custom_sim
    ldrb    ip, [ip]
    cmp     ip, #0
    bne     .Lisp_post_call
    ldr     ip, .Lconst_chrome_blue
    ldrb    ip, [ip]
    cmp     ip, #0
    bne     .Lisp_post_call
    ldr     ip, .Lconst_chrome_red
    ldrb    ip, [ip]
    cmp     ip, #0
    beq     .Lisp_post_ret
.Lisp_post_call:
    push    {r0-r3, lr}             /* 5 words = 20 B -> strict 8-byte aligned */
    mov     r0, r5                  /* arg0: out_isp_regs (5,748 B) */
    mov     r1, r4                  /* arg1: in_params */
    bl      zqp2_apply_still_isp
    pop     {r0-r3, lr}
.Lisp_post_ret:
    pop     {r4, r5, r6, r7, r8, fp, pc}

/* --------------------------------------------------------------------------
 * Hook 10: 0x014C448C (Property preview/commit validator; displaced: push {r4,r5,fp,lr})
 * Remaps custom FilmSim tokens (r1==0x01D6 && 0x20<=r2<0x25) to r2=0 (stock
 * PROVIA) and falls straight through to stock 0x014C448C, guaranteeing 100%
 * stock-identical validation across all modes (1/2/3) and all 30 callers.
 * -------------------------------------------------------------------------- */
tramp_prop_check:
    movw    ip, #0x01D6
    cmp     r1, ip
    bne     .Lprop_chk_stock
    sub     ip, r2, #0x20
    cmp     ip, #10
    movlo   r2, #0
.Lprop_chk_stock:
    push    {r4, r5, fp, lr}
    ldr     pc, .Lret_14c4490

/* --------------------------------------------------------------------------
 * Hook 11: 0x0165F5C0 (Task 3 Live View FilmSim diff check; displaced: cmp r3, r2)
 * Compares incoming IPC 0x020D FilmSim byte (r2) vs cached [0x01C9C29C+0x40] (r3).
 * When equal (e.g. PROVIA(0) <-> custom_sim(0)), stock branches past [0x01B81C12] |= 0x10.
 * When g_zqp2_lv_dirty != 0 && r1 != 0 (actual LV update pass): clears dirty on
 * Task 3's own thread and resumes at 0x0165F5C8 (bypassing beq 0x0165F624) so
 * Task 3 immediately runs 0x01658640 -> 0x014D859C and uploads new LV ISP regs.
 * -------------------------------------------------------------------------- */
tramp_t3_fs_diff:
    ldr     ip, .Lconst_lv_dirty
    ldrb    ip, [ip]
    cmp     ip, #0
    beq     .Lt3_fs_diff_stock
    cmp     r1, #0
    beq     .Lt3_fs_diff_stock
    push    {r0}
    mov     r0, #0
    ldr     ip, .Lconst_lv_dirty
    strb    r0, [ip]
    pop     {r0}
    ldr     pc, .Lret_165f5c8
.Lt3_fs_diff_stock:
    cmp     r3, r2
    ldr     pc, .Lret_165f5c4

/* --------------------------------------------------------------------------
 * Hook 12: 0x014D859C (Live View ISP upload gate; displaced: 0xE92D4800 push {fp,lr})
 * Called by BOTH Live View init (0x01658624 in 0x01658110) and Live View
 * live-update (0x01658BD0 in 0x01658640, which bypasses 0x014D7860!).
 * Entry: r0 = out_isp_regs (0x01B58668), r1 = lv_mask ([in_params + 0x6C]).
 * Both callers place in_params at r0 - 0x144 (0x01B58524).
 * When custom_sim == 0 && chrome_blue == 0 && chrome_red == 0: 100% stock output.
 * -------------------------------------------------------------------------- */
tramp_lv_upload:
    ldr     ip, .Lconst_custom_sim
    ldrb    ip, [ip]
    cmp     ip, #0
    bne     .Llv_upload_call
    ldr     ip, .Lconst_chrome_blue
    ldrb    ip, [ip]
    cmp     ip, #0
    bne     .Llv_upload_call
    ldr     ip, .Lconst_chrome_red
    ldrb    ip, [ip]
    cmp     ip, #0
    beq     .Llv_upload_stock
.Llv_upload_call:
    push    {r0-r3, ip, lr}         /* 6 words = 24 B -> strict 8-byte aligned */
    mov     r2, r1                  /* arg2: lv_mask */
    sub     r1, r0, #0x144          /* arg1: in_params (r0 - 0x144) */
    bl      zqp2_apply_lv_isp       /* (out_isp_regs, in_params, lv_mask) */
    pop     {r0-r3, ip, lr}
.Llv_upload_stock:
    push    {fp, lr}
    ldr     pc, .Lret_14d85a0

/* Literal pool (strictly read-only constants & verified stock return targets) */
    .align 2
.Lconst_lr_cur_tok:     .word 0x01366BA8
.Lconst_lr_cur_tok2:    .word 0x01362FC8
.Lconst_prop_lib:       .word 0x000007FE
.Lconst_bank0_ram:      .word 0x01122E3C
.Lconst_ui_open:        .word g_zqp1_ui_open
.Lconst_overlay_active: .word g_zqp1_overlay_active
.Lconst_back_pressed:   .word g_zqp1_back_pressed
.Lconst_custom_sim:     .word g_zqp2_custom_sim
.Lconst_lv_dirty:       .word g_zqp2_lv_dirty
.Lconst_chrome_blue:    .word g_zqp2_chrome_blue
.Lconst_chrome_red:     .word g_zqp2_chrome_red
.Lconst_user_touched_fs:.word g_zqv2_user_touched_fs
.Lconst_utf16_ptrs:     .word g_zqp1_utf16_ptrs
.Lconst_fs_utf16_ptrs:  .word g_zqp2_fs_utf16_ptrs
.Lconst_iq_label:       .word g_zqp1_iq_label_utf16
.Lconst_send_wifi_label:.word g_zqv24_send_wifi_label_utf16
.Lconst_v24_send_dpof:  .word g_v24_send_after_dpof

.Lret_14ca160:          .word 0x014CA160
.Lret_14c834c:          .word 0x014C834C
.Lret_14c924c:          .word 0x014C924C
.Lret_25d5f9c:          .word 0x025D5F9C
.Lret_14be8f0:          .word 0x014BE8F0
.Lret_bb6510:           .word 0x00BB6510
.Lret_bb63a0:           .word 0x00BB63A0
.Lret_13f78f8:          .word 0x013F78F8
.Lret_14c4490:          .word 0x014C4490
.Lret_165f5c4:          .word 0x0165F5C4
.Lret_165f5c8:          .word 0x0165F5C8
.Lret_14d85a0:          .word 0x014D85A0

/* Freestanding ARM EABI struct-copy / zero helpers (48 bytes total, zero libc).
 * CRITICAL: every symbol MUST carry .type %function (STT_FUNC) so GNU ld converts
 * Thumb-2 C callers' `bl` into interworking `blx` when entering these .arm routines! */
    .section .text.zqp1_aeabi, "ax", %progbits
    .align 2
    .global __aeabi_memcpy
    .type   __aeabi_memcpy, %function
    .global __aeabi_memcpy4
    .type   __aeabi_memcpy4, %function
    .global __aeabi_memcpy8
    .type   __aeabi_memcpy8, %function
    .global __aeabi_memclr
    .type   __aeabi_memclr, %function
    .global __aeabi_memclr4
    .type   __aeabi_memclr4, %function
    .global __aeabi_memclr8
    .type   __aeabi_memclr8, %function

__aeabi_memcpy:
__aeabi_memcpy4:
__aeabi_memcpy8:
    cmp     r2, #0
    bxeq    lr
1:
    ldrb    r3, [r1], #1
    strb    r3, [r0], #1
    subs    r2, r2, #1
    bne     1b
    bx      lr

__aeabi_memclr:
__aeabi_memclr4:
__aeabi_memclr8:
    cmp     r1, #0
    bxeq    lr
    mov     r2, #0
2:
    strb    r2, [r0], #1
    subs    r1, r1, #1
    bne     2b
    bx      lr

    .section .note.GNU-stack, "", %progbits
