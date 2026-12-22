# FJ-095 lead implementation — host selection boundary

Status: lead host PASS, awaiting independent Muse review. Native menu ID,
physical OK/Back producer, renderer, runtime memory ownership, application,
non-persistence and V4 SD trial are NOT qualified. No firmware or device build.
The synthetic identity values are intentionally not a stock menu or available
device registration; never bind them to native firmware. No new hardware
results. Camera-qualified recipes remain 0/107.

Stacked on lead PR #51 at 78fee5c5d960b095a97df7a7e29618d8d37e395b.
No changes to #50 or #51. The ten existing core/compact/picker/apply/projection
C/header files used locally were checked against the Git blobs at that ref.

New portable functions in recipe_selection_boundary.c/.h:
- Real ZQF2 zq_validate (including CRC and record validation); validated
  private host snapshot, existing compact picker/session and projection APIs.
  Caller separately verifies the exact recipe pack pin. Private copy is host
  memory, NOT an executable/device memory placement. No C-slot or device API.
- Synthetic 40-byte record accepts mode/identity/subtype/property, selected
  code at +12 and row index at +20, via explicit little-endian reads. Distinct
  synthetic code/row/recipe-ID mapping, not names embedded in a record.
- Three catalog records: IDs 8/9/10, actual names Vintage Kodachrome,
  Kodak Gold 200, Classic Chrome, read and projected from data, not canned.
  Directly use real picker ordering and existing session stage/confirm.
- Separate logical token for each open session and revision per focus.
  Stale token/revision, repeat OK, invalid/mismatched/default/stock record,
  revoked session and Back do not confirm. Current-session malformed focus
  revokes. Logical token is scoped to caller-owned object lifetime; not a
  cryptographic auth credential. Serialized host contract only. DR ISO guard
  rechecked at confirmation. No native event inferred from a record.

## Reproduce
Use branch tip and a clean working directory. From repository root:
```sh
(cd recipe-library && sha256sum -c SHA256SUMS.txt)
cd standalone
tmp="$(mktemp -d)"
trap 'rm -rf "$tmp"' EXIT
pack=../recipe-library/host-extended-107.zqf
sha256sum "$pack"
src="recipe_core.c recipe_compact.c recipe_picker.c recipe_apply.c x100f_recipe_projection.c recipe_overlay_session.c recipe_selection_boundary.c test_recipe_selection_boundary.c"
for profile in "" "-DZQP_COMPACT_DIRECT=1"; do
  cc -std=c99 -Wall -Wextra -Werror -DZQ_EXTENDED_FORMAT=1 $profile $src -o "$tmp/selection-test"
  "$tmp/selection-test" "$pack" || exit 1
done
python3 - "$tmp/fake.zqf" <<'PY'
from pathlib import Path
import sys
Path(sys.argv[1]).write_bytes(b'X'+bytes(10287))
PY
"$tmp/selection-test" "$tmp/fake.zqf"
rc=$?
test "$rc" = 3 || exit 1
cc -std=c99 -Wall -Wextra -Werror -DZQ_EXTENDED_FORMAT=1 -DZQP_COMPACT_DIRECT=1 recipe_core.c recipe_compact.c recipe_picker.c recipe_apply.c x100f_recipe_projection.c recipe_overlay_session.c test_recipe_overlay_session.c -o "$tmp/overlay-test"
"$tmp/overlay-test" "$pack"
```
Run assertions enabled, not -DNDEBUG; fake file MUST be rejected, not just
a printed PASS. If executing with shell errexit, put the negative invocation
inside an if statement or temporarily disable errexit and check result.

## Lead actual receipts
GCC Debian 14.2.0-19. Pack 10288 B, SHA256
3a6fba4b8db66f0ec68712bb2c0067cbb1e7a89dc22766f76545a806075b8028
before/after. Both full and direct profile exit 0:
```
pack negatives: fake magic/CRC/truncation/wrong profile/duplicate/missing required ID PASS
three real recipe projections, OK/Back/repeat/stale revision/session/revoke PASS
snapshot negatives: short/long/default/stock/identity/subtype/range/index-value/null PASS
DR400 policy recheck: low ISO refuses confirm PASS
FJ-095 host selection boundary PASS; native not qualified
```
External fake pack: REJECT invalid pack, exit 3.
ASan+UBSan run passed with ASAN_OPTIONS=detect_leaks=0 and
UBSAN_OPTIONS=halt_on_error=1; initial LeakSanitizer initialization could
not run under the environment's tracing restrictions. No leak check claim.
Existing PR51 session test also freshly passed real 107 and synthetic 255
record traversal/projection, DR400, changed-record rejection. This capacity
check is for the existing session API; the new boundary is deliberately
limited to three synthetic rows. No production file, pack, binary,
firmware, raw device data or temporary test executable changed/committed.
