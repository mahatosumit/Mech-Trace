"""MECH-TRACE Method B v1.3 public verification package.

Separates deterministic computer-vision schematic topology extraction,
electrical graph reachability verification, semantic consistency validation,
and optional isolated OpenCode VLM evaluation harness bindings.
"""
from __future__ import annotations

import sys
from pathlib import Path

_PKG_DIR = Path(__file__).resolve().parent
if str(_PKG_DIR) not in sys.path:
    sys.path.insert(0, str(_PKG_DIR))

from independent_topology_extractor import (  # noqa: E402
    extract_independent_topology,
    measure_image_clarity_v1_3,
)
from method_b_schemas import (  # noqa: E402
    ReviewerModelSpec,
    extract_json_object,
)
from pixel_topology_extractor import (  # noqa: E402
    extract_wire_mask_and_crossings,
    measure_image_clarity,
)
from semantic_validator_v1_2 import (  # noqa: E402
    ContradictoryAssessmentV12Error,
    FROZEN_RUBRIC_V1_2_SHA256,
    FROZEN_RUBRIC_V1_2_TEXT,
    FROZEN_RUBRIC_V1_2_VERSION,
    check_v1_2_four_way_consistency,
    validate_v1_2_assessment,
)
from topology_schema import (  # noqa: E402
    TOPOLOGY_VERSION,
    TopologySchemaError,
    find_electrical_path,
    normalize_node_id,
    topology_sha256,
    validate_topology_structure,
)

__version__ = "1.3.0"

__all__ = [
    "__version__",
    "TOPOLOGY_VERSION",
    "TopologySchemaError",
    "ContradictoryAssessmentV12Error",
    "FROZEN_RUBRIC_V1_2_VERSION",
    "FROZEN_RUBRIC_V1_2_TEXT",
    "FROZEN_RUBRIC_V1_2_SHA256",
    "ReviewerModelSpec",
    "extract_json_object",
    "extract_independent_topology",
    "measure_image_clarity_v1_3",
    "extract_wire_mask_and_crossings",
    "measure_image_clarity",
    "find_electrical_path",
    "normalize_node_id",
    "topology_sha256",
    "validate_topology_structure",
    "check_v1_2_four_way_consistency",
    "validate_v1_2_assessment",
]
