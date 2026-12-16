"""Safe adapter for optional external PrusaSlicer/OrcaSlicer-style CLI checks."""
from __future__ import annotations

from dataclasses import dataclass
import math
import os
from pathlib import Path
import re
import subprocess
import tempfile
import time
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
        try:
            timeout = float(self.timeout_seconds)
        except (TypeError, ValueError, OverflowError):
            raise ValueError("timeout_seconds must be finite and greater than zero.") from None
        if isinstance(self.timeout_seconds, bool) or not math.isfinite(timeout) or timeout <= 0:
            raise ValueError("timeout_seconds must be finite and greater than zero.")
        object.__setattr__(self, "timeout_seconds", timeout)
        for name in ("version_args", "export_args", "output_args", "profile_args"):
            value = getattr(self, name)
            if not isinstance(value, tuple) or any(not isinstance(part, str) for part in value):
                raise ValueError(f"{name} must be a tuple of strings.")
        if not isinstance(self.supported_extensions, tuple) or not self.supported_extensions or any(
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
    if not isinstance(config, SlicerConfig):
        raise ValueError("config must be a SlicerConfig instance.")
    result = _run((*config.command, *config.version_args), min(config.timeout_seconds, 30.0))
    version_text = (result.stdout or result.stderr).strip()
    if result.returncode != 0 or not version_text:
        raise ValueError("Configured slicer did not return a usable version string.")
    return SlicerVersion(version_text, config.command)


def _gcode_metadata(path: Path) -> tuple[int, float | None, float | None]:
    size = path.stat().st_size
    estimated_time = None
    filament_used = None
    time_patterns = (
        re.compile(r"^;TIME:([0-9]+(?:\.[0-9]+)?)$"),
        re.compile(r"^; estimated printing time \(normal mode\) = (.+)$", re.I),
    )
    filament_pattern = re.compile(r"^;Filament used: ([0-9]+(?:\.[0-9]+)?) ?m$", re.I)
    with path.open("r", encoding="utf-8", errors="replace") as stream:
        for line in stream:
            line = line.strip()
            for pattern in time_patterns:
                match = pattern.match(line)
                if match and estimated_time is None:
                    try:
                        value = float(match.group(1))
                        if math.isfinite(value) and value >= 0:
                            estimated_time = value
                    except ValueError:
                        pass
            match = filament_pattern.match(line)
            if match and filament_used is None:
                value = float(match.group(1)) * 1000.0
                if math.isfinite(value) and value >= 0:
                    filament_used = value
    return size, estimated_time, filament_used


def slice_model(
    input_path: str | Path,
    config: SlicerConfig,
    *,
    output_path: str | Path | None = None,
    profile_path: str | Path | None = None,
    progress: Callable[[str], None] | None = None,
) -> SlicerResult:
    """Slice a model and validate non-empty G-code output.

    Uses an argument vector (never a shell), a bounded timeout, and a temporary
    output file. If output_path is provided, replacement is atomic and the
    source model is never overwritten. Without output_path, the returned G-code
    remains in a uniquely named system temporary file.
    """
    if not isinstance(config, SlicerConfig):
        raise ValueError("config must be a SlicerConfig instance.")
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
    if destination is not None:
        destination.parent.mkdir(parents=True, exist_ok=True)
        descriptor, temp_name = tempfile.mkstemp(
            prefix=f".{destination.name}.", suffix=".gcode", dir=destination.parent,
        )
    else:
        descriptor, temp_name = tempfile.mkstemp(prefix="hx3d-slicer-", suffix=".gcode")
    os.close(descriptor)
    temporary_output = Path(temp_name)
    temporary_output.unlink()
    if progress:
        progress("slicing_started")
    started = time.monotonic()
    args = [*config.command, *config.export_args, *config.output_args, str(temporary_output)]
    if profile is not None:
        args.extend((*config.profile_args, str(profile.resolve())))
    args.append(str(source.resolve()))
    try:
        completed = _run(args, config.timeout_seconds)
        elapsed = time.monotonic() - started
        if completed.returncode != 0:
            temporary_output.unlink(missing_ok=True)
            return SlicerResult(
                False, str(source.resolve()), None, version.version_text, elapsed,
                completed.returncode, completed.stdout, completed.stderr, 0,
                None, None, ("slicer_process_failed",),
            )
        if not temporary_output.is_file() or temporary_output.stat().st_size == 0:
            temporary_output.unlink(missing_ok=True)
            return SlicerResult(
                False, str(source.resolve()), None, version.version_text, elapsed,
                completed.returncode, completed.stdout, completed.stderr, 0,
                None, None, ("slicer_output_missing_or_empty",),
            )
        size, estimate, filament = _gcode_metadata(temporary_output)
        if destination is not None:
            os.replace(temporary_output, destination)
            final_path = destination.resolve()
        else:
            final_path = temporary_output.resolve()
        if progress:
            progress("slicing_completed")
        return SlicerResult(
            True, str(source.resolve()), str(final_path), version.version_text,
            elapsed, completed.returncode, completed.stdout, completed.stderr,
            size, estimate, filament, (),
        )
    except Exception:
        temporary_output.unlink(missing_ok=True)
        raise
