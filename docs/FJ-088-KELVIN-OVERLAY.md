# FJ-088 Kelvin Overlay paper
WB_KELVIN 0x1AF route 0xC0BBBC converts active storage to internal code and
writes shadow +0x3F. Analogous route-scoped effective-storage substitution
before native conversion would avoid active/custom/mirror writes by contract.
Exact getter call site, policy/error branches, refresh timing, EXIF/PTP/UI,
backflow and Live View/JPEG causality for overlay UNKNOWN. No artifact.
Bounded sandbox trace mode 0x24: stored10->shadow20, writes error byte +
Kelvin shadow only, no backend calls; route enters 0xB534B0 then 0xBEC768
conversion family, returns via 0xC0BC44.. and shadow setter 0xBF0994.
Exact getter substitution site not isolated; stop.
Three-level sandbox PASS: 2500K stored30->shadow0; 5000K 10->20;
6700K 5->25; writes error+shadow, no backend calls.
Exact getter site: 0xC0BC18 BL 0xB510B8 (prop 0x1AF,bank0), next
0xC0BC1C MOV r1,r0, conversion 0xC0BC2C BL 0xB524D8 rep1->3.
Paper substitution MOV r0,#stored at 0xC0BC18 analogous Film overlay.
Getter-bypass matrix PASS 9/9 stored/effective 30,10,5; shadow/write trace
equals stock-seeded reference, getter counter 0, storage unchanged, no calls.
