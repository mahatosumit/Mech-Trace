"""Machine-readable Electrical Topology schema and deterministic BFS graph engine (v1.2)."""
from __future__ import annotations

import hashlib
import json
from collections import deque
from typing import Any

TOPOLOGY_VERSION = "method-b-topology-v1.2"

ALLOWED_LEGIBILITY_STATUSES = (
    "CLEAR",
    "DEGRADED_BLUR",
    "CLIPPED_OR_OCCLUDED",
    "AMBIGUOUS_OVERPRINT",
)

ALLOWED_COMPONENT_KINDS = (
    "IC",
    "MOTOR",
    "BATTERY",
    "NET_CAPSULE",
    "LED",
    "MCU",
    "UNKNOWN",
)

TOPOLOGY_REQUIRED_TOP_KEYS = (
    "topology_version",
    "image_metadata",
    "components_and_terminals",
    "pin_labels",
    "wire_segments",
    "junction_nodes",
    "crossovers",
    "source_destination_relationships",
)


class TopologySchemaError(ValueError):
    """Raised when an ElectricalTopology structure violates schema or graph invariants."""


def normalize_node_id(raw: str) -> str:
    """Canonical lowercase key preserving component.pin boundary while stripping excess whitespace."""
    return " ".join(str(raw).strip().lower().split())


def validate_topology_structure(topo: dict[str, Any]) -> None:
    """Validate strict structure and crossover/junction invariants of an ElectricalTopology dict."""
    if not isinstance(topo, dict):
        raise TopologySchemaError("topology_must_be_dict")
    expected = set(TOPOLOGY_REQUIRED_TOP_KEYS)
    actual = set(topo.keys())
    if actual != expected:
        raise TopologySchemaError(
            f"topology_keys_mismatch:missing={sorted(expected - actual)},extra={sorted(actual - expected)}"
        )
    if topo["topology_version"] != TOPOLOGY_VERSION:
        raise TopologySchemaError(f"invalid_topology_version:{topo['topology_version']}")

    meta = topo["image_metadata"]
    if not isinstance(meta, dict) or meta.get("legibility_status") not in ALLOWED_LEGIBILITY_STATUSES:
        raise TopologySchemaError("invalid_image_metadata_legibility_status")

    term_ids: set[str] = set()
    for comp in topo["components_and_terminals"]:
        if not isinstance(comp, dict) or not comp.get("component_id"):
            raise TopologySchemaError("invalid_component_entry")
        for term in comp.get("terminals", []):
            tid = str(term.get("terminal_id", "")).strip()
            if not tid:
                raise TopologySchemaError("empty_terminal_id")
            term_ids.add(normalize_node_id(tid))

    for pl in topo["pin_labels"]:
        if not isinstance(pl, dict) or not pl.get("node_id") or not pl.get("component_id"):
            raise TopologySchemaError("invalid_pin_label_entry")

    junc_ids: set[str] = set()
    for jn in topo["junction_nodes"]:
        jid = str(jn.get("node_id", "")).strip()
        if not jid:
            raise TopologySchemaError("empty_junction_node_id")
        junc_ids.add(normalize_node_id(jid))

    known_nodes = term_ids | junc_ids
    seg_ids: set[str] = set()
    for seg in topo["wire_segments"]:
        sid = str(seg.get("segment_id", "")).strip()
        s_node = normalize_node_id(seg.get("start_node_id", ""))
        e_node = normalize_node_id(seg.get("end_node_id", ""))
        if not sid or not s_node or not e_node:
            raise TopologySchemaError(f"invalid_wire_segment:{seg}")
        if s_node not in known_nodes or e_node not in known_nodes:
            raise TopologySchemaError(
                f"wire_segment_references_unknown_node:{sid}({s_node}->{e_node})"
            )
        seg_ids.add(sid)

    for jn in topo["junction_nodes"]:
        for csid in jn.get("connected_segment_ids", []):
            if csid not in seg_ids:
                raise TopologySchemaError(f"junction_references_unknown_segment:{csid}")

    for xo in topo["crossovers"]:
        if xo.get("junction_dot_present") is not False or xo.get("electrically_connected") is not False:
            raise TopologySchemaError(
                f"crossover_must_have_false_junction_and_connection:{xo.get('crossover_id')}"
            )
        if xo.get("segment_a_id") not in seg_ids or xo.get("segment_b_id") not in seg_ids:
            raise TopologySchemaError(f"crossover_references_unknown_segment:{xo.get('crossover_id')}")

    for rel in topo["source_destination_relationships"]:
        if not isinstance(rel, dict) or not isinstance(rel.get("electrically_connected"), bool):
            raise TopologySchemaError("invalid_relationship_entry")


def build_electrical_adjacency(topo: dict[str, Any]) -> dict[str, set[str]]:
    """Construct undirected electrical connectivity graph using ONLY continuous segments + junction nodes.

    Crossovers NEVER add edges between crossing segments.
    """
    adj: dict[str, set[str]] = {}
    for comp in topo.get("components_and_terminals", []):
        for term in comp.get("terminals", []):
            adj.setdefault(normalize_node_id(term["terminal_id"]), set())
    for jn in topo.get("junction_nodes", []):
        adj.setdefault(normalize_node_id(jn["node_id"]), set())

    seg_by_id: dict[str, dict[str, Any]] = {}
    for seg in topo.get("wire_segments", []):
        sid = seg["segment_id"]
        seg_by_id[sid] = seg
        if not seg.get("continuous", True):
            continue
        u = normalize_node_id(seg["start_node_id"])
        v = normalize_node_id(seg["end_node_id"])
        adj.setdefault(u, set()).add(v)
        adj.setdefault(v, set()).add(u)

    # Junction nodes explicitly merge all attached continuous segments at that junction vertex
    for jn in topo.get("junction_nodes", []):
        jn_id = normalize_node_id(jn["node_id"])
        for sid in jn.get("connected_segment_ids", []):
            seg = seg_by_id.get(sid)
            if seg and seg.get("continuous", True):
                for ep in (normalize_node_id(seg["start_node_id"]), normalize_node_id(seg["end_node_id"])):
                    adj.setdefault(jn_id, set()).add(ep)
                    adj.setdefault(ep, set()).add(jn_id)
    return adj


def find_electrical_path(
    topo: dict[str, Any],
    source_node_id: str,
    destination_node_id: str,
) -> tuple[bool, list[str]]:
    """Deterministic BFS returning (is_connected, shortest_path_node_ids)."""
    adj = build_electrical_adjacency(topo)
    src = normalize_node_id(source_node_id)
    dst = normalize_node_id(destination_node_id)
    if src not in adj or dst not in adj:
        return False, []
    if src == dst:
        return True, [src]
    q: deque[list[str]] = deque([[src]])
    seen = {src}
    while q:
        path = q.popleft()
        cur = path[-1]
        for nxt in sorted(adj.get(cur, ())):
            if nxt in seen:
                continue
            new_path = path + [nxt]
            if nxt == dst:
                return True, new_path
            seen.add(nxt)
            q.append(new_path)
    return False, []


def topology_sha256(topo: dict[str, Any]) -> str:
    validate_topology_structure(topo)
    raw = json.dumps(topo, sort_keys=True, separators=(",", ":"), ensure_ascii=False).encode("utf-8")
    return hashlib.sha256(raw).hexdigest()
