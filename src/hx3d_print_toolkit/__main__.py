"""Command-line interface for 3MF inspection, repair and QA bundles."""
from __future__ import annotations

import argparse
from dataclasses import asdict
import json
from pathlib import Path
import sys

from .threemf_geometry import analyze_3mf_geometry_file
from .threemf_repair import (
    build_3mf_qa_bundle, get_3mf_repair_profile, preview_3mf_repair,
    repair_3mf_file,
)


def _parser():
    parser = argparse.ArgumentParser(prog="hx3d-print-toolkit")
    commands = parser.add_subparsers(dest="command", required=True)

    inspect = commands.add_parser("inspect-3mf", help="Analyze 3MF geometry without modifying it.")
    inspect.add_argument("input", type=Path)

    preview = commands.add_parser("preview-3mf", help="Preview repair changes without writing a repaired file.")
    preview.add_argument("input", type=Path)
    preview.add_argument("--profile", choices=("safe-default", "manifold-orientation"),
                         default="safe-default")

    repair = commands.add_parser("repair-3mf", help="Write a repaired 3MF to a separate destination.")
    repair.add_argument("input", type=Path)
    repair.add_argument("output", type=Path)
    repair.add_argument("--profile", choices=("safe-default", "manifold-orientation"),
                        default="safe-default")

    bundle = commands.add_parser("qa-bundle-3mf", help="Create an audit bundle with original and repaired files.")
    bundle.add_argument("input", type=Path)
    bundle.add_argument("output", type=Path)
    bundle.add_argument("--profile", choices=("safe-default", "manifold-orientation"),
                        default="safe-default")
    return parser


def main(argv=None) -> int:
    parser = _parser()
    args = parser.parse_args(argv)
    try:
        if args.command == "inspect-3mf":
            report = analyze_3mf_geometry_file(args.input)
            payload = asdict(report)
        elif args.command == "preview-3mf":
            profile = get_3mf_repair_profile(args.profile)
            payload = asdict(preview_3mf_repair(args.input.read_bytes(), profile.options))
        elif args.command == "repair-3mf":
            profile = get_3mf_repair_profile(args.profile)
            payload = asdict(repair_3mf_file(args.input, args.output, profile.options))
        elif args.command == "qa-bundle-3mf":
            profile = get_3mf_repair_profile(args.profile)
            bundle = build_3mf_qa_bundle(args.input.read_bytes(), profile.options)
            args.output.parent.mkdir(parents=True, exist_ok=True)
            args.output.write_bytes(bundle)
            payload = {"output": str(args.output), "bytes_written": len(bundle)}
        else:
            parser.error("Unknown command.")
            return 2
        print(json.dumps(payload, sort_keys=True, indent=2))
        return 0
    except (OSError, ValueError) as error:
        print(json.dumps({"error": str(error)}, sort_keys=True), file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
