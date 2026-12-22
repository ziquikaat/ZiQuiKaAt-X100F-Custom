# V4 Zaka analysis
Host reproduced PASS 50. Native rebuild blocked locally missing keystone; prebuilt module in zip.
Blockers: resident load/ownership, UI renderer, Fn3/key runtime, B51098 persistence, 50 not 107.
Next: marker-only resident load test design, owner approval before SD.
Owner trial 2026-12-22: V4 resident ffboot did not boot. No retry.
Symptoms: black screen, green LED solid/no blink. Stock recovered after battery/card removal.
Diag A section+append boot PASS. B Fn3 no response. C key boot/buttons PASS. D guard black/green. D1 CC5310 alone black/green.
Inference: resident append likely not loaded/executable; guard executed early jumps resident and hangs.
E3/E4 cave hooks black screen. E5 proven V3+ACROS only boot PASS owner 2026-12-22.
Conclusion hooks/module cause hang; V3 base valid.
Lead takeover 2026-12-22. Muse no self-release firmware/no more owner diag trials.
Handover: V4 zip owner-supplied, diag hashes in chat/PR, E5 V3 PASS, stock recovered owner-reported.
