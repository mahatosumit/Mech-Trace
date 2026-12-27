"""Deterministic graph verification and independent extraction regression suite (v1.3)."""
from __future__ import annotations

import json
import unittest
from pathlib import Path
from typing import Any

from mech_trace_method_b import (
    ContradictoryAssessmentV12Error,
    TopologySchemaError,
    extract_independent_topology,
    find_electrical_path,
    validate_topology_structure,
    validate_v1_2_assessment,
)

REPO_ROOT = Path(__file__).resolve().parents[1]
SYNTH_ROOT = REPO_ROOT / "data/synthetic"
DEV_ROOT = SYNTH_ROOT / "dev"
HOLD_ROOT = SYNTH_ROOT / "holdout"
REF_ROOT = SYNTH_ROOT / "reference_graphs"


def _wrap_assessment(
    topo: dict[str, Any],
    case_id: str,
    expected_entry: str,
    finding: str,
    status: str,
    comparison: str,
    continuity: str,
    junction: str,
    sufficiency: str,
    conf: str,
    obs_src: tuple[str, str],
    obs_dst: tuple[str, str],
    summary: str,
) -> tuple[dict[str, Any], dict[str, Any]]:
    case_obj = {"blind_item_id": case_id, "entry_under_review": expected_entry}
    assessment = {
        "case_id": case_id,
        "review_topic": "Wire Endpoint Routing",
        "visual_observations": {
            k: "Verified direct pixel observation."
            for k in (
                "component_identity", "pin_identity", "net_membership", "wire_continuity",
                "junction_dots", "dotless_crossings", "terminal_identity", "ambiguity_or_illegibility",
            )
        },
        "connectivity_graph": topo,
        "structured_assessment": {
            "observed_source_component": obs_src[0],
            "observed_source_pin": obs_src[1],
            "observed_destination_component": obs_dst[0],
            "observed_destination_terminal": obs_dst[1],
            "expected_source_and_destination": expected_entry,
            "visual_continuity_assessment": continuity,
            "junction_interpretation": junction,
            "evidence_sufficiency": sufficiency,
            "comparison_result": comparison,
            "concise_evidence_summary": summary,
        },
        "proposed_finding": finding,
        "adjudication_status": status,
        "confidence": conf,
    }
    return assessment, case_obj


class MethodBV13VerificationTests(unittest.TestCase):
    def test_01_connected_paths_and_multi_junction_traceability(self) -> None:
        refs = json.loads((REF_ROOT / "v13_holdout_reference_graphs.json").read_text(encoding="utf-8"))["references"]
        topo_ref = refs["V13-HOLD-03"]["topology"]
        conn, path = find_electrical_path(topo_ref, "PWR1.V5", "DEV2.VDD")
        self.assertTrue(conn)
        self.assertEqual(path, ["pwr1.v5", "j1", "j2", "dev2.vdd"])

        ext = extract_independent_topology(HOLD_ROOT / "assets_opaque/V13-HOLD-03_full.png")
        self.assertEqual(ext["detected_legibility"], "CLEAR")
        rels = ext["topology"]["source_destination_relationships"]
        self.assertEqual(len(rels), 3)
        self.assertTrue(all(r["electrically_connected"] for r in rels))

    def test_02_disconnected_crossovers_diagonal_and_dense_remain_disconnected(self) -> None:
        ext_h01 = extract_independent_topology(HOLD_ROOT / "assets_opaque/V13-HOLD-01_full.png")
        self.assertEqual(ext_h01["detected_legibility"], "CLEAR")
        connected_pairs = [r for r in ext_h01["topology"]["source_destination_relationships"] if r["electrically_connected"]]
        self.assertEqual(len(connected_pairs), 2)

        ext_h04 = extract_independent_topology(HOLD_ROOT / "assets_opaque/V13-HOLD-04_full.png")
        self.assertEqual(sum(1 for r in ext_h04["topology"]["source_destination_relationships"] if r["electrically_connected"]), 2)
        ext_h05 = extract_independent_topology(HOLD_ROOT / "assets_opaque/V13-HOLD-05_full.png")
        self.assertEqual(len(ext_h05["topology"]["junction_nodes"]), 1)
        self.assertEqual(sum(1 for r in ext_h05["topology"]["source_destination_relationships"] if r["electrically_connected"]), 6)

    def test_03_junction_and_crossover_symmetry_validation_enforced(self) -> None:
        refs = json.loads((REF_ROOT / "v13_holdout_reference_graphs.json").read_text(encoding="utf-8"))["references"]
        topo_dotless = refs["V13-HOLD-01"]["topology"]
        bad_xo, case_xo = _wrap_assessment(
            topo_dotless, "V13-HOLD-01", "conn.IC1.X1->LD1.Y1",
            finding="CONFIRMED_CORRECT", status="CONNECTED", comparison="EXACT_MATCH",
            continuity="CONTINUOUS_SINGLE_NET", junction="DOTLESS_CROSSOVER_NO_CONNECTION",
            sufficiency="SUFFICIENT", conf="High",
            obs_src=("IC1", "X1"), obs_dst=("LD1", "Y1"),
            summary="Falsely claiming bridged path across dotless diagonal crossing.",
        )
        with self.assertRaises(ContradictoryAssessmentV12Error) as ctx:
            validate_v1_2_assessment(bad_xo, case_xo)
        self.assertIn("graph_proves_disconnection", str(ctx.exception))

        topo_dotted = refs["V13-HOLD-02"]["topology"]
        bad_dot, case_dot = _wrap_assessment(
            topo_dotted, "V13-HOLD-02", "conn.IC1.X2->LD1.Y2",
            finding="CONFIRMED_ERROR", status="ROUTED_ELSEWHERE", comparison="MISMATCH",
            continuity="ROUTED_ELSEWHERE", junction="JUNCTION_DOT_PRESENT",
            sufficiency="SUFFICIENT", conf="High",
            obs_src=("IC1", "X2"), obs_dst=("LD1", "Y1"),
            summary="Observed dot at intersection yet claimed error.",
        )
        with self.assertRaises(ContradictoryAssessmentV12Error) as ctx2:
            validate_v1_2_assessment(bad_dot, case_dot)
        self.assertIn("graph_proves_electrical_connectivity", str(ctx2.exception))

    def test_04_invalid_references_rejected_strictly(self) -> None:
        refs = json.loads((REF_ROOT / "v13_dev_reference_graphs.json").read_text(encoding="utf-8"))["references"]
        bad_seg = json.loads(json.dumps(refs["V13-DEV-01"]["topology"]))
        bad_seg["wire_segments"].append({"segment_id": "SEG-BAD", "start_node_id": "U1.P1", "end_node_id": "NO_SUCH_PIN", "continuous": True})
        with self.assertRaises(TopologySchemaError) as ctx:
            validate_topology_structure(bad_seg)
        self.assertIn("wire_segment_references_unknown_node", str(ctx.exception))

        bad_junc = json.loads(json.dumps(refs["V13-DEV-02"]["topology"]))
        bad_junc["junction_nodes"][0]["connected_segment_ids"].append("SEG-MISSING")
        with self.assertRaises(TopologySchemaError) as ctx2:
            validate_topology_structure(bad_junc)
        self.assertIn("junction_references_unknown_segment", str(ctx2.exception))

        bad_xo = json.loads(json.dumps(refs["V13-DEV-01"]["topology"]))
        bad_xo["crossovers"][0]["segment_b_id"] = "SEG-MISSING"
        with self.assertRaises(TopologySchemaError) as ctx3:
            validate_topology_structure(bad_xo)
        self.assertIn("crossover_references_unknown_segment", str(ctx3.exception))

    def test_05_uncertain_visuals_and_overprints_force_abstention(self) -> None:
        for cid in ("V13-HOLD-09", "V13-HOLD-10", "V13-HOLD-11", "V13-HOLD-12"):
            ext = extract_independent_topology(HOLD_ROOT / f"assets_opaque/{cid}_full.png")
            self.assertNotEqual(ext["detected_legibility"], "CLEAR", f"{cid} failed non-clear detection")
            topo = ext["topology"]
            topo["source_destination_relationships"] = []
            bad_ass, case_obj = _wrap_assessment(
                topo, cid, "conn.U1.P1->M1.T1",
                finding="CONFIRMED_CORRECT", status="CONNECTED", comparison="EXACT_MATCH",
                continuity="CONTINUOUS_SINGLE_NET", junction="NO_CROSSING",
                sufficiency="SUFFICIENT", conf="High",
                obs_src=("U1", "P1"), obs_dst=("M1", "T1"),
                summary="Fabricated certainty despite non-clear image legibility.",
            )
            with self.assertRaises(ContradictoryAssessmentV12Error) as ctx:
                validate_v1_2_assessment(bad_ass, case_obj)
            self.assertIn("non_clear_topology_requires_abstention", str(ctx.exception))

    def test_06_v13_datasets_leak_free_and_split_disjoint(self) -> None:
        dev_cases = json.loads((DEV_ROOT / "cases.json").read_text(encoding="utf-8"))["cases"]
        hold_cases = json.loads((HOLD_ROOT / "cases.json").read_text(encoding="utf-8"))["cases"]
        self.assertEqual(len(dev_cases), 32)
        self.assertEqual(len(hold_cases), 12)
        dev_ids = {c["blind_item_id"] for c in dev_cases}
        hold_ids = {c["blind_item_id"] for c in hold_cases}
        self.assertEqual(dev_ids & hold_ids, set())
        forbidden = {"expected_finding", "expected_effect", "transformation", "crop_region_description", "expected_legibility"}
        for c in dev_cases + hold_cases:
            self.assertEqual(set(c.keys()) & forbidden, set())


if __name__ == "__main__":
    unittest.main()
