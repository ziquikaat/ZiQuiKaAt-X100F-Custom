# X100F 2.12 target evidence intake

Current status: no physical camera connected; all entries below are pending
unless backed by an actual observation. Do not copy X-T20 values.

## Stage A: owner-supported settings baseline (no firmware modification)
- Confirm model and installed firmware using the camera firmware display.
- Preserve a charged main battery and separate test SD; record current time,
  active bank, all C1-C7 settings and each WB shift before changing anything.
- Use the official X Acquire settings backup workflow in normal USB backup
  mode if supported. Preserve original private backup; hash it locally.
- Compare the same banks after a normal shutdown and battery removal.
  Do not restore or reset settings without the owner's explicit approval.
- Keep camera identifiers and backups private, outside version control.

## Stage B: stock startup evidence (separate research)
Obtain a target-specific, independently documented startup record from an
authorized source: firmware hash, physical/declared DRAM extent and basis,
board/reset inputs, all placed image addresses/lengths/offsets/encodings/hashes,
entry PC and Pstate plus relevant register values, loader handoff bytes/hash,
flash extent and digest, required assets. Record provenance per field.
Validate candidate with:
  python -m tools.x100f_boot_gate --update PATH --startup CANDIDATE.json

Do not treat a structurally valid record as verified firmware execution.
The pinned XPP application path does not use Boot ROM directly. ROM identity
can be checked separately if obtained lawfully; no service-mode, memory writes,
or firmware changes are authorized by this checklist. No guessed startup
addresses or synthetic defaults in a stock-qualified profile.