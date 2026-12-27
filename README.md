# MECH-TRACE Method B v1.3.0

**Release Candidate Status:** Prepared for owner release approval and Elsevier *SoftwareX* submission preparation (synthetic-only research software; not certified for real-world A1 or production sign-off).  
**Author & Copyright Holder:** Sumit Kumar Mahato (`2026`)  
**Licenses:** Code under [MIT License](LICENSE) | Documentation, synthetic dataset, and figures under [CC BY 4.0](LICENSE-DOCS) (see [NOTICE](NOTICE) and [COPYRIGHT](COPYRIGHT)).

## 1. What MECH-TRACE Method B v1.3 Does

`mech_trace_method_b` is a Python software package that verifies electrical schematic wiring claims through four isolated stages:
1. Pure computer-vision (CV) topology extraction from raster schematic images (`independent_topology_extractor.py`).
2. Schema validation and Breadth-First Search (BFS) electrical path verification (`topology_schema.py`).
3. Optional blinded vision-language model (VLM) evaluation bindings (`optional_vlm_eval.py`, not run by default).
4. Four-way semantic consistency gating across pixel observations, structured endpoints, connectivity graphs, and final verdicts (`semantic_validator_v1_2.py`).

## 2. Problem Addressed

When vision-language models evaluate electrical diagrams, they often mix up literal pixels with prior circuit expectations. A model can write matching component pins in its observation text while outputting a contradicting error verdict, guess across blurred or occluded crops, or take hints from evaluation artifacts such as diagram banners, fault-disclosing filenames, and worked JSON schema templates. Separating pure CV graph extraction from language-model reasoning and enforcing deterministic consistency checks exposes where visual perception fails versus where structured reasoning breaks.

## 3. Architecture Overview

- `src/mech_trace_method_b/independent_topology_extractor.py`: Extracts component enclosures, external wire masks, Zhang-Suen 1-pixel skeletons, 9x9 perimeter intersections, angular bisector junction/crossover decisions, and blur/occlusion/overprint flags without LLM calls or reference graph access.
- `src/mech_trace_method_b/topology_schema.py`: Validates component, terminal, segment, junction, and non-connecting crossover invariants (`electrically_connected == False` on dotless crossings) and runs undirected BFS reachability.
- `src/mech_trace_method_b/semantic_validator_v1_2.py`: Checks four-way consistency across `visual_observations`, `structured_assessment`, `connectivity_graph` BFS reachability, and `proposed_finding` / `adjudication_status`.
- `src/mech_trace_method_b/benchmark_topology_extractor.py`: Compares `v1.2` (`pixel_topology_extractor.py`) and `v1.3` (`independent_topology_extractor.py`) outputs against private CAD reference graphs.
- `src/mech_trace_method_b/generate_v1_3_dataset.py`: Deterministically renders the 44 CAD-grounded synthetic schematics (32 Development, 12 disjoint Holdout) with zero text banners or spoilers.

See [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md) for module boundaries.

## 4. Installation

See [docs/INSTALLATION.md](docs/INSTALLATION.md) and [environment/README.md](environment/README.md).

```bash
python -m venv .venv_release
# Windows PowerShell: .venv_release\Scripts\Activate.ps1
# Linux/macOS: source .venv_release/bin/activate
python -m pip install -e ".[figures,test]"
```

All core CV, BFS graph verification, figure generation, and test steps run on standard CPU; no GPU is required.

## 5. Quick-Start Example

Run the bundled quick-start script on a single synthetic Development schematic (`V13-DEV-01`, no holdout data or external APIs):

```bash
python examples/quick_start_dev_example.py
```

Or extract one schematic directly from the CLI:

```bash
mech-trace extract data/synthetic/dev/assets_opaque/V13-DEV-01_full.png
```

## 6. Running Offline Tests

```bash
pytest
```

Or using standard-library `unittest`:

```bash
python -m unittest discover -s tests -p "test_*.py" -v
```

No external API keys or real schematic assets are required or accessed.

## 7. Reproducing Synthetic Benchmarks and Figures

```bash
# Reproduce v1.2 baseline vs. v1.3 CV extractor metrics against synthetic CAD reference graphs
mech-trace benchmark --data-root data/synthetic --output-json results/reproduced_extractor_benchmark.json

# Regenerate CSV summary tables and manuscript figures (Figures 2-4)
mech-trace figures --data-root data/synthetic --results-dir results --figures-dir manuscript/figures --tables-dir results/tables
```

See [docs/REPRODUCIBILITY.md](docs/REPRODUCIBILITY.md) for optional live VLM commands and output checks.

## 8. Expected Benchmark Outputs

On the frozen synthetic splits (`results/extractor_benchmark.json`):
- **Development split (32 cases: 24 clear, 8 non-clear; 127 terminals; 314 unordered clear terminal pairs):** `1.0000` (`314/314` pairs) graph connectivity (`0` FP, `0` FN), `0.9960` endpoint F1 (`126/126` prec, `126/127` rec), `1.0000` (`15/15`) junction precision, `0.8824` (`15/17`) junction recall, `0.9556` (`86/90`) wire-segment accuracy, `1.0000` (`8/8`) non-clear abstention detection.
- **Holdout split (12 cases: 8 clear, 4 non-clear; 37 terminals; 78 unordered clear terminal pairs):** `1.0000` (`78/78` pairs) graph connectivity (`0` FP, `0` FN), `0.9863` endpoint F1 (`36/36` prec, `36/37` rec), `1.0000` (`4/4`) junction precision, `0.8000` (`4/5`) junction recall, `0.9231` (`24/26`) wire-segment accuracy, `1.0000` (`4/4`) non-clear abstention detection.

## 9. Scope and Limitations

- **Corpus scope:** Evaluates 32 synthetic Development fixtures and 12 disjoint synthetic Holdout fixtures only.
- **No real A1 cases evaluated:** Zero of the 115 private real A1 evaluation cases have been processed (`0/115`).
- **No completed human ground truth:** The independent owner visual-review sheet remains unpopulated (`0/10`).
- **Synthetic-only evidence:** Clean vector PNG performance does not establish robustness on scanned drawings, hand sketches, curved wires, or dense commercial CAD sheets.
- **No production-readiness claim:** Method B v1.3 is an experimental research and verification benchmark and must not be used for automated electrical sign-off.

See [docs/LIMITATIONS.md](docs/LIMITATIONS.md) for algorithm-level error patterns.

## 10. Citation

Author name (`Sumit Kumar Mahato`), version (`1.3.0`), and licenses (`MIT` / `CC BY 4.0`) are recorded in [CITATION.cff](CITATION.cff) and [codemeta.json](codemeta.json). Institutional affiliation, ORCID, contact email, public repository URL, and archival Zenodo DOI remain `[AUTHOR TO COMPLETE]` until the owner completes publication metadata and external release.
