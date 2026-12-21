# FJ-084 — Film Simulation Swap host candidate

Owner Full `bfbdda4c…4358`, property `UI_SETP_FILM_SIM 0x1d6`, table
`0x00e5a598`: 20 rows + sentinel. Existing backup mapping: PROVIA storage 0,
ACROS storage 14. Rows: PROVIA internal 0; ACROS internal 11.
Private derivative swaps only internal words at `0xe5a5a0` (0→11) and
`0xe5a6a0` (11→0), preserving storage/labels and column uniqueness.
Whole-file diff exactly 2 bytes; same size; SHA-256 7bc4c90dd33a1c04c6c0eb237d3878c78adc1f6f9f2f0b2931b6798b3d2bcd4a.
Quarantined LAB_NOT_FOR_SD. No SD/camera/hook/RAM/tracer/flash.
Expected if later approved: select PROVIA→ACROS mono, ACROS→PROVIA colour,
control unchanged. Live View/JPEG/C1-C7/EXIF/recovery NOT_RUN.
Verdict: FILM_SIM_SWAP_HOST_CANDIDATE / HARDWARE_NOT_RUN.
