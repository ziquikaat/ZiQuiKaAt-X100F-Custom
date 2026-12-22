# FJ-087 Dynamic Native Overlay feasibility

FJ-086 Fixed ACROS Overlay: owner/lead-reported real X100F success including
normal stock return. EXIF and no-C1-C7/NVRAM not independently verified.

Goal: Fn3 toggles ACROS overlay on/off, Live View/JPEG update without reboot.
Required edges: (1) Fn3 event claim/suppression, (2) owned state storage,
(3) route conditional effective value, (4) refresh/publication trigger,
(5) disable stock reevaluation, (6) concurrency/failure semantics.
Existing evidence does not yet qualify Fn3 producer/claim, persistent owned
RAM placement, or refresh trigger. Paper verdict FEASIBILITY_BLOCKED on
state+Fn3+refresh edges; no artifact/hardware.
