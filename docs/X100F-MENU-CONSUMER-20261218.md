# X100F 2.12 native menu consumer / active selection checkpoint (MSI, 2026-12-18)

## Proven within bounded offline CPU tests
Continued exact prior Fn audit, no new preset catalog and no PC UI.
tools/x100f_fn_route_audit.py now optionally observes the exact mailbox
bytes after the stock dispatch has written them. Default audit unchanged.
tools/x100f_menu_consumer_audit.py consumes those bytes, not a re-created
request, through stock consumer/gateway/wrapper/root dispatcher/registry.
All code pages RX; all RAM synthetic, exact write allowlist and instruction
limit. Test-only packet gate rejects unknown keys, commands, params.
32 actual emitted packets (8 Fn indexes x 4 control assignments) x 60
synthetic contexts (10 mode bytes x 2 state bytes x 3 submode bytes):
1,920/1,920 stock root-prefix runs PASS; 480 for Film Simulation key 13,
and 480 each for control kinds 10/12/14. 128 wrong-tag negative controls
take native reject branch without entering gateway or altering root state.
This is a second isolated CPU arena; selected state and event context are
not physical. The snapshot memcpy is modeled; six gateway callbacks
intercepted in order (including pre-open side effect), not actual native
side effects. No claim that arbitrary physical modes are legal.

Extended the same 1,920 cases (not an additional independent set) through
stock memory clear, descriptor row count, remembered value lookup, and
selection-state initialization. All native rows and one missing remembered
value per root were exercised. Exact writes include only temporary root
state and UI scratch; compare whole root canary after 60 allowed writes.
Film shortcut has 9 base rows; root selection fallback for a missing value
is row 0 in these tests. Stock command 0x1d visibility entry reached but
NOT invoked. Native row selection is not a 255-recipe display test.
Max 848 instructions in this bounded prefix.

## Active Film Simulation reading
tools/x100f_menu_initial_audit.py executes actual stock Film Simulation
initial-value route, getter, converter, and row lookup with no callback
stubs. Synthetic current film state byte: 256 possible values x 6 command
codes x 2 menu kinds (Quick and Film shortcut): 3,072/3,072 compared with
independent exact converter table and subtype normalization. 2,856 expected
unsupported conversions (238 raw byte values x 12 contexts), not errors in
the audit. 256/256 actual native row lookups; 3 convertible values lack a
native shortcut row in this descriptor and fall back to row 0. A
convertible result does NOT imply physical support, and fallback is NOT
permission to apply a different recipe. No active-setting writes; allowed
converter scratch and synthetic stack only. Max 381 instructions.

## Further static analysis (private, read-only)
6/6 targeted Ghidra decompilations. Root command dispatch selects a
visibility/initial-selection preparation function; Film Simulation
visibility per row uses stateful scratch and other stock subsystem calls.
These must NOT be run unrestricted. Function initially named
renderer_command in the private audit is actually a descriptor descend/
ascend transition, not proof of LCD rendering. Active raw film byte is
read via native menu getter, including MONO/ACROS normalization; this is
not proof of ISP preview or output. Keep custom recipe identifiers
separate from stock film property IDs and ordinary menu row counts.

## Gate and preservation
227/227 Python regression groups + 3/3 packer PASS, 15 new test groups.
Original 107 record ZQF2 pack, packer, source DAT, decoded image exact
SHA-256 unchanged; no SD, camera hardware, USB command, firmware write,
boot artifact or PC presentation. No native renderer, real key lifecycle,
async SD lease, ISP preview/commit or real JPEG verified.
Deployment BLOCKED; next qualify visibility/safe lifecycle and separate
display path; only bind compact scene after native input, render and ISP
contracts are qualified. Evidence under docs/evidence/menu-consumer-20261218.

