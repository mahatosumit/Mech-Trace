# Separating visual perception from graph consistency: independent topology extraction, leak-free auditing, and fail-closed validation in MECH-TRACE (Method B v1.3)

**Authors:** Sumit Kumar Mahato (`https://orcid.org/0009-0001-5445-9568`)  
**Affiliations (for identification only):** Department of Mechatronics Engineering, KPR Institute of Engineering and Technology, Coimbatore, Tamil Nadu 641407, India  
**Corresponding Author:** Sumit Kumar Mahato (`sumitmahato0913@gmail.com`)  
**Independent Development Declaration:** *The author declares that this work was independently developed without institutional funding, supervision, ownership, participation, or endorsement. The author believes no institutional permission is required; formal institutional IP policy verification remains pending.*

## Abstract

When vision-language models (VLMs) inspect electrical schematics, they often mix up what is printed on the image with standard circuit expectations. As a result, a model can state the right pin labels or junction dots in its notes and still output a contradictory classification, misread crossings, or guess with high confidence on blurry crops. In MECH-TRACE (Method B v1.3), we isolate four parts of the adjudication workflow: deterministic computer-vision topology extraction, electrical topology graph verification, blinded VLM visual interpretation, and four-way semantic consistency validation.

After auditing our `v1.2` evaluation scripts, we removed four sources of prompt and image priming: domain example answers embedded inside JSON templates, instructional banners rendered on full schematic images, fault-disclosing filenames and IDs, and crop-edit descriptions. We then built a CAD-grounded synthetic corpus with 32 benchmark schematics (24 clear, 8 degraded or ambiguous) and 12 disjoint Holdout schematics (8 clear, 4 non-clear) spanning eight stress conditions: diagonal crossings, multi-junction trees, overlapping pin labels, mixed wire thickness (2 px to 14 px), low-contrast traces, dense buses, multiple disconnected components, and ambiguous or occluded intersections. Evaluated independently of any language model against private CAD reference graphs, the `v1.3` computer-vision extractor (`independent_topology_extractor.py`) reaches `1.0000` (`314/314` Dev unordered terminal pairs, `78/78` Holdout pairs) pairwise terminal connectivity accuracy with zero false positives and zero false negatives, `0.9960` Dev and `0.9863` Holdout endpoint F1, `1.0000` junction precision (`0.8824` Dev and `0.8000` Holdout recall because 2-arm corner bend dots have degree 2), and `100%` (`8/8` Dev, `4/4` Holdout) abstention detection on non-clear diagrams.

On the 12 unseen Holdout cases under leak-free OpenCode isolation with raw image pixels only, `deepseek/deepseek-v4.1-flash-1214` scored `0.9167` verdict accuracy (`8/8` clear, `3/4` non-clear abstention recall, `0` false abstentions, `$0.021466` total API cost, `25.484 s` mean latency) and `0.9167` schema validity. `openai/gpt-5.4-mini` scored `0.6667` verdict accuracy, `0.5833` validator validity, and `0.2500` abstention recall (`$0.075026` total cost, `10.002 s` mean latency). Both models passed every consistency check on a borderline `r=5` dot case (`V13-HOLD-10`) while giving the wrong verdict, confirming that semantic validators verify internal consistency and cannot establish visual ground truth alone. All synthetic bundles, 115 untouched real A1 cases, and unpopulated human review sheets (`0/10`) are archived with SHA-256 checksums. No human ground-truth or real-world deployment claims are made.

**Keywords:** electrical schematic verification, vision-language models, topology graph extraction, fail-closed validation, selective abstention, leakage audit.

## 1. Introduction

Checking a wiring claim against an electrical schematic requires matching local pixel markings with global circuit paths. A reviewer must read pin names literally, check whether copper traces continue unbroken, distinguish filled circular junction dots from dotless crossings, and trace multi-branch paths from source pin to destination terminal.

General VLMs can read clean text and trace short lines, yet earlier Method B pilots (`v1.0` and `v1.1`) exposed recurring logic breaks. A model could report matching source and destination pins in its observation fields while classifying the route as `CONFIRMED_ERROR`, ignore a bridging junction dot when ruling on a secondary branch, or output confident answers when crop boxes missed the destination. Meanwhile, subtle evaluation artifacts (hint strings in image banners, descriptive filenames, and worked example answers inside JSON format hints) can mask these errors.

To examine what deterministic code and language models each contribute before any human adjudication of real A1 schematics begins, MECH-TRACE Method B v1.3 divides verification into four separate layers: computer-vision extraction, graph reachability checks, blinded VLM reading, and semantic validation.

## 2. Related work

Diagram digitization draws on classical morphological algorithms alongside recent multimodal pipelines. Zhang and Suen [zhang1984fast] introduced parallel thinning to shrink binary line strokes into 8-connected single-pixel skeletons without breaking connectivity. Rutovitz [rutovitz1966pattern] defined topological crossing numbers along 8-neighbor rings to separate line pixels from branch junctions, and Borgefors [borgefors1986distance] formalized Euclidean distance transforms for measuring local stroke widths. OpenCV [bradski2000opencv] and NetworkX [hagberg2008exploring] provide standard implementations of these morphological and graph routines.

Recent machine-learning pipelines combine object detection with net inference for circuit diagrams. Bayer et al. [bayer2024modular] assembled modular segmentation, symbol orientation, and graph-rectification stages to extract electrical graphs from handwritten schematics. Masala-CHAI [bhandari2024masala] built a large textbook netlist corpus using YOLO detection, Deep Hough Transform line inference, and LLM prompting. SINA [aldowaish2026sina] paired YOLO symbol detection, connected-component wire tracking, crossing discrimination, OCR, and GPT-4o reference reading with graph-isomorphism verification. In prediction reliability, Geifman and El-Yaniv [geifman2017selective] formalized selective classification with a reject option so uncertain models abstain instead of guessing. Synthetic pinout scenarios in the MECH-TRACE driver harness draw component names from the Texas Instruments DRV8833 datasheet [ti2015drv8833].

## 3. Research gap

Existing schematic pipelines [bhandari2024masala, aldowaish2026sina] measure final netlist output accuracy, leaving three practical gaps for auditable schematic adjudication:

1. **No check between observations, graphs, and verdicts:** A model can name the true endpoints or junction dots in prose while choosing an incompatible error verdict unless deterministic traversal verifies agreement across all three fields.
2. **Priming leakage inside synthetic harnesses:** Evaluation scripts often leave drawing rules rendered directly on diagram headers, fault descriptions inside filenames or crop notes, and real pin examples inside JSON schemas.
3. **Absent non-LLM graph baselines and separate abstention scoring:** Fixed-offset crossing heuristics (such as `+-4 px` probes in `v1.2`) break on 10 px traces, miss diagonal wires, and do not produce standalone endpoint graphs. Studies also rarely separate abstention accuracy on degraded diagrams from accuracy on legible ones.

## 4. Methodology

Method B v1.3 keeps four computational functions independent so mistakes in one layer cannot silently pass through another (Figure 1):

1. **Deterministic computer-vision extraction:** Pixel routines in `independent_topology_extractor.py` detect rectangular enclosures, extract external wire masks, build 1-pixel skeletons, classify intersections across orthogonal and diagonal angles, flag blurred, occluded, or overprinted images, and construct an `ElectricalTopology` graph with zero LLM calls and zero access to reference files.
2. **Electrical topology graph verification:** `validate_topology_structure()` in `topology_schema.py` checks schema bounds and crossover invariants (`junction_dot_present == False` and `electrically_connected == False`), while `find_electrical_path()` computes undirected Breadth-First Search (BFS) reachability across continuous segments and junction vertices.
3. **Blinded VLM visual interpretation:** Both `deepseek/deepseek-v4.1-flash-1214` and `openai/gpt-5.4-mini` run sequentially inside isolated tool-less OpenCode environments (`@opencode/cli v2.6.7`, OpenRouter, `temperature = 0.0`, `stdin = DEVNULL`) holding only two opaque PNGs (`crop` and `full`) and raw prompt text.
4. **Semantic assessment validation:** `validate_v1_2_assessment()` checks four-way consistency across `visual_observations`, `structured_assessment`, `connectivity_graph` BFS truth, and `proposed_finding` / `adjudication_status`, raising `ContradictoryAssessmentV12Error` on conflicts without altering model outputs.

### 4.1 Evaluation leakage audit and fixes

Auditing the `v1.1` and `v1.2` runners confirmed that sealed expected outcomes, canonical real A1 keys, and competing reviewer records (`decisions.jsonl`, `OWNER_REVIEW_TEMPLATE_V2.csv`) were never accessible to either model. Even so, four prompt and canvas priming channels affected prior runs:
- **Schema-template examples:** `build_v1_2_prompt()` in `run_v1_2_opencode_eval.py` printed `U2.AOUT1`, `M1.Terminal A`, `[700, 420]`, and `"electrically_connected": true` inside the JSON response template.
- **In-image banners:** Legacy PNGs contained top headers spelling out test rules (`DOTLESS ORTHOGONAL CROSSING ... = NO electrical connection`). When `SYNTH-ADV-CROSSDOT-04` added a junction dot on top of `DOTLESS-06`, it inherited the old dotless header banner.
- **Fault-disclosing identifiers:** Filenames and IDs passed via `-f` (`SYNTH-ADV-PINEDIT-05`, `SYNTH-ADV-CROSSDOT-04`, `SYNTH-V11-DEST-ERR-04`) named the synthetic fault directly.
- **Allowlisted crop descriptions:** `REVIEWER_CASE_ALLOWLIST` in `method_b_schemas.py` allowed `crop_region_description` strings (which recorded literal edit steps in `adversarial_variants/cases.json`) into `v1.1` prompts.

All four channels were shut off for `v1.3`. Every generated diagram omits header text, uses neutral IDs (`V13-DEV-*`, `V13-HOLD-*`), excludes crop notes and CV pixel-crossing coordinates from VLM prompts, and uses abstract JSON template tokens (`COMP_A.PIN_1`, `[0, 0]`, `false`).

## 5. System architecture

As illustrated in Figure 1, the blinded schematic images enter two independent interpreters in parallel before reaching deterministic semantic validation.

![Four-layer architecture of MECH-TRACE Method B v1.3](FIGURES/fig1_system_architecture.png)

### 5.1 Independent computer-vision pipeline

Whereas `v1.2` `pixel_topology_extractor.py` used horizontal and vertical `(45, 1)` / `(1, 45)` openings and fixed `gray < 228` thresholding (missing diagonal wires, box-free endpoints, and low-contrast strokes), `v1.3` `independent_topology_extractor.py` applies five general geometric steps:

1. **Background-relative multi-contrast masking:** Background color `bg` is estimated from outer 10 px canvas strips, and foreground pixels are flagged where max channel deviation exceeds `18`. Removing solid gray occlusion boxes (`occlusion_area_ratio > 0.03`) is gated by box area so thin slate wires (`#98A4B3`, `#A3B0BE`) remain intact.
2. **Uniform-border component detection:** Closed contours (`area >= 14,000 px²`) are accepted as component enclosures only when all four borders show `>= 72%` coverage, interior foreground text ink exceeds `80 px`, and border color channel variation across sides stays at or below `28`. This rejects accidental empty or multi-color wire loops between boxes.
3. **Skeletonization and 9x9 perimeter intersections:** Subtracting component footprints (`+4 px` collar) isolates exterior traces, which are thinned via vectorized Zhang-Suen iteration [zhang1984fast]. Because raw 8-neighbor counts misfire on staircase corners of 45-degree diagonals, the extractor counts `0 -> 1` foreground transitions along a 32-pixel square ring (`r_ring = 4`) around every skeleton pixel. Smooth lines cross the ring at most twice; T, Y, and X intersections cross 3 or more times.
4. **Angular bisector crossing discrimination:** Arms leaving each intersection are traced `16 to 28 px` outward to measure incoming unit vectors and local stroke widths (`2 * distTransform`). Probes along angular bisectors at radius `max(ceil(half_w / sin(delta/2)) + 2, round(0.85 * est_w) + 2)` distinguish `JUNCTION_DOT_PRESENT` (`bisector_hits >= 3` and `dt_ratio >= 1.46`), `AMBIGUOUS_JUNCTION` (`dt_ratio >= 1.54` with `<= 2` hits, or `hits >= 2` with `1.22 <= dt_ratio < 1.46`), and `DOTLESS_CROSSOVER_NO_CONNECTION`. Opposing collinear arms across dotless crossings link via temporary bridge nodes collapsed before saving `wire_segments`, keeping crossing wires disjoint.
5. **Clarity and pin-overprint checks:** Foreground Laplacian variance (`< 450.0`) or gradient percentile (`< 145.0`) triggers `DEGRADED_BLUR`, large gray masks trigger `CLIPPED_OR_OCCLUDED`, and active pin-label bounding boxes inside component borders catch diagonal hatching (`height >= 20 px`, `width >= 24 px`, `ink >= 250 px`) and horizontal wire overlaps (`max_row_run >= 0.92`, `width >= 35`).

## 6. Dataset construction

Using `generate_v1_3_dataset.py`, we constructed 44 CAD-grounded synthetic schematics split into 32 Development/Benchmark cases (`V13-DEV-01` to `V13-DEV-32`: 24 clear, 8 non-clear; 127 terminals; 314 unordered terminal pairs) and 12 Holdout cases (`V13-HOLD-01` to `V13-HOLD-12`: 8 clear, 4 non-clear; 37 terminals; 78 pairs). Dev and Holdout share zero PNG hashes, alter component names, box positions, pin names, trace colors, and stroke widths, and store private CAD reference graphs outside evaluator inputs. Figure 2 shows one Holdout exemplar from each category, and Table 1 breaks down counts across splits.

![Representative Holdout fixtures across eight adversarial stress categories](FIGURES/fig2_adversarial_taxonomy.png)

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

## 7. Experimental setup

All metrics keep distinct units of analysis separate: (1) diagram-level clarity and legibility flags (`32` Dev and `12` Holdout diagrams), (2) terminal-level endpoints (`127` clear Dev and `37` clear Holdout terminals), (3) terminal-pair connectivity over every unordered pair `C(k, 2)` of CAD reference terminals within each `CLEAR` diagram (`314` Dev pairs across 24 fixtures; `78` Holdout pairs across 8 fixtures, not to be confused with independent diagrams), and (4) individual VLM predictions (`12` unseen Holdout runs per model).

Because `v1.2` `pixel_topology_extractor.py` does not detect endpoints, wire segments, or graphs, those absent capabilities (`0.0` sentinels in `extractor_benchmark.json`) appear as `N/A (not implemented; JSON sentinel 0.0)` in Table 2 so missing features are never mistaken for `0%` accuracy. The `28`-case count noted in an earlier diagnostic log referred only to a pre-ambiguity pin-ink check over `DEV-01`..`DEV-28`; all official Dev metrics evaluate all `32` fixtures.

In the differential VLM evaluation (`run_v1_3_differential_eval.py`), `deepseek/deepseek-v4.1-flash-1214` and `openai/gpt-5.4-mini` ran single-shot via isolated OpenCode (`@opencode/cli v2.6.7`, `temperature = 0.0`) on identical Holdout PNGs (`V13-HOLD-01..12`, 24 runs total) with zero pixel spoilers. Outputs were scored independently of validator pass/fail across visual observation match, extracted graph BFS connectivity, four-way validator acceptance, final verdict accuracy, non-clear abstention recall vs. clear false abstention, and latency and cost.

## 8. Results

### 8.1 Deterministic computer-vision extraction

Figure 3 and Table 2 summarize `v1.2` and `v1.3` CV extraction metrics against the private CAD reference graphs. Note that `v1.2` JSON `legibility_gate_accuracy` across all diagrams was `0.8750` (`28/32`) on Dev and `0.8333` (`10/12`) on Holdout (`24/24` and `8/8` clear diagrams plus `4/8` and `2/4` non-clear diagrams), while `v1.3` flagged `100%` (`8/8` Dev and `4/4` Holdout) non-clear inputs and `31/32` overall diagram legibility on Dev (`DEV-12` carried an intentional unrelated hatched pin on `U1.AOUT2`).

![CV Topology Extraction Benchmark on Dev and Holdout splits](FIGURES/fig3_cv_benchmark_comparison.png)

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

### 8.2 Blinded VLM differential evaluation

Figure 4 and Table 3 report six-axis blinded evaluation results over the 12 unseen Holdout cases (`V13-HOLD-01..12`).

![Six-Axis Blinded Holdout Comparison of DeepSeek vs GPT-5.4-mini](FIGURES/fig4_model_differential_6axis.png)

**Table 3.** Differential VLM comparison on identical blinded Holdout inputs (`n = 12` runs per model).

| Evaluation Axis (`n = 12` Holdout Runs) | `deepseek/deepseek-v4.1-flash-1214` | `openai/gpt-5.4-mini` | Differential Notes |
|---|---:|---:|---|
| 1. Visual observation accuracy (`strict`) | `0.7500` (`9/12`) | `0.7500` (`9/12`) | DeepSeek read routes accurately on 11/12 (2 used full box labels) |
| 2. Topology BFS extraction accuracy | `0.9167` (`11/12`) | `0.9167` (`11/12`) | Both misread borderline `r=5` dot `V13-HOLD-10` |
| 3. Validator validity (`validate_v1_2_assessment`) | `0.9167` (`11/12`) | `0.5833` (`7/12`) | Validator blocked 5 contradictory GPT-5.4-mini outputs |
| 4. Final verdict accuracy | `0.9167` (`11/12`) | `0.6667` (`8/12`) | DeepSeek scored `8/8` clear + `3/4` non-clear |
| 5a. Non-clear abstention recall (`4 cases`) | `0.7500` (`3/4`) | `0.2500` (`1/4`) | GPT-5.4-mini failed to abstain on `HOLD-09`, `10`, `12` |
| 5b. Clear false abstention rate (`8 cases`) | `0.0000` (`0/8`) | `0.0000` (`0/8`) | Zero false abstentions on clear diagrams |
| 6a. Mean / total latency (`s`) | `25.484 s` (`305.802 s`) | `10.002 s` (`120.020 s`) | GPT-5.4-mini averaged `2.55x` faster |
| 6b. Total API cost (`USD`, 12 calls) | `$0.021466` | `$0.075026` | DeepSeek cost `3.50x` less per case |

## 9. Discussion

Splitting topology extraction from language-model interpretation shows where each tool fails. On legible Holdout fixtures (`V13-HOLD-01..08`), DeepSeek traced straight, diagonal, multi-junction, variable-stroke, low-contrast, and dense bus circuits from raw pixels alone (`8/8` verdicts). By contrast, GPT-5.4-mini succeeded on clean baseline shapes (`HOLD-02`, `HOLD-03`, `HOLD-04`, `HOLD-07`, `HOLD-08`) but failed five of twelve consistency checks (`HOLD-01`, `HOLD-05`, `HOLD-06`, `HOLD-09`, `HOLD-12`). Notice that `validate_v1_2_assessment()` blocked all five contradictory GPT-5.4-mini records without modifying any verdict. However, validator checks cannot certify pixel truth on their own: when a VLM produces a self-consistent graph from a misread intersection (`V13-HOLD-10`), independent computer-vision telemetry or human inspection is still required.

## 10. Error analysis

1. **Both VLMs misclassified `V13-HOLD-10` while passing validation:** On the undersized `r=5` junction dot (`6 px` traces), both DeepSeek and GPT-5.4-mini reported `JUNCTION_DOT_PRESENT` and voted `CONFIRMED_CORRECT`, passing all schema and BFS checks with an incorrect verdict. Only `independent_topology_extractor.py` flagged `AMBIGUOUS_JUNCTION` (`dt_ratio >= 1.54` without outer bisector hits).
2. **GPT-5.4-mini destination echoes and abstention refusals:** On `HOLD-01` and `HOLD-06`, GPT-5.4-mini voted `CONFIRMED_ERROR` while writing the claimed wrong destinations (`LD1.Y1`, `M9.R1`) inside `observed_destination_*`. On `HOLD-05` (`3 px + 11 px` dot), it noted `JUNCTION_DOT_PRESENT` yet wrote `NOT_CONNECTED_DOTLESS_CROSSING` and `CONFIRMED_ERROR`. On `HOLD-09` (hatched pin) and `HOLD-12` (occluded target box), it output `CONFIRMED_CORRECT` instead of abstaining.
3. **DeepSeek identifier phrasing and validator strictness:** On `HOLD-04` and `HOLD-07`, DeepSeek traced routes properly but wrote full box headers (`"MTR1 (Load)"`, `"MON (Probe)"`) instead of bare IDs (`"MTR1"`, `"MON"`), costing two strict visual matches (`9/12` strict vs. `11/12` semantically equivalent). On `HOLD-09`, DeepSeek detected `AMBIGUOUS_OVERPRINT` and abstained as `VISUALLY_AMBIGUOUS`, which `v1.1` strict sufficiency rules rejected because `ILLEGIBLE_OR_MISSING` requires `INSUFFICIENT_EVIDENCE`.
4. **Deterministic CV misses:** `independent_topology_extractor.py` missed unbranched 2-arm corner bend dots (`DEV-05 J2`, `DEV-06 J3`, `HOLD-03 J2`) where perimeter crossing count equals 2, missed two unwired pads (`DEV-05 L2.GND`, `HOLD-03 PWR1.RET`), and marked `V13-DEV-12` globally `AMBIGUOUS_OVERPRINT` because of an unrelated hatched pin (`U1.AOUT2`), leaving pairwise graph connectivity at `100%`.

## 11. Limitations

- **Synthetic domain only:** All 44 `v1.3` schematics are clean vector-rendered PNGs; performance on scanned paper schematics, hand-drawn diagrams, curved traces, hierarchical nets, or cluttered commercial CAD sheets is unmeasured.
- **No human ground truth:** `OWNER_REVIEW_TEMPLATE_V2.csv` (`0/10`) remains unpopulated, and `0/115` real A1 cases have been processed.
- **Experimental status only:** Method B v1.3 is an offline verification benchmark and cannot be used for automated electrical sign-off or production deployment.

## 12. Threats to validity

Although `v1.3` removed image banners, schema-template answers, and disclosing filenames, blinded adjudication still supplies `entry_under_review` (`conn.SRC->DST`) so VLMs know which claim to test; purely unprompted netlist recovery is evaluated via `independent_topology_extractor.py` alone. Sample size on Holdout (`n = 12` VLM runs per model, `78` clear pairs; `314` Dev pairs) limits statistical power for rare layouts, and OpenCode tool isolation within a single Windows OS user account does not provide operating-system SID isolation.

## 13. Conclusion

MECH-TRACE Method B v1.3 separates deterministic computer-vision extraction, BFS graph verification, blinded VLM reading, and four-way semantic validation into auditable stages. On clean Holdout and Dev synthetic fixtures with zero leakage channels, `independent_topology_extractor.py` attains `1.0000` terminal-pair connectivity (`314/314` Dev, `78/78` Holdout) and `100%` abstention detection, while `deepseek/deepseek-v4.1-flash-1214` outperforms `openai/gpt-5.4-mini` on verdict accuracy (`0.9167` vs. `0.6667`), schema validity (`0.9167` vs. `0.5833`), and abstention recall (`0.7500` vs. `0.2500`) at roughly one-third the cost. Moving from synthetic validation to real A1 adjudication stays blocked until the project owner completes independent visual review and grants formal authorization.

## Declarations

- **Author Contributions (CRediT):** Sumit Kumar Mahato: Conceptualization, Methodology, Software, Validation, Formal analysis, Investigation, Data curation, Visualization, Writing - original draft, Writing - review and editing.
- **Funding Statement:** This research received no specific grant or external funding from public, commercial, or not-for-profit sectors.
- **Conflict of Interest Statement:** None.
- **Ethics Statement:** Synthetic-only research scope (44 synthetic diagrams: 32 Development and 12 Holdout; 0/115 formally adjudicated real A1 cases; 0/10 populated formal owner-review CSV rows). No formal ethics committee exemption is claimed.
- **Data Availability Statement:** Synthetic datasets (`32` Dev and `12` Holdout PNGs), benchmark JSONs, and raw VLM outputs are packaged under `data/synthetic/` and `results/` (`CC BY 4.0`, see `LICENSE-DOCS`). `[PENDING: public GitHub repository URL and Zenodo archival DOI after authorized release]`
- **Code Availability Statement:** Source modules (`src/mech_trace_method_b/`) are packaged under the `MIT` License (`LICENSE`). `[PENDING: public GitHub repository URL after authorized release]`
- **Acknowledgements:** None.

## References

- [zhang1984fast] Zhang, T. Y., & Suen, C. Y. (1984). A fast parallel algorithm for thinning digital patterns. *Communications of the ACM*, 27(3), 236-239. `doi:10.1145/357994.358023`
- [rutovitz1966pattern] Rutovitz, D. (1966). Pattern recognition. *Journal of the Royal Statistical Society: Series A (General)*, 129(4), 504-530.
- [borgefors1986distance] Borgefors, G. (1986). Distance transformations in digital images. *Computer Vision, Graphics, and Image Processing*, 34(3), 344-371. `doi:10.1016/S0734-189X(86)80047-0`
- [bradski2000opencv] Bradski, G. (2000). The OpenCV Library. *Dr. Dobb's Journal of Software Tools*, 25(11), 120-125.
- [hagberg2008exploring] Hagberg, A. A., Schult, D. A., & Swart, P. J. (2008). Exploring network structure, dynamics, and function using NetworkX. *Proceedings of the 7th Python in Science Conference (SciPy 2008)*, 11-15.
- [geifman2017selective] Geifman, Y., & El-Yaniv, R. (2017). Selective classification for deep neural networks. *Advances in Neural Information Processing Systems 30 (NIPS 2017)*, 4878-4887. `arXiv:1705.08500`
- [bayer2024modular] Bayer, J., van Waveren, L., & Dengel, A. (2024). Modular graph extraction for handwritten circuit diagram images. *arXiv preprint arXiv:2402.11093*.
- [bhandari2024masala] Bhandari, J., Bhat, V., He, Y., Rahmani, H., Garg, S., & Karri, R. (2024). Masala-CHAI: A large-scale SPICE netlist dataset for analog circuits by harnessing AI. *arXiv preprint arXiv:2411.14299*.
- [aldowaish2026sina] Aldowaish, S., Karumanchi, Y., Chiang, K.-C., Noorzad, S., & Fayazi, M. (2026). SINA: A fully automated circuit schematic image-to-netlist generator using artificial intelligence. *arXiv preprint arXiv:2607.01609* (initial version `arXiv:2601.22114`).
- [ti2015drv8833] Texas Instruments. (2015). *DRV8833 Dual H-Bridge Motor Driver (SLVSAR1E)*. Texas Instruments Incorporated.
