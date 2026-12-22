# FJ-089 Fn3 Recipe Library package
Milestone: Fn3 opens Recipe Library, select recipe in session, Live View/JPEG.
Architecture: Fn3 claim -> picker state -> recipe projection -> route-scoped
effective overlays (Film 0xC154B4, Kelvin 0xC0BC18, other native routes TBD)
-> common refresh -> Live View/JPEG. Preview/OK/Back/Disable, no C1-C7/NVRAM
by design. Blockers: R10 Fn3 handler/claim, owned session RAM/code placement,
picker UI surface, refresh publication timing, remaining recipe fields.
107 pack intact, capacity 255. No fixed-colour trials, no artifact yet.
Audit: dispatcher 0x1477D28 28 BL sites; assignment helper 0x145DDF8;
mapping 0xBEDBB0. Shooting-state Fn3 caller/producer/claim UNKNOWN.
No owned RAM/code; native Fn3 reuse + stock session field hypothesis.
Refresh generic, APPLY_CUSTOM_ISP wrapper backend risk unqualified.
Conversion verification: 0x18 ptr E56798 8 rows identity rep0=rep1, input2->slot2.
0x20 ptr E591C8 2 rows. 0x1CE/0x1D0 ptr E574A8 64 rows; 0x3E is rep1 at
row58 (rep0=58), row62 unsupported. 0xB533BC(0x20) source UNKNOWN.
