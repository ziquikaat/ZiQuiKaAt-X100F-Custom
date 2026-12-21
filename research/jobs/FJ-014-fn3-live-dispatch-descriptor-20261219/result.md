# FJ-014 Fn3 live dispatch descriptor — result

Status: PARTIAL / BOUNDARY. Hardware NOT_RUN. Deployment BLOCKED. No self-approval; awaiting lead review.
Read-only static analysis on exact image `analysis-only-stock-ram.bin`, size 44,969,984, SHA-256 `0c7cd9050b67807796c9f195453dc439f2ef470a77254fb670b96d6048eb2ae5`. Capstone unavailable on MSI; exact raw ARM decoding used and manually verified for shifted operands/UXTH/SXTH/MUL. Nothing installed. No project/upstream edits.

## Verdict per edge

1. UI loop -> group0: PROVEN with conditional filter.
   - Receive `0x145754c` at `0x1394558`/`0x13946b0` into ctx `0x119d998`; on success post-receive `0x1457f2c` at `0x1394564`/`0x13946bc`.
   - `0x1457f2c` returns 0 (event live) when flag byte `0x11b4cb8+0x77==0`, or when `ctx+0xee28==0` for non-special codes. Only when flag set and `ctx+0xee28!=0` does it consume: phase!=0 returns 1; phase0 codes 2-5 get special handling and return 1; other codes return 1.
   - r7 derivation `0x1394564..0x139475c`: r7=1 if filter returns 0, or `0x149ec3c()==0`, or code is 6/`0x2004`/13/14/`0x202d`. Helpers `0x14d73a8`/`0x14d5aa4`/`0x14d720c` returning 1 force r7=0. If r7==0, code/+4/phase are cleared at `0x1394754..5c` before group0; if r7!=0 the event stays live into `0x13948e0 -> 0x1368190 -> 0x136752c` (group0/UI reader).
   - Therefore DSC4 ON/REPEAT/BREAK normally reaches the UI reader live with phase intact; it is consumed/cleared only in the filter special mode or forced-clear helper paths. Phase is distinct from selector4.

2. Dispatcher `0x1367364`: PROVEN arithmetic.
   - `desc=word[0x1886b60+g*4]`, `cb=word[0x188bb40+g*4]`, `cb2=word[0x188d274+g*4]`, `ev=half[0x1b8a91c+g*2]`, `state=half[0x1b56060+g*2]`, `cols=half[0x1871d00+g*2]`.
   - `index=uxth(cols*ev)` (`mul` at `0x13673bc`, `uxth` at `0x13673c0`); entry at `desc+index*4`; `cbidx=half[entry]`; callback `cb[cbidx]` null-checked, BLX at `0x13673ec`. Helper `0x1458210` stores group/state/event to ctx+`0xb486/b488/b48a` and debug-logs via `0x14a85e4` (scene name table `0xf4f5a0`).
   - Second halfword signed: `second>0` calls `cb2[second]` BLX `0x136741c` (result ignored, first result returned); `second<=0` stores `-second` to state array at `0x1367428..38`.
   - Descriptor data is `[event][state]` rows of `cols` entries (group0 cols13, group49 cols9, C_REC group70 cols38); negative second values are bounded by cols, consistent with `-(next state)`.

3. Concrete DSC4 -> A/B row: PROVEN as descriptor data, with one boundary.
   - Group70 is `C_REC` (scene name table `0xf4f5a0[70]`), reader `0x13775b4`, desc `0x1876b34`, cb `0x188dd58`, cb2 `0x1885d04`, cols38.
   - Reader70 DSC4/57 case at `0x1377d88`: phase0 -> ev38, phase `0x400` REPEAT -> ev39, phase `0x800` BREAK -> ev40, each storing ev to `0x1b8a91c+140` and calling dispatcher group70.
   - Descriptor rows at state4: ev38 idx1448 cbidx257 -> `cb[257]=0x13d5224` (A); ev39 idx1486 cbidx275 -> `0x13d6850`; ev40 idx1524 cbidx281 -> `cb[281]=0x13d6c84` (B). All second=1.
   - So in C_REC state4, DSC4 ON maps to A, REPEAT to `0x13d6850`, BREAK to B. This closes the static invocation edge DSC4+phase -> selector-4 A/B pair at descriptor level.
   - BOUNDARY: decoded dispatcher index is `cols*ev` with no state add, while A/B rows sit at `ev*cols+4`. Runtime descriptor base must therefore be state-offset (`desc+state*4`) for those rows to be selected. The writer that offsets the descriptor pointer table was not located in bounded movw/movpair/literal searches (only dispatcher materializes `0x1886b60`). This is the single remaining static boundary; it does not change the row mapping, but the state-offset mechanism is not yet proven.
   - Reader70 is called from 22 bounded BL sites in the group0 callback cluster; e.g. group0 ev4/state3 cbidx16 -> `0x1394c24`, which calls reader70 when `0x1455198()==6` (mode7 takes another path). Shooting owner is therefore C_REC group70 reached via UI group0 callbacks, conditional on mode/state predicates not fully decoded.

4. Claim/stock authority: UNKNOWN.
   - Dispatcher returns first callback result; second callback result ignored; readers store result; decoded UI loop slice does not use group0 result to suppress stock behavior. No exclusive claim/owner or stock-suppression authority is proven. A/B internal gates (FJ-006/012/013) remain the only stock-behavior control evidence.
   - Secondary DSC4 forwarding (`0xea3980`, IDs `0x109/0x189`) remains a separate transport; no data-flow link to A/B was proven and it was not pursued further per task.

## Single next dependency
Prove the runtime descriptor-base state-offset mechanism (who writes `desc ptr table[g] = desc + state*4`, or equivalent) and the C_REC state4 entry predicate / mode6 owner condition. Without that, physical Fn3 press claim/release in shooting state is statically mapped but not fully invocation-proven.

## Baselines unchanged
- `standalone/x100f_native_recipe_scene.c` `b99c69b7cd37915d907f61784ecc4e39ec1696dc063f2d81ca2f1a034aac7c88`
- `standalone/x100f_native_recipe_scene.h` `6d5aff40224bdcc762635959560e59539ed0987f4ca2e1e63bfbe132a69b3a32`
- `standalone/x100f_native_lease_lifecycle.h` `13bc03b42fe83d15b81a4c38a02a8cafd61d3c74d1b658e06ca04151f7718a78`
- `local-vault/host-extended-107.zqf` `3a6fba4b8db66f0ec68712bb2c0067cbb1e7a89dc22766f76545a806075b8028`
- `docs/STATUS.md` `413467515ca1f18478e52f47f60a8d00eaada917a0ebe0c574e0f834be8ea354`
- Upstream HEAD `d2310b0f505337023f3e41883c2ecd9c15c56337`, clean.

Hardware NOT_RUN, deployment BLOCKED, 0 hardware-qualified recipes. No SD/device/flash/boot/patch. Awaiting lead review; no self-approval.
