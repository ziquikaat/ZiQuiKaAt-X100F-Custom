# Zaka round2 applied
- TTBR0=0x108000 structural ceiling FACT
- Window 0x103000-0x107fff RW exec cacheable; 0x41000000 RO XN dead
- Occupied preload 0x103000-0x1030ef, 0x103198-0x1031d7
- Free candidate 0x1031d8-0x107fff 20008B (zeros in image; allocator exclusion still HYPOTHESIS)
- Cache publish: 0x58F84(lo,len,1) then (lo,len,4)
- Stub non-reentrant, D-only clean bug if pointed at code
- Delta sites CC0B0C/CC17A8/CC1904 need manifest classification
- Next reads E1 [108004]=00114C06, E2 SCTLR, E3, E5 DACR
