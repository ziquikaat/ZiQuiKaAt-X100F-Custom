# X100F 2.12 — native Film visibility orchestration (2026-12-18, MSI)

## Scope and result
Resume the exact 2.12 private image and existing host checkout. Do not replace the
107-recipe pack, standalone packer, established audits, upstream checkout, or
official firmware. No camera/device/SD/USB access or flash/boot artifact.

New independent host audit: `tools/x100f_native_visibility_audit.py`.
The actual stock Fn3 logical route emits one mailbox, and the existing bounded
consumer prepares the stock Film root. Copy its prepared CPU registers, stack and
synthetic pages into the full offline arena. Start the native visibility
orchestrator. Each of its nine policy calls executes the qualified native
policy/callback/recursive paths **in that same arena**, without writing a policy
result into a CPU register. Check original row order, native return status,
callback/row/orchestration stack balances, independent selection/root oracle,
write ranges, immutable RX pages, and full non-stack synthetic BSS comparison.
The prior test's modeled per-row result is not used.

Fixture boundary: prior mailbox consumer still uses six pre-open side-effect
stubs and a modeled snapshot copy. At the prepared boundary seed coherent prior
snapshot index/count, shooting ID, shadow context and mode, active raw Film,
Function Lock kind=0 and all binary lock flags=0, scene and unknown probe=0.
Everything else is synthetic RAM; outside callback frames BSS reads are recorded,
not a fully qualified live ownership map. Callback reads are bounded to the
prior root/probe/scene and qualified lock-family reads. No hardware/UI claim.

The initial 250,000 total-instruction cap stopped after six rows; no pass was
claimed. Use the existing 250,000 **per-row** cap, 16,000 orchestrator cap,
and aggregate cap of 2,266,000. No code/write allowlist broadened for the run.
Single-context follow-up passed nine native rows; it overlaps the final grid,
so do not add it to the totals.

## Final grid
- Nine numeric shooting IDs (0,29,31,32,33,34,35,36,44), modes 4/7, contexts 0/1,
  active raw Film 0/5: 72 contexts, 648 native row returns.
- Status 0: 348; status 2: 120; status 3: 180. Status 1 not observed.
- 52 cases return 1 with nine displayed rows; 20 return 0 with zero displayed
  rows (no selectable row). 24 cases have mixed policy statuses (0/2).
  Mixed visible/hidden rows were not observed in this grid; the older modeled
  oracle test is not evidence of native occurrence.
- 4,872 balanced callback returns; 1,392 recursive policy calls. Maximum
  362,906 instructions for a complete orchestration; no unqualified code,
  no forbidden write, no setter, no C-slot or persistent mutation.
- 286 project tests and 3 standalone tests passed, including six new pure
  guard/oracle tests. The standalone test count is separate.

## Evidence and provenance
- Aggregate evidence: `docs/evidence/native-visibility-20261218-resume/result.json`
  SHA256 c48d825c26b89d4583bcc072cc05bffe4a6d21c54375bd3fc67fd77c183b7897
- Private run: native-visibility-20261218-04.json, invoked with --grid.
- Audit SHA256 c4bde7590f4a299ee738d634fa0e30a18a7ff820ccc7d507c60d6caaaf7fccc8
- Tests SHA256 1cbbb6a49af76ab72ba8b6a26634ce7d2b0f9c3cf0ebc92c96df2e392f043cc3
- Original DAT SHA256 c0d4c31985aaf793e060924fbfdfbd7cf205a27986cda43c1806688e01523f89
- Private decoded analysis image SHA256 0c7cd9050b67807796c9f195453dc439f2ef470a77254fb670b96d6048eb2ae5
- 107 recipe pack SHA256 3a6fba4b8db66f0ec68712bb2c0067cbb1e7a89dc22766f76545a806075b8028
- Packer SHA256 5375b9e1d0602113f70dc3810855a93d7b0c213abb09095d8ee70d766edff4d6
- Pre-edit checkpoint C:\Projects\ZiQuiKaAt-FujiOS-checkpoints\film-native-visibility-pre-edit-20261218-134121; 348 files verified unchanged before STATUS append.

Reproduction: use the existing private exact DAT/image/recipe/locator/catalog and
pinned Unicorn/Capstone deps with `python -m tools.x100f_native_visibility_audit
--image ... --dat ... --recipe ... --locator ... --catalog ... --deps ... --out
<new-private-output> --grid`. Exclusive output creation, no stock writes.
Regression: `python -m unittest discover -s tests -q`; from standalone:
`python -m unittest test_recipe_pack -q`.

## Next boundary
Qualify the actual downstream caller after the completed visibility
orchestration, starting with bounded offline renderer-entry and state ownership.
Expand native contexts for lock/scene/snapshot variation and all valid Film raw
values if relevant; do not assume native status 1 or mixed hidden states. Actual
LCD/EVF, live-view preview, direct apply, real JPEG, SD lease, scratch lifetime
and serialization, ISP and recovery still unqualified. No deployable payload,
physical test approval, or production readiness.
