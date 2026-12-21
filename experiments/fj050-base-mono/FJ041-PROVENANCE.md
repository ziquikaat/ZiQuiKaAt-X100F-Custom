# FJ-041 provenance and quarantine notice

- Upstream: `LUJUNRU123456/x100f-xpan-mod`
- Exact commit: `c2c7eccc37d99e5ae51885f0a03499eb556bff02`
- FJ-039 candidate SHA256: `c809db6998343b99d351761224d2a9eba0f85a34f97b536ca7226096c1886daf`
- Primary pinned source: `scripts/build_v2_sd_boot.py`, SHA256 `b4318246cb5432323c6b32f826a0b4ea1ee562f8ff02c73030cf5bb84dea0f04`
- Entry geometry source: `scripts/lut_fitter.py`, SHA256 `c43a6c744e8be9ee7a7d5af87881d9efb2516244de9f76f20b24c7535b876653`
- License: GPL-2.0-only; exact upstream `LICENSE` retained beside derivative.
- Derivative: `xpan_base_six_isp.py`, SHA256 `5b4a6f23f78dfd0e9d7d9938320b02c5739e925857fa60381d932d2672bd77fc`

Retained exactly from the FJ-039 candidate: curve helper and six ISP hook
fragments (candidate lines 354-513), plus literal/branch finalization
(candidate lines 596-621, with only comment/assert-message narrowing).
Selector is a bounded BASE-only replacement for candidate lines 322-352.
Entry packing follows pinned `pack_entry_256` geometry but fixes slot=7,
film=0, flags=0x001f and validates ranges instead of masking/truncating.
Install plan is exactly the six section-6 ISP hook edges.

Removed relative to FJ-039: string/menu table builders, GetString fragment,
4:3 JPEG/OVF fragments and constants, aspect/menu install edges, Micro tail
hook install edges, and all configurable feature/install inputs. Micro
Stage-1 remains only the previously studied eventual carrier; no carrier or
boot image is created or installed here.

This is a job-local research derivative only: not upstream, production, a
complete builder/CLI, installable package, SD boot, payload, or deployment
candidate. Encoders remain unresolved on disk. Synthetic host qualification
does not prove RAM ownership, loader fail-stop, recovery, whole-firmware
NO_NVRAM, native recipe application, preview/JPEG, or hardware safety.
