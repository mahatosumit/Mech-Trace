"""Release hygiene, leakage barrier, and end-to-end offline reproducibility checks."""
from __future__ import annotations

import hashlib
import json
import re
import unittest
from pathlib import Path

from mech_trace_method_b.benchmark_topology_extractor import run_benchmark

REPO_ROOT = Path(__file__).resolve().parents[1]


class ReleaseReproducibilityTests(unittest.TestCase):
    def test_01_zero_sha_overlap_dev_vs_holdout(self) -> None:
        dev_hashes = {
            hashlib.sha256(p.read_bytes()).hexdigest()
            for p in (REPO_ROOT / "data/synthetic/dev/assets_opaque").glob("*.png")
        }
        hold_hashes = {
            hashlib.sha256(p.read_bytes()).hexdigest()
            for p in (REPO_ROOT / "data/synthetic/holdout/assets_opaque").glob("*.png")
        }
        self.assertEqual(len(dev_hashes), 62)  # DEV-25 & DEV-26 share identical diagram geometry with flipped claim
        self.assertEqual(len(hold_hashes), 24)
        self.assertEqual(dev_hashes & hold_hashes, set())

    def test_02_no_secrets_private_paths_or_real_a1_references_in_staged_src_and_data(self) -> None:
        forbidden = re.compile(r"(?i)(c:\\\\users\\\\sumit|d:\\\\mech trace|locked_test|sk-or-v1-|phase13_human_adjudication)")
        for folder in (REPO_ROOT / "src", REPO_ROOT / "data", REPO_ROOT / "results"):
            for fp in folder.rglob("*"):
                if not fp.is_file() or fp.suffix in (".png", ".pyc"):
                    continue
                txt = fp.read_text(encoding="utf-8", errors="ignore")
                self.assertIsNone(forbidden.search(txt), f"Forbidden token matched in {fp}")

    def test_03_reproduced_cv_benchmark_matches_frozen_results(self) -> None:
        frozen = json.loads((REPO_ROOT / "results/extractor_benchmark.json").read_text(encoding="utf-8"))
        reproduced = run_benchmark(data_root=REPO_ROOT / "data/synthetic", output_json=None)

        for split in ("dev", "holdout"):
            self.assertEqual(reproduced[split]["total_cases"], frozen[split]["total_cases"])
            self.assertEqual(reproduced[split]["v12_baseline"], frozen[split]["v12_baseline"])
            self.assertEqual(reproduced[split]["v13_independent"], frozen[split]["v13_independent"])

    def test_04_frozen_vlm_eval_counts_verified_offline(self) -> None:
        diff = json.loads((REPO_ROOT / "results/v1_3_differential_eval.json").read_text(encoding="utf-8"))
        ds = diff["summary"]["deepseek/deepseek-v4.1-flash-1214"]
        gp = diff["summary"]["openai/gpt-5.4-mini"]
        self.assertEqual(ds["total_cases"], 12)
        self.assertEqual(gp["total_cases"], 12)
        self.assertEqual(ds["final_verdict_accuracy"], 0.9167)
        self.assertEqual(gp["final_verdict_accuracy"], 0.6667)


if __name__ == "__main__":
    unittest.main()
