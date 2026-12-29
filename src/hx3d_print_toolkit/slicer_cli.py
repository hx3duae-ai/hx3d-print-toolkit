"""Command-line entry points for external slicer detection and validation."""
from __future__ import annotations

import argparse
import json

from .slicer import ExternalSlicerConfig, detect_slicer, slice_model
from .slicer_advanced import classify_slicer_error


def _parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="hx3d-slicer")
    sub = parser.add_subparsers(dest="action", required=True)
    detect = sub.add_parser("detect", help="detect a configured slicer version")
    detect.add_argument("--executable", required=True)
    detect.add_argument("--command-prefix", nargs="*", default=[])
    detect.add_argument("--timeout", type=float, default=30.0)
    slicing = sub.add_parser("slice", help="slice a model and emit a JSON QA report")
    slicing.add_argument("model")
    slicing.add_argument("--executable", required=True)
    slicing.add_argument("--command-prefix", nargs="*", default=[])
    slicing.add_argument("--output")
    slicing.add_argument("--profile")
    slicing.add_argument("--timeout", type=float, default=600.0)
    slicing.add_argument("--max-output-bytes", type=int, default=536870912)
    slicing.add_argument("--build-volume", nargs=3, type=float, metavar=("X", "Y", "Z"))
    slicing.add_argument("--extruders", type=int)
    slicing.add_argument("--filament-diameter", type=float)
    return parser


def main(argv: list[str] | None = None) -> int:
    """Run the slicer CLI; return 0 on success and 2 on validation failure."""
    args = _parser().parse_args(argv)
    config = ExternalSlicerConfig(
        command=tuple(args.command_prefix) + (args.executable,),
        timeout_seconds=args.timeout,
        maximum_output_bytes=getattr(args, "max_output_bytes", 536870912),
        build_volume_mm=tuple(args.build_volume) if getattr(args, "build_volume", None) else None,
        expected_tool_count=getattr(args, "extruders", None),
        filament_diameter_mm=getattr(args, "filament_diameter", None),
    )
    if args.action == "detect":
        try:
            version = detect_slicer(config)
        except (ValueError, TimeoutError) as error:
            print(json.dumps({"success": False, "failure_code": classify_slicer_error(error), "error": str(error)}))
            return 2
        print(json.dumps({"success": True, "version": version.version_text}))
        return 0
    try:
        result = slice_model(args.model, config, output_path=args.output, profile_path=args.profile)
    except (ValueError, TimeoutError, OSError) as error:
        print(json.dumps({"success": False, "error": str(error)}))
        return 2
    print(result.to_json())
    return 0 if result.success else 2


if __name__ == "__main__":
    raise SystemExit(main())
