# Reproducibility Guide

## 1. Independent Verification Without Private Workspace Files

An external reviewer receives no private real A1 cases, no unpopulated owner review templates (`OWNER_REVIEW_TEMPLATE_V2.csv`), and no API keys. Every offline experiment reported in the manuscript is reproducible from `data/synthetic/`, `src/mech_trace_method_b/`, and `results/`.

## 2. Deterministic Reproduction Steps

### Step 1: Run Offline Test Suite

```bash
pytest
```

Expected: All tests in `tests/test_method_b_v1_3_verification.py`, `tests/test_v1_2_core_units.py`, and `tests/test_release_reproducibility.py` pass without network access.

### Step 2: Reproduce Computer-Vision Benchmark (`results/extractor_benchmark.json`)

```bash
mech-trace benchmark --data-root data/synthetic --output-json results/reproduced_extractor_benchmark.json
```

Compare `results/reproduced_extractor_benchmark.json` directly against frozen `results/extractor_benchmark.json` (`dev` and `holdout` metrics match identically). Notice `independent_topology_extractor.py` only loads raw PNG files (`assets_opaque/*.png`); `data/synthetic/reference_graphs/*.json` are loaded strictly inside `evaluate_split()` for post-hoc metric calculation.

### Step 3: Regenerate Tables and Publication Figures

```bash
mech-trace figures --data-root data/synthetic --results-dir results --figures-dir manuscript/figures --tables-dir results/tables
```

This updates `results/tables/table1_dataset_summary.csv`, `table2_cv_benchmark_metrics.csv`, `table3_differential_model_comparison.csv`, and `manuscript/figures/fig2..fig4.png`. (`manuscript/figures/fig1_system_architecture.png` is a static architecture diagram included directly.)

### Step 4: Optional Live VLM Re-Run (Not Executed Automatically)

Raw outputs for the 24 frozen OpenRouter calls (`deepseek/deepseek-v4.1-flash-1214` and `openai/gpt-5.4-mini` on `V13-HOLD-01..12`) are stored in `results/v1_3_differential_eval.json`. Re-running live VLM inference requires `@opencode/cli` (`v2.6.7` tested) on `PATH` and an operator-supplied `OPENROUTER_API_KEY` environment variable, invoked manually via `mech_trace_method_b.optional_vlm_eval.run_opencode_single_case()`. Remote API latency, pricing, and snapshot availability depend on OpenRouter upstream state.
