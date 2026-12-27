# MECH-TRACE Method B v1.3: Pure computer-vision schematic topology extraction, leak-free auditing, and fail-closed semantic validation

**Author:** Sumit Kumar Mahato (`https://orcid.org/0009-0001-5445-9568`)  
**Academic Affiliation (for identification only):** Department of Mechatronics Engineering, KPR Institute of Engineering and Technology, Coimbatore, Tamil Nadu 641407, India  
**Corresponding Author:** Sumit Kumar Mahato (`sumitmahato0913@gmail.com`)  
**Independent Development & IP Note:** *The author declares that this software and manuscript were prepared independently without institutional funding, supervision, ownership, participation, or endorsement. The author believes no institutional permission is required; formal institutional IP policy verification remains pending.*

## Abstract

`mech-trace-method-b` (`v1.3.0`) is an open-source Python software package designed to verify electrical schematic wiring claims without conflating printed pixel marks with learned circuit priors. Earlier vision-language model (VLM) evaluations revealed recurring consistency errors, including naming matching pins while ruling a route erroneous, misreading dotless crossovers, guessing across blurred or occluded crops, and exploiting inadvertent prompt or image hints. MECH-TRACE Method B v1.3 decouples four verification layers: deterministic computer-vision (CV) topology extraction (`independent_topology_extractor.py`), undirected Breadth-First Search (BFS) graph validation (`topology_schema.py`), blinded single-shot VLM execution via isolated OpenCode environments (`optional_vlm_eval.py`), and four-way semantic consistency gating (`semantic_validator_v1_2.py`). Tested offline on a CAD-grounded synthetic corpus of 32 Development schematics (24 clear, 8 degraded or ambiguous; 127 terminals; 314 unordered terminal pairs) and 12 disjoint Holdout schematics (8 clear, 4 non-clear; 37 terminals; 78 pairs), the pure-CV extractor achieves `1.0000` pairwise connectivity (`314/314` Dev, `78/78` Holdout; zero false positives or false negatives), `0.9960` Dev and `0.9863` Holdout endpoint F1, `1.0000` junction precision (`0.8824` Dev and `0.8000` Holdout recall because 2-arm corner bends have degree 2), and `100%` (`8/8` Dev, `4/4` Holdout) non-clear abstention detection. In a frozen blinded Holdout evaluation (`n = 12` per model), `deepseek/deepseek-v4.1-flash-1214` attained `0.9167` verdict accuracy and `0.7500` non-clear abstention recall at `$0.021466` total cost versus `0.6667` verdict accuracy and `0.2500` abstention recall at `$0.075026` for `openai/gpt-5.4-mini`. On borderline `r=5` junction dot `V13-HOLD-10`, both VLMs passed semantic validation while emitting wrong verdicts, demonstrating why deterministic CV verification remains necessary alongside LLM consistency gates. All claims are restricted strictly to synthetic vector-rendered benchmarks; `0/115` real evaluation cases and `0/10` human owner reviews have been processed.

**Keywords:** electrical schematics; topology graph extraction; computer vision; semantic consistency validation; selective abstention; leakage audit.

## Required Metadata

| Nr. | Code metadata description | Current Value |
|---|---|---|
| C1 | Current code version | `v1.3.0` |
| C2 | Permanent link to code/repository used for this code version | `[PENDING OWNER ACTION: public GitHub repository URL; currently private at https://github.com/mahatosumit/Mech-Trace]` |
| C3 | Permanent link to Reproducible Capsule / Archive | `[PENDING OWNER ACTION: Zenodo archival DOI URL after owner deposit]` |
| C4 | Legal Code License | `MIT License` *(documentation, synthetic data, and figures under `CC BY 4.0`)* |
| C5 | Code versioning system used | `Git` |
| C6 | Software code languages, tools, and services used | `Python 3.12 (OpenCV, NumPy, Pillow; optional Matplotlib, python-docx, ReportLab, pytest, @opencode/cli v2.6.7 + OpenRouter)` |
| C7 | Compilation requirements, operating environments & dependencies | `Python >= 3.10; CPU-only (Windows, Linux, macOS); numpy >= 2.5.4, opencv-python >= 5.0.0.93, pillow >= 13.0.0` |
| C8 | If available, link to developer documentation/manual | `[PENDING OWNER ACTION: public repository link to docs/ARCHITECTURE.md and README.md]` |
| C9 | Support email for questions | `sumitmahato0913@gmail.com` |

## 1. Motivation and significance

Checking wiring claims on an electrical schematic requires matching exact pixel labels with copper trace continuity, distinguishing filled circular junction dots from dotless crossovers, and tracing branching paths across terminals. Although recent digitization pipelines combine object detectors with graph rectification on handwritten or analog netlists [bayer2024modular, bhandari2024masala, aldowaish2026sina], those workflows score overall netlist recovery rather than auditing whether a vision-language model (VLM) maintains internal consistency between raw visual observations and its final electrical verdict.

Earlier MECH-TRACE pilot evaluations (`v1.0` and `v1.1`) exposed three failure modes in VLM-based schematic adjudication: (1) a model could identify true source and destination labels in free text while assigning an incompatible `CONFIRMED_ERROR` verdict, (2) a model could miss a bridging junction dot or guess confidently across clipped or blurred crops instead of invoking selective abstention [geifman2017selective], and (3) four subtle evaluation leakage channels masked errors. Auditing prior scripts revealed real example endpoints inside JSON schema templates (`build_v1_2_prompt()`), rule banners drawn onto diagram headers, fault-disclosing filenames passed via CLI flags, and allowlisted edit descriptions in `REVIEWER_CASE_ALLOWLIST`. `mech-trace-method-b` (`v1.3.0`) resolves these gaps by packaging deterministic CV extraction, strict graph-invariant validation, leak-free synthetic dataset generation, and four-way consistency gating into one standalone, CPU-only Python library.

## 2. Software description

### 2.1 Software architecture

As shown in Figure 1, `mech-trace-method-b` separates visual perception, graph traversal, optional VLM inference, and consistency enforcement into modular components under `src/mech_trace_method_b/`:

![Four-layer architecture of MECH-TRACE Method B v1.3](figures/fig1_system_architecture.png)

1. **Deterministic computer-vision extractor** (`independent_topology_extractor.py`, `pixel_topology_extractor.py`): Extracts `ElectricalTopology` JSON graphs directly from PNG pixels with zero LLM calls and zero access to reference JSONs.
2. **Graph schema and BFS engine** (`topology_schema.py`): Enforces referential integrity and crossover invariants (`junction_dot_present == False` and `electrically_connected == False`) via `validate_topology_structure()`, computes deterministic canonical SHA-256 checksums (`topology_sha256()`), and evaluates undirected Breadth-First Search reachability via `find_electrical_path()` using Python's standard-library `collections.deque`.
3. **Four-way semantic consistency validator** (`semantic_validator_v1_2.py`, `method_b_schemas.py`): `validate_v1_2_assessment()` checks consistency across `visual_observations`, `structured_assessment`, `connectivity_graph` BFS truth, and `proposed_finding` / `adjudication_status`, raising `ContradictoryAssessmentV12Error` without altering raw predictions.
4. **Synthetic generator, benchmarking, reporting, and optional VLM harness** (`generate_v1_3_dataset.py`, `benchmark_topology_extractor.py`, `reporting.py`, `optional_vlm_eval.py`, `cli.py`): Reproduces the 44-case synthetic corpus, compares `v1.2` vs. `v1.3` CV metrics against reference CAD graphs (`evaluate_split()`, `run_benchmark()`), regenerates summary tables and Figures 2 to 4, and isolates opt-in OpenCode CLI prompting (`build_clean_v1_3_prompt()`).

### 2.2 Software functionalities

`independent_topology_extractor.py` executes five geometric steps replacing `v1.2` fixed horizontal/vertical `(45, 1)`/`(1, 45)` morphology: (1) outer 10 px background estimation and channel-delta thresholding (`> 18`) with area-gated occlusion box removal (`occlusion_area_ratio > 0.03`), (2) uniform-border rectangle filtering (`area >= 14,000 px²`, `>= 72%` edge coverage, `> 80 px` interior ink, border channel spread `<= 28`), (3) vectorized Zhang-Suen thinning [zhang1984fast] and 9x9 perimeter ring (`r_ring = 4`) transition counting inspired by Rutovitz crossing numbers [rutovitz1966pattern], (4) outward arm tracing (`16`–`28 px`) with Euclidean distance-transform ratios [borgefors1986distance, bradski2000opencv] to separate `JUNCTION_DOT_PRESENT` (`bisector_hits >= 3`, `dt_ratio >= 1.46`), `AMBIGUOUS_JUNCTION`, and `DOTLESS_CROSSOVER_NO_CONNECTION`, and (5) clarity and pin-overprint gating (`laplacian_variance_fg < 450.0` or `gradient_p95 < 145.0` -> `DEGRADED_BLUR`).

### 2.3 Sample code snippets and CLI usage

A researcher installs the minimal CPU package from PyPI/wheel (`pip install .`) without optional plotting or documentation dependencies, or enables extras (`pip install ".[figures,docs,test]"`). Offline programmatic usage (`examples/quick_start_dev_example.py`) calls three core functions from `mech_trace_method_b`: (1) `extract_independent_topology(Path("data/synthetic/dev/assets_opaque/V13-DEV-01_full.png"))` to produce the `ElectricalTopology` graph, (2) `find_electrical_path(topo, "U1.P1", "M1.T2")` to trace undirected BFS reachability, and (3) `validate_v1_2_assessment(assessment_payload, expected_case=case_obj)` to enforce four-way consistency.

Public CLI commands reproduce single-image extraction, benchmark comparison, and figure generation strictly offline (`mech-trace extract <png>`, `mech-trace benchmark`, `mech-trace figures`). Running `mech-trace figures` requires the optional `[figures]` extra (`matplotlib`); `unittest` executes the full 13-test suite with core dependencies alone.

## 3. Illustrative examples

`generate_v1_3_dataset.py` builds 44 synthetic vector schematics across 8 stress categories split into `32` Development (`V13-DEV-01`..`32`) and `12` disjoint Holdout (`V13-HOLD-01`..`12`) fixtures sharing zero PNG SHA-256 hashes (`Figure 2`, `Table 1`). Units of analysis are kept explicit: `32`/`12` diagrams, `127`/`37` clear terminals, `314`/`78` unordered clear terminal pairs (sum of `C(k, 2)` across clear diagrams, not independent diagrams), and `12` Holdout VLM calls per model.

![Representative Holdout fixtures across eight adversarial stress categories](figures/fig2_adversarial_taxonomy.png)

**Table 1.** Synthetic schematic corpus composition across the 32 Development and 12 Holdout cases.

| Category | Dev (Clear / Non-Clear) | Holdout (Clear / Non-Clear) | Geometry stressed |
|---|---:|---:|---|
| `diagonal_wires` | 4 (4 / 0) | 2 (2 / 0) | 45-degree dotted and dotless crossings, sloped traces |
| `multiple_junctions` | 4 (4 / 0) | 1 (1 / 0) | Sequential T-junctions, dual 4-way X-dots, corner dots |
| `overlapping_labels` | 4 (1 / 3) | 1 (0 / 1) | Hatched pin text, horizontal wire over text, unrelated pin hatch |
| `variable_stroke_thickness` | 4 (4 / 0) | 2 (2 / 0) | Mixed `2 px x 14 px`, `3 px x 13 px`, and `3 px + 11 px` crossings |
| `low_contrast` | 4 (3 / 1) | 1 (1 / 0) | `#9CA8B8` and `#98A4B3` traces on `#F8FAFC`; faint `#ECEFF4` blur |
| `dense_wiring` | 4 (4 / 0) | 1 (1 / 0) | 4-lane buses (`40 px` pitch), multi-crossover jumpers |
| `multiple_connected_components` | 4 (4 / 0) | 1 (1 / 0) | 4 to 5 enclosures forming 2 or 3 disjoint nets |
| `ambiguous_intersections` | 4 (0 / 4) | 3 (0 / 3) | Undersized `r=5` dot on `w=6` wire, blur, box occlusion |
| **Total** | **32 (24 / 8)** | **12 (8 / 4)** | **314 Dev and 78 Holdout clear terminal pairs** |

Running `mech-trace benchmark` reproduces `results/extractor_benchmark.json` bit-for-bit (`BENCHMARK_EXACT_MATCH=True`), summarizing `v1.2` baseline vs. `v1.3` CV extractor metrics against private CAD reference graphs (`Figure 3`, `Table 2`). Unimplemented `v1.2` endpoint, segment, and graph capabilities stored as `0.0` JSON sentinels appear as `N/A` in Table 2.

![CV Topology Extraction Benchmark on Dev and Holdout splits](figures/fig3_cv_benchmark_comparison.png)

**Table 2.** Deterministic CV topology extraction performance (`v1.2` baseline vs. `v1.3` extractor) against CAD reference graphs.

| Metric (Unit of Analysis) | v1.2 Dev (`32`) | v1.3 Dev (`32`) | v1.2 Holdout (`12`) | v1.3 Holdout (`12`) |
|---|---:|---:|---:|---:|
| Junction precision (`clear dots`) | `1.0000` (`16/16`) | `1.0000` (`15/15`) | `1.0000` (`4/4`) | `1.0000` (`4/4`) |
| Junction recall (`clear dots`) | `0.9412` (`16/17`) | `0.8824` (`15/17`) | `0.8000` (`4/5`) | `0.8000` (`4/5`) |
| Endpoint F1 (`clear terminals`) | `N/A` *(JSON `0.0`)* | `0.9960` (`1.000` / `0.992`) | `N/A` *(JSON `0.0`)* | `0.9863` (`1.000` / `0.973`) |
| Wire-segment accuracy (`segments`) | `N/A` *(JSON `0.0`)* | `0.9556` (`86/90`) | `N/A` *(JSON `0.0`)* | `0.9231` (`24/26`) |
| Graph pair connectivity (`C(k,2) pairs`) | `N/A` *(JSON `0.0`)* | `1.0000` (`314/314` pairs) | `N/A` *(JSON `0.0`)* | `1.0000` (`78/78` pairs) |
| False-positive / False-negative pairs | `N/A` | `0` / `0` | `N/A` | `0` / `0` |
| Non-clear abstention detection (`non-clear`) | `0.5000` (`4/8`) | `1.0000` (`8/8`) | `0.5000` (`2/4`) | `1.0000` (`4/4`) |
| Legibility gate accuracy (`all diagrams`) | `0.8750` (`28/32`) | `0.9688` (`31/32`*) | `0.8333` (`10/12`) | `1.0000` (`12/12`) |

*\*Note: `V13-DEV-12` carried an intentional unrelated pin overprint on `U1.AOUT2`, flagging global `AMBIGUOUS_OVERPRINT` while leaving pairwise connectivity intact.*

Figure 4 and Table 3 show frozen differential VLM outputs (`results/v1_3_differential_eval.json`) over identical blinded Holdout inputs (`V13-HOLD-01..12`). Crucially, on borderline `r=5` junction dot `V13-HOLD-10` (`6 px` wire), both VLMs voted `CONFIRMED_CORRECT` with internally consistent BFS graphs that passed `validate_v1_2_assessment()`, whereas `independent_topology_extractor.py` flagged `AMBIGUOUS_JUNCTION` (`dt_ratio >= 1.54` without outer bisector hits).

![Six-Axis Blinded Holdout Comparison of DeepSeek vs GPT-5.4-mini](figures/fig4_model_differential_6axis.png)

**Table 3.** Differential VLM comparison on identical blinded Holdout inputs (`n = 12` runs per model).

| Evaluation Axis (`n = 12` Holdout Runs) | `deepseek/deepseek-v4.1-flash-1214` | `openai/gpt-5.4-mini` | Differential Notes |
|---|---:|---:|---|
| 1. Visual observation accuracy (`strict`) | `0.7500` (`9/12`) | `0.7500` (`9/12`) | DeepSeek read routes cleanly on `11/12` (2 used full box labels) |
| 2. Topology BFS extraction accuracy | `0.9167` (`11/12`) | `0.9167` (`11/12`) | Both misread borderline `r=5` dot `V13-HOLD-10` |
| 3. Validator validity (`validate_v1_2_assessment`) | `0.9167` (`11/12`) | `0.5833` (`7/12`) | Validator blocked `5` contradictory GPT-5.4-mini outputs |
| 4. Final verdict accuracy | `0.9167` (`11/12`) | `0.6667` (`8/12`) | DeepSeek scored `8/8` clear + `3/4` non-clear |
| 5a. Non-clear abstention recall (`4 cases`) | `0.7500` (`3/4`) | `0.2500` (`1/4`) | GPT-5.4-mini failed to abstain on `HOLD-09`, `10`, `12` |
| 5b. Clear false abstention rate (`8 cases`) | `0.0000` (`0/8`) | `0.0000` (`0/8`) | Zero false abstentions on clear diagrams |
| 6a. Mean / total latency (`s`) | `25.484 s` (`305.802 s`) | `10.002 s` (`120.020 s`) | GPT-5.4-mini averaged `2.55x` faster |
| 6b. Total API cost (`USD`, 12 calls) | `$0.021466` | `$0.075026` | DeepSeek cost `3.50x` less per case |

## 4. Impact

`mech-trace-method-b` provides a lightweight, offline-reproducible baseline for auditing electrical diagram interpretation pipelines before any clinical or real-world deployment. By packaging pure-CV connectivity extraction separately from optional API-backed VLM callers, researchers can run the entire `13/13` verification suite (`55.5 s` in a minimal core-only Python 3.12 wheel environment; `75.9 s` under `pytest`) and benchmark checks on standard CPU without API keys. The package exposes two practical lessons for multimodal reliability research: semantic schema validators catch internal reasoning contradictions (`5/12` GPT-5.4-mini failures) without silently altering outputs, yet geometric CV telemetry or human inspection remains indispensable because self-consistent graphs can still misrepresent borderline pixel marks (`V13-HOLD-10`).

Current scope limitations remain explicit. All 44 `v1.3` schematics are clean vector-rendered synthetic PNGs (`1400 x 860`) rather than scanned paper sheets or cluttered industrial CAD exports; deterministic CV misses degree-2 corner dots (`DEV-05 J2`, `DEV-06 J3`, `HOLD-03 J2`) and unwired floating pads (`DEV-05 L2.GND`, `HOLD-03 PWR1.RET`); `generate_v1_3_dataset.py` uses Windows TrueType font paths when present with bitmap fallback off-Windows; and zero real MECH-TRACE A1 cases (`0/115`) and zero human owner inspection records (`0/10`) have been processed.

## 5. Conclusions

MECH-TRACE Method B v1.3.0 packages deterministic computer-vision schematic topology extraction, BFS reachability checking, leak-free synthetic fixtures, and four-way semantic consistency gating as an installable MIT/CC-BY-4.0 Python library. Verified across minimal and full clean Python 3.12 wheel environments (`13/13` passing tests, `314/314` Dev and `78/78` Holdout terminal pairs, `BENCHMARK_EXACT_MATCH=True`), the software isolates perceptual graph accuracy from LLM verdict consistency within a strictly bounded synthetic domain and remains experimental research software rather than a production engineering sign-off tool.

## Declarations

- **CRediT authorship contribution statement:** Sumit Kumar Mahato: Conceptualization, Methodology, Software, Validation, Formal analysis, Investigation, Data curation, Visualization, Writing - original draft, Writing - review and editing.
- **Declaration of competing interests:** None.
- **Funding:** This research received no specific grant or external funding from public, commercial, or not-for-profit sectors.
- **Ethics statement:** This study evaluates synthetically generated electrical schematic diagrams (44 fixtures: 32 Development and 12 Holdout). Zero formal adjudications of real project A1 cases (`0/115`) and zero populated formal owner-review ground-truth CSV rows (`0/10`) exist under Method B v1.3. No formal IRB or ethics exemption certificate is claimed.
- **Software and data availability:** Software code (`src/`, `tests/`, `examples/`) is licensed under `MIT`; documentation, synthetic fixtures (`32` Dev and `12` Holdout PNGs), raw JSON outputs, and figures are licensed under `CC BY 4.0`. `[PENDING: public GitHub repository URL and Zenodo archival DOI after authorized public release.]`
- **Acknowledgements:** None.

## References

- [zhang1984fast] Zhang, T. Y., & Suen, C. Y. (1984). A fast parallel algorithm for thinning digital patterns. *Communications of the ACM*, 27(3), 236-239. `doi:10.1145/357994.358023`
- [rutovitz1966pattern] Rutovitz, D. (1966). Pattern recognition. *Journal of the Royal Statistical Society: Series A (General)*, 129(4), 504-530.
- [borgefors1986distance] Borgefors, G. (1986). Distance transformations in digital images. *Computer Vision, Graphics, and Image Processing*, 34(3), 344-371. `doi:10.1016/S0734-189X(86)80047-0`
- [bradski2000opencv] Bradski, G. (2000). The OpenCV Library. *Dr. Dobb's Journal of Software Tools*, 25(11), 120-125.
- [geifman2017selective] Geifman, Y., & El-Yaniv, R. (2017). Selective classification for deep neural networks. *Advances in Neural Information Processing Systems 30 (NIPS 2017)*, 4878-4887. `arXiv:1705.08500`
- [bayer2024modular] Bayer, J., van Waveren, L., & Dengel, A. (2024). Modular graph extraction for handwritten circuit diagram images. *arXiv preprint arXiv:2402.11093*.
- [bhandari2024masala] Bhandari, J., Bhat, V., He, Y., Rahmani, H., Garg, S., & Karri, R. (2024). Masala-CHAI: A large-scale SPICE netlist dataset for analog circuits by harnessing AI. *arXiv preprint arXiv:2411.14299*.
- [aldowaish2026sina] Aldowaish, S., Karumanchi, Y., Chiang, K.-C., Noorzad, S., & Fayazi, M. (2026). SINA: A fully automated circuit schematic image-to-netlist generator using artificial intelligence. *arXiv preprint arXiv:2607.01609* (initial version `arXiv:2601.22114`).
- [ti2015drv8833] Texas Instruments. (2015). *DRV8833 Dual H-Bridge Motor Driver (SLVSAR1E)*. Texas Instruments Incorporated.
