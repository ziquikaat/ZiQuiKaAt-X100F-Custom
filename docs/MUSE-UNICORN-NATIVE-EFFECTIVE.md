# Muse Unicorn verification — owner 50 Pink Portrait
Pack SHA256 9b5617e46beaff2f56cb8d5779974e48b77d79d085e4797b5e09b87cf4bea269
Owner Full SHA256 bfbdda4c4ef67ba1a84bc91918612b824d41bee08ad8c4f106955bf200564358
Result: 50/50 select -> native shadow -> disable restore PASS in Unicorn.
Protected active storage + mirror windows unchanged.
Related Film 1D7/1D8 in 50 pack: 0.
Refresh: C161D8 calls Film C15458, DR C15538, WB C150E0, Kelvin aggregate C0BA60; 100+ BL callers. Whole refresh NOT executed; Live View/JPEG sync and ownership unqualified.
No firmware/SD/camera/flash.
Whole refresh Unicorn attempt C161D8: 11453 writes then invalid instruction PC 0xBED46C with synthetic RAM; not qualified. Needs real context/state seeding from lead.
VFP init 0x58CCC + FPEXC 0x59228 in Unicorn: refresh C161D8 passed VPUSH, 11667 writes, next stop invalid memory read PC 0x5782C. Protected storage/mirror unchanged in model.
MMIO timer 0xFFF1A1F0 modeled only: refresh C161D8 returned for timer 0 and 0x12345678, 15677 writes both. Write regions FAxxxx 7134, 11Axxxx 5799, 11Bxxxx 1641, 112xxxx 1069, 5xxxx 34. Mirror FAD000 unchanged; active window synthetic A5 bytes cleared/initialized by refresh (3692 diffs), so storage unchanged NOT proven with synthetic seed.
Aggregate C18110 50 recipes: 0/50 exact shadow vs reference/restore in synthetic model. Backend calls observed B51098/CD42F0/BB6FFC/CD431C/CC59AC x2 stock, x4 overlay+restore. Mirror unchanged. Not qualified; late Film/DR writers and backend persistence need lead adjudication.
14B8AC0 slice stop before 14B8B34: 50/50 overlay exact vs reference and restore stock shadow. Consumers checked statically; backend/mirror in results JSON. JPEG unproven.
Fix lead review: write whitelist restored (ERR+shadow offsets only), continuous same-RAM 50 transitions + restore each, 50/50 PASS. ISP consumer evidence still static only; shadow base literal 0x112F560 at 0x19BFAB4, no direct Film shadow literal. Pipeline to ISP/JPEG unproven.
