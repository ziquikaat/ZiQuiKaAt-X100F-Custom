# RAM dump export path — static only (Owner Full bfbdda4c…564358)
No SD/camera/flash. Image 44,969,984 B.
## Verdict: EXPORT_PATH_FOUND_STATIC, trigger/context UNPROVEN
Stock wrapper 0x14D5D18(path,mode,buf,len): mode0=read,1=create/write,2=append.
- 14D5D40 cc8e00()->strb [path] (drive letter overwritten, path must be writable RAM copy)
- cc901c(14D6078,path,mode) open; mode1/2 cc9148(14D604C,handle,len,buf) write; mode0 cc9118(14D6020,...) read; cc9178/cc9230 close; semaphore cca9cc(0x1011,...)
- 8 BL callers only, all in UILOG/MSGLOG/CAMERABK module.
Proven uses: A:\UILOG\COUNTER.TXT read/write 4B; LOG0000.BIN variable len from 1C22FC4; MSGLOG.BIN mode1 0x20 header + mode2 append 0x4000; CAMERABK.BIN mode1 0xE74 / mode0 read.
Paths exact movw xrefs: 14D5ED8/14D5F80 COUNTER, 14D5FC0 LOG0000, 14D6FFC MSGLOG, 14D7744/7774 CAMERABK, 15C3248 DEBUG/filename.txt (different cc9814/cc9928 API), 17A48B0 TGKAI.
Dump size F598FC..F5E000 = 0x4704; chunking mode1 0x4000 + mode2 0x470 matches proven MSGLOG pattern.
## Unknowns
- Directory creation: wrapper has no mkdir; UILOG dir pre-existence/creation elsewhere unproven. Use existing UILOG dir or prove mkdir.
- Calling context: semaphore/globals imply task context after FS mount; early-boot preload call UNPROVEN, may deadlock/fail. Late sample feasible in principle via resident hook; early sample needs FS-ready hook point.
- Return/error semantics partially inferred; [1C638A4]!=0 skips transfer.
- No stock RAM-dump/DUMP string (only EGL), no ffboot string. This is repurposing stock log writer, not a documented dump feature.
