# Data Dictionary

## Directory Separation

All experimental assets are synthetic vector-rendered PNG schematics (`1400 x 860`) produced deterministically by `generate_v1_3_dataset.py`.

| Path | Contents | Role & Access Boundary |
|---|---|---|
| `data/synthetic/dev/cases.json` | `32` blinded Dev items (`V13-DEV-01`..`V13-DEV-32`) | Model-facing schema fields only (`blind_item_id`, `review_topic`, `entry_under_review`, `full_image_url`, `crop_image_url`, SHA-256 sums) |
| `data/synthetic/dev/assets_opaque/` | `64` Dev PNGs (`32` full, `32` crop) | Zero text headers or fault hints |
| `data/synthetic/holdout/cases.json` | `12` blinded Holdout items (`V13-HOLD-01`..`V13-HOLD-12`) | Model-facing fields only; zero SHA-256 image overlap with `dev/` |
| `data/synthetic/holdout/assets_opaque/` | `24` Holdout PNGs (`12` full, `12` crop) | Unseen geometry split for cross-model and holdout generalization |
| `data/synthetic/reference_graphs/v13_dev_reference_graphs.json` | `32` CAD ground-truth graphs + `expected_finding` | Post-hoc benchmark scoring only; NEVER passed to CV extractor or VLMs |
| `data/synthetic/reference_graphs/v13_holdout_reference_graphs.json` | `12` CAD ground-truth graphs + `expected_finding` | Post-hoc benchmark scoring only; NEVER passed to `examples/` or VLMs |

## Stress Categories (8 Categories Across 44 Diagrams)

1. `diagonal_wires` (`4` Dev clear, `2` Holdout clear)
2. `multiple_junctions` (`4` Dev clear, `1` Holdout clear)
3. `overlapping_labels` (`1` Dev clear / `3` non-clear, `0` Holdout clear / `1` non-clear)
4. `variable_stroke_thickness` (`4` Dev clear, `2` Holdout clear)
5. `low_contrast` (`3` Dev clear / `1` non-clear, `1` Holdout clear)
6. `dense_wiring` (`4` Dev clear, `1` Holdout clear)
7. `multiple_connected_components` (`4` Dev clear, `1` Holdout clear)
8. `ambiguous_intersections` (`0` Dev clear / `4` non-clear, `0` Holdout clear / `3` non-clear)

## Stored Result Artifacts (`results/`)

- `results/extractor_benchmark.json`: Frozen `v1.2` vs. `v1.3` CV evaluation JSON (`dev` and `holdout`).
- `results/v1_3_differential_eval.json`: `24` frozen blinded Holdout records (`12` DeepSeek v4.1 Flash, `12` OpenAI GPT-5.4-mini) containing parsed JSON outputs, latency, OpenRouter cost, validation errors, and 6-axis scores. Zero API keys are present.
- `results/tables/table1_dataset_summary.csv`, `table2_cv_benchmark_metrics.csv`, `table3_differential_model_comparison.csv`: Comma-separated exports aligned with the manuscript.
