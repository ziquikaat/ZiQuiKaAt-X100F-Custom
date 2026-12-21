# FJ-030 Result — X100F 2.12 film/BASE-change producer gate

Status: **UNKNOWN / PARK** for the film/BASE-change trigger. Awaiting ChatGPT lead review; not self-approved.
Hardware: **NOT_RUN**. Deployment: **BLOCKED**. Scope: bounded read-only/static, job-local probes/evidence only. No production/source/pack/upstream edits, no payload/SD/device/camera/NVRAM/flash/VM/install/external contact.

## Firmware identity
- Exact private X100F 2.12 analysis image on MSI (bytes not copied here): SHA256 `0c7cd9050b67807796c9f195453dc439f2ef470a77254fb670b96d6048eb2ae5`, 44,969,984 bytes; rehashed match in probe6–probe10.

## Verdict
- **PROVEN (static):** dirty bit `0x10` at `0x1b81c12` + active bit `0x80` at `0x1b81c1d` gate both recalculation wrappers; explicit dirty producers exist; full/incremental/pending/deferred software lifecycle as below.
- **CONDITIONAL:** the three full-wrapper caller sequences that set many flag bits, clear guard bytes and call init/update helpers are initialization/rebuild-like. Classification is not proven; they are **not** proven runtime film-change producers.
- **UNKNOWN / PARK:** no proven connected edge from a stock film/BASE-setting change to a dirty producer. XPan static BASE selector is not runtime trigger authority. Per task, stop here; do not start another scan/task.

## Gate and lifecycle (probe9/probe10, evidence.tsv)
- Active helper `0x1662e2c`: if active clear, sets active bit and byte `0x1cf4db2=1`, returns 0; if already active returns `0x86`. This is **not** dirty production. Adjacent `0x1662e84` clears active + that byte and calls `0x1657f24`.
- Full wrapper `0x1662ed0`: dirty clear -> return without clearing dirty. Dirty set + active clear -> skip recalc, clear dirty. Dirty + active -> load fields from struct `0x1c62fc4` (+0,+4,+30,+32,+8,+84) and pass settings pointer `0x1c9c29c` to full recalc `0x1658110`, then clear dirty (BFC bit 4). Field semantics UNKNOWN.
- Incremental wrapper `0x1662f58`: independent early guard byte `0x1b6bed2==1` returns immediately leaving dirty set. Then same dirty/active gates; dirty+active calls incremental recalc `0x1658640`, sets pending `0x1bd9dce=1`, clears dirty. Active-clear path skips recalc/pending and clears dirty.
- Deferred `0x1663004`: pending==1 -> call `0x1657f00`, then pending=0. Sole aligned BL candidate `0x166125c` in fn `0x1661088`; preceding conditional exits (`0x1661248`, `0x1661258`) can skip it, leaving pending set. No same-invocation or eventual completion guarantee.
- Mask/dirty/pending clears are software bookkeeping, not hardware acknowledgement/readback/restoration (FJ-029 qualification stands).

## Dirty producers and callers
- Explicit writer search (adjacent MOVW/MOVT materializations of flag bases, byte accesses to dirty byte): 52 candidates = 39 SET10, 2 CLEAR10 (the wrappers), 6 ORR_NO10, 4 BFC_NO10, 1 false-positive OTHER (`0x1660958`, base register reused). Indirect/table/task/aliased writers are **not** excluded.
- SET10 sites include the three init-like stores `0x165378c`, `0x1653db4`, `0x16543d4` (ORR #0x11) and a setter cluster around `0x165e000–0x1660200` plus `0x16613b8`. Full list in probe3.txt / probe10.txt.
- Aligned unconditional BL candidates (not CFG-exhaustive): active helper 4 (`0x16537c0`, `0x1653de8`, `0x1654458`, `0x16614e4`); full wrapper immediately after each (`0x16537c4`, `0x1653dec`, `0x165445c`, `0x16614e8`); incremental 3 in fn `0x1661088` under state bytes `0x1b6b680`, `0x1b6b82c`, `0x1b6b9d8` ==1; deferred 1; each recalc sole candidate inside its wrapper.
- Fourth full caller `0x16614e8` runs only if active was clear; no local dirty set seen — dirty may have been set earlier/elsewhere.
- Contrast / generic producer: setter `0x165ee2c` compares input words +0/+4/+8 against settings global `0x1c9c29c`, copies 12 bytes on change, and only with flag+active does ORRNE dirty #0x10 (`0x165ef58`/`0x165ef5c`). Dirty production is therefore generic settings-change machinery, not film-specific proof. Another producer `0x165e29c` sets dirty after helper `0x1661b38` when active; input semantics UNKNOWN.
- No established caller/input edge ties any SET10 setter to the stock film-setting UI/property. That missing edge is the blocker.

## Curve/property dataflow (does not close the trigger)
- Shared curve helper `0x14e1118`: property getter `0x00cbfd5c` with ids `0xb5`, `0xf740–0xf746` in branches; ctx+81 gate; ctx+102 indexes u16 property table `0x1897210` (first ids `0xfb2b`…); ctx+82 indexes table `0x1897cd0` with stride 6 u16 in one branch; ctx+320 and ctx+88 also consumed.
- In setter cluster `0x14e9000–0x14f0000`, only ctx+82 store found is init-zero `0x14eac2c`; ctx+81 has one store `0x14ebe6c` (rn=r4); ctx+102 none. Producers/semantics of ctx+81/+82/+102 remain UNKNOWN. Project text search found no `1c9c29c`/`1c62fc4`/`1b81c12`/`1897210` catalog mapping; `f740` hits are not exact-model proof. No film identity inferred from names/ids.

## Full vs incremental choice
- Full is called after active-set in init-like sequences; incremental is called from fn `0x1661088` under separate state bytes, subject to early guard. No proven selector ties a film/BASE change to either path. Choice semantics UNKNOWN.

## BASE-only experiment / still-JPEG
- Runtime BASE-only experiment: **paper acceptance design only (CONDITIONAL)** — gate/recalc path is coherent, but film/BASE source edge, RAM reservation/ownership, injection, restore/cancel and hardware verification are unqualified. No modification/injection plan is claimed qualified or feasible to run.
- Still/JPEG consumer: **UNKNOWN**. Preview/publication evidence is not capture proof. No independently evidenced real data-flow edge to still/JPEG was found in this bounded pass.

## Missing evidence / next action
1. Caller/input semantics of setter-cluster entries: which settings field (in `0x1c9c29c` / `0x1c62fc4`) is film/BASE, with exact-model catalog/property cross-check and an unrelated-change contrast.
2. Indirect/table/task edges into wrappers/setters not covered by aligned BL + explicit-alias search.
3. Producers/semantics of ctx+81/+82/+102 and guard/state bytes.
4. Hardware frame/preview/JPEG verification — separate qualified stage only.
Next action: lead review; park trigger as UNKNOWN unless lead assigns a new bounded job with a concrete edge. Do not expand scans independently.

## Files changed (job-local only)
- `probe1.py/.txt` … `probe10.py/.txt` (read-only probes; probe9/probe10 added in final pass), `evidence.tsv`, `result.md`, `verify.py/.txt`. Prior artifacts preserved.
- Protected verification (probe9): pack `local-vault/host-extended-107.zqf` SHA256 `3a6fba4b8db66f0ec68712bb2c0067cbb1e7a89dc22766f76545a806075b8028` (10,288 B); `standalone/recipe_compact.c` `be3e7444484fbe2e7a74e528d1dc089f86cf0c2a751eb1ce6771d85bbda4bd6a`; `.h` `83d96428a062f545fda9020998bf49aa5db57b04de878134fef7b91a8e54b7a4`; `docs/STATUS.md` `25498fc67e755cb21599289f82a5b44a7304e20113380b92c92b9109f4fc54b8`; upstream FujiMod HEAD `d2310b0f505337023f3e41883c2ecd9c15c56337`, status porcelain empty.
- Static: PASS for gate/producer/lifecycle mapping; film trigger UNKNOWN. Host: probes ran read-only on MSI. Hardware: NOT_RUN. Deployment: BLOCKED.
