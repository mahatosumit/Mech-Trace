# Packaging & Clean-Environment Reproducibility Report (`release_candidate_v1.3.0`)

**Verification Date:** `2026-12-27`  
**Python Runtime:** `Python 3.12.10` (`build==1.6.1`, `setuptools==84.2.1`, CPU-only).  
**Preservation Guarantee:** All tests executed inside external temporary virtual environments; zero build artifacts (`*.egg-info`, `__pycache__`, `.pytest_cache`) were retained inside `RELEASE_CANDIDATE/` or `release_staging/mech-trace-method-b-v1.3/`.

## 1. Source Distribution (`sdist`) & Wheel (`bdist_wheel`) Verification

`python -m build RELEASE_CANDIDATE/` succeeded with **zero warnings and zero errors**, producing:
- `mech_trace_method_b-1.3.0.tar.gz` (source distribution bundling `COPYRIGHT`, `LICENSE`, `LICENSE-DOCS`, `NOTICE`, `README.md`, `pyproject.toml`, `src/mech_trace_method_b/*.py`, `tests/*.py`)
- `mech_trace_method_b-1.3.0-py3-none-any.whl` (wheel bundling all 4 license artifacts inside `dist-info/licenses/` plus CLI entry point `mech-trace`)

## 2. Minimal Core-Wheel Clean Venv (`rc_min_venv`) vs. Full Extras Clean Venv (`rc_full_venv`)

| Verification Check | Clean Environment | Observed Result |
|---|---|---|
| **Minimal wheel install** (`pip install <.whl>`) | `rc_min_venv` (Py 3.12.10) | Installed only `numpy==2.5.5`, `opencv-python==5.1.0.95`, `pillow==13.0.0`, `mech-trace-method-b==1.3.0` |
| **Optional deps stay optional** (`importlib.util.find_spec`) | `rc_min_venv` | **`OPTIONAL_DEPS_TRULY_ABSENT: True`** (`matplotlib`, `python-docx`, `reportlab`, `pytest` absent) |
| **Core offline test suite (`unittest`)** | `rc_min_venv` | **`Ran 13 tests in 55.462s — OK`** (`13/13` passed) |
| **Quick-start Dev example (`V13-DEV-01`)** | `rc_min_venv` | Passed (`CLEAR`, `6` detected pairs, semantic validator PASSED; zero Holdout access) |
| **Public CLI `mech-trace extract`** | `rc_min_venv` | `CLI_EXTRACT_EXIT: 0` on `V13-DEV-01_full.png` |
| **Public CLI `mech-trace benchmark`** | `rc_min_venv` | **`BENCHMARK_EXACT_MATCH=True`** vs. `results/extractor_benchmark.json` |
| **Full extras wheel install** (`pip install <.whl>[figures,docs,test]`) | `rc_full_venv` | Installed all optional groups (`matplotlib==3.11.2`, `python-docx==1.2.0`, `reportlab==5.2.0`, `pytest==9.2.0`) |
| **Full offline test suite (`pytest`)** | `rc_full_venv` | **`13 passed in 75.93s`** (`0` failed, `0` skipped) |
| **Public CLI `mech-trace figures`** | `rc_full_venv` | Regenerated `fig2_adversarial_taxonomy.png`, `fig3_cv_benchmark_comparison.png`, `fig4_model_differential_6axis.png` and `table1..table3.csv` cleanly |

## 3. Acceptance Criteria Reconciliation

| Criterion | Verified Measured Outcome | Status |
|---|---|---|
| `13/13` tests | `13/13` passed in BOTH `unittest` (minimal wheel) and `pytest` (full wheel) | **PASS** |
| `314/314` Dev pairs | `graph_pair_counts == [314, 314]` (`0` FP, `0` FN) | **PASS** |
| `78/78` Holdout pairs | `graph_pair_counts == [78, 78]` (`0` FP, `0` FN) | **PASS** |
| `8/8` Dev & `4/4` Holdout non-clear abstention | `non_clear_abstention_detection == [8, 8]` (Dev) and `[4, 4]` (Holdout) | **PASS** |
| `BENCHMARK_EXACT_MATCH=True` | Reproduced JSON equals `results/extractor_benchmark.json` identically | **PASS** |
| Figures 2–4 & Tables 1–3 regenerated | All 3 generated charts + 3 CSV tables built cleanly on CPU via CLI | **PASS** |
| No real A1 assets / secrets / personal paths | Enforced in `test_02` + regex audit across `src/`, `data/`, `results/` | **PASS** |
