# Supplementary Audit Reconciliation Matrix (Method B v1.3)

This reconciliation note resolves every reporting question raised during the Final Closure Audit without altering any frozen source code, dataset pixels, or raw evaluation JSON logs:

1. **Zero-Valued `v1.2` Baseline Metrics (`0.0` in JSON vs. `N/A` in Tables):**
   - `analysis/method_b_v1_2_topology/pixel_topology_extractor.py` implements image clarity (`measure_image_clarity`) and orthogonal crossing classification (`classify_crossing_adaptive`), but does **not** detect component boxes, border endpoints, wire segments, or connectivity graphs.
   - `benchmark_results/extractor_benchmark.json` encodes these absent capabilities as `0.0` floats (`endpoint_detection_accuracy`, `wire_segment_detection_accuracy`, `graph_connectivity_accuracy`). All closure tables label those fields **`N/A (not implemented in v1.2; JSON sentinel 0.0)`** so absence of functionality is never confused with a `0%` extraction attempt.

2. **`32` vs. `28` Development Fixture Counts:**
   - The official `v1.3` development/benchmark split contains **`32` synthetic schematics** (`V13-DEV-01..32`): **`24` `CLEAR`** diagrams (categories 1, 2, 4, 5 (`17–19`), 6, 7, plus `V13-DEV-12` clean-target pin) and **`8` `NON-CLEAR`** diagrams (`V13-DEV-09, 10, 11, 20, 29, 30, 31, 32`).
   - The count `28` (`V13-DEV-01..28`) appeared only during an intermediate diagnostic threshold probe evaluating clean vs. hatched pin-label densities before `V13-DEV-29..32` (`ambiguous_intersections`), and is never used as a benchmark denominator.

3. **Unit-of-Analysis Verification for `314/314` (Dev) and `78/78` (Holdout) Connectivity:**
   - Graph connectivity accuracy evaluates all unordered terminal pairs $\binom{k}{2}$ within each `CLEAR` schematic (`found_connected(u, v) == reference_connected(u, v)` via deterministic BFS):
     - **Dev (`24` `CLEAR` fixtures, `127` CAD terminals):** histogram of terminal counts $k$: `{4: 14, 5: 1, 6: 5, 8: 1, 9: 2, 10: 1}` -> $14\binom{4}{2} + 1\binom{5}{2} + 5\binom{6}{2} + 1\binom{8}{2} + 2\binom{9}{2} + 1\binom{10}{2} = 84 + 10 + 75 + 28 + 72 + 45 = \mathbf{314}$ unordered terminal pairs (`314/314` correct; `0` FP, `0` FN).
     - **Holdout (`8` `CLEAR` fixtures, `37` CAD terminals):** `{4: 7, 9: 1}` -> $7\binom{4}{2} + 1\binom{9}{2} = 42 + 36 = \mathbf{78}$ unordered terminal pairs (`78/78` correct; `0` FP, `0` FN).

4. **Holdout Separation & CAD Reference Isolation Verification:**
   - `shared_image_hashes == 0` across all `32` Dev and `12` Holdout full/crop PNGs; `dev_ids ∩ holdout_ids == ∅`.
   - Automated inspection confirms `independent_topology_extractor.py` never imports, opens, or reads `v13_dev_reference_graphs.json`, `v13_holdout_reference_graphs.json`, or `cases.json`.
   - `build_clean_v1_3_prompt()` in `run_v1_3_differential_eval.py` accesses ONLY opaque image files (`crop`, `full`) and `blind_item_id`, `review_topic`, and `entry_under_review`; reference JSONs are read strictly post-hoc in `main()` for scoring.
