# Software Architecture

Method B v1.3 divides schematic verification into four strictly decoupled software stages:

## 1. Deterministic CV Topology Extractor (`independent_topology_extractor.py`)
- **Inputs:** One PNG image path (`crop` or `full`). No `cases.json` text and no CAD reference JSONs are read.
- **Pipeline steps:**
  1. `measure_image_clarity_v1_3()`: Estimates outer 10 px background median, detects foreground pixels (`max channel delta > 18`), detects gray occlusion rectangles (`occlusion_area_ratio > 0.03`), and computes foreground Laplacian variance (`< 450.0`) and 95th-percentile Sobel gradient (`< 145.0`).
  2. Uniform-border enclosure detection: Filters contours (`area >= 14,000 px²`) requiring `>= 72%` border continuity, interior text ink (`> 80 px`), and channel homogeneity (`<= 28`).
  3. Vectorized Zhang-Suen skeletonization (`r_ring = 4`, 32-pixel square ring transitions) and angular bisector probing (`distTransform` ratios and bisector hits) to separate `JUNCTION_DOT_PRESENT`, `AMBIGUOUS_JUNCTION`, and `DOTLESS_CROSSOVER_NO_CONNECTION`.
  4. Pin-label hatching and wire-overprint inspection inside component borders.
- **Output:** `ElectricalTopology` JSON graph plus detected clarity status.

## 2. Electrical Graph Schema & BFS Reachability (`topology_schema.py`)
- Validates node/segment referential integrity (`validate_topology_structure()`).
- Enforces crossover safety invariants: every crossover must keep `junction_dot_present == False` and `electrically_connected == False`.
- Provides undirected BFS reachability (`find_electrical_path()`) across segments and junction vertices with deterministic canonical SHA-256 hashing (`topology_sha256()`).

## 3. Semantic Consistency Validator (`semantic_validator_v1_2.py`, `method_b_schemas.py`)
- Checks four-way alignment across `visual_observations`, `structured_assessment`, `connectivity_graph` BFS reachability, and `proposed_finding` / `adjudication_status`.
- Raises `ContradictoryAssessmentV12Error` if non-clear clarity (`!= "CLEAR"`) is paired with certainty verdicts (`CONFIRMED_CORRECT` / `CONFIRMED_ERROR`) or if observed endpoints disagree with graph paths or summary text.

## 4. Optional External VLM Wrapper (`optional_vlm_eval.py`)
- Disabled by default (`never run automatically`). Constructs leak-free prompt templates (`build_clean_v1_3_prompt()`) using opaque images and abstract schema placeholders (`COMP_A.PIN_1`), and scores responses independently across visual observation, topology BFS, schema validity, verdict match, and abstention recall (`score_single_response()`).
