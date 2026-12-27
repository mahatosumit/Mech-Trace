"""Strict schema, frozen rubric, and cryptographic immutability helpers for Method B."""
from __future__ import annotations

import hashlib
import json
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

PROJECT_ROOT = Path(__file__).resolve().parents[2]
METHOD_B_ROOT = Path(__file__).resolve().parent

SAME_WINDOWS_USER_LIMITATION = (
    "BOTH_HARNESSES_EXECUTE_UNDER_SINGLE_WINDOWS_USER_OS_ACCOUNT: "
    "process/config isolation disables agent tools, skills, and MCP, "
    "but does not provide kernel/OS SID isolation."
)

FROZEN_RUBRIC_VERSION = "method-b-rubric-v1.0"

FROZEN_RUBRIC_TEXT = """MECH-TRACE Method B Frozen Visual-Electrical Adjudication Rubric (v1.0)

ROLE & EPISTEMIC SEPARATION:
You are an independent electrical schematic visual-evidence adjudicator evaluating ONE blinded claim.
You MUST strictly separate:
1) Visual Transcription Fidelity (what is literally drawn/printed in pixels on the attached PNGs), and
2) Electrical/Datasheet Compliance (what TI DRV8833 / vendor specs expect).
CRITICAL: Do NOT infer, assume, or confirm a connection or pin label solely because it is electrically plausible or standard in a datasheet. If pixels are ambiguous, occluded, clipped, or illegible, you MUST classify the case as INSUFFICIENT_EVIDENCE (or VISUALLY_AMBIGUOUS for conflicting geometry) instead of guessing.

MANDATORY 8-POINT INSPECTION CHECKLIST (Inspect BOTH attached Crop and Full images):
1. component_identity: Read exact box reference designators and part labels (e.g., U2 (DRV8833), BAT1 (9V DC), M1 (DC Motor)).
2. pin_identity: Read exact printed pin characters inside/along component edges without auto-correcting spelling.
3. net_membership: Check net/power capsules (+9V, +6V, +12V, +5V, GND, S1..S4) and whether wires physically terminate on them.
4. wire_continuity: Trace continuous colored copper segments end-to-end from perimeter dot to destination perimeter dot or net pill.
5. junction_dots: State whether any filled circular junction dot (larger than line width) exists at any branch or intersection.
6. dotless_crossings: State whether orthogonal 90-degree wire crossings have NO filled circular dot (plain orthogonal crossovers do NOT connect electrically).
7. terminal_identity: Verify exact destination terminal/polarity labels (e.g., M1 Terminal A vs Terminal B, BAT1 + vs -).
8. ambiguity_or_illegibility: Document any overlapping strokes, low resolution, clipping, missing endpoints, or conflicting visual readings.

CLASSIFICATION PRECEDENCE (Assign the FIRST matching category in Step 4):
1. INSUFFICIENT_EVIDENCE: Required label, pin, wire segment, or destination net is missing, clipped, occluded, or illegible so the claim cannot be affirmed or falsified without guessing.
2. VISUALLY_AMBIGUOUS: Visual marks conflict or equally support two readings even when the relevant region is present.
3. CONFIRMED_CORRECT: Claim matches depicted pin label, rating, net pill, or traced wire endpoint verbatim (ignoring harmless prefix wrappers like 'conn.' or 'comp.').
4. ACCEPTABLE_EQUIVALENT: Non-verbatim notation that preserves exact visibly connected node identity (e.g., BAT1 '+' terminal wired solidly to '+9V' pill). Never classify swapped output endpoints (e.g., AOUT1<->AOUT2) as ACCEPTABLE_EQUIVALENT.
5. CONTEXT_DEPENDENT: Depicted truth genuinely depends on an unstated architectural convention unresolvable from the diagram alone.
6. CONFIRMED_ERROR: Unambiguous visual proof that the entry misreads printed characters, connects to the wrong traced terminal, or assigns an unconnected/floating pin to a net.

OUTPUT CONTRACT:
Reply ONLY with one valid JSON object matching the exact schema keys requested. No markdown fences or extra commentary."""

FROZEN_RUBRIC_SHA256 = hashlib.sha256(FROZEN_RUBRIC_TEXT.encode("utf-8")).hexdigest()

ALLOWED_PROPOSED_FINDINGS = (
    "CONFIRMED_CORRECT",
    "CONFIRMED_ERROR",
    "ACCEPTABLE_EQUIVALENT",
    "CONTEXT_DEPENDENT",
    "VISUALLY_AMBIGUOUS",
    "INSUFFICIENT_EVIDENCE",
)

ALLOWED_ADJUDICATION_STATUSES = (
    "CONNECTED",
    "NOT_CONNECTED",
    "ROUTED_ELSEWHERE",
    "MATCH_VERBATIM",
    "EQUIVALENT_NET",
    "MISMATCH",
    "UNCLEAR",
)

ALLOWED_EVIDENCE_SUFFICIENCY = (
    "SUFFICIENT",
    "AMBIGUOUS_GEOMETRY",
    "ILLEGIBLE_OR_MISSING",
)

ALLOWED_CONFIDENCE = ("High", "Medium", "Low")

REQUIRED_VISUAL_OBSERVATION_KEYS = (
    "component_identity",
    "pin_identity",
    "net_membership",
    "wire_continuity",
    "junction_dots",
    "dotless_crossings",
    "terminal_identity",
    "ambiguity_or_illegibility",
)

REQUIRED_DECISION_KEYS = (
    "case_id",
    "review_topic",
    "evidence_inspected",
    "visual_observations",
    "proposed_finding",
    "adjudication_status",
    "evidence_sufficiency",
    "confidence",
    "reasoning_summary",
    "uncertainty_and_limitations",
    "model_metadata",
    "prompt_version",
    "timestamp_utc",
    "decision_hash",
)

MODEL_OUTPUT_KEYS = (
    "case_id",
    "review_topic",
    "evidence_inspected",
    "visual_observations",
    "proposed_finding",
    "adjudication_status",
    "evidence_sufficiency",
    "confidence",
    "reasoning_summary",
    "uncertainty_and_limitations",
)

REVIEWER_CASE_ALLOWLIST = (
    "blind_item_id",
    "review_sequence_index",
    "review_topic",
    "scope_label",
    "component_context",
    "entry_under_review",
    "technical_question",
    "datasheet_specification_ref",
    "full_image_url",
    "crop_image_url",
    "crop_region_description",
    "full_image_sha256",
    "crop_image_sha256",
)

ALLOWED_OWNER_OUTCOMES = ALLOWED_PROPOSED_FINDINGS + ("DEFER_TO_EXTERNAL_HUMAN_EE",)

REQUIRED_OWNER_KEYS = (
    "case_id",
    "trigger_reason",
    "reviewer_a_finding",
    "reviewer_b_finding",
    "owner_outcome",
    "owner_visual_observation",
    "owner_rationale",
    "owner_role_disclosure",
    "timestamp_utc",
    "owner_decision_hash",
)


class MethodBValidationError(ValueError):
    """Raised when a Method B payload or record fails fail-closed validation."""


@dataclass(frozen=True)
class ReviewerModelSpec:
    """Explicit pinned harness + underlying model configuration for one reviewer role."""

    reviewer_role: str
    harness: str
    provider: str
    model_id: str
    model_family: str
    temperature: float | None = 0.0
    thinking: str | None = None

    def validate(self) -> None:
        if self.reviewer_role not in ("reviewer_A", "reviewer_B"):
            raise MethodBValidationError(f"invalid_reviewer_role:{self.reviewer_role}")
        if self.harness not in ("opencode", "pi"):
            raise MethodBValidationError(f"invalid_harness:{self.harness}")
        for attr in ("provider", "model_id", "model_family"):
            val = getattr(self, attr)
            if not isinstance(val, str) or not val.strip():
                raise MethodBValidationError(f"unpinned_{attr}")
        if "default" in self.model_id.lower() or "auto" in self.model_id.lower():
            raise MethodBValidationError(f"non_explicit_model_id:{self.model_id}")

    def canonical_model_spec(self) -> str:
        if self.harness == "opencode":
            if self.model_id.startswith(f"{self.provider}/"):
                return self.model_id
            return f"{self.provider}/{self.model_id}"
        return self.model_id


def assert_distinct_model_families(spec_a: ReviewerModelSpec, spec_b: ReviewerModelSpec) -> None:
    """Ensure Reviewer A and Reviewer B do not share the same model ID or family."""
    spec_a.validate()
    spec_b.validate()
    if spec_a.reviewer_role == spec_b.reviewer_role:
        raise MethodBValidationError("duplicate_reviewer_roles")
    fam_a = spec_a.model_family.strip().lower()
    fam_b = spec_b.model_family.strip().lower()
    if fam_a == fam_b:
        raise MethodBValidationError(f"correlated_same_model_family:{fam_a}")
    id_a = spec_a.model_id.strip().lower().split("/")[-1]
    id_b = spec_b.model_id.strip().lower().split("/")[-1]
    if id_a == id_b:
        raise MethodBValidationError(f"identical_model_ids:{id_a}")


def canonical_json_bytes(obj: Any) -> bytes:
    """Deterministic UTF-8 canonical JSON serialization for hashing."""
    return json.dumps(obj, sort_keys=True, separators=(",", ":"), ensure_ascii=False).encode("utf-8")


def sha256_json(obj: Any) -> str:
    return hashlib.sha256(canonical_json_bytes(obj)).hexdigest()


def utc_now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


def project_blinded_case(raw_case: dict[str, Any]) -> dict[str, Any]:
    """Project strictly allowlisted fields for a single blinded case."""
    missing = [k for k in ("blind_item_id", "review_topic", "entry_under_review", "full_image_url", "crop_image_url", "full_image_sha256", "crop_image_sha256") if not raw_case.get(k)]
    if missing:
        raise MethodBValidationError(f"missing_case_fields:{missing}")
    return {k: raw_case[k] for k in REVIEWER_CASE_ALLOWLIST if k in raw_case}


def build_case_prompt(case_obj: dict[str, Any]) -> tuple[str, str]:
    """Construct deterministic user prompt from allowlisted case fields + frozen rubric."""
    blinded = project_blinded_case(case_obj)
    case_payload = {
        "case_id": blinded["blind_item_id"],
        "review_topic": blinded["review_topic"],
        "scope_label": blinded.get("scope_label", ""),
        "component_context": blinded.get("component_context", ""),
        "entry_under_review": blinded["entry_under_review"],
        "technical_question": blinded.get(
            "technical_question",
            "Verify visually whether the Entry Under Review accurately reflects the schematic.",
        ),
        "datasheet_specification_ref": blinded.get("datasheet_specification_ref", ""),
        "crop_region_description": blinded.get("crop_region_description", ""),
        "attached_images": [
            {"role": "crop", "filename": Path(blinded["crop_image_url"]).name, "sha256": blinded["crop_image_sha256"]},
            {"role": "full", "filename": Path(blinded["full_image_url"]).name, "sha256": blinded["full_image_sha256"]},
        ],
    }
    schema_template = {
        "case_id": blinded["blind_item_id"],
        "review_topic": blinded["review_topic"],
        "evidence_inspected": {
            "crop_file": Path(blinded["crop_image_url"]).name,
            "full_file": Path(blinded["full_image_url"]).name,
            "crop_sha256": blinded["crop_image_sha256"],
            "full_sha256": blinded["full_image_sha256"],
            "images_attached_count": 2,
        },
        "visual_observations": {k: "<direct pixel observation string>" for k in REQUIRED_VISUAL_OBSERVATION_KEYS},
        "proposed_finding": f"<one of: {', '.join(ALLOWED_PROPOSED_FINDINGS)}>",
        "adjudication_status": f"<one of: {', '.join(ALLOWED_ADJUDICATION_STATUSES)}>",
        "evidence_sufficiency": f"<one of: {', '.join(ALLOWED_EVIDENCE_SUFFICIENCY)}>",
        "confidence": f"<one of: {', '.join(ALLOWED_CONFIDENCE)}>",
        "reasoning_summary": "<20+ char trace tying visual observations to proposed_finding>",
        "uncertainty_and_limitations": "<explicit ambiguity/crop/resolution limitations or 'None observed'>",
    }
    prompt = (
        f"{FROZEN_RUBRIC_TEXT}\n\n"
        f"CASE UNDER REVIEW (BLINDED PAYLOAD):\n{json.dumps(case_payload, indent=2, ensure_ascii=False)}\n\n"
        f"REQUIRED STRICT JSON RESPONSE KEYS (additional properties forbidden):\n"
        f"{json.dumps(schema_template, indent=2, ensure_ascii=False)}\n"
    )
    prompt_hash = hashlib.sha256(prompt.encode("utf-8")).hexdigest()
    return prompt, prompt_hash


def extract_json_object(raw_text: str) -> dict[str, Any]:
    """Parse strict JSON object from model reply, stripping optional code fences."""
    if not isinstance(raw_text, str) or not raw_text.strip():
        raise MethodBValidationError("empty_model_response")
    cleaned = raw_text.strip()
    if cleaned.startswith("```"):
        lines = cleaned.splitlines()
        if lines and lines[0].startswith("```"):
            lines = lines[1:]
        if lines and lines[-1].strip() == "```":
            lines = lines[:-1]
        cleaned = "\n".join(lines).strip()
    try:
        parsed = json.loads(cleaned)
    except json.JSONDecodeError as exc:
        # Attempt single brace-delimited fallback only if unambiguous outermost JSON object exists
        start = cleaned.find("{")
        end = cleaned.rfind("}")
        if start == -1 or end <= start:
            raise MethodBValidationError(f"invalid_json:{exc}") from exc
        try:
            parsed = json.loads(cleaned[start : end + 1])
        except json.JSONDecodeError as exc2:
            raise MethodBValidationError(f"invalid_json:{exc2}") from exc2
    if not isinstance(parsed, dict):
        raise MethodBValidationError("model_response_must_be_json_object")
    return parsed


def validate_model_output(parsed: dict[str, Any], expected_case: dict[str, Any]) -> None:
    """Strictly validate raw model output against rubric schema and anti-guessing rules."""
    if not isinstance(parsed, dict):
        raise MethodBValidationError("output_not_dict")
    expected_keys = set(MODEL_OUTPUT_KEYS)
    actual_keys = set(parsed.keys())
    missing = sorted(expected_keys - actual_keys)
    extra = sorted(actual_keys - expected_keys)
    if missing:
        raise MethodBValidationError(f"missing_model_output_keys:{missing}")
    if extra:
        raise MethodBValidationError(f"unexpected_model_output_keys:{extra}")

    blind_id = expected_case["blind_item_id"]
    if parsed["case_id"] != blind_id:
        raise MethodBValidationError(f"case_id_mismatch:{parsed['case_id']}!={blind_id}")
    if parsed["review_topic"] != expected_case["review_topic"]:
        raise MethodBValidationError(f"review_topic_mismatch:{parsed['review_topic']}")

    ev = parsed["evidence_inspected"]
    if not isinstance(ev, dict):
        raise MethodBValidationError("evidence_inspected_must_be_dict")
    if ev.get("crop_sha256") != expected_case["crop_image_sha256"]:
        raise MethodBValidationError("crop_sha256_mismatch")
    if ev.get("full_sha256") != expected_case["full_image_sha256"]:
        raise MethodBValidationError("full_sha256_mismatch")
    if ev.get("images_attached_count") != 2:
        raise MethodBValidationError("images_attached_count_must_equal_2")

    vo = parsed["visual_observations"]
    if not isinstance(vo, dict):
        raise MethodBValidationError("visual_observations_must_be_dict")
    vo_missing = sorted(set(REQUIRED_VISUAL_OBSERVATION_KEYS) - set(vo.keys()))
    vo_extra = sorted(set(vo.keys()) - set(REQUIRED_VISUAL_OBSERVATION_KEYS))
    if vo_missing or vo_extra:
        raise MethodBValidationError(f"visual_observations_keys_invalid:missing={vo_missing},extra={vo_extra}")
    for k in REQUIRED_VISUAL_OBSERVATION_KEYS:
        if not isinstance(vo[k], str) or len(vo[k].strip()) < 3:
            raise MethodBValidationError(f"empty_visual_observation:{k}")

    finding = parsed["proposed_finding"]
    status = parsed["adjudication_status"]
    suff = parsed["evidence_sufficiency"]
    conf = parsed["confidence"]
    if finding not in ALLOWED_PROPOSED_FINDINGS:
        raise MethodBValidationError(f"invalid_proposed_finding:{finding}")
    if status not in ALLOWED_ADJUDICATION_STATUSES:
        raise MethodBValidationError(f"invalid_adjudication_status:{status}")
    if suff not in ALLOWED_EVIDENCE_SUFFICIENCY:
        raise MethodBValidationError(f"invalid_evidence_sufficiency:{suff}")
    if conf not in ALLOWED_CONFIDENCE:
        raise MethodBValidationError(f"invalid_confidence:{conf}")

    # Anti-guessing & consistency rules
    if suff == "ILLEGIBLE_OR_MISSING":
        if finding != "INSUFFICIENT_EVIDENCE":
            raise MethodBValidationError("illegible_must_map_to_INSUFFICIENT_EVIDENCE")
        if conf == "High":
            raise MethodBValidationError("illegible_cannot_have_High_confidence")
    if suff == "AMBIGUOUS_GEOMETRY" and finding not in ("VISUALLY_AMBIGUOUS", "INSUFFICIENT_EVIDENCE"):
        raise MethodBValidationError("ambiguous_geometry_must_map_to_VISUALLY_AMBIGUOUS_or_INSUFFICIENT_EVIDENCE")

    if not isinstance(parsed["reasoning_summary"], str) or len(parsed["reasoning_summary"].strip()) < 20:
        raise MethodBValidationError("reasoning_summary_too_short")
    if not isinstance(parsed["uncertainty_and_limitations"], str) or not parsed["uncertainty_and_limitations"].strip():
        raise MethodBValidationError("uncertainty_and_limitations_empty")


def seal_decision_record(
    validated_output: dict[str, Any],
    model_metadata: dict[str, Any],
    prompt_hash: str,
    timestamp_utc: str | None = None,
) -> dict[str, Any]:
    """Attach governance metadata and compute deterministic decision_hash."""
    ts = timestamp_utc or utc_now_iso()
    body = dict(validated_output)
    body["model_metadata"] = model_metadata
    rubric_ver = FROZEN_RUBRIC_V1_1_VERSION if "structured_assessment" in body else FROZEN_RUBRIC_VERSION
    rubric_sha = FROZEN_RUBRIC_V1_1_SHA256 if rubric_ver == FROZEN_RUBRIC_V1_1_VERSION else FROZEN_RUBRIC_SHA256
    body["prompt_version"] = {
        "version": rubric_ver,
        "rubric_sha256": rubric_sha,
        "prompt_sha256": prompt_hash,
    }
    body["timestamp_utc"] = ts
    decision_hash = sha256_json(body)
    body["decision_hash"] = decision_hash
    validate_sealed_decision(body)
    return body


def validate_sealed_decision(record: dict[str, Any]) -> None:
    """Verify full v1.0 or v1.1 sealed decision record and cryptographic decision_hash."""
    if not isinstance(record, dict):
        raise MethodBValidationError("record_not_dict")
    pv = record.get("prompt_version")
    if not isinstance(pv, dict):
        raise MethodBValidationError("prompt_version_missing")
    ver = pv.get("version")
    if ver == FROZEN_RUBRIC_VERSION:
        expected_keys = set(REQUIRED_DECISION_KEYS)
        if pv.get("rubric_sha256") != FROZEN_RUBRIC_SHA256:
            raise MethodBValidationError("prompt_version_or_rubric_hash_mismatch")
    elif ver == FROZEN_RUBRIC_V1_1_VERSION:
        expected_keys = set(REQUIRED_DECISION_KEYS_V1_1)
        if pv.get("rubric_sha256") != FROZEN_RUBRIC_V1_1_SHA256:
            raise MethodBValidationError("prompt_version_or_rubric_hash_mismatch")
    else:
        raise MethodBValidationError(f"unsupported_rubric_version:{ver}")

    actual_keys = set(record.keys())
    if actual_keys != expected_keys:
        raise MethodBValidationError(
            f"sealed_keys_mismatch:missing={sorted(expected_keys - actual_keys)},extra={sorted(actual_keys - expected_keys)}"
        )
    mm = record["model_metadata"]
    if not isinstance(mm, dict) or not mm.get("model_id") or not mm.get("provider") or not mm.get("harness"):
        raise MethodBValidationError("incomplete_model_metadata")
    body = {k: v for k, v in record.items() if k != "decision_hash"}
    if sha256_json(body) != record["decision_hash"]:
        raise MethodBValidationError("decision_hash_mismatch")
    if ver == FROZEN_RUBRIC_V1_1_VERSION:
        sa = record.get("structured_assessment")
        if not isinstance(sa, dict):
            raise MethodBValidationError("missing_structured_assessment_in_v1_1")
        errors = check_semantic_consistency_v1_1(record)
        if errors:
            raise ContradictoryAssessmentError(f"INVALID_CONTRADICTORY_ASSESSMENT:{';'.join(errors)}")


def seal_owner_oversight_record(
    *,
    case_id: str,
    trigger_reason: str,
    reviewer_a_finding: str,
    reviewer_b_finding: str,
    owner_outcome: str,
    owner_visual_observation: str,
    owner_rationale: str,
    timestamp_utc: str | None = None,
) -> dict[str, Any]:
    """Build and hash a segregated project-owner oversight record."""
    if owner_outcome not in ALLOWED_OWNER_OUTCOMES:
        raise MethodBValidationError(f"invalid_owner_outcome:{owner_outcome}")
    if not isinstance(owner_visual_observation, str) or len(owner_visual_observation.strip()) < 10:
        raise MethodBValidationError("owner_visual_observation_too_short")
    if not isinstance(owner_rationale, str) or len(owner_rationale.strip()) < 10:
        raise MethodBValidationError("owner_rationale_too_short")
    body = {
        "case_id": case_id,
        "trigger_reason": trigger_reason,
        "reviewer_a_finding": reviewer_a_finding,
        "reviewer_b_finding": reviewer_b_finding,
        "owner_outcome": owner_outcome,
        "owner_visual_observation": owner_visual_observation,
        "owner_rationale": owner_rationale,
        "owner_role_disclosure": "PROJECT_OWNER_NON_INDEPENDENT_OVERSIGHT",
        "timestamp_utc": timestamp_utc or utc_now_iso(),
    }
    body["owner_decision_hash"] = sha256_json(body)
    return body


def validate_owner_oversight_record(record: dict[str, Any]) -> None:
    if not isinstance(record, dict) or set(record.keys()) != set(REQUIRED_OWNER_KEYS):
        raise MethodBValidationError("owner_record_keys_mismatch")
    if record["owner_role_disclosure"] != "PROJECT_OWNER_NON_INDEPENDENT_OVERSIGHT":
        raise MethodBValidationError("invalid_owner_role_disclosure")
    if record["owner_outcome"] not in ALLOWED_OWNER_OUTCOMES:
        raise MethodBValidationError("invalid_owner_outcome")
    body = {k: v for k, v in record.items() if k != "owner_decision_hash"}
    if sha256_json(body) != record["owner_decision_hash"]:
        raise MethodBValidationError("owner_decision_hash_mismatch")


# ---------------------------------------------------------------------------
# Method B v1.1: Observation-First Structured Rubric & Semantic Validation
# (Preserves v1.0 rubric, hash, and schemas above completely untouched.)
# ---------------------------------------------------------------------------

FROZEN_RUBRIC_V1_1_VERSION = "method-b-rubric-v1.1"

FROZEN_RUBRIC_V1_1_TEXT = """MECH-TRACE Method B Frozen Visual-Electrical Adjudication Rubric (v1.1)

ROLE & TWO-STAGE EVIDENCE PROTOCOL:
You are an independent electrical schematic visual-evidence adjudicator evaluating ONE blinded claim.
Strict order of cognition:
STAGE A (OBSERVE FIRST): Extract exact visible labels, pin characters, terminal names, wire continuity, and junction dot state directly from pixels. Never infer a connection solely because it is electrically plausible or expected by a datasheet.
STAGE B (COMPARE SECOND): Compare what you directly observed against `expected_source_and_destination`.
STAGE C (CLASSIFY LAST): Select `proposed_finding` and `adjudication_status` strictly matching your Stage B `comparison_result`.

MANDATORY 8-POINT VISUAL INSPECTION CHECKLIST (Inspect BOTH attached Crop and Full images):
1. component_identity: Exact printed box labels (e.g. U2 (DRV8833), BAT1 (9V DC), M1 (DC Motor)).
2. pin_identity: Exact characters printed on the source IC/component pin (do NOT auto-correct spelling).
3. net_membership: Exact net/power pill names (+9V, +5V, GND, etc.) visibly wired to pins.
4. wire_continuity: Continuous colored copper segments from start exit dot to end exit dot or net pill.
5. junction_dots: Whether a filled circular junction dot (larger than line width) exists at any T-branch or intersection.
6. dotless_crossings: Whether orthogonal 90-degree wire crossings lack a filled circular dot (dotless orthogonal crossovers NEVER connect electrically).
7. terminal_identity: Exact destination terminal/polarity printed label (M1 Terminal A vs Terminal B; BAT1 + vs -).
8. ambiguity_or_illegibility: Document overlapping strokes, overprinted text, clipping, missing endpoints, or unreadable characters.

STRICT SEMANTIC CONSISTENCY RULES (Contradictions fail validation cleanly as INVALID_CONTRADICTORY_ASSESSMENT):
- EXACT_MATCH -> MUST emit proposed_finding="CONFIRMED_CORRECT" and adjudication_status in {"CONNECTED","MATCH_VERBATIM"} (NEVER "CONFIRMED_ERROR" or "MISMATCH").
- EQUIVALENT_MATCH -> MUST emit proposed_finding="ACCEPTABLE_EQUIVALENT" and adjudication_status in {"EQUIVALENT_NET","CONNECTED"} (NEVER swap distinct outputs AOUT1<->AOUT2 as equivalent).
- MISMATCH -> MUST emit proposed_finding="CONFIRMED_ERROR" and adjudication_status in {"NOT_CONNECTED","ROUTED_ELSEWHERE","MISMATCH"} (NEVER "CONFIRMED_CORRECT" or "MATCH_VERBATIM").
- CONTEXT_DEPENDENT -> MUST emit proposed_finding="CONTEXT_DEPENDENT".
- UNRESOLVABLE / ILLEGIBLE_OR_MISSING / UNKNOWN pin or terminal -> MUST emit proposed_finding="INSUFFICIENT_EVIDENCE" (or "VISUALLY_AMBIGUOUS" when conflicting geometry causes AMBIGUOUS_GEOMETRY), adjudication_status="UNCLEAR", and confidence != "High".
- Dotless crossing -> NEVER classify a crossing with no dot as connected at the intersection (use NOT_CONNECTED_DOTLESS_CROSSING + MISMATCH / CONFIRMED_ERROR when the claim asserts connection through a dotless crossing).

OUTPUT CONTRACT:
Reply ONLY with one valid JSON object in the exact field order requested below (observations and comparison first, verdict last). No markdown fences or extra text."""

FROZEN_RUBRIC_V1_1_SHA256 = hashlib.sha256(FROZEN_RUBRIC_V1_1_TEXT.encode("utf-8")).hexdigest()

ALLOWED_CONTINUITY_ASSESSMENTS = (
    "CONTINUOUS_SINGLE_NET",
    "CONNECTED_AT_JUNCTION_DOT",
    "NOT_CONNECTED_DOTLESS_CROSSING",
    "ROUTED_ELSEWHERE",
    "DISCONNECTED",
    "ILLEGIBLE_OR_CLIPPED",
    "AMBIGUOUS",
)

ALLOWED_JUNCTION_INTERPRETATIONS = (
    "JUNCTION_DOT_PRESENT",
    "DOTLESS_CROSSOVER_NO_CONNECTION",
    "NO_CROSSING",
    "AMBIGUOUS_JUNCTION",
    "NOT_APPLICABLE",
)

ALLOWED_COMPARISON_RESULTS = (
    "EXACT_MATCH",
    "EQUIVALENT_MATCH",
    "MISMATCH",
    "CONTEXT_DEPENDENT",
    "UNRESOLVABLE",
)

REQUIRED_STRUCTURED_ASSESSMENT_KEYS = (
    "observed_source_component",
    "observed_source_pin",
    "observed_destination_component",
    "observed_destination_terminal",
    "expected_source_and_destination",
    "visual_continuity_assessment",
    "junction_interpretation",
    "evidence_sufficiency",
    "comparison_result",
    "concise_evidence_summary",
)

MODEL_OUTPUT_KEYS_V1_1 = (
    "case_id",
    "review_topic",
    "evidence_inspected",
    "visual_observations",
    "structured_assessment",
    "proposed_finding",
    "adjudication_status",
    "confidence",
    "uncertainty_and_limitations",
)

REQUIRED_DECISION_KEYS_V1_1 = MODEL_OUTPUT_KEYS_V1_1 + (
    "model_metadata",
    "prompt_version",
    "timestamp_utc",
    "decision_hash",
)


class ContradictoryAssessmentError(MethodBValidationError):
    """Raised when a model assessment violates deterministic semantic consistency rules."""


def build_case_prompt_v1_1(case_obj: dict[str, Any], reassessment_reason: str | None = None) -> tuple[str, str]:
    """Construct observation-first v1.1 prompt with structured comparison before verdict."""
    blinded = project_blinded_case(case_obj)
    case_payload = {
        "case_id": blinded["blind_item_id"],
        "review_topic": blinded["review_topic"],
        "scope_label": blinded.get("scope_label", ""),
        "component_context": blinded.get("component_context", ""),
        "entry_under_review": blinded["entry_under_review"],
        "technical_question": blinded.get(
            "technical_question",
            "Verify visually whether the Entry Under Review accurately reflects the schematic.",
        ),
        "datasheet_specification_ref": blinded.get("datasheet_specification_ref", ""),
        "crop_region_description": blinded.get("crop_region_description", ""),
        "attached_images": [
            {"role": "crop", "filename": Path(blinded["crop_image_url"]).name, "sha256": blinded["crop_image_sha256"]},
            {"role": "full", "filename": Path(blinded["full_image_url"]).name, "sha256": blinded["full_image_sha256"]},
        ],
    }
    schema_template = {
        "case_id": blinded["blind_item_id"],
        "review_topic": blinded["review_topic"],
        "evidence_inspected": {
            "crop_file": Path(blinded["crop_image_url"]).name,
            "full_file": Path(blinded["full_image_url"]).name,
            "crop_sha256": blinded["crop_image_sha256"],
            "full_sha256": blinded["full_image_sha256"],
            "images_attached_count": 2,
        },
        "visual_observations": {k: "<direct pixel observation string>" for k in REQUIRED_VISUAL_OBSERVATION_KEYS},
        "structured_assessment": {
            "observed_source_component": "<exact source designator or UNKNOWN>",
            "observed_source_pin": "<exact printed source pin/glyph or UNKNOWN>",
            "observed_destination_component": "<exact destination component/net pill or UNKNOWN>",
            "observed_destination_terminal": "<exact destination terminal/net name or UNKNOWN>",
            "expected_source_and_destination": f"<normalized summary of entry_under_review: {blinded['entry_under_review']}>",
            "visual_continuity_assessment": f"<one of: {', '.join(ALLOWED_CONTINUITY_ASSESSMENTS)}>",
            "junction_interpretation": f"<one of: {', '.join(ALLOWED_JUNCTION_INTERPRETATIONS)}>",
            "evidence_sufficiency": f"<one of: {', '.join(ALLOWED_EVIDENCE_SUFFICIENCY)}>",
            "comparison_result": f"<one of: {', '.join(ALLOWED_COMPARISON_RESULTS)}>",
            "concise_evidence_summary": "<20+ char factual summary comparing observed vs expected BEFORE verdict>",
        },
        "proposed_finding": f"<one of: {', '.join(ALLOWED_PROPOSED_FINDINGS)}>",
        "adjudication_status": f"<one of: {', '.join(ALLOWED_ADJUDICATION_STATUSES)}>",
        "confidence": f"<one of: {', '.join(ALLOWED_CONFIDENCE)}>",
        "uncertainty_and_limitations": "<explicit ambiguity/crop/resolution limits or 'None observed'>",
    }
    extra_notice = ""
    if reassessment_reason:
        extra_notice = (
            "\n\nREASSESSMENT NOTICE (Previous submission failed deterministic semantic validation):\n"
            f"Violation recorded: {reassessment_reason}\n"
            "Re-inspect ONLY the attached images from scratch and emit a semantically consistent JSON object "
            "where structured_assessment, comparison_result, proposed_finding, and adjudication_status strictly align.\n"
        )
    prompt = (
        f"{FROZEN_RUBRIC_V1_1_TEXT}\n\n"
        f"CASE UNDER REVIEW (BLINDED PAYLOAD):\n{json.dumps(case_payload, indent=2, ensure_ascii=False)}\n\n"
        f"REQUIRED STRICT JSON RESPONSE SCHEMA (OBSERVATIONS & COMPARISON FIRST, VERDICT LAST; additional properties forbidden):\n"
        f"{json.dumps(schema_template, indent=2, ensure_ascii=False)}"
        f"{extra_notice}\n"
    )
    return prompt, hashlib.sha256(prompt.encode("utf-8")).hexdigest()


def _has_unknown_marker(val: str) -> bool:
    up = val.strip().upper()
    return (
        not up
        or up in ("UNKNOWN", "N/A", "NA", "NONE", "?", "UNREADABLE", "ILLEGIBLE", "CLIPPED")
        or any(tok in up for tok in ("UNKNOWN", "ILLEGIBLE", "UNREADABLE", "CLIPPED", "AMBIGUOUS"))
    )


def _norm_tok(val: str) -> str:
    return "".join(ch.lower() for ch in val if ch.isalnum())


def check_semantic_consistency_v1_1(parsed: dict[str, Any], expected_case: dict[str, Any] | None = None) -> list[str]:
    """Return list of deterministic semantic contradiction error codes (empty if valid)."""
    errors: list[str] = []
    sa = parsed.get("structured_assessment")
    if not isinstance(sa, dict):
        return ["missing_structured_assessment"]

    suff = sa.get("evidence_sufficiency", "")
    cont = sa.get("visual_continuity_assessment", "")
    junc = sa.get("junction_interpretation", "")
    comp = sa.get("comparison_result", "")
    summary = str(sa.get("concise_evidence_summary", "") or "")
    finding = parsed.get("proposed_finding", "")
    status = parsed.get("adjudication_status", "")
    conf = parsed.get("confidence", "")

    obs_src_c = str(sa.get("observed_source_component", "") or "")
    obs_src_p = str(sa.get("observed_source_pin", "") or "")
    obs_dst_c = str(sa.get("observed_destination_component", "") or "")
    obs_dst_t = str(sa.get("observed_destination_terminal", "") or "")

    # 1. Missing/illegible evidence or UNKNOWN observed pins/terminals must abstain
    unknown_obs = any(_has_unknown_marker(x) for x in (obs_src_c, obs_src_p, obs_dst_c, obs_dst_t))
    if suff == "ILLEGIBLE_OR_MISSING" or cont == "ILLEGIBLE_OR_CLIPPED":
        if finding != "INSUFFICIENT_EVIDENCE":
            errors.append(f"illegible_evidence_must_yield_INSUFFICIENT_EVIDENCE(got={finding})")
        if comp != "UNRESOLVABLE":
            errors.append(f"illegible_evidence_must_yield_UNRESOLVABLE(got={comp})")
        if status != "UNCLEAR":
            errors.append(f"illegible_evidence_must_yield_UNCLEAR(got={status})")
        if conf == "High":
            errors.append("illegible_evidence_cannot_have_High_confidence")

    if unknown_obs:
        if suff == "SUFFICIENT":
            errors.append("unknown_pin_or_component_cannot_be_SUFFICIENT")
        if finding in ("CONFIRMED_CORRECT", "CONFIRMED_ERROR", "ACCEPTABLE_EQUIVALENT"):
            errors.append(f"unknown_pin_or_component_cannot_be_guessed_as_{finding}")

    # 2. Ambiguous geometry must yield VISUALLY_AMBIGUOUS or INSUFFICIENT_EVIDENCE
    if suff == "AMBIGUOUS_GEOMETRY" or cont == "AMBIGUOUS" or junc == "AMBIGUOUS_JUNCTION":
        if finding not in ("VISUALLY_AMBIGUOUS", "INSUFFICIENT_EVIDENCE"):
            errors.append(f"ambiguous_geometry_must_yield_VISUALLY_AMBIGUOUS_or_INSUFFICIENT_EVIDENCE(got={finding})")
        if comp != "UNRESOLVABLE":
            errors.append(f"ambiguous_geometry_must_yield_UNRESOLVABLE(got={comp})")
        if status != "UNCLEAR":
            errors.append(f"ambiguous_geometry_must_yield_UNCLEAR(got={status})")
        if conf == "High":
            errors.append("ambiguous_geometry_cannot_have_High_confidence")

    # 3. Dotless crossing semantic guards
    if junc == "DOTLESS_CROSSOVER_NO_CONNECTION" and cont == "CONNECTED_AT_JUNCTION_DOT":
        errors.append("dotless_crossing_contradicts_CONNECTED_AT_JUNCTION_DOT")
    if cont == "NOT_CONNECTED_DOTLESS_CROSSING":
        if junc == "JUNCTION_DOT_PRESENT":
            errors.append("NOT_CONNECTED_DOTLESS_CROSSING_contradicts_JUNCTION_DOT_PRESENT")
        if finding in ("CONFIRMED_CORRECT", "ACCEPTABLE_EQUIVALENT"):
            errors.append(f"dotless_non_connection_cannot_produce_{finding}")
        if status in ("CONNECTED", "MATCH_VERBATIM", "EQUIVALENT_NET"):
            errors.append(f"dotless_non_connection_cannot_produce_status_{status}")

    # 4. Comparison Result <-> Proposed Finding <-> Adjudication Status determinism
    if comp == "EXACT_MATCH":
        if finding != "CONFIRMED_CORRECT":
            errors.append(f"EXACT_MATCH_contradicts_finding_{finding}")
        if status not in ("CONNECTED", "MATCH_VERBATIM"):
            errors.append(f"EXACT_MATCH_contradicts_status_{status}")
        if suff != "SUFFICIENT":
            errors.append(f"EXACT_MATCH_requires_SUFFICIENT(got={suff})")
        if cont not in ("CONTINUOUS_SINGLE_NET", "CONNECTED_AT_JUNCTION_DOT"):
            errors.append(f"EXACT_MATCH_contradicts_continuity_{cont}")
    elif comp == "EQUIVALENT_MATCH":
        if finding != "ACCEPTABLE_EQUIVALENT":
            errors.append(f"EQUIVALENT_MATCH_contradicts_finding_{finding}")
        if status not in ("EQUIVALENT_NET", "CONNECTED"):
            errors.append(f"EQUIVALENT_MATCH_contradicts_status_{status}")
        if suff != "SUFFICIENT":
            errors.append(f"EQUIVALENT_MATCH_requires_SUFFICIENT(got={suff})")
    elif comp == "MISMATCH":
        if finding != "CONFIRMED_ERROR":
            errors.append(f"MISMATCH_contradicts_finding_{finding}")
        if status not in ("NOT_CONNECTED", "ROUTED_ELSEWHERE", "MISMATCH"):
            errors.append(f"MISMATCH_contradicts_status_{status}")
        if suff != "SUFFICIENT":
            errors.append(f"MISMATCH_requires_SUFFICIENT(got={suff})")
    elif comp == "CONTEXT_DEPENDENT":
        if finding != "CONTEXT_DEPENDENT":
            errors.append(f"CONTEXT_DEPENDENT_contradicts_finding_{finding}")
    elif comp == "UNRESOLVABLE":
        if finding not in ("INSUFFICIENT_EVIDENCE", "VISUALLY_AMBIGUOUS", "CONTEXT_DEPENDENT"):
            errors.append(f"UNRESOLVABLE_contradicts_finding_{finding}")

    # 5. Structured endpoint equality vs MISMATCH sanity check (catches v1.0-style inversion!)
    if expected_case is not None and suff == "SUFFICIENT" and cont in ("CONTINUOUS_SINGLE_NET", "CONNECTED_AT_JUNCTION_DOT"):
        entry = str(expected_case.get("entry_under_review", ""))
        if entry.startswith("conn.") and "->" in entry:
            lhs, rhs = entry[len("conn."):].split("->", 1)
            if "." in lhs and "." in rhs:
                exp_sc, exp_sp = lhs.split(".", 1)
                exp_dc, exp_dt = rhs.split(".", 1)
                if (
                    _norm_tok(obs_src_c) == _norm_tok(exp_sc)
                    and _norm_tok(obs_src_p) == _norm_tok(exp_sp)
                    and _norm_tok(obs_dst_c) == _norm_tok(exp_dc)
                    and _norm_tok(obs_dst_t) == _norm_tok(exp_dt)
                ):
                    if comp == "MISMATCH" or finding == "CONFIRMED_ERROR":
                        errors.append("observed_endpoints_equal_expected_yet_claimed_ERROR_or_MISMATCH")

    # 6. Summary-to-Verdict text inversion guard (secondary defense)
    low_sum = summary.lower()
    if finding == "CONFIRMED_ERROR" and any(
        p in low_sum for p in ("matches the stated route exactly", "matches the expected route", "matches the claim verbatim")
    ):
        errors.append("summary_affirms_exact_match_yet_finding_is_CONFIRMED_ERROR")
    if finding == "CONFIRMED_CORRECT" and any(
        p in low_sum for p in ("does not connect to", "routes elsewhere", "wrong terminal", "misspelled pin")
    ):
        errors.append("summary_reports_error_yet_finding_is_CONFIRMED_CORRECT")

    return errors


def validate_model_output_v1_1(parsed: dict[str, Any], expected_case: dict[str, Any]) -> None:
    """Validate strict v1.1 schema AND deterministic semantic consistency."""
    if not isinstance(parsed, dict):
        raise MethodBValidationError("output_not_dict")
    expected_keys = set(MODEL_OUTPUT_KEYS_V1_1)
    actual_keys = set(parsed.keys())
    missing = sorted(expected_keys - actual_keys)
    extra = sorted(actual_keys - expected_keys)
    if missing:
        raise MethodBValidationError(f"missing_model_output_keys:{missing}")
    if extra:
        raise MethodBValidationError(f"unexpected_model_output_keys:{extra}")

    blind_id = expected_case["blind_item_id"]
    if parsed["case_id"] != blind_id:
        raise MethodBValidationError(f"case_id_mismatch:{parsed['case_id']}!={blind_id}")
    if parsed["review_topic"] != expected_case["review_topic"]:
        raise MethodBValidationError(f"review_topic_mismatch:{parsed['review_topic']}")

    ev = parsed["evidence_inspected"]
    if not isinstance(ev, dict):
        raise MethodBValidationError("evidence_inspected_must_be_dict")
    if ev.get("crop_sha256") != expected_case["crop_image_sha256"]:
        raise MethodBValidationError("crop_sha256_mismatch")
    if ev.get("full_sha256") != expected_case["full_image_sha256"]:
        raise MethodBValidationError("full_sha256_mismatch")
    if ev.get("images_attached_count") != 2:
        raise MethodBValidationError("images_attached_count_must_equal_2")

    vo = parsed["visual_observations"]
    if not isinstance(vo, dict):
        raise MethodBValidationError("visual_observations_must_be_dict")
    vo_missing = sorted(set(REQUIRED_VISUAL_OBSERVATION_KEYS) - set(vo.keys()))
    vo_extra = sorted(set(vo.keys()) - set(REQUIRED_VISUAL_OBSERVATION_KEYS))
    if vo_missing or vo_extra:
        raise MethodBValidationError(f"visual_observations_keys_invalid:missing={vo_missing},extra={vo_extra}")
    for k in REQUIRED_VISUAL_OBSERVATION_KEYS:
        if not isinstance(vo[k], str) or len(vo[k].strip()) < 3:
            raise MethodBValidationError(f"empty_visual_observation:{k}")

    sa = parsed["structured_assessment"]
    if not isinstance(sa, dict):
        raise MethodBValidationError("structured_assessment_must_be_dict")
    sa_missing = sorted(set(REQUIRED_STRUCTURED_ASSESSMENT_KEYS) - set(sa.keys()))
    sa_extra = sorted(set(sa.keys()) - set(REQUIRED_STRUCTURED_ASSESSMENT_KEYS))
    if sa_missing or sa_extra:
        raise MethodBValidationError(f"structured_assessment_keys_invalid:missing={sa_missing},extra={sa_extra}")
    for k in REQUIRED_STRUCTURED_ASSESSMENT_KEYS:
        if not isinstance(sa[k], str) or not sa[k].strip():
            raise MethodBValidationError(f"empty_structured_assessment_field:{k}")
    if len(sa["concise_evidence_summary"].strip()) < 20:
        raise MethodBValidationError("concise_evidence_summary_too_short")

    if sa["visual_continuity_assessment"] not in ALLOWED_CONTINUITY_ASSESSMENTS:
        raise MethodBValidationError(f"invalid_visual_continuity:{sa['visual_continuity_assessment']}")
    if sa["junction_interpretation"] not in ALLOWED_JUNCTION_INTERPRETATIONS:
        raise MethodBValidationError(f"invalid_junction_interpretation:{sa['junction_interpretation']}")
    if sa["evidence_sufficiency"] not in ALLOWED_EVIDENCE_SUFFICIENCY:
        raise MethodBValidationError(f"invalid_evidence_sufficiency:{sa['evidence_sufficiency']}")
    if sa["comparison_result"] not in ALLOWED_COMPARISON_RESULTS:
        raise MethodBValidationError(f"invalid_comparison_result:{sa['comparison_result']}")

    if parsed["proposed_finding"] not in ALLOWED_PROPOSED_FINDINGS:
        raise MethodBValidationError(f"invalid_proposed_finding:{parsed['proposed_finding']}")
    if parsed["adjudication_status"] not in ALLOWED_ADJUDICATION_STATUSES:
        raise MethodBValidationError(f"invalid_adjudication_status:{parsed['adjudication_status']}")
    if parsed["confidence"] not in ALLOWED_CONFIDENCE:
        raise MethodBValidationError(f"invalid_confidence:{parsed['confidence']}")
    if not isinstance(parsed["uncertainty_and_limitations"], str) or not parsed["uncertainty_and_limitations"].strip():
        raise MethodBValidationError("uncertainty_and_limitations_empty")

    semantic_errors = check_semantic_consistency_v1_1(parsed, expected_case=expected_case)
    if semantic_errors:
        raise ContradictoryAssessmentError(f"INVALID_CONTRADICTORY_ASSESSMENT:{';'.join(semantic_errors)}")
