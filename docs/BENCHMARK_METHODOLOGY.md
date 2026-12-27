# Benchmark Methodology

## Distinct Units of Analysis

Every benchmark metric keeps its exact statistical unit separated:

1. **Diagram-level checks (`32` Dev, `12` Holdout):** Overall legibility (`CLEAR` vs. non-clear classes `DEGRADED_BLUR`, `CLIPPED_OR_OCCLUDED`, `AMBIGUOUS_OVERPRINT`) and non-clear abstention detection (`8/8` Dev, `4/4` Holdout).
2. **Junction-dot matching (`CLEAR` fixtures only):** Greedy 1-to-1 coordinate match within `<= 24 px` Euclidean distance against reference `junction_nodes`.
3. **Terminal-endpoint matching (`127` Dev clear terminals, `37` Holdout clear terminals):** Greedy 1-to-1 spatial anchor match within `<= 20 px`.
4. **Wire-segment reachability (`90` Dev segments, `26` Holdout segments):** Verifies mapped CAD segment endpoints are mutually reachable in extracted BFS graphs.
5. **Pairwise terminal connectivity (`314` Dev pairs across `24` clear diagrams; `78` Holdout pairs across `8` clear diagrams):** Evaluates all $\binom{k}{2}$ unordered reference terminal pairs per `CLEAR` diagram. These `314` and `78` counts represent terminal pairs, not `314` or `78` distinct schematics.
6. **Blinded VLM differential runs (`n = 12` unseen Holdout items per model):** Each run is scored independently on strict visual field match, topology BFS truth + junction presence, `validate_v1_2_assessment()` schema acceptance, final verdict accuracy, non-clear abstention recall, clear false-abstention rate, latency, and API cost.

## Handling `v1.2` Sentinel Zeros

In `results/extractor_benchmark.json`, `v1.2` `pixel_topology_extractor.py` does not output endpoint graphs or wire segments, storing `0.0` placeholder keys (`endpoint_detection_accuracy`, `wire_segment_detection_accuracy`, `graph_connectivity_accuracy`). Published tables and charts label those fields `N/A (not implemented; JSON 0.0)` rather than reporting unimplemented methods as `0%` accuracy.
