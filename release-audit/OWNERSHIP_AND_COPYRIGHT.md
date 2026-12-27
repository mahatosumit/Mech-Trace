# Ownership and Copyright Audit (`release_candidate_v1.3.0`)

**Declared Sole Author & Copyright Holder:** Sumit Kumar Mahato  
**Declared Copyright Year:** `2026`  
**Declared Licenses:**
- **Software (`src/`, `tests/`, `examples/`, `pyproject.toml`):** `MIT` (`LICENSE`)
- **Documentation, Synthetic Data, Results & Manuscript Artifacts (`docs/`, `data/synthetic/`, `results/`, `manuscript/`, `README.md`, `CITATION.cff`, `codemeta.json`, `CHANGELOG.md`):** `CC BY 4.0` (`LICENSE-DOCS`)

## Provenance Breakdown

| Asset Category | Owner / Creator | License Applied | Excluded / Protected Material |
|---|---|---|---|
| `src/mech_trace_method_b/*.py` | Sumit Kumar Mahato (`2026`) | MIT | Excluded `method_b_orchestrator.py` (personal paths / Pi harness) |
| `tests/*.py`, `examples/*.py` | Sumit Kumar Mahato (`2026`) | MIT | Zero sealed real A1 or unpopulated owner-review data |
| `data/synthetic/` (`32` Dev + `12` Holdout PNGs & JSONs) | Sumit Kumar Mahato (`2026`) | CC BY 4.0 | Real `115` A1 cases (`dataset/locked_test/`) excluded permanently |
| `results/` & `manuscript/` | Sumit Kumar Mahato (`2026`) | CC BY 4.0 | `OWNER_REVIEW_TEMPLATE_V2.csv` (`0/10`) excluded |
| Frozen `release_staging/mech-trace-method-b-v1.3/` | Unmodified snapshot preserved | Pre-RC staging baseline | Recorded in `FROZEN_STAGING_SNAPSHOT_SHA256.txt` (`156` files) |

## Governance Caution
No institutional affiliation, grant number, or university/employer IP assignment record exists inside the repository. Before pushing to GitHub or signing Elsevier's publishing agreement, Sumit Kumar Mahato should verify personally that no employment, degree, or sponsor agreement restricts sole personal copyright ownership.
