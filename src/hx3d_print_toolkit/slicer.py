"""Optional external slicer adapter for reproducible integration checks.

The adapter never invokes a shell. It runs a configured slicer executable with
an argument vector, enforces a timeout, preserves the input model, and reports
G-code metadata separately from geometry diagnostics.
"""
from __future__ import annotations

from dataclasses import dataclass
import math
import os
from pathlib import Path
import re
import subprocess
import tempfile
from typing import Callable, Sequence


@dataclass(frozen=True)
class SlicerConfig:
    command: tuple[str, ...]
    version_args: tuple[str, ...] = ("--version",)
    export_args: tuple[str, ...] = ("--export-gcode",)
    output_args: tuple[str, ...] = ("--output",)
    profile_args: tuple[str, ...] = ("--load",)
    timeout_seconds: float = 600.0
    supported_extensions: tuple[str, ...] = (".stl", ".3mf", ".obj", ".amf")

    def __post_init__(self) -> None:
        if not isinstance(self.command, tuple) or not self.command or any(
            not isinstance(part, str) or not part.strip() for part in self.command
        ):
            raise ValueError("command must be a non-empty tuple of executable arguments.")
        if not math.isfinite(float(self.timeout_seconds)) or self.timeout_seconds <= 0:
            raise ValueError("timeout_seconds must be finite and greater than zero.")
        if not self.supported_extensions or any(
            not isinstance(ext, str) or not ext.startswith(".") for ext in self.supported_extensions
        ):
            raise ValueError("supported_extensions must contain dotted file extensions.")


@dataclass(frozen=True)
class SlicerVersion:
    version_text: str
    executable: tuple[str, ...]


@dataclass(frozen=True)
class SlicerResult:
    success: bool
    input_path: str
    output_path: str | None
    slicer_version: str | None
    elapsed_seconds: float
    return_code: int | None
    stdout: str
    stderr: str
    gcode_bytes: int
    estimated_time_seconds: float | None
    filament_used_mm: float | None
    warnings: tuple[str, ...]


def _run(command: Sequence[str], timeout: float) -> subprocess.CompletedProcess[str]:
    try:
        return subprocess.run(
            list(command), capture_output=True, text=True, timeout=timeout,
            check=False, shell=False,
        )
    except subprocess.TimeoutExpired:
        raise TimeoutError("Slicer process exceeded the configured timeout.") from None
    except OSError:
        raise ValueError("Unable to start the configured slicer executable.") from None


def detect_slicer(config: SlicerConfig) -> SlicerVersion:
    """Run the configured version command and return its reported identity."""
    result = _run((*config.command, *config.version_args), min(config.timeout_seconds, 30.0))
    text = (result.stdout or result.stderr).strip()
    if result.returncode != 0 or not text:
        raise ValueError("Configured slicer did not return a usable version string.")
    return SlicerVersion(text, config.command)


def _gcode_metadata(path: Path) -> tuple[int, float | None, float | None]:
    size = path.stat().st_size
    estimated_time = None
    filament_used = None
    time_patterns = (re.compile(r"^;TIME:([0-9]+(?:\\.[0-9]+)?)$"),
                     re.compile(r"^; estimated printing time \(normal mode\) = (.+)$", re.I))
    filament_pattern = re.compile(r"^;Filament used: ([0-9]+(?:\\.[0-9]+)?) ?m$", re.I)
    with path.open("r", encoding="utf-8", errors="replace") as stream:
        for line in stream:
            line = line.strip()
            for pattern in time_patterns:
                match = pattern.match(line)
                if match and estimated_time is None:
                    value = match.group(1)
                    try:
                        estimated_time = float(value)
                    except ValueError:
                        estimated_time = None
            match = filament_pattern.match(line)
            if match and filament_used is None:
                filament_used = float(match.group(1)) * 1000.0
    return size, estimated_time, filament_used


def slice_model(
    input_path: str | Path,
    config: SlicerConfig,
    *,
    output_path: str | Path | None = None,
    profile_path: str | Path | None = None,
    progress: Callable[[str], None] | None = None,
) -> SlicerResult:
    """Slice a model using a configured PrusaSlicer/OrcaSlicer-style CLI.

    Output is written to a temporary G-code file first and atomically moved to
    the requested destination only after a successful process and non-empty
    output. If no destination is supplied, the temporary output is retained
    in a managed temporary directory and its path is returned.
    """
    source = Path(input_path)
    if not source.is_file():
        raise ValueError("Input model does not exist or is not a regular file.")
    if source.suffix.lower() not in config.supported_extensions:
        raise ValueError("Input model extension is not supported by this slicer configuration.")
    destination = Path(output_path) if output_path is not None else None
    if destination is not None and source.resolve() == destination.resolve():
        raise ValueError("Slicer output path must differ from the input model.")
    profile = Path(profile_path) if profile_path is not None else None
    if profile is not None and not profile.is_file():
        raise ValueError("Slicer profile does not exist or is not a regular file.")
    version = detect_slicer(config)
    if progress:
        progress("slicing_started")
    started = __import__("time").monotonic()
    temporary_directory = tempfile.TemporaryDirectory(prefix="hx3d-slicer-")
    temporary_output = Path(temporary_directory.name) / "result.gcode"
    args = [*config.command, *config.export_args, *config.output_args,
            str(temporary_output)]
    if profile is not None:
        args.extend((*config.profile_args, str(profile)))
    args.append(str(source.resolve()))
    try:
        completed = _run(args, config.timeout_seconds)
        elapsed = __import__("time").monotonic() - started
        if completed.returncode != 0:
            temporary_directory.cleanup()
            return SlicerResult(
                False, str(source.resolve()), None, version.version_text, elapsed,
                completed.returncode, completed.stdout, completed.stderr, 0,
                None, None, ("slicer_process_failed",),
            )
        if not temporary_output.is_file() or temporary_output.stat().st_size == 0:
            temporary_directory.cleanup()
            return SlicerResult(
                False, str(source.resolve()), None, version.version_text, elapsed,
                completed.returncode, completed.stdout, completed.stderr, 0,
                None, None, ("slicer_output_missing_or_empty",),
            )
        size, estimate, filament = _gcode_metadata(temporary_output)
        if destination is not None:
            destination.parent.mkdir(parents=True, exist_ok=True)
            os.replace(temporary_output, destination)
            final_path = destination.resolve()
            temporary_directory.cleanup()
        else:
            final_path = temporary_output.resolve()
            # Keep the TemporaryDirectory alive by detaching its cleanup finalizer.
            temporary_directory._finalizer.detach()
        if progress:
            progress("slicing_completed")
        return SlicerResult(
            True, str(source.resolve()), str(final_path), version.version_text,
            elapsed, completed.returncode, completed.stdout, completed.stderr,
            size, estimate, filament, (),
        )
    except Exception:
        temporary_directory.cleanup()
        raise
