# X100F 2.12 native outer menu snapshot dispatch — 2026-12-18, MSI

## Result

Continues the independently audited stock 40-byte Film record route offline in synthetic RAM. The actual native outer POP returns to the observed caller and balances its stack; no forced return. Two further native copies (80 and 20 bytes), followed by three native stack-record producer/getter returns, establish the next 108-byte caller snapshot. Independent field oracle verifies the 100 copied bytes, descriptor halfword and selected row code, with 2-byte padding untouched. Exact read order, write site, source preservation, stack balances, and full BSS check. 4 nonzero source/destination canary cases.

- 22 representative replays (16 arrivals); full 88 replays, 64 actual downstream arrivals, 20 hidden controls and 4 side-effect stop controls.
- 128 native copy returns, 6,400 bytes; 192 native stack-record and getter returns. 42 ordered getter BSS reads per successful caller; max 1,303 caller instructions. All reached 0x14b90e0 with actual args (1,13,0,470) and stop before executing it in the accepted grid.
- Synthetic copy-source and zero-probe ownership are not real-device proven; six existing pre-open stubs remain. No new stub. Do not label this renderer, LCD, EVF or ISP proof.
- Exploratory single continuation after the accepted boundary followed actual literal branch to 0x14b9160, read a byte at 0x112f560 (prior software parameter shadow, not ISP register) at 0x14b91a4, and reached 0xc03510 with actual (29,13,0,470); stopped before executing it. This is not a full-grid result. Next qualify its consumer and hardware-facing interfaces; no assumption of actual display.
- Original interactive Virtual Lab left unchanged and responsive. New Stock-Trace.cmd is a separate, optional local stock ARM diagnostic using only pinned private inputs. Default single representative trace PASS (~1.16s CPU audit, no boot); --grid repeats 88. This is NOT full-machine stock boot or an interactive stock display; don't mix synthetic original FujiOS guest with stock native calls or claim full emulation.

## QA / provenance

328 project + 3 packer tests PASS. 378 prior files hash-checked unchanged before STATUS append; existing Virtual Lab and 107 pack unchanged. No camera USB/SD, native persistent properties, C-slots, hardware ISP, JPEG, flash or boot image.

- New tools/x100f_menu_dispatch_audit.py SHA256 e0e187ef69410522f876a37779987d04bd3d66afedf584279839e9ad757452e4
- tests/test_x100f_menu_dispatch_audit.py SHA256 c5aaff20e6296cb7efbe9ffedf497df88c02ce4c4362f38d0396d6f777778088
- Evidence docs/evidence/menu-dispatch-20261218-resume/result.json SHA256 29b9adf8746b8edcc2f578d5a6bf2052535b8a9040ddcf706ac0ab447b53a8cf
- Optional local trace runner tools/x100f_stock_lab.py; launch Stock-Trace.cmd from project root.
- Checkpoint C:\Projects\ZiQuiKaAt-FujiOS-checkpoints\menu-dispatch-pre-edit-20261218-151438.
- Deployment/SD Boot BLOCKED.
