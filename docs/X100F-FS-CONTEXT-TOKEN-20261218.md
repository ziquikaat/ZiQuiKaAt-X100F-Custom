# X100F 2.12 — logical drive token and filesystem context banks (MSI, 2026-12-18)

Continue native SD read integration, exact stock image only. No camera, card,
USB, flash, boot, other model, virtual machine, service commands, C1-C7 or
physical JPEG evidence. No stock code or raw decompilation copied to project.

## Verified new native findings

- 36 focused static function observations across five read-only Ghidra jobs
  (34 new candidates, two rechecked owner/publish functions); all report
  function creation/decompile success. Context slot init 0x9676dc produced
  a decompiler unreadable-address warning; do not regard its decomp as fully
  qualified. All project changes discarded. Independent audit checks exact
  DAT/image hashes, summary counts, actual operands/branches, references.
- The prior three context transition targets are NOT simple independent
  handle operations. At 0x96fec4 / 0x970008 / 0x97015c they map 18
  shared words into/out of a context bank 0x9c195c + 108 * index. All 18
  save and restore mappings match via affine operand provenance. Restore
  additionally zeros 0x9c191c. Clear zeros 17 indexed fields; offset 72
  (associated with global 0x9c18d8) is not cleared by that routine. This is
  observed behavior, not proof of what the retained field means. A shared
  pointer readback cannot certify context independence.
- Downstream calls 0x973778 / 0x973798 / 0x973788 lead to 0x9793f4 /
  0x979490 / 0x979450. They save/restore/clear four more words in two
  8-byte-stride indexed banks, and call lower layer. At 0x9563b4 /
  0x956420 / 0x9563ec exact argument provenance shows 56-byte copy in
  either direction / zero fill between global 0x9acc2c and slot block
  0x9acb80 + 56 * index. This strengthens the prohibition on calling
  context switch from a new scene: it has broad mutable shared state and
  further downstream calls. None were executed. No global state is
  borrowed or written by our bridge.
- **Exact logical drive descriptors**: paired tables at 0x988230 and
  0xa88230 match, each three 4-byte descriptors. Independently observed
  field-1 enable check, letter comparison and field-2 selection loop at
  0x9678e4 (root length 12 bytes).
  | Character | Stock enabled flag | Index | Other tag (meaning unqualified) |
  | --- | --- | --- | --- |
  | A | 1 | 0 | 8 |
  | B | 1 | 1 | 10 |
  | C | 0 | 2 | 9 |
  These are static logical descriptors only. Do not conclude which
  enabled slot is physical SD; do not enable C.
- Actual drive-token publication at 0x967960: caller record pointer+8
  yields descriptor; char at descriptor+52 is normalized from a-z to
  A-Z. Independent 0x9678e4 lookup determines slot index; local init
  record has index at +16, logical token at +20 and second byte at +22.
  Link at 0x967be4 to 0x96a6c0; indexed byte stores at 0x96a99c and
  0x96a9b4 publish to slot offsets 0 and 1. Verify width: index load is
  32-bit, token and secondary field are bytes.
- Runtime token lookup is exact, not guessed: 0x96bb04 reads the byte
  at base + 108 * index. 0x96bb2c compares tokens at offsets 0,108,216,
  returning 0/1/2 or -1. Five independent unconditional direct callers;
  0x9686e0 normalizes and verifies A-Z, then invokes lookup and handles
  not-found; 0x96b72c feeds first byte of caller path at 0x96b764. This
  proves logical drive-letter-to-context association but neither the
  physical mount's stable generation, handle ownership, nor task
  synchronization. The 12-byte file request found previously still
  requires native private callback and safe publication.
- Exact ref counts reproduced for twenty primary context fields and two
  static descriptor roots. No alias completeness or live lease proof.

## Reproducible output

tools/x100f_fs_context_token_audit.py (SHA256
5646057597996da02dcfec10e6ee9312aa655c26b34ffcc6ca85858a2289c9f2)
runs with python -B -m tools.x100f_fs_context_token_audit and exact
private --image --dat --analysis --deps, exclusive --out.
PASS: 36 focused function observations, 18/17 primary words, four second
layer words, 56 byte third block, exact indexed logical token.
docs/evidence/fs-context-token-20261218/result.json SHA256
5654973c022bea569e367a03cfc784a11f272a71eada1fb384386c62440790d6.
No full regression or repeated host/ARM compile: previous verified C/ARM
bridge unchanged. Selected checkpoint
C:\Projects\ZiQuiKaAt-FujiOS-checkpoints\fs-context-token-pre-edit-20261218-184129
(8 files, checked unchanged before report/status append). Existing 107-pack,
packer, scene, bridge C/h/test and previous evidence untouched.

## Next exact native boundary

The static logical A/B slot identification is now verified; do not confuse
it with physical SD or a lease. Follow descriptor registration/lifecycle
and physical driver ownership, including 0x967440/0x9676dc/0x9677c0,
0x9686e0 → 0x96c5b0 and actual mount revocation. Resolve physical identity,
worker ownership and callback/handle without switching global context or
calling unbounded stock waits. Bind zqsd_port only when those semantics are
qualified. No native port, physical Fn3, preview or JPEG evidence yet.
Deployment remains BLOCKED; no package or device action performed.
