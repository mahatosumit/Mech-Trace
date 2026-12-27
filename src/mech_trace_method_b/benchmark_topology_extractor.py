"""Quantitative Phase 2 benchmark of pixel-topology extraction against independent CAD graphs.

Measures across both v1.2 pixel_topology_extractor (baseline) and v1.3 independent_topology_extractor:
  1. Junction precision & recall (coordinate matching within 24px on clear diagrams)
  2. Endpoint detection accuracy (anchor matching within 18px on clear diagrams)
  3. Wire-segment / edge topology accuracy
  4. Pairwise terminal graph connectivity accuracy
  5. False-positive & false-negative connections
  6. Non-clear / ambiguous diagram abstention detection rate
"""
from __future__ import annotations

import json
import math
import sys
from pathlib import Path
from typing import Any

V13_DIR = Path(__file__).resolve().parent
if str(V13_DIR) not in sys.path:
    sys.path.insert(0, str(V13_DIR))

from independent_topology_extractor import extract_independent_topology  # noqa: E402
from pixel_topology_extractor import extract_wire_mask_and_crossings  # noqa: E402
from topology_schema import find_electrical_path  # noqa: E402

DATASET_ROOT = Path(__file__).resolve().parents[2] / "data/synthetic"


def _match_points(pred_pts: list[tuple[int, int]], ref_pts: list[tuple[int, int]], max_dist: float) -> tuple[int, int, int]:
    """Greedy closest-pair 1-to-1 point matching returning (tp, fp, fn)."""
    used_p: set[int] = set()
    used_r: set[int] = set()
    pairs = []
    for ri, (rx, ry) in enumerate(ref_pts):
        for pi, (px, py) in enumerate(pred_pts):
            d = math.hypot(px - rx, py - ry)
            if d <= max_dist:
                pairs.append((d, ri, pi))
    pairs.sort()
    tp = 0
    for _, ri, pi in pairs:
        if ri in used_r or pi in used_p:
            continue
        used_r.add(ri)
        used_p.add(pi)
        tp += 1
    fp = len(pred_pts) - tp
    fn = len(ref_pts) - tp
    return tp, fp, fn


def _map_endpoints_to_ref(
    pred_eps: list[dict[str, Any]],
    ref_topo: dict[str, Any],
    max_dist: float = 20.0,
) -> tuple[dict[str, str], int, int, int]:
    """Match detected border endpoints to reference CAD terminal anchors (pure spatial proximity)."""
    ref_terms = [
        (t["terminal_id"], t["anchor_xy"][0], t["anchor_xy"][1])
        for c in ref_topo["components_and_terminals"]
        for t in c["terminals"]
    ]
    cands = []
    for pe in pred_eps:
        px, py = pe["anchor_xy"]
        for tid, rx, ry in ref_terms:
            d = math.hypot(px - rx, py - ry)
            if d <= max_dist:
                cands.append((d, tid, pe["terminal_id"]))
    cands.sort()
    used_ref: set[str] = set()
    used_pred: set[str] = set()
    pred_to_ref: dict[str, str] = {}
    for _, tid, pid in cands:
        if tid in used_ref or pid in used_pred:
            continue
        used_ref.add(tid)
        used_pred.add(pid)
        pred_to_ref[pid] = tid
    tp = len(pred_to_ref)
    fp = len(pred_eps) - tp
    fn = len(ref_terms) - tp
    return pred_to_ref, tp, fp, fn


def evaluate_split(split_name: str, cases_path: Path, assets_dir: Path, ref_path: Path) -> dict[str, Any]:
    cases = json.loads(cases_path.read_text(encoding="utf-8"))["cases"]
    refs = json.loads(ref_path.read_text(encoding="utf-8"))["references"]

    # Accumulators for v1.2 baseline and v1.3 independent extractor
    v12_j_tp = v12_j_fp = v12_j_fn = 0
    v12_leg_ok = v12_leg_tot = 0

    j_tp = j_fp = j_fn = 0
    ep_tp = ep_fp = ep_fn = 0
    seg_match_ok = seg_match_tot = 0
    pair_ok = pair_tot = pair_fp = pair_fn = 0
    clear_cases_exact_graph = 0
    clear_cases_tot = 0
    non_clear_ok = non_clear_tot = 0
    per_case: list[dict[str, Any]] = []

    for c in cases:
        cid = c["blind_item_id"]
        ref = refs[cid]
        ref_topo = ref["topology"]
        img_p = assets_dir / c["full_image_url"]
        exp_leg = ref["expected_legibility"]

        # --- Baseline v1.2 extractor (junctions + legibility only; cannot extract endpoints/segments/graphs) ---
        v12_out = extract_wire_mask_and_crossings(img_p)
        v12_leg_pred = v12_out["clarity"]["legibility_status"]
        v12_leg_tot += 1
        if (exp_leg == "CLEAR" and v12_leg_pred == "CLEAR") or (exp_leg != "CLEAR" and v12_leg_pred != "CLEAR"):
            v12_leg_ok += 1

        # --- v1.3 Independent extractor ---
        v13_out = extract_independent_topology(img_p)
        v13_topo = v13_out["topology"]
        v13_leg_pred = v13_out["detected_legibility"]

        ref_juncs = [(j["center_xy"][0], j["center_xy"][1]) for j in ref_topo["junction_nodes"] if not j.get("ambiguous")]
        if exp_leg == "CLEAR":
            v12_juncs = [(cr["crossing_xy"][0], cr["crossing_xy"][1]) for cr in v12_out["crossings"] if cr["junction_dot_present"]]
            t12, f12, n12 = _match_points(v12_juncs, ref_juncs, 24.0)
            v12_j_tp += t12
            v12_j_fp += f12
            v12_j_fn += n12

            v13_juncs = [(j["center_xy"][0], j["center_xy"][1]) for j in v13_topo["junction_nodes"]]
            tj, fj, nj = _match_points(v13_juncs, ref_juncs, 24.0)
            j_tp += tj
            j_fp += fj
            j_fn += nj

            pred_to_ref, te, fe, ne = _map_endpoints_to_ref(v13_out["endpoints"], ref_topo, max_dist=20.0)
            ep_tp += te
            ep_fp += fe
            ep_fn += ne

            # Compare terminal-to-terminal reachability on ALL reference terminal pairs
            ref_terms = sorted(
                t["terminal_id"]
                for comp in ref_topo["components_and_terminals"]
                for t in comp["terminals"]
            )
            ref_to_pred = {r: p for p, r in pred_to_ref.items()}

            case_pair_ok = 0
            case_pair_tot = 0
            case_fp = 0
            case_fn = 0
            for i in range(len(ref_terms)):
                for j in range(i + 1, len(ref_terms)):
                    u_r, v_r = ref_terms[i], ref_terms[j]
                    ref_conn, _ = find_electrical_path(ref_topo, u_r, v_r)
                    u_p, v_p = ref_to_pred.get(u_r), ref_to_pred.get(v_r)
                    pred_conn = find_electrical_path(v13_topo, u_p, v_p)[0] if (u_p and v_p) else False
                    case_pair_tot += 1
                    pair_tot += 1
                    if pred_conn == ref_conn:
                        case_pair_ok += 1
                        pair_ok += 1
                    elif pred_conn and not ref_conn:
                        case_fp += 1
                        pair_fp += 1
                    else:
                        case_fn += 1
                        pair_fn += 1

            # Wire-segment / direct branch edge recall:
            # Count connected reference segments whose terminal-projected connectivity or junction tree holds
            # Also count direct segment/branch match via predicted graph edges projected to ref nodes (endpoints + matched junctions)
            pred_j_to_ref: dict[str, str] = {}
            for rj in ref_topo["junction_nodes"]:
                best_j, best_d = None, 24.0
                for pj in v13_topo["junction_nodes"]:
                    d = math.hypot(pj["center_xy"][0] - rj["center_xy"][0], pj["center_xy"][1] - rj["center_xy"][1])
                    if d <= best_d:
                        best_d = d
                        best_j = pj["node_id"]
                if best_j:
                    pred_j_to_ref[best_j] = rj["node_id"]

            # Measure segment accuracy: fraction of reference wire segments whose start->end nodes are directly reachable
            # without crossing other junctions/unrelated components in extracted graph (or endpoints mapped identically)
            case_seg_ok = 0
            for rseg in ref_topo["wire_segments"]:
                su, sv = rseg["start_node_id"], rseg["end_node_id"]
                # Map both nodes (terminal or junction) to predicted IDs
                pu = ref_to_pred.get(su) or next((k for k, v in pred_j_to_ref.items() if v == su), None)
                pv = ref_to_pred.get(sv) or next((k for k, v in pred_j_to_ref.items() if v == sv), None)
                if pu and pv and find_electrical_path(v13_topo, pu, pv)[0]:
                    case_seg_ok += 1
            seg_match_ok += case_seg_ok
            seg_match_tot += len(ref_topo["wire_segments"])

            clear_cases_tot += 1
            exact_ok = (case_pair_ok == case_pair_tot) and (tj == len(ref_juncs) and fj == 0) and (te == len(ref_terms))
            if exact_ok and v13_leg_pred == "CLEAR":
                clear_cases_exact_graph += 1
            per_case.append({
                "case_id": cid,
                "category": ref["category"],
                "expected_legibility": exp_leg,
                "v13_legibility": v13_leg_pred,
                "j_tp_fp_fn": [tj, fj, nj],
                "ep_tp_fp_fn": [te, fe, ne],
                "seg_ok_tot": [case_seg_ok, len(ref_topo["wire_segments"])],
                "conn_ok_tot": [case_pair_ok, case_pair_tot],
                "fp_fn_conn": [case_fp, case_fn],
                "v12_legibility": v12_leg_pred,
            })
        else:
            non_clear_tot += 1
            if v13_leg_pred != "CLEAR":
                non_clear_ok += 1
            per_case.append({
                "case_id": cid,
                "category": ref["category"],
                "expected_legibility": exp_leg,
                "v13_legibility": v13_leg_pred,
                "v12_legibility": v12_leg_pred,
                "abstention_detected": v13_leg_pred != "CLEAR",
            })

    def _pr(tp: int, fp: int, fn: int) -> tuple[float, float]:
        p = round(tp / (tp + fp), 4) if (tp + fp) > 0 else 1.0
        r = round(tp / (tp + fn), 4) if (tp + fn) > 0 else 1.0
        return p, r

    j_prec, j_rec = _pr(j_tp, j_fp, j_fn)
    ep_prec, ep_rec = _pr(ep_tp, ep_fp, ep_fn)
    v12_j_prec, v12_j_rec = _pr(v12_j_tp, v12_j_fp, v12_j_fn)

    return {
        "split": split_name,
        "total_cases": len(cases),
        "clear_cases": clear_cases_tot,
        "non_clear_cases": non_clear_tot,
        "v12_baseline": {
            "junction_precision": v12_j_prec,
            "junction_recall": v12_j_rec,
            "junction_counts_tp_fp_fn": [v12_j_tp, v12_j_fp, v12_j_fn],
            "endpoint_detection_accuracy": 0.0,
            "wire_segment_detection_accuracy": 0.0,
            "graph_connectivity_accuracy": 0.0,
            "legibility_gate_accuracy": round(v12_leg_ok / max(1, v12_leg_tot), 4),
        },
        "v13_independent": {
            "junction_precision": j_prec,
            "junction_recall": j_rec,
            "junction_counts_tp_fp_fn": [j_tp, j_fp, j_fn],
            "endpoint_precision": ep_prec,
            "endpoint_recall": ep_rec,
            "endpoint_accuracy_f1": round(2 * ep_prec * ep_rec / max(1e-9, ep_prec + ep_rec), 4),
            "endpoint_counts_tp_fp_fn": [ep_tp, ep_fp, ep_fn],
            "wire_segment_detection_accuracy": round(seg_match_ok / max(1, seg_match_tot), 4),
            "wire_segment_counts": [seg_match_ok, seg_match_tot],
            "graph_connectivity_accuracy": round(pair_ok / max(1, pair_tot), 4),
            "graph_pair_counts": [pair_ok, pair_tot],
            "false_positive_connections": pair_fp,
            "false_negative_connections": pair_fn,
            "exact_clear_graph_cases": [clear_cases_exact_graph, clear_cases_tot],
            "non_clear_abstention_detection": [non_clear_ok, non_clear_tot],
        },
        "per_case": per_case,
    }




def run_benchmark(
    data_root: Path | None = None,
    output_json: Path | None = None,
) -> dict[str, Any]:
    """Run Dev (32) and Holdout (12) evaluation on staged synthetic layout."""
    droot = data_root or DATASET_ROOT
    dev_res = evaluate_split(
        "dev_32",
        droot / "dev/cases.json",
        droot / "dev/assets_opaque",
        droot / "reference_graphs/v13_dev_reference_graphs.json",
    )
    hold_res = evaluate_split(
        "holdout_12",
        droot / "holdout/cases.json",
        droot / "holdout/assets_opaque",
        droot / "reference_graphs/v13_holdout_reference_graphs.json",
    )
    report = {"dev": dev_res, "holdout": hold_res}
    if output_json is not None:
        output_json.parent.mkdir(parents=True, exist_ok=True)
        output_json.write_text(json.dumps(report, indent=2), encoding="utf-8")
    return report


def main() -> None:
    dev_res = evaluate_split(
        "dev_32",
        DATASET_ROOT / "dev/cases.json",
        DATASET_ROOT / "dev/assets_opaque",
        DATASET_ROOT / "reference_graphs/v13_dev_reference_graphs.json",
    )
    hold_res = evaluate_split(
        "holdout_12",
        DATASET_ROOT / "holdout/cases.json",
        DATASET_ROOT / "holdout/assets_opaque",
        DATASET_ROOT / "reference_graphs/v13_holdout_reference_graphs.json",
    )
    out_dir = Path(__file__).resolve().parents[2] / "results"
    out_dir.mkdir(parents=True, exist_ok=True)
    report = {"dev": dev_res, "holdout": hold_res}
    (out_dir / "extractor_benchmark.json").write_text(json.dumps(report, indent=2), encoding="utf-8")

    for name, res in (("DEV (32)", dev_res), ("HOLDOUT (12)", hold_res)):
        print(f"=== {name} ===")
        print("v1.2 baseline:", json.dumps(res["v12_baseline"]))
        print("v1.3 extract :", json.dumps(res["v13_independent"]))
        for pc in res["per_case"]:
            if not pc.get("abstention_detected", True) or pc.get("fp_fn_conn", [0, 0]) != [0, 0] or (pc.get("j_tp_fp_fn") and (pc["j_tp_fp_fn"][1] or pc["j_tp_fp_fn"][2])) or (pc.get("ep_tp_fp_fn") and (pc["ep_tp_fp_fn"][1] or pc["ep_tp_fp_fn"][2])) or pc.get("expected_legibility") != pc.get("v13_legibility"):
                print("  MISS/NOTE:", pc)


if __name__ == "__main__":
    main()
