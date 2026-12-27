# Changelog

## [1.3.0] - 2026-12-27 (Release Candidate)

### Licensing & Author Metadata Applied
- Declared sole copyright holder: Sumit Kumar Mahato (`2026`).
- Applied **MIT License** (`LICENSE`) to software source code, tests, CLI, and examples.
- Applied **CC BY 4.0** (`LICENSE-DOCS`) to documentation, synthetic datasets, result files, figures, and manuscript artifacts.
- Added [CITATION.cff](CITATION.cff), [codemeta.json](codemeta.json), [NOTICE](NOTICE), and [COPYRIGHT](COPYRIGHT) with explicit `[AUTHOR TO COMPLETE]` placeholders for unprovided ORCID, email, affiliation, funding, GitHub URL, and Zenodo DOI.

### Experimental Snapshot (Frozen from `analysis/method_b_v1_3_topology/`)
- `independent_topology_extractor.py`: background-relative contrast masking, uniform-border enclosure detection, vectorized Zhang-Suen thinning, 9x9 perimeter intersections, angular bisector dot/crossover classification, and blur/occlusion/overprint gating.
- Eliminated four v1.1/v1.2 priming channels (`schema_hint` real-example tokens, PNG text banners, fault-disclosing filenames, allowlisted `crop_region_description`).
- Verified `32` Dev and `12` Holdout CAD-grounded synthetic fixtures (`314/314` Dev pairs, `78/78` Holdout pairs, `8/8` and `4/4` non-clear abstention) and recorded `results/v1_3_differential_eval.json`.

### Packaging & Release-Candidate Engineering
- Packaged into `src/mech_trace_method_b/` with `pyproject.toml`, `requirements.txt`, CLI (`mech-trace`), and `13` offline tests (`tests/`).
- Separated core offline modules (`numpy`, `opencv-python`, `pillow`) from optional `[figures]` (`matplotlib`), `[docs]` (`python-docx`, `reportlab`), `[test]` (`pytest`), and manual opt-in OpenCode VLM runner (`optional_vlm_eval.py`).
