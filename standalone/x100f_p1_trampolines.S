/* Pure ARM32 AAPCS-safe function-entry trampolines for ZiQuiKaAt FujiOS P1
 * Active-50 Recipe Library on Fujifilm X100F firmware 2.12.
 *
 * Entry point: dedicated row [17] "RECIPE LIBRARY" inside stock I.Q. menu
 * (Page 3, directly below EDIT/SAVE CUSTOM SETTING). Fn3 is 100% stock!
 *
 * Every hook replaces only a verified function-entry prologue instruction
 * (except GetString 0x025D5F94 which is >32 MiB away and replaces the verified
 * 2-word prologue push {fp,lr}; add fp,sp,#4 with ldr pc,[pc,#-4]; .word).
 *
 * Passthrough path executes the exact displaced instruction(s) and branches
 * directly to orig+4 (or orig+8 for GetString) with all callee-saved registers
 * and input arguments preserved bit-for-bit.
 */

    .syntax unified
    .arm
    .section .text.zqp1_trampolines, "ax", %progbits
    .align 2

    .global zqp1_header
    .global tramp_avail
    .global tramp_cur_tok
    .global tramp_notify
    .global tramp_get_string
    .global tramp_prop_apply
    .global tramp_guard_bb650c
    .global tramp_guard_bb639c
    .global tramp_back_key

    .extern zqp1_hook_availability
    .extern zqp1_hook_current_token
    .extern zqp1_hook_notify
    .extern zqp1_hook_prop_apply
    .extern g_zqp1_ui_open
    .extern g_zqp1_overlay_active
    .extern g_zqp1_back_pressed
    .extern g_zqp1_utf16_ptrs
    .extern g_zqp1_iq_label_utf16

/* 40-byte header / entry directory at start of Region B (0x00103200) */
zqp1_header:
    .ascii "ZQP1A50\0"          /* +0x00 magic */
    .word tramp_avail           /* +0x08 Hook 1: 0x014CA15C */
    .word tramp_cur_tok         /* +0x0C Hook 2: 0x014C8348 */
    .word tramp_notify          /* +0x10 Hook 3: 0x014C9248 */
    .word tramp_get_string      /* +0x14 Hook 4: 0x025D5F94 */
    .word tramp_prop_apply      /* +0x18 Hook 5: 0x014BE8EC */
    .word tramp_guard_bb650c    /* +0x1C Hook 6: 0x00BB650C (leaf) */
    .word tramp_guard_bb639c    /* +0x20 Hook 7: 0x00BB639C (leaf) */
    .word tramp_back_key        /* +0x24 Hook 8: 0x013F78F4 (DISP/BACK) */

/* --------------------------------------------------------------------------
 * Hook 1: 0x014CA15C (Row availability; displaced: 0xE92D4FF0 push {r4-sl,fp,lr})
 * Fast-path:
 *  - (r0==0x0006 && r1==0x01F0): I.Q. row [17] RECIPE LIBRARY availability
 *  - (r0==0x07FE && 0x100 <= r1 < 0x132): 50 recipe rows inside submenu
 * All stock I.Q. rows and stock Film Simulation (0x01D6) pass straight through.
 * -------------------------------------------------------------------------- */
tramp_avail:
    cmp     r0, #0x0006
    bne     .Lavail_chk_lib
    cmp     r1, #0x01F0
    beq     .Lavail_enter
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
 * Fast-path: only intercept private r3==0x07FE when LR==0x01366BA8 (submenu
 * cursor) or LR==0x01362FC8 (parent I.Q. row badge -> 0x7FFFFFFE clean row).
 * C prototype: zqp1_hook_current_token(lr, arg0, arg1, req_id, prop_id)
 * -------------------------------------------------------------------------- */
tramp_cur_tok:
    ldr     ip, .Lconst_prop_lib
    cmp     r3, ip
    bne     .Lcur_tok_stock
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
 *  - r3==0x07FE (scroll preview, cmd=23 submenu exit, cmd=2 shutter close)
 *  - r0==22 && r3==0x0006 (entering an I.Q. submenu; C checks [0x01114EC0])
 * C prototype: zqp1_hook_notify(lr, cmd, req_id, reason, prop_id) -> 1=skip
 * -------------------------------------------------------------------------- */
tramp_notify:
    ldr     ip, .Lconst_prop_lib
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
 * Hook 4: 0x025D5F94 (GetString wrapper; displaced 2 words: push {fp, lr}; add fp, sp, #4)
 * - ALWAYS maps unused str_id 0x04F9 -> UTF-16LE "RECIPE LIBRARY" (I.Q. row [17]).
 * - ONLY while g_zqp1_ui_open != 0, maps stock-valid str_id 0x0475..0x04D8
 *   (<= 0xAF3 so 0x025D62B4 uses valid font metrics) -> 50 names + 50 style_vi.
 * - All other strings pass straight through to stock 0x025D5F9C.
 * -------------------------------------------------------------------------- */
tramp_get_string:
    movw    ip, #0x04F9
    cmp     r0, ip
    ldreq   r0, .Lconst_iq_label
    bxeq    lr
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
 * Fast-path: ONLY intercept private r0==0x07FE AND 0x100 <= r1 < 0x132.
 * Stock Film Simulation (0x01D6) and all other properties pass straight through.
 * -------------------------------------------------------------------------- */
tramp_prop_apply:
    ldr     ip, .Lconst_prop_lib
    cmp     r0, ip
    bne     .Lprop_apply_stock
    sub     ip, r1, #0x100
    cmp     ip, #50
    bhs     .Lprop_apply_stock
    push    {r0-r3, ip, lr}         /* 6 words = 24 B (strict 8-byte AAPCS aligned) */
    bl      zqp1_hook_prop_apply    /* (r0=prop_id, r1=token) -> void */
    pop     {r0-r3, ip, pc}         /* return directly (void) */
.Lprop_apply_stock:
    push    {r4-sl, fp, lr}
    ldr     pc, .Lret_14be8f0

/* --------------------------------------------------------------------------
 * Hook 6: 0x00BB650C (Bank0 EEPROM reload; displaced: 0xE92D4810 push {r4,fp,lr})
 * Hook 7: 0x00BB639C (Bank0 EEPROM flush;  displaced: 0xE92D4810 push {r4,fp,lr})
 * While a recipe is active (g_zqp1_overlay_active != 0), BOTH return 0 (OK)
 * immediately as 7-instruction zero-stack leaves:
 *   - 0x00BB650C never overwrites Bank0 RAM (0x01122E3C) from EEPROM!
 *   - 0x00BB639C never flushes RAM-only recipes to EEPROM (0 NVRAM writes)!
 * At boot & when no recipe is active (g_zqp1_overlay_active == 0): 100% stock.
 * -------------------------------------------------------------------------- */
tramp_guard_bb650c:
    ldr     ip, .Lconst_overlay_active
    ldrb    ip, [ip]
    cmp     ip, #0
    bne     .Lguard_ret0
    push    {r4, fp, lr}
    ldr     pc, .Lret_bb6510

tramp_guard_bb639c:
    ldr     ip, .Lconst_overlay_active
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
 * While Recipe Library submenu is open (g_zqp1_ui_open != 0), latch
 * g_zqp1_back_pressed=1 so submenu close unconditionally restores the exact
 * pre-open baseline instead of committing a scrolled preview.
 * When g_zqp1_ui_open == 0 (stock menus/Q-menu/I.Q.), 4-insn zero-stack passthrough.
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

/* Literal pool (strictly read-only constants & verified stock return targets) */
    .align 2
.Lconst_lr_cur_tok:     .word 0x01366BA8
.Lconst_lr_cur_tok2:    .word 0x01362FC8
.Lconst_prop_lib:       .word 0x000007FE
.Lconst_ui_open:        .word g_zqp1_ui_open
.Lconst_overlay_active: .word g_zqp1_overlay_active
.Lconst_back_pressed:   .word g_zqp1_back_pressed
.Lconst_utf16_ptrs:     .word g_zqp1_utf16_ptrs
.Lconst_iq_label:       .word g_zqp1_iq_label_utf16

.Lret_14ca160:          .word 0x014CA160
.Lret_14c834c:          .word 0x014C834C
.Lret_14c924c:          .word 0x014C924C
.Lret_25d5f9c:          .word 0x025D5F9C
.Lret_14be8f0:          .word 0x014BE8F0
.Lret_bb6510:           .word 0x00BB6510
.Lret_bb63a0:           .word 0x00BB63A0
.Lret_13f78f8:          .word 0x013F78F8

/* Freestanding ARM EABI struct-copy / zero helpers (48 bytes total, zero libc) */
    .section .text.zqp1_aeabi, "ax", %progbits
    .align 2
    .global __aeabi_memcpy
    .global __aeabi_memcpy4
    .global __aeabi_memcpy8
    .global __aeabi_memclr
    .global __aeabi_memclr4
    .global __aeabi_memclr8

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
