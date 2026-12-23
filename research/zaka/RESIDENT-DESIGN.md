# Resident design (host only)
Base candidate 0x1031d8, size 20008, ceiling 0x108000
Layout: header 0x100, code, 50 names, catalog 4816B, state, stack guard
Publish: write, DSB, 58F84(lo,len,1), 58F84(lo,len,4), DSB ISB
Allocator exclusion still unproven; no SD/camera
