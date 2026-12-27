"""Quick-start example on one synthetic Development fixture (zero holdout files accessed).

Demonstrates:
1. Deterministic computer-vision topology extraction (`extract_independent_topology`)
2. BFS electrical reachability (`find_electrical_path`)
3. Four-way semantic consistency validation (`validate_v1_2_assessment`)
"""
from __future__ import annotations

import json
from pathlib import Path

from mech_trace_method_b import (
    extract_independent_topology,
    find_electrical_path,
    validate_v1_2_assessment,
)


def main() -> None:
    repo_root = Path(__file__).resolve().parents[1]
    dev_cases = json.loads((repo_root / "data/synthetic/dev/cases.json").read_text(encoding="utf-8"))["cases"]
    case_obj = dev_cases[0]  # V13-DEV-01 (Development fixture only)
    img_path = repo_root / "data/synthetic/dev/assets_opaque" / case_obj["full_image_url"]

    extracted = extract_independent_topology(img_path)
    topo = extracted["topology"]
    print(f"Case ID          : {case_obj['blind_item_id']}")
    print(f"Detected clarity : {extracted['detected_legibility']}")
    print(f"Junction dots    : {len(topo['junction_nodes'])}")
    print(f"Crossovers       : {len(topo['crossovers'])}")

    rels = topo["source_destination_relationships"]
    print(f"Detected pairs   : {len(rels)}")

    # Verify BFS on extracted graph
    terms = [t["terminal_id"] for c in topo["components_and_terminals"] for t in c["terminals"]]
    if len(terms) >= 2:
        conn, path = find_electrical_path(topo, terms[0], terms[1])
        print(f"Sample BFS ({terms[0]} -> {terms[1]}): connected={conn}, path={path}")

    # Verify semantic validation against an illustrative non-connected crossover check
    sample_assessment = {
        "case_id": case_obj["blind_item_id"],
        "review_topic": case_obj["review_topic"],
        "visual_observations": {
            "component_identity": "U1 and M1 boxes legible.",
            "pin_identity": "P1 and T1 legible.",
            "net_membership": "Wire traces routed across central crossing.",
            "wire_continuity": "Traces unbroken to opposing right terminals.",
            "junction_dots": "No filled dot at crossing.",
            "dotless_crossings": "Dotless orthogonal crossing observed.",
            "terminal_identity": "U1.P1 connects to M1.T2; U1.P2 connects to M1.T1.",
            "ambiguity_or_illegibility": "None; diagram is crisp and legible.",
        },
        "connectivity_graph": topo,
        "structured_assessment": {
            "observed_source_component": "U1",
            "observed_source_pin": "P1",
            "observed_destination_component": "M1",
            "observed_destination_terminal": "T2",
            "expected_source_and_destination": case_obj["entry_under_review"],
            "visual_continuity_assessment": "ROUTED_ELSEWHERE",
            "junction_interpretation": "DOTLESS_CROSSOVER_NO_CONNECTION",
            "evidence_sufficiency": "SUFFICIENT",
            "comparison_result": "MISMATCH",
            "concise_evidence_summary": "U1.P1 routes directly to M1.T2 across a dotless crossing rather than M1.T1.",
        },
        "proposed_finding": "CONFIRMED_ERROR",
        "adjudication_status": "ROUTED_ELSEWHERE",
        "confidence": "High",
    }
    validate_v1_2_assessment(sample_assessment, expected_case=case_obj)
    print("Semantic validator check: PASSED cleanly.")


if __name__ == "__main__":
    main()
