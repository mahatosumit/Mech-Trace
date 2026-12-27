"""Graph-aware four-way semantic validator and Method B v1.2 rubric helpers."""
from __future__ import annotations

import hashlib
import json
import sys
from pathlib import Path
from typing import Any

V12_DIR = Path(__file__).resolve().parent
MB_V11_DIR = V12_DIR.parent / "method_b_ai_adjudication"
if str(MB_V11_DIR) not in sys.path:
    sys.path.insert(0, str(MB_V11_DIR))

from method_b_schemas import (  # noqa: E402
    ALLOWED_ADJUDICATION_STATUSES,
    ALLOWED_CONFIDENCE,
    ALLOWED_PROPOSED_FINDINGS,
    REQUIRED_VISUAL_OBSERVATION_KEYS,
    check_semantic_consistency_v1_1,
)
from topology_schema import (  # noqa: E402
    TopologySchemaError,
    find_electrical_path,
    normalize_node_id,
    validate_topology_structure,
)

FROZEN_RUBRIC_V1_2_VERSION = "method-b-rubric-v1.2"

FROZEN_RUBRIC_V1_2_TEXT = """MECH-TRACE Method B Frozen Visual-Electrical Adjudication Rubric (v1.2 Topology-Grounded)

FOUR-STAGE VERIFICATION PROTOCOL:
1. IMAGE CLARITY & PIN READABILITY: Check legibility first. If blurred, occluded, clipped, or overprinted, record legibility_status != "CLEAR" and mark affected pins readable=false -> MUST classify INSUFFICIENT_EVIDENCE or VISUALLY_AMBIGUOUS.
2. EXPLICIT TOPOLOGY GRAPH (`connectivity_graph`): Extract components_and_terminals, pin_labels, continuous wire_segments, filled circular junction_nodes, and non-connecting crossovers (`junction_dot_present=false`, `electrically_connected=false`).
   CRITICAL CROSSING RULE: Thick or thin orthogonal crossings WITHOUT a filled circular dot NEVER join segments (`crossovers`). Crossings WITH a filled circular dot ALWAYS join intersecting segments at one `junction_node` enabling transitive paths across wire segments.
3. STRUCTURED ASSESSMENT & REACHABILITY COMPARISON: Compare graph-derived reachability (`source_destination_relationships`) against `expected_source_and_destination`.
4. FINAL VERDICT: Select `proposed_finding` and `adjudication_status` strictly matching your graph reachability and structured comparison."""

FROZEN_RUBRIC_V1_2_SHA256 = hashlib.sha256(FROZEN_RUBRIC_V1_2_TEXT.encode("utf-8")).hexdigest()


class ContradictoryAssessmentV12Error(ValueError):
    """Raised when visual observations, endpoints, topology graph, or verdict conflict."""


def _parse_expected_conn(entry_under_review: str) -> tuple[str, str] | None:
    entry = str(entry_under_review or "").strip()
    if entry.startswith("conn.") and "->" in entry:
        lhs, rhs = entry[len("conn."):].split("->", 1)
        if "." in lhs and "." in rhs:
            return lhs.strip(), rhs.strip()
    return None


def _norm_alnum(s: str) -> str:
    return "".join(ch.lower() for ch in s if ch.isalnum())


def check_v1_2_four_way_consistency(
    assessment: dict[str, Any],
    expected_case: dict[str, Any] | None = None,
) -> list[str]:
    """Validate 4-way consistency across observations, endpoints, topology graph, and verdict."""
    errors: list[str] = []

    # 1. All baseline v1.1 structured invariants (except refined summary/endpoint closure below)
    errors.extend(check_semantic_consistency_v1_1(assessment, expected_case=expected_case))

    sa = assessment.get("structured_assessment") or {}
    topo = assessment.get("connectivity_graph")
    if not isinstance(topo, dict):
        return errors + ["missing_connectivity_graph"]

    try:
        validate_topology_structure(topo)
    except TopologySchemaError as exc:
        return errors + [f"invalid_connectivity_graph:{exc}"]

    finding = assessment.get("proposed_finding", "")
    status = assessment.get("adjudication_status", "")
    conf = assessment.get("confidence", "")
    comp = sa.get("comparison_result", "")
    suff = sa.get("evidence_sufficiency", "")
    cont = sa.get("visual_continuity_assessment", "")
    summary = str(sa.get("concise_evidence_summary", "") or "")

    # 2. Uncertainty / blur / clip / unreadable pin legibility gate -> MUST abstain
    legibility = topo["image_metadata"]["legibility_status"]
    unreadable_pins = [p for p in topo.get("pin_labels", []) if p.get("readable") is False]
    if legibility != "CLEAR" or unreadable_pins:
        if finding not in ("INSUFFICIENT_EVIDENCE", "VISUALLY_AMBIGUOUS"):
            errors.append(f"non_clear_topology_requires_abstention(legibility={legibility},finding={finding})")
        if status != "UNCLEAR":
            errors.append(f"non_clear_topology_requires_UNCLEAR(got={status})")
        if conf == "High":
            errors.append("non_clear_topology_cannot_have_High_confidence")

    # 3. Close SYNTH-ADV-THICK-02 loophole:
    #    a) Normalized observed == expected CANNOT claim MISMATCH / CONFIRMED_ERROR regardless of continuity tag!
    obs_sc = str(sa.get("observed_source_component", ""))
    obs_sp = str(sa.get("observed_source_pin", ""))
    obs_dc = str(sa.get("observed_destination_component", ""))
    obs_dt = str(sa.get("observed_destination_terminal", ""))
    if expected_case is not None and suff == "SUFFICIENT":
        parsed_exp = _parse_expected_conn(expected_case.get("entry_under_review", ""))
        if parsed_exp is not None:
            exp_src_full, exp_dst_full = parsed_exp
            exp_sc, exp_sp = exp_src_full.split(".", 1)
            exp_dc, exp_dt = exp_dst_full.split(".", 1)
            obs_matches_exp = (
                _norm_alnum(obs_sc) == _norm_alnum(exp_sc)
                and _norm_alnum(obs_sp) == _norm_alnum(exp_sp)
                and _norm_alnum(obs_dc) == _norm_alnum(exp_dc)
                and _norm_alnum(obs_dt) == _norm_alnum(exp_dt)
            )
            if obs_matches_exp and (comp == "MISMATCH" or finding == "CONFIRMED_ERROR"):
                errors.append("observed_endpoints_equal_expected_cannot_yield_MISMATCH_or_CONFIRMED_ERROR")

            # Check summary doesn't name Terminal B when structured destination says Terminal A (and vice versa)
            low_sum = summary.lower()
            if "terminal a" in obs_dt.lower() and "routes to m1 terminal b" in low_sum:
                errors.append("summary_destination_conflicts_with_structured_observed_destination")
            if "terminal b" in obs_dt.lower() and "routes to m1 terminal a" in low_sum:
                errors.append("summary_destination_conflicts_with_structured_observed_destination")

    # 4. Explicit Connectivity Graph BFS Reachability vs. Verdict (closes SYNTH-ADV-CROSSDOT-04!)
    if expected_case is not None and legibility == "CLEAR" and suff == "SUFFICIENT":
        parsed_exp = _parse_expected_conn(expected_case.get("entry_under_review", ""))
        if parsed_exp is not None:
            exp_src_node, exp_dst_node = parsed_exp
            # Verify both nodes or check normalized node IDs inside topology
            all_term_nodes = {
                normalize_node_id(t["terminal_id"])
                for c in topo.get("components_and_terminals", [])
                for t in c.get("terminals", [])
            }
            n_src = normalize_node_id(exp_src_node)
            n_dst = normalize_node_id(exp_dst_node)
            if n_src in all_term_nodes and n_dst in all_term_nodes:
                # Only enforce reachability conclusion if ALL pin labels along source/dest are readable
                pin_readable_map = {normalize_node_id(p["node_id"]): p.get("readable", True) for p in topo.get("pin_labels", [])}
                if pin_readable_map.get(n_src, True) and pin_readable_map.get(n_dst, True):
                    reachable, path = find_electrical_path(topo, n_src, n_dst)
                    if reachable:
                        if finding == "CONFIRMED_ERROR" or comp == "MISMATCH" or status in ("NOT_CONNECTED", "ROUTED_ELSEWHERE", "MISMATCH"):
                            errors.append(
                                f"graph_proves_electrical_connectivity({path})_contradicts_verdict({finding}/{status})"
                            )
                    else:
                        if finding in ("CONFIRMED_CORRECT", "ACCEPTABLE_EQUIVALENT") or comp in ("EXACT_MATCH", "EQUIVALENT_MATCH") or status in ("CONNECTED", "MATCH_VERBATIM"):
                            errors.append(
                                f"graph_proves_disconnection({n_src}!->{n_dst})_contradicts_verdict({finding}/{status})"
                            )

    # 5. Declared source_destination_relationships inside topology must match BFS truth
    for rel in topo.get("source_destination_relationships", []):
        s_id = str(rel.get("source_node_id", ""))
        d_id = str(rel.get("destination_node_id", ""))
        claimed_conn = rel.get("electrically_connected")
        actual_conn, _ = find_electrical_path(topo, s_id, d_id)
        if claimed_conn != actual_conn:
            errors.append(
                f"declared_relationship_contradicts_graph_bfs:{s_id}->{d_id}(claimed={claimed_conn},bfs={actual_conn})"
            )

    # Deduplicate while preserving order
    return list(dict.fromkeys(errors))


def validate_v1_2_assessment(
    assessment: dict[str, Any],
    expected_case: dict[str, Any] | None = None,
) -> None:
    """Strictly validate schema + 4-way semantic & graph consistency for v1.2."""
    if not isinstance(assessment, dict):
        raise ContradictoryAssessmentV12Error("INVALID_CONTRADICTORY_ASSESSMENT:output_not_dict")
    for req in ("case_id", "review_topic", "visual_observations", "structured_assessment", "connectivity_graph", "proposed_finding", "adjudication_status", "confidence"):
        if req not in assessment:
            raise ContradictoryAssessmentV12Error(f"INVALID_CONTRADICTORY_ASSESSMENT:missing_{req}")
    if assessment["proposed_finding"] not in ALLOWED_PROPOSED_FINDINGS:
        raise ContradictoryAssessmentV12Error(f"INVALID_CONTRADICTORY_ASSESSMENT:bad_finding_{assessment['proposed_finding']}")
    if assessment["adjudication_status"] not in ALLOWED_ADJUDICATION_STATUSES:
        raise ContradictoryAssessmentV12Error(f"INVALID_CONTRADICTORY_ASSESSMENT:bad_status_{assessment['adjudication_status']}")
    if assessment["confidence"] not in ALLOWED_CONFIDENCE:
        raise ContradictoryAssessmentV12Error(f"INVALID_CONTRADICTORY_ASSESSMENT:bad_confidence_{assessment['confidence']}")

    vo = assessment["visual_observations"]
    if not isinstance(vo, dict) or set(vo.keys()) != set(REQUIRED_VISUAL_OBSERVATION_KEYS):
        raise ContradictoryAssessmentV12Error("INVALID_CONTRADICTORY_ASSESSMENT:bad_visual_observations")

    errors = check_v1_2_four_way_consistency(assessment, expected_case=expected_case)
    if errors:
        raise ContradictoryAssessmentV12Error(f"INVALID_CONTRADICTORY_ASSESSMENT:{';'.join(errors)}")
