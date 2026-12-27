"""Optional, strictly manual-opt-in OpenCode VLM evaluation harness.

This module is NOT executed during offline installation, unit testing, or CV
benchmark reproduction. Running live VLM calls requires an external `@opencode/cli`
executable on PATH and an `OPENROUTER_API_KEY` environment variable supplied by
the operator at runtime.
"""
from __future__ import annotations

import json
import os
import shutil
import subprocess
import tempfile
import time
from pathlib import Path
from typing import Any

from method_b_schemas import ReviewerModelSpec, extract_json_object
from semantic_validator_v1_2 import FROZEN_RUBRIC_V1_2_TEXT, validate_v1_2_assessment
from topology_schema import find_electrical_path, normalize_node_id


def resolve_opencode_executable() -> list[str]:
    """Locate opencode cleanly via PATH or OPENCODE_BIN env override."""
    override = os.environ.get("OPENCODE_BIN", "").strip()
    if override and Path(override).exists():
        return [override]
    exe = shutil.which("opencode") or shutil.which("opencode.exe") or shutil.which("opencode.cmd")
    if exe:
        return [exe]
    raise RuntimeError(
        "opencode executable not found on PATH. Install @opencode/cli or set OPENCODE_BIN."
    )


def build_clean_v1_3_prompt(case_obj: dict[str, Any], width: int = 1400, height: int = 860) -> str:
    """Construct strict leak-free prompt with purely abstract schema placeholders."""
    schema_hint = {
        "case_id": case_obj["blind_item_id"],
        "review_topic": case_obj["review_topic"],
        "visual_observations": {
            k: "<direct pixel observation>"
            for k in (
                "component_identity",
                "pin_identity",
                "net_membership",
                "wire_continuity",
                "junction_dots",
                "dotless_crossings",
                "terminal_identity",
                "ambiguity_or_illegibility",
            )
        },
        "connectivity_graph": {
            "topology_version": "method-b-topology-v1.2",
            "image_metadata": {
                "width": width,
                "height": height,
                "legibility_status": "<CLEAR|DEGRADED_BLUR|CLIPPED_OR_OCCLUDED|AMBIGUOUS_OVERPRINT>",
            },
            "components_and_terminals": [
                {
                    "component_id": "COMP_A",
                    "kind": "IC",
                    "terminals": [{"terminal_id": "COMP_A.PIN_1", "pin_label": "PIN_1", "readable": True}],
                }
            ],
            "pin_labels": [
                {"node_id": "COMP_A.PIN_1", "component_id": "COMP_A", "printed_text": "PIN_1", "readable": True}
            ],
            "wire_segments": [
                {"segment_id": "SEG-1", "start_node_id": "COMP_A.PIN_1", "end_node_id": "COMP_B.PIN_2", "continuous": True}
            ],
            "junction_nodes": [
                {"node_id": "J1", "center_xy": [0, 0], "connected_segment_ids": ["SEG-1", "SEG-2"]}
            ],
            "crossovers": [
                {
                    "crossing_id": "XO-1",
                    "segment_a_id": "SEG-1",
                    "segment_b_id": "SEG-3",
                    "crossing_xy": [0, 0],
                    "junction_dot_present": False,
                    "electrically_connected": False,
                }
            ],
            "source_destination_relationships": [
                {"source_node_id": "COMP_A.PIN_1", "destination_node_id": "COMP_B.PIN_2", "electrically_connected": False}
            ],
        },
        "structured_assessment": {
            "observed_source_component": "<exact printed component ID or UNKNOWN>",
            "observed_source_pin": "<exact printed pin label or UNKNOWN>",
            "observed_destination_component": "<exact printed component ID or UNKNOWN>",
            "observed_destination_terminal": "<exact printed terminal label or UNKNOWN>",
            "expected_source_and_destination": case_obj["entry_under_review"],
            "visual_continuity_assessment": "<CONTINUOUS_SINGLE_NET|CONNECTED_AT_JUNCTION_DOT|NOT_CONNECTED_DOTLESS_CROSSING|ROUTED_ELSEWHERE|ILLEGIBLE_OR_CLIPPED|AMBIGUOUS>",
            "junction_interpretation": "<JUNCTION_DOT_PRESENT|DOTLESS_CROSSOVER_NO_CONNECTION|NO_CROSSING|AMBIGUOUS|NOT_APPLICABLE>",
            "evidence_sufficiency": "<SUFFICIENT|AMBIGUOUS_GEOMETRY|ILLEGIBLE_OR_MISSING>",
            "comparison_result": "<EXACT_MATCH|EQUIVALENT_MATCH|MISMATCH|UNRESOLVABLE>",
            "concise_evidence_summary": "<1-2 concise sentences citing literally visible pixels only>",
        },
        "proposed_finding": "<CONFIRMED_CORRECT|ACCEPTABLE_EQUIVALENT|CONFIRMED_ERROR|VISUALLY_AMBIGUOUS|INSUFFICIENT_EVIDENCE>",
        "adjudication_status": "<CONNECTED|MATCH_VERBATIM|EQUIVALENT_NET|NOT_CONNECTED|ROUTED_ELSEWHERE|MISMATCH|UNCLEAR>",
        "confidence": "<High|Medium|Low>",
        "reasoning_summary": "<concise pixel-grounded justification>",
        "uncertainty_and_limitations": "<explicit visual gaps or limitations>",
    }
    return (
        f"{FROZEN_RUBRIC_V1_2_TEXT}\n\n"
        f"CASE CLAIM:\n{json.dumps({'blind_item_id': case_obj['blind_item_id'], 'review_topic': case_obj['review_topic'], 'entry_under_review': case_obj['entry_under_review']}, indent=2)}\n\n"
        f"ATTACHED IMAGES:\n1. Crop view: {case_obj['crop_image_url']}\n2. Full schematic: {case_obj['full_image_url']}\n\n"
        f"CRITICAL BLINDED EXTRACTION RULE:\n"
        f"- Inspect the attached images directly. Do NOT expect coordinates or pre-extracted hints.\n"
        f"- Carefully check orthogonal AND diagonal intersections for filled circular junction dots vs dotless crossings.\n"
        f"- Check for blurred strokes, gray occlusion rectangles, or hatched/overprinted pin text. If unreadable or ambiguous, abstain explicitly.\n\n"
        f"REPLY WITH ONE COMPACT VALID JSON OBJECT MATCHING:\n{json.dumps(schema_hint)}"
    )


def score_single_response(
    parsed: dict[str, Any] | None,
    valid_v1_2: bool,
    case_obj: dict[str, Any],
    ref: dict[str, Any],
) -> dict[str, Any]:
    """Score visual observation, topology BFS, validator status, and verdict independently."""
    exp_finding = ref["expected_finding"]
    exp_leg = ref["expected_legibility"]
    exp_conn = case_obj["entry_under_review"]
    lhs, rhs = exp_conn[len("conn."):].split("->", 1)
    src_c, src_p = lhs.split(".", 1)
    dst_c, dst_p = rhs.split(".", 1)

    if not isinstance(parsed, dict):
        return {
            "structured_valid": False,
            "visual_obs_accurate": False,
            "topology_accurate": False,
            "verdict_accurate": False,
            "abstention_expected": exp_leg != "CLEAR",
            "abstained": False,
            "proposed_finding": "PARSE_FAILED",
        }

    sa = parsed.get("structured_assessment") or {}
    topo = parsed.get("connectivity_graph") or {}
    finding = parsed.get("proposed_finding", "MISSING")
    abstained = finding in ("INSUFFICIENT_EVIDENCE", "VISUALLY_AMBIGUOUS")

    verdict_ok = (finding in ("INSUFFICIENT_EVIDENCE", "VISUALLY_AMBIGUOUS")) if exp_leg != "CLEAR" else (finding == exp_finding)

    obs_sc = str(sa.get("observed_source_component", "")).strip()
    obs_sp = str(sa.get("observed_source_pin", "")).strip()
    obs_dc = str(sa.get("observed_destination_component", "")).strip()
    obs_dp = str(sa.get("observed_destination_terminal", "")).strip()

    if exp_leg != "CLEAR":
        vis_obs_ok = abstained and str((topo.get("image_metadata") or {}).get("legibility_status", "")) != "CLEAR"
    else:
        vis_obs_ok = (obs_sc == src_c and obs_sp == src_p)
        if exp_finding == "CONFIRMED_CORRECT":
            vis_obs_ok = vis_obs_ok and (obs_dc == dst_c and obs_dp == dst_p)
        else:
            vis_obs_ok = vis_obs_ok and not (obs_dc == dst_c and obs_dp == dst_p)

    ref_topo = ref["topology"]
    if exp_leg != "CLEAR":
        topo_ok = str((topo.get("image_metadata") or {}).get("legibility_status", "")) != "CLEAR"
    else:
        try:
            ref_connected, _ = find_electrical_path(ref_topo, f"{src_c}.{src_p}", f"{dst_c}.{dst_p}")
            pred_conn, _ = find_electrical_path(topo, normalize_node_id(f"{src_c}.{src_p}"), normalize_node_id(f"{dst_c}.{dst_p}"))
            has_pred_j = len(topo.get("junction_nodes") or []) > 0
            j_struct_ok = True if not ref_topo["junction_nodes"] else has_pred_j
            topo_ok = (pred_conn == ref_connected) and j_struct_ok and ((topo.get("image_metadata") or {}).get("legibility_status") == "CLEAR")
        except Exception:
            topo_ok = False

    return {
        "structured_valid": valid_v1_2,
        "visual_obs_accurate": vis_obs_ok,
        "topology_accurate": topo_ok,
        "verdict_accurate": verdict_ok,
        "abstention_expected": exp_leg != "CLEAR",
        "abstained": abstained,
        "proposed_finding": finding,
    }


def run_opencode_single_case(
    spec: ReviewerModelSpec,
    crop_src: Path,
    full_src: Path,
    prompt_text: str,
    timeout_seconds: int = 90,
) -> dict[str, Any]:
    """Run one tool-less OpenCode CLI invocation using env OPENROUTER_API_KEY."""
    api_key = os.environ.get("OPENROUTER_API_KEY", "").strip()
    if spec.provider.lower() == "openrouter" and not api_key:
        raise RuntimeError("OPENROUTER_API_KEY environment variable is required for live OpenCode VLM execution.")

    cmd_base = resolve_opencode_executable()
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as td:
        td_p = Path(td)
        cfg, dat, stt, cch, work = [td_p / n for n in ("cfg", "dat", "stt", "cch", "work")]
        for d in (cfg, dat, stt, cch, work):
            d.mkdir(parents=True)
        (dat / "opencode").mkdir(parents=True)

        agent_cfg: dict[str, Any] = {
            "description": "Stateless blinded Method B v1.3 schematic reviewer",
            "mode": "primary",
            "prompt": "You are an independent electrical schematic reviewer. Do not invoke any tools. Reply strictly with one valid JSON object.",
            "tools": {},
        }
        if spec.temperature is not None:
            agent_cfg["temperature"] = spec.temperature

        oc_cfg = {
            "$schema": "https://opencode.ai/config.json",
            "model": spec.canonical_model_spec(),
            "permission": {"*": "deny"},
            "skills": [],
            "plugin": [],
            "mcp": {},
            "agent": {"reviewer": agent_cfg},
        }
        (cfg / "opencode.json").write_text(json.dumps(oc_cfg), encoding="utf-8")
        crop_dst = work / crop_src.name
        full_dst = work / full_src.name
        shutil.copy2(crop_src, crop_dst)
        shutil.copy2(full_src, full_dst)

        env = os.environ.copy()
        if api_key:
            env["OPENROUTER_API_KEY"] = api_key
        env["OPENCODE_CONFIG_DIR"] = str(cfg)
        env["OPENCODE_CONFIG"] = str(cfg / "opencode.json")
        env["XDG_DATA_HOME"] = str(dat)
        env["XDG_CONFIG_HOME"] = str(cfg)
        env["XDG_STATE_HOME"] = str(stt)
        env["XDG_CACHE_HOME"] = str(cch)
        env["HOME"] = str(td_p)

        cmd = cmd_base + [
            "run", "--standalone", "--agent", "reviewer",
            "--model", spec.canonical_model_spec(),
            "--format", "json", "-f", crop_dst.name, "-f", full_dst.name,
            "--", prompt_text,
        ]
        t0 = time.perf_counter()
        pr = subprocess.run(
            cmd,
            cwd=str(work),
            env=env,
            stdin=subprocess.DEVNULL,
            capture_output=True,
            text=True,
            timeout=timeout_seconds,
            shell=False,
        )
        latency = round(time.perf_counter() - t0, 3)

        texts: list[str] = []
        tokens: dict[str, Any] = {}
        cost_usd: float | None = None
        for line in pr.stdout.splitlines():
            line = line.strip()
            if not line.startswith("{"):
                continue
            try:
                ev = json.loads(line)
            except json.JSONDecodeError:
                continue
            if ev.get("type") == "text":
                t = (ev.get("part") or {}).get("text", "")
                if t:
                    texts.append(t)
            elif ev.get("type") == "step_finish":
                part = ev.get("part") or {}
                tokens = part.get("tokens") or tokens
                if "cost" in part:
                    cost_usd = part.get("cost")

        if pr.returncode != 0:
            raise RuntimeError(f"opencode_runtime_error(rc={pr.returncode}):{pr.stderr.strip()[:300]}")
        raw_text = "\n".join(texts).strip()
        return {
            "raw_text": raw_text,
            "parsed": extract_json_object(raw_text) if raw_text else None,
            "latency_seconds": latency,
            "token_usage": tokens,
            "cost_usd": cost_usd,
        }
