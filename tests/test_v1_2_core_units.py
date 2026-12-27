"""Deterministic tests for core topology_schema, semantic_validator_v1_2, and pixel baseline."""
from __future__ import annotations

import hashlib
import unittest
from pathlib import Path
from typing import Any

from mech_trace_method_b import (
    FROZEN_RUBRIC_V1_2_SHA256,
    TOPOLOGY_VERSION,
    ContradictoryAssessmentV12Error,
    TopologySchemaError,
    extract_independent_topology,
    extract_wire_mask_and_crossings,
    find_electrical_path,
    topology_sha256,
    validate_topology_structure,
    validate_v1_2_assessment,
)

REPO_ROOT = Path(__file__).resolve().parents[1]
SYNTH_ROOT = REPO_ROOT / "data/synthetic"


def _sample_topology(*, legibility: str = "CLEAR", with_junction_dot: bool = False, with_crossover: bool = False) -> dict[str, Any]:
    comps = [
        {"component_id": "U2", "component_label": "U2", "kind": "IC", "terminals": [{"terminal_id": "U2.AOUT1", "pin_label": "AOUT1", "readable": legibility == "CLEAR"}, {"terminal_id": "U2.BOUT1", "pin_label": "BOUT1", "readable": True}]},
        {"component_id": "M1", "component_label": "M1", "kind": "MOTOR", "terminals": [{"terminal_id": "M1.Terminal A", "pin_label": "Terminal A", "readable": legibility == "CLEAR"}]},
        {"component_id": "M2", "component_label": "M2", "kind": "MOTOR", "terminals": [{"terminal_id": "M2.Terminal A", "pin_label": "Terminal A", "readable": True}]},
    ]
    pins = [
        {"node_id": "U2.AOUT1", "component_id": "U2", "printed_text": "AOUT1", "readable": legibility == "CLEAR"},
        {"node_id": "U2.BOUT1", "component_id": "U2", "printed_text": "BOUT1", "readable": True},
        {"node_id": "M1.Terminal A", "component_id": "M1", "printed_text": "Terminal A", "readable": legibility == "CLEAR"},
        {"node_id": "M2.Terminal A", "component_id": "M2", "printed_text": "Terminal A", "readable": True},
    ]
    if with_junction_dot:
        segs = [
            {"segment_id": "SEG-1", "start_node_id": "U2.AOUT1", "end_node_id": "J1", "continuous": True},
            {"segment_id": "SEG-2", "start_node_id": "J1", "end_node_id": "M1.Terminal A", "continuous": True},
            {"segment_id": "SEG-3", "start_node_id": "J1", "end_node_id": "M2.Terminal A", "continuous": True},
        ]
        juncs = [{"node_id": "J1", "center_xy": [700, 420], "connected_segment_ids": ["SEG-1", "SEG-2", "SEG-3"]}]
        cross = []
        rels = [
            {"source_node_id": "U2.AOUT1", "destination_node_id": "M1.Terminal A", "electrically_connected": True},
            {"source_node_id": "U2.AOUT1", "destination_node_id": "M2.Terminal A", "electrically_connected": True},
        ]
    else:
        segs = [
            {"segment_id": "SEG-1", "start_node_id": "U2.AOUT1", "end_node_id": "M1.Terminal A", "continuous": True},
            {"segment_id": "SEG-2", "start_node_id": "U2.BOUT1", "end_node_id": "M2.Terminal A", "continuous": True},
        ]
        juncs = []
        cross = [{"crossing_id": "XO-1", "segment_a_id": "SEG-1", "segment_b_id": "SEG-2", "crossing_xy": [700, 420], "junction_dot_present": False, "electrically_connected": False}] if with_crossover else []
        rels = [{"source_node_id": "U2.AOUT1", "destination_node_id": "M1.Terminal A", "electrically_connected": True}]
    return {
        "topology_version": TOPOLOGY_VERSION,
        "image_metadata": {"width": 1400, "height": 860, "legibility_status": legibility},
        "components_and_terminals": comps,
        "pin_labels": pins,
        "wire_segments": segs,
        "junction_nodes": juncs,
        "crossovers": cross,
        "source_destination_relationships": rels,
    }


def _make_assessment(topo: dict[str, Any], *, finding: str, status: str, comparison: str, continuity: str, junction: str, sufficiency: str = "SUFFICIENT", conf: str = "High", obs_dst: tuple[str, str] = ("M1", "Terminal A"), summary: str = "U2.AOUT1 observed routing to M1.Terminal A.") -> tuple[dict[str, Any], dict[str, Any]]:
    case = {"blind_item_id": "UNIT-01", "entry_under_review": "conn.U2.AOUT1->M1.Terminal A"}
    payload = {
        "case_id": "UNIT-01",
        "review_topic": "Wire Endpoint Routing",
        "visual_observations": {k: "Visible pixel trace." for k in ("component_identity", "pin_identity", "net_membership", "wire_continuity", "junction_dots", "dotless_crossings", "terminal_identity", "ambiguity_or_illegibility")},
        "connectivity_graph": topo,
        "structured_assessment": {
            "observed_source_component": "U2",
            "observed_source_pin": "AOUT1",
            "observed_destination_component": obs_dst[0],
            "observed_destination_terminal": obs_dst[1],
            "expected_source_and_destination": "conn.U2.AOUT1->M1.Terminal A",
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
    return payload, case


class V12CoreUnitTests(unittest.TestCase):
    def test_01_rubric_hash_and_graph_sha256_determinism(self) -> None:
        self.assertEqual(len(FROZEN_RUBRIC_V1_2_SHA256), 64)
        topo = _sample_topology(with_junction_dot=True)
        validate_topology_structure(topo)
        self.assertEqual(topology_sha256(topo), topology_sha256(topo))
        conn, path = find_electrical_path(topo, "U2.AOUT1", "M2.Terminal A")
        self.assertTrue(conn)
        self.assertEqual(path, ["u2.aout1", "j1", "m2.terminal a"])

    def test_02_crossover_invariant_and_validator_rejection(self) -> None:
        topo_bad = _sample_topology(with_crossover=True)
        topo_bad["crossovers"][0]["electrically_connected"] = True
        with self.assertRaises(TopologySchemaError):
            validate_topology_structure(topo_bad)

        topo_xo = _sample_topology(with_crossover=True)
        bad_payload, case = _make_assessment(
            topo_xo, finding="CONFIRMED_ERROR", status="MISMATCH", comparison="MISMATCH",
            continuity="NOT_CONNECTED_DOTLESS_CROSSING", junction="DOTLESS_CROSSOVER_NO_CONNECTION",
            obs_dst=("M1", "Terminal A"),
            summary="Observed U2.AOUT1 connects to M1 Terminal A yet ruled error.",
        )
        with self.assertRaises(ContradictoryAssessmentV12Error):
            validate_v1_2_assessment(bad_payload, case)

    def test_03_pixel_baseline_vs_v13_clarity_gates(self) -> None:
        v12_blur = extract_wire_mask_and_crossings(SYNTH_ROOT / "dev/assets_opaque/V13-DEV-30_full.png")
        v13_blur = extract_independent_topology(SYNTH_ROOT / "dev/assets_opaque/V13-DEV-30_full.png")
        self.assertEqual(v12_blur["clarity"]["legibility_status"], "DEGRADED_BLUR")
        self.assertEqual(v13_blur["detected_legibility"], "DEGRADED_BLUR")

        v13_faint = extract_independent_topology(SYNTH_ROOT / "dev/assets_opaque/V13-DEV-31_full.png")
        self.assertNotEqual(v13_faint["detected_legibility"], "CLEAR")


if __name__ == "__main__":
    unittest.main()
