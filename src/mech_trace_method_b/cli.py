"""Command-line entrypoints for reproducing offline Method B v1.3 artifacts."""
from __future__ import annotations

import argparse
import json
from pathlib import Path

from mech_trace_method_b.benchmark_topology_extractor import run_benchmark
from mech_trace_method_b.independent_topology_extractor import extract_independent_topology


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="mech-trace", description="MECH-TRACE Method B v1.3 offline CLI")
    sub = parser.add_subparsers(dest="cmd", required=True)

    p_ext = sub.add_parser("extract", help="Extract topology graph from one PNG schematic")
    p_ext.add_argument("image", type=Path)

    p_bench = sub.add_parser("benchmark", help="Reproduce v1.2/v1.3 CV benchmark against synthetic CAD graphs")
    p_bench.add_argument("--data-root", type=Path, default=Path("data/synthetic"))
    p_bench.add_argument("--output-json", type=Path, default=Path("results/reproduced_extractor_benchmark.json"))

    p_fig = sub.add_parser("figures", help="Regenerate CSV tables and publication figures")
    p_fig.add_argument("--data-root", type=Path, default=Path("data/synthetic"))
    p_fig.add_argument("--results-dir", type=Path, default=Path("results"))
    p_fig.add_argument("--figures-dir", type=Path, default=Path("manuscript/figures"))
    p_fig.add_argument("--tables-dir", type=Path, default=Path("results/tables"))

    args = parser.parse_args(argv)
    if args.cmd == "extract":
        res = extract_independent_topology(args.image)
        print(json.dumps(res, indent=2))
        return 0
    if args.cmd == "benchmark":
        rep = run_benchmark(data_root=args.data_root, output_json=args.output_json)
        print(json.dumps({"dev_v13": rep["dev"]["v13_independent"], "holdout_v13": rep["holdout"]["v13_independent"]}, indent=2))
        return 0
    if args.cmd == "figures":
        from mech_trace_method_b.reporting import build_tables_and_figures

        build_tables_and_figures(
            data_root=args.data_root,
            results_dir=args.results_dir,
            figures_dir=args.figures_dir,
            tables_dir=args.tables_dir,
        )
        print("Rebuilt tables and figures cleanly.")
        return 0
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
