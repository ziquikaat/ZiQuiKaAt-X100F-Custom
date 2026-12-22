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
