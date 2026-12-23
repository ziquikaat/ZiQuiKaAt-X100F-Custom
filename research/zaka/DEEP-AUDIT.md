# Deep static audit 0x14D5D18 (Owner Full bfbdda4c…564358, 44,969,984B)
No SD/camera/flash. Whole-image aligned BL/B scan + movw/movt pair scan + literal scan + disasm wrapper/callees/callers/upward 2 levels.

## Verdict: BLOCKED for early-boot dump; late task-context dump plausible but UNQUALIFIED
Export wrapper is real stock log writer. No stock RAM-dump trigger. Calling it from preload/early boot is unproven and likely unsafe (task/FS/semaphore context). A late sample from a resident hook running in a normal task after FS mount matches stock usage pattern, but hook point, directory existence, and reentrancy remain unproven. Two identical dumps alone do not prove unowned (lead point stands).

## Wrapper 14D5D18(path r0, mode r1, buf r2, len r3) -> r0=[1C638A4]
- 14D5D40 bl CC8E00 with r0=0; CC8E00: cmp r0,#0; moveq r0,#0x41 ('A'); 14D5D44 strb r0,[path]. Drive letter forcibly 'A', path must be writable RAM (stock paths are .data strings 19B8188 COUNTER, 19B81A0 LOG0000, 19B81BC MSGLOG, 19B81D0 CAMERABK).
- 14D5D48 bl CCA5A8 (=bl 57E20 current-task-id; 57E20: bl 52030, bl 4EA98) -> strb [1CFB2C0]. So wrapper records calling task.
- 14D5D58 bl CCAAB4 (57E20 + 4A894 check, error path 56FB0/CC9FC8, stores [11BC4F8]).
- 14D5D6C bl CC901C(14D6078,path,mode) open. CC901C: cc80f0(path) drive index, table 111B0D8/111A26C, blx [vtable+0x74]; if fail spin? cmn r0,#-1 beq self-loop at CC9044 when drive invalid. Early call before FS/driver registration risks hang, not clean error.
- handle stored [1B81C2C] (14D5D78). Single global handle: NOT reentrant, concurrent callers clobber.
- 14D5D88 bl CCA9CC(0x1011,stack,-1); CCA9CC: 57E20, bl 5520C(task?,0x1011,0,ptr,-1) event/semaphore wait-or-signal; error unless 0/-0x32.
- 14D5D8C CCAAB4 again; gate [1C638A4]!=0 (14D5D98) skips transfer to 14D5E84, returns that value.
- mode 1/2: (mode-1)&0xFF<=1 -> 14D5DD0 CC9148(14D604C,handle,len,buf) write vtable+0x7C. mode0: 14D5DFC CC9118(14D6020,handle,len,buf) read vtable+0x78. Other modes: no transfer.
- 14D5E0C CCA9CC, CCAAB4, gate again: ==0 -> CC9178(14D5FF4,handle,0,0) close vtable+0x80; !=0 -> CC9230(14D5FF4,handle) vtable+0x8C. CCA9CC after each.
- Return [1C638A4] (14D5E8C), not bytes transferred. Callers mostly ignore/check ==0.
- No mkdir anywhere in wrapper; UILOG/CAMERABK dirs must pre-exist or be created elsewhere (unproven). Writing new file in existing UILOG is the only stock-pattern option.
- movpair refs: 1C638A4 only in 14D5D90/E14/E84 + thunks 14D5FFC/6028/6054/608C; 1B81C2C only wrapper+14D6080; 1CFB2C0 wrapper+thunks. No literal/movpair refs to 14D5D18 itself: only 8 direct BL callers, no function-pointer table entry found.

## 8 callers (complete BL scan)
1. 14D5EEC in 14D5E98: COUNTER.TXT mode0 read 4B. Gate once-flag [19D2794] (set before read; if already set r4=2 skip to 14D5FA4). Then counter parse cce368, cap 0x270F, format cce5f4, 14D5F94 COUNTER mode1 write 4B.
2. 14D5FD4 same func: LOG0000.BIN mode=r4 (1) write buf 1C22FC4 len [19D2788]; gate CCA5A8()==1 at 14D5FA4 (task id 1 only); then clear len, memset 0x40000 cce5a4. Log ring flush.
3. 14D7014/7030 in 14D6FC8: MSGLOG.BIN mode1 write 0x20 stack header, mode2 append 0x4000 from [11B0DB0]. First bl 14D5E98 (counter/log flush). Upward: 1455DD4 gate [11B4CD5]&2; 14D7200 gate [119D998]==6 or 0x2004 after 14D60B0 log-record.
4. 14D757C in 14D73A8: stack path fp-0x4C, mode1, buf [fp-0x10], len w*h*4 (14D7560-78). Gates: [11B4D2F]!=0, [11B4CD5]&0x10, [119D998]==6, [119D9A0]==0x800, 14A2E2C(2). Image/frame dump-like, callers 13945C4/139471C.
5. 14D7604 in 14D75CC: CAMERABK mode0 read 0xE74, gate [119D998+0xB1A0]&~2==4; then cd431c parse. Callers 13650B8 thunk (13650C0) and 14D774C.
6. 14D7788 in 14D7640: CAMERABK mode1 write 0xE74 from literal buf, same gate family + bedae8 checks, [119D998]==7. Caller 1394740.

## Trigger/context conclusion
- All stock triggers are gated by config/state bytes ([11B4CD5] bits, [11B4D2F], [119D998] mode) and run in task context (task-id recorded, semaphore 0x1011, FS vtable). None is early-boot/preload.
- 14D60B0 log producer flushes via 14D5E98 when ring >=0x30000 (14D6134) — asynchronous log context, not a user trigger we can invoke cleanly.
- Dump 0xF598FC..0xF5E000 = 0x4704B fits mode1 0x4000 + mode2 append 0x704 (correcting earlier 0x470 typo), same chunking as MSGLOG. But buffer source being live object RAM is fine for read; risk is call context, single global handle, directory, and [1C638A4] gate state.
- Minimal qualified test design (not executed): resident hook in proven task context after FS ready, writable RAM path copy in UILOG, mode1+mode2, check return 0, hash file off-camera, early-vs-late diff. Early sample still needs FS-ready hook point — that is the blocker.
