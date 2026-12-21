# FJ-027 — XPan BASE/ISP source reverse engineering

## Verdict

**BASE/ISP is a viable research candidate only; deployment remains BLOCKED.**
The exact-commit source proves a coherent selector and parameter-builder override
mechanism. It does not prove safe RAM ownership, stock recalculation/publication,
LiveView/JPEG correctness on hardware, Fn3 ingress, exclusive claim, backup, or
recovery. Hardware: **NOT_RUN**. No self-approval.

## Provenance and scope

- Public repository: `LUJUNRU123456/x100f-xpan-mod`, exact commit
  `c2c7eccc37d99e5ae51885f0a03499eb556bff02`, GPL-2.0.
- Read-only fetched into the job folder; builder was not imported or executed,
  nothing installed, and no third-party code copied into FujiOS production.
- `scripts/build_v2_sd_boot.py`: 58,857 B, SHA-256
  `b4318246cb5432323c6b32f826a0b4ea1ee562f8ff02c73030cf5bb84dea0f04`.
  Byte-identical to the 2026-12-17 scratch review copy.
- `scripts/lut_fitter.py`: 23,142 B, SHA-256
  `c43a6c744e8be9ee7a7d5af87881d9efb2516244de9f76f20b24c7535b876653`.
- Exact private X100F 2.12 stock RAM image rehashed:
  `0c7cd9050b67807796c9f195453dc439f2ef470a77254fb670b96d6048eb2ae5`
  (44,969,984 B). Private bytes/disassembly stayed on MSI.

## Selector and entry format

`lut_fitter.py:25-45` declares active-slot byte `0x0112307D`
(`0..6=C1..C7`, `7=BASE`) and the six sites. In
`build_v2_sd_boot.py:344-850`, `find_custom_filter(ctx)` reads film ID from
`ctx+0x52`; `find_by_fsim` then requires an exact match of both active slot and
film ID against 256-byte table entries. Entry layout (`lut_fitter.py:109-150`):
slot/film/flags, 3×3 matrix, 2×2 chroma, luma bounds/bands, three 28-point
curves, UTF-16LE name. Film IDs: PROVIA 0, VELVIA 4, ASTIA 5, PRO_NEG_STD 6,
PRO_NEG_HI 7, CLASSIC_CHROME 8.

Entries are fitted/packed at build time (`build_v2_sd_boot.py:1027-1041`) into a
RAM table. The inspected engine only reads that table; no runtime recipe update
path was found. A BASE-only entry is representable (`slot=7`), and ISP hooks are
installed whenever at least one fitted entry exists (`:1141-1160`).

## Six-hook table

All six expected displaced prologues match the exact private stock image.
Direct-BL caller lists below are bounded exact-target observations, not an
exhaustive indirect-call proof. On selector miss or disabled stage flag, each
hook restores its saved registers, emits the displaced stock prologue, and
branches to `site+4`, so the stock builder runs. On match, the first five skip
the stock builder and return after writing parameter-struct fields; they do not
themselves write ISP registers or explicitly commit/publish parameters.

| Hook | Site / stock prologue | Inputs and match output | Direct BL callers | Path evidence |
|---|---|---|---|---|
| `mat3x3` | `0x014E07F8`, `push {r4-r10,fp,lr}` | `r0=out`, `r1=ctx`; flag bit0; `out[0]=1`, 9×s16 matrix to `out+2..+19` | `0x014DE79C`, `0x014E0D54` | Shared/unknown; wrappers call it for two output structs. No LV/JPEG proof. |
| `lv_curve` | `0x014DEAF0`, `push {r4,fp,lr}` | `r0=ctx`, `r1=dst`; flag bit1; 3×(28 curve points + `0x3fff,0`) to `dst+0x6C`, 180 B | `0x014D7F44`, `0x014EA650` | Upstream calls this LiveView; caller structure is consistent with a distinct curve destination, but hardware LV publication is unproven. |
| `st_curve` | `0x014E1388`, `push {r4,r5,fp,lr}` | `r0=ctx`, `r1=dst`; flag bit1; same 180 B curve block to `dst+0x4A` | `0x014D7964` | Upstream calls this still/JPEG; distinct destination/caller cluster supports separation, not JPEG correctness. |
| `chroma2` | `0x014DC758`, `push {r4-r9,fp,lr}` | `r0=ctx`, `r1=ch`; flag bit2; `ch[2]=1`, 4×s16 to `ch+0x2A` | `0x014D7A54`, `0x014DEC38` | Shared/unknown. |
| `luma5` | `0x014DCF94`, `push {r4-r6,fp,lr}` | `r0=ctx`, `r1=ch`; flag bit3; `ch[5]=1`, 4 bound bytes + 10 halfwords from `ch+0x60` | `0x014D7A9C`, `0x014DEEC4` | Shared/unknown. |
| `hue_off` | `0x014DD20C`, `push {r4-r10,fp,lr}` | `r0=ctx`, `r1=ch`; flag bit4; recreates prologue/frame, `r5=ctx`, `r4=ch`, branches to stock `0x014DD238` | `0x014D7ACC`, `0x014DEF84` | Partial stock resume at upstream-declared identity target; identity semantics/hardware effect unproven here. |

Important fallback nuance: flags are per-stage. A matched entry with some
flags clear produces a mixed custom/stock parameter set. There is no explicit
clear/invalidate operation when leaving BASE; stock behavior resumes only when
stock builders are invoked again and miss. Whether slot/film changes always
trigger complete recalculation and publication, and whether stale parameters
can persist meanwhile, is **UNKNOWN**.

## BASE transient behavior

BASE is not a separate transient recipe system in XPan. It is selector value 7
in the same static filter table. Therefore:

- Static at boot/build: fitted entries, names, engine, hook patches.
- Runtime-variable: active slot byte and `ctx+0x52` film ID select an entry.
- Recalculation trigger: invocation of the stock parameter builders; the ISP
  hooks themselves do not initiate recalculation.
- No-match: stock builder fallback per stage, as above.
- Leaving BASE: no explicit XPan clear path in the ISP hooks; depends entirely
  on subsequent stock builder invocation/publication.
- The QoL BASE WB-shift restore hook is separate: if active slot `<7`, it copies
  that slot's WB shift to live, then calls `0x014B8AC0`. That call was already
  rejected in FJ-001 as an unqualified temporary-ISP override; this job does not
  upgrade it to a proven refresh/publication edge.

## Persistent C-bank/NVRAM separation

The ISP selector/hooks contain no call to the persistent QoL paths. Conceptually
they are separable. In the upstream artifact they are not cleanly separated:
one unified engine is always assembled (`build_v2_sd_boot.py:1069-1072`), and
GetString is installed unconditionally (`:1162-1166`).

Persistent or C-bank-affecting QoL mechanisms:

- Kelvin guard at `0x00BEB740`: changes live Kelvin property behavior.
- WB-shift copy at `0x00BEB8FC`: writes 24 B into C-slot reserved space and its
  shadow on save/reset; loads slot-to-live on select.
- Auto-save at `0x00BE24E0`: for active/Q-menu slot `<7`, writes recipe/WB-shift
  properties into that C slot and calls `write_custom_slot` at `0x00BB63F4`,
  upstream-identified as NVRAM persistence. This directly violates FujiOS's
  no-C-save contract and is unsuitable.
- BASE WB restore at `0x014B8F24`: copies C-slot WB shift to live; not an ISP
  filter clear and not needed for a BASE-only transient design.

`--no-qol` (`enable_qol = not args.no_qol`, install block `:1168-1218`) removes
the QoL patch/entry edges. It does **not** remove the emitted QoL code from the
unified engine; dormant auto-save code, including the BL to
`WRITE_CUSTOM_SLOT_ADDR`, remains in engine bytes. Thus `--no-qol` is not a
no-internal-write proof for the upstream artifact, although dormant code has no
installed entry edge in that build mode.

RAM boot versus runtime persistence must stay distinct: upstream claims the SD
boot/engine/table are RAM-session resident, while QoL auto-save deliberately
persists through Fujifilm's settings/NVRAM API. Neither claim qualifies FujiOS
placement or safety. XPan's declared `0x00103000..0x00107C00` gap intersects the
stock L2 allocator arena; the prior rejection stands and usable bytes remain 0.

## GetString, `.cube`, and the 107-recipe contract

GetString at `0x025DAB10` (stock words verified) redirects aspect labels and,
on active-slot/film match, returns the entry's UTF-16LE name. It is a menu-label
mechanism only; it proves neither Fn3 takeover nor recipe application.

`.cube` fitting produces hardware parameters: matrix, RGB curves, chroma,
luma bands, and hue bypass. It does not encode native FujiOS recipe fields such
as WB mode/shift, grain, DR, highlight/shadow, color, sharpness, NR, or exact
film-simulation semantics. Unsupported fields remain unknown; there is no fake
equivalence. Substituting fitted `.cube` parameters for the 107 native recipes
would break the existing contract. At most, this is a separate approximation
layer requiring its own qualification.

## Comparison with FujiOS evidence

Genuinely new verified anchors relative to FJ-001/FJ-014–FJ-017: six exact
parameter-builder sites/prologues, bounded direct callers, active-slot byte,
`ctx+0x52` film selector, BASE=7 table semantics, output offsets, per-stage
fallback, and GetString site. These do not close Fn3 ingress/claim, normal
C_REC entry, placement/reservation, loader fail-stop, backup/restore, preview
publication, or JPEG correctness.

Classification:

- **Transferable concept:** BASE-only selector, exact slot+film predicate,
  per-stage stock fallback, separation of label lookup from color application.
- **Unqualified dependency:** builder caller → parameter struct → ISP register
  publication chain; LV/still semantics; recalculation on BASE entry/exit;
  hue-identity target; active-slot/context ownership and concurrency.
- **Unsuitable:** upstream unified artifact as-is, declared RAM gap, default
  crop/GetString coupling, all QoL C-bank/NVRAM paths, `.cube` substitution for
  native recipes, copying GPL code into production without a licensing decision.

## Next gate

One precise host/paper gate before any implementation: prove, from exact stock
caller/control anchors only, the complete recalculation/publication chain for
both curve destinations and the shared stages—specifically what invokes each
builder on BASE entry, film change, BASE exit, preview, and capture; which
struct fields are consumed; and what invalidates stale custom parameters.
Missing evidence is that chain plus an independently reserved memory owner.
Until then, stop at research; do not build a payload or propose hardware use.

## Preservation checks

- Protected scene/lease/compact/STATUS hashes and 107-recipe pack hash unchanged
  (see `evidence.tsv`).
- Pinned FujiMod upstream HEAD
  `d2310b0f505337023f3e41883c2ecd9c15c56337`, clean.
- Only job-local result/evidence/probe/source-review files were written.
- No production edit, payload, SD/USB/camera/flash/VM/external contact, install,
  builder execution, or broad firmware scan.
