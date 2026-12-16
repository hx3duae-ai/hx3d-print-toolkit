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
class ExternalSlicerConfig:
    command: tuple[str, ...]
    version_args: tuple[str, ...] = ("--version",)
    export_args: tuple[str, ...] = ("--export-gcode",)
    output_args: tuple[str, ...] = ("--output",)
    profile_args: tuple[str, ...] = ("--load",)
    timeout_seconds: float = 600.0
    maximum_output_bytes: int = 536870912
    maximum_log_characters: int = 200000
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
        for name, value in (("maximum_output_bytes", self.maximum_output_bytes),
                            ("maximum_log_characters", self.maximum_log_characters)):
            if isinstance(value, bool) or not isinstance(value, int) or value <= 0:
                raise ValueError(f"{name} must be a positive integer.")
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
class GCodeArtifactReport:
    file_bytes: int
    line_count: int
    motion_command_count: int
    extrusion_move_count: int
    layer_count: int
    bounds_min_xyz: tuple[float, float, float] | None
    bounds_max_xyz: tuple[float, float, float] | None
    estimated_time_seconds: float | None
    filament_used_mm: float | None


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
    artifact: GCodeArtifactReport | None = None


def _trim_log(value: str, maximum: int) -> str:
    if len(value) <= maximum:
        return value
    return value[:maximum] + " [truncated by HX 3D Print Toolkit]"


def _run(
    command: Sequence[str], timeout: float, maximum_log_characters: int = 200000,
) -> subprocess.CompletedProcess[str]:
    """Run a process while draining pipes and retaining bounded log output."""
    try:
        process = subprocess.Popen(
            list(command), stdout=subprocess.PIPE, stderr=subprocess.PIPE,
            text=False, shell=False,
        )
    except OSError:
        raise ValueError("Unable to start the configured slicer executable.") from None

    limit = maximum_log_characters * 4 + 4
    captured = {"stdout": bytearray(), "stderr": bytearray()}
    truncated = {"stdout": False, "stderr": False}

    def drain(name: str, pipe) -> None:
        while True:
            chunk = pipe.read(8192)
            if not chunk:
                break
            remaining = limit - len(captured[name])
            if remaining > 0:
                captured[name].extend(chunk[:remaining])
            if len(chunk) > max(remaining, 0):
                truncated[name] = True

    import threading
    readers = [
        threading.Thread(target=drain, args=("stdout", process.stdout), daemon=True),
        threading.Thread(target=drain, args=("stderr", process.stderr), daemon=True),
    ]
    for reader in readers:
        reader.start()
    try:
        return_code = process.wait(timeout=timeout)
    except subprocess.TimeoutExpired:
        process.kill()
        process.wait()
        for reader in readers:
            reader.join()
        raise TimeoutError("Slicer process exceeded the configured timeout.") from None
    for reader in readers:
        reader.join()

    def decode(name: str) -> str:
        value = captured[name].decode("utf-8", errors="replace")
        if truncated[name]:
            value = value[:maximum_log_characters] + "\n...[truncated by HX 3D Print Toolkit]"
        return value

    return subprocess.CompletedProcess(
        list(command), return_code, decode("stdout"), decode("stderr"),
    )


def detect_slicer(config: ExternalSlicerConfig) -> SlicerVersion:
    """Run the configured version command and return its reported identity."""
    if not isinstance(config, ExternalSlicerConfig):
        raise ValueError("config must be a ExternalSlicerConfig instance.")
    result = _run((*config.command, *config.version_args), min(config.timeout_seconds, 30.0), config.maximum_log_characters)
    version_text = (result.stdout or result.stderr).strip()
    if result.returncode != 0 or not version_text:
        raise ValueError("Configured slicer did not return a usable version string.")
    return SlicerVersion(version_text, config.command)


def inspect_sliced_gcode(path: str | Path) -> GCodeArtifactReport:
    """Inspect a G-code artifact for motion, extrusion, layers, and XYZ bounds."""
    source = Path(path)
    if not source.is_file() or source.stat().st_size == 0:
        raise ValueError("G-code artifact is missing or empty.")
    size = source.stat().st_size
    line_count = motion_count = extrusion_count = layer_count = 0
    estimated_time = filament_used = None
    minima = [math.inf, math.inf, math.inf]
    maxima = [-math.inf, -math.inf, -math.inf]
    axis_pattern = re.compile(r"([XYZ])([-+]?(?:[0-9]+(?:\.[0-9]*)?|\.[0-9]+))", re.I)
    time_pattern = re.compile(r"^;TIME:([0-9]+(?:\.[0-9]+)?)$")
    filament_pattern = re.compile(r"^;Filament used: ([0-9]+(?:\.[0-9]+)?) ?m$", re.I)
    with source.open("r", encoding="utf-8", errors="replace") as stream:
        for raw_line in stream:
            line_count += 1
            line = raw_line.strip()
            if line.upper().startswith((";LAYER:", ";LAYER_CHANGE")):
                layer_count += 1
            match = time_pattern.match(line)
            if match and estimated_time is None:
                candidate = float(match.group(1))
                if math.isfinite(candidate) and candidate >= 0:
                    estimated_time = candidate
            match = filament_pattern.match(line)
            if match and filament_used is None:
                candidate = float(match.group(1)) * 1000.0
                if math.isfinite(candidate) and candidate >= 0:
                    filament_used = candidate
            command = line.split(";", 1)[0].strip()
            words = command.split()
            if not words or words[0].upper() not in {"G0", "G00", "G1", "G01", "G2", "G02", "G3", "G03"}:
                continue
            motion_count += 1
            extrusion_match = re.search(r"(?:^|\s)E([-+]?(?:[0-9]+(?:\.[0-9]*)?|\.[0-9]+))", command, re.I)
            if extrusion_match and float(extrusion_match.group(1)) > 0:
                extrusion_count += 1
            for axis_match in axis_pattern.finditer(command):
                axis = "XYZ".index(axis_match.group(1).upper())
                value = float(axis_match.group(2))
                if math.isfinite(value):
                    minima[axis] = min(minima[axis], value)
                    maxima[axis] = max(maxima[axis], value)
    bounds_min = tuple(minima) if all(math.isfinite(value) for value in minima) else None
    bounds_max = tuple(maxima) if all(math.isfinite(value) for value in maxima) else None
    return GCodeArtifactReport(
        size, line_count, motion_count, extrusion_count, layer_count,
        bounds_min, bounds_max, estimated_time, filament_used,
    )


def slice_model(
    input_path: str | Path,
    config: ExternalSlicerConfig,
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
    if not isinstance(config, ExternalSlicerConfig):
        raise ValueError("config must be a ExternalSlicerConfig instance.")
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
    if destination is not None and profile is not None and destination.resolve() == profile.resolve():
        raise ValueError("Slicer output path must differ from the profile path.")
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
        completed = _run(args, config.timeout_seconds, config.maximum_log_characters)
        elapsed = time.monotonic() - started
        if completed.returncode != 0:
            temporary_output.unlink(missing_ok=True)
            return SlicerResult(
                False, str(source.resolve()), None, version.version_text, elapsed,
                completed.returncode, _trim_log(completed.stdout, config.maximum_log_characters),
                _trim_log(completed.stderr, config.maximum_log_characters), 0,
                None, None, ("slicer_process_failed",),
            )
        if not temporary_output.is_file() or temporary_output.stat().st_size == 0:
            temporary_output.unlink(missing_ok=True)
            return SlicerResult(
                False, str(source.resolve()), None, version.version_text, elapsed,
                completed.returncode, _trim_log(completed.stdout, config.maximum_log_characters),
                _trim_log(completed.stderr, config.maximum_log_characters), 0,
                None, None, ("slicer_output_missing_or_empty",),
            )
        if temporary_output.stat().st_size > config.maximum_output_bytes:
            temporary_output.unlink(missing_ok=True)
            return SlicerResult(
                False, str(source.resolve()), None, version.version_text, elapsed,
                completed.returncode, _trim_log(completed.stdout, config.maximum_log_characters),
                _trim_log(completed.stderr, config.maximum_log_characters), 0,
                None, None, ("gcode_output_exceeds_size_limit",),
            )
        artifact = inspect_sliced_gcode(temporary_output)
        if artifact.motion_command_count == 0:
            temporary_output.unlink(missing_ok=True)
            return SlicerResult(
                False, str(source.resolve()), None, version.version_text, elapsed,
                completed.returncode, _trim_log(completed.stdout, config.maximum_log_characters),
                _trim_log(completed.stderr, config.maximum_log_characters), artifact.file_bytes,
                artifact.estimated_time_seconds, artifact.filament_used_mm,
                ("gcode_contains_no_motion_commands",), artifact,
            )
        size, estimate, filament = (
            artifact.file_bytes, artifact.estimated_time_seconds, artifact.filament_used_mm,
        )
        if destination is not None:
            os.replace(temporary_output, destination)
            final_path = destination.resolve()
        else:
            final_path = temporary_output.resolve()
        if progress:
            progress("slicing_completed")
        return SlicerResult(
            True, str(source.resolve()), str(final_path), version.version_text,
            elapsed, completed.returncode, _trim_log(completed.stdout, config.maximum_log_characters),
            _trim_log(completed.stderr, config.maximum_log_characters),
            size, estimate, filament, (), artifact,
        )
    except Exception:
        temporary_output.unlink(missing_ok=True)
        raise
