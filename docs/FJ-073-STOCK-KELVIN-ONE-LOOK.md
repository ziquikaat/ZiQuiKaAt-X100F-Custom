# FJ-073 — stock Kelvin one-look candidate

Issue #30. Documentation-only; no implementation/build/SD/camera/raw upload,
instruction edit, engine, RAM placement, setter, C1–C7/NVRAM, or self-merge.

## Verdict

`KELVIN_TABLE_IDENTIFIED / NO_QUALIFIED_KELVIN_DATA_TARGET_YET`

## Evidence

- Project portable Kelvin domain has 31 points, 2500–10000 K. This is
  project data, not native proof by itself.
- Owner Full contains an exact ascending unsigned-16 sequence beginning at
  `0x00f3fca2`: the same 31 points, followed by 10900, 11900, 13150, then
  zero. Thus native table width/domain is at least 34 entries; project
  domain is a subset, not complete native domain.
- No aligned literal references table start or adjacent starts were found.
  Consumer may use computed/relative addressing, so absence of literal is
  not absence of use.
- Existing evidence does not establish mapping direction in menu action,
  forward/reverse readback, shared aliases/other modes, persistence, or
  whether entry is actual selected temperature versus display/validation
  domain. Numeric sequence match alone is not consumer proof.
- Therefore remapping e.g. 5000 K entry is not yet justified. Smallest
  missing edge: one exact consumer/readback path from ordinary Kelvin menu
  selection through this table to stored/applied value, including reverse
  lookup and persistence behavior.

## Future ordinary-stock comparison plan (design only)

Owner-approved session only: fixed scene/tripod/exposure/focus/ISO/DR/film;
record prior WB/Kelvin and C1–C7; capture Live View reference and fresh JPEG
at two normal stock Kelvin points (e.g. 5000 K and 2500 K or 10000 K);
record displayed setting and EXIF; restore prior setting; verify stock UI.
This establishes visible effect magnitude only, not mod safety or persistence
absence. Ordinary stock settings may persist.

Hardware colour NOT_RUN; 0/107; deployment BLOCKED.
