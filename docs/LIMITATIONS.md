# Limitations and Failure Taxonomy

## Dataset & Scope Boundaries

1. **Synthetic-Only Corpus:** All `44` v1.3 schematics are clean, programmatic CAD-style raster PNGs (`generate_v1_3_dataset.py`). Performance on scanned paper prints, hand-drawn circuit sketches, curved splines, hierarchical buses, or cluttered commercial schematics is unmeasured.
2. **Zero Real A1 Cases & Zero Human Ground Truth:** `0` of `115` real MECH-TRACE A1 evaluation items have been processed, and `OWNER_REVIEW_TEMPLATE_V2.csv` remains `0/10` unpopulated.
3. **Small Holdout Sample:** `12` Holdout diagrams (`n = 12` per VLM) expose systematic failure patterns but lack statistical power for broad cross-architecture claims.
4. **No Production Readiness Claim:** Intended purely for research reproducibility and offline verification analysis.

## Observed Algorithmic Failure Modes

1. **2-Arm Corner Dots Missed (`v1.3` CV):** Unbranched 90-degree bend dots (`DEV-05 J2`, `DEV-06 J3`, `HOLD-03 J2`) cross the 9x9 ring perimeter twice rather than `>= 3` times, reducing junction recall to `0.8824` (`15/17`) on Dev and `0.8000` (`4/5`) on Holdout while leaving endpoint-pair connectivity unaffected.
2. **Unwired Floating Pads (`v1.3` CV):** Terminal pads with zero attached exterior wires (`DEV-05 L2.GND`, `HOLD-03 PWR1.RET`) are skipped by exterior trace anchoring (`endpoint_recall = 0.9921` Dev, `0.9730` Holdout).
3. **Global vs. Local Pin-Overprint Flag (`DEV-12`):** `V13-DEV-12` contains hatching on an unrelated pin (`U1.AOUT2`), causing `independent_topology_extractor.py` to flag global `AMBIGUOUS_OVERPRINT` (`31/32` Dev legibility alignment).
4. **Validator Blind Spot (`V13-HOLD-10`):** Semantic validation checks consistency, not pixel truth. Both `deepseek/deepseek-v4.1-flash-1214` and `openai/gpt-5.4-mini` passed `validate_v1_2_assessment()` while misclassifying an undersized `r=5` dot (`6 px` wire) as `CONFIRMED_CORRECT`.
5. **Windows TrueType Font Fallback:** `generate_v1_3_dataset.py` uses `C:/Windows/Fonts/{arial,segoeui,consola}.ttf` when present and falls back to Pillow's built-in bitmap font on non-Windows systems without Microsoft core fonts; exact pixel reproduction of the bundled PNGs assumes Windows TrueType metrics.
