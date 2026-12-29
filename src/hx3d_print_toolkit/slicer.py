"""Safe adapter for optional external PrusaSlicer/OrcaSlicer-style CLI checks."""
from __future__ import annotations

from dataclasses import asdict, dataclass
from hashlib import sha256
from io import BytesIO
import json
import math
import os
from pathlib import Path
import re
import subprocess
import tempfile
import time
import zipfile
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
    build_volume_mm: tuple[float, float, float] | None = None
    expected_tool_count: int | None = None
    filament_diameter_mm: float | None = None
    expected_bounds_mm: tuple[tuple[float, float, float], tuple[float, float, float]] | None = None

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
        if self.build_volume_mm is not None and (
            not isinstance(self.build_volume_mm, tuple) or len(self.build_volume_mm) != 3
            or any(isinstance(v, bool) or not isinstance(v, (int, float))
                   or not math.isfinite(float(v)) or float(v) <= 0 for v in self.build_volume_mm)
        ):
            raise ValueError("build_volume_mm must contain three finite positive dimensions.")
        if self.expected_tool_count is not None and (
            isinstance(self.expected_tool_count, bool) or not isinstance(self.expected_tool_count, int)
            or self.expected_tool_count < 1
        ):
            raise ValueError("expected_tool_count must be a positive integer.")
        if self.expected_bounds_mm is not None and (
            not isinstance(self.expected_bounds_mm, tuple) or len(self.expected_bounds_mm) != 2
            or any(not isinstance(bounds, tuple) or len(bounds) != 3 for bounds in self.expected_bounds_mm)
            or any(isinstance(v, bool) or not isinstance(v, (int, float)) or not math.isfinite(float(v))
                   for bounds in self.expected_bounds_mm for v in bounds)
        ):
            raise ValueError("expected_bounds_mm must contain finite minimum and maximum XYZ tuples.")
        if self.filament_diameter_mm is not None and (
            isinstance(self.filament_diameter_mm, bool)
            or not isinstance(self.filament_diameter_mm, (int, float))
            or not math.isfinite(float(self.filament_diameter_mm))
            or float(self.filament_diameter_mm) <= 0
        ):
            raise ValueError("filament_diameter_mm must be finite and positive.")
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
    travel_move_count: int = 0
    extrusion_mm_by_tool: tuple[tuple[int, float], ...] = ()
    tool_changes: int = 0
    tool_count: int = 1
    units: str = "mm"
    coordinate_mode: str = "absolute"
    extrusion_mode: str = "absolute"
    command_counts: tuple[tuple[str, int], ...] = ()
    start_marker_present: bool = False
    end_marker_present: bool = False
    warnings: tuple[str, ...] = ()
    retraction_mm_by_tool: tuple[tuple[int, float], ...] = ()
    material_volume_mm3_by_tool: tuple[tuple[int, float], ...] = ()
    gcode_sha256: str = ""
    out_of_bounds_move_count: int = 0
    bounds_within_build_volume: bool | None = None
    tool_count_matches_expected: bool | None = None
    bounds_match_expected: bool | None = None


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

    @property
    def failure_code(self) -> str | None:
        return self.warnings[0] if not self.success and self.warnings else None

    def to_dict(self) -> dict:
        payload = asdict(self)
        payload["failure_code"] = self.failure_code
        return payload

    def to_json(self) -> str:
        return json.dumps(self.to_dict(), sort_keys=True)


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


def inspect_sliced_gcode(
    path: str | Path,
    *,
    build_volume_mm: tuple[float, float, float] | None = None,
    expected_tool_count: int | None = None,
    filament_diameter_mm: float | None = None,
    expected_bounds_mm: tuple[tuple[float, float, float], tuple[float, float, float]] | None = None,
    bounds_tolerance_mm: float = 0.05,
) -> GCodeArtifactReport:
    """Inspect common modal G-code state and summarize the generated toolpath."""
    source = Path(path)
    if build_volume_mm is not None and (
        not isinstance(build_volume_mm, tuple) or len(build_volume_mm) != 3
        or any(isinstance(v, bool) or not isinstance(v, (int, float)) or not math.isfinite(float(v)) or float(v) <= 0 for v in build_volume_mm)
    ):
        raise ValueError("build_volume_mm must contain three finite positive dimensions.")
    if expected_tool_count is not None and (
        isinstance(expected_tool_count, bool) or not isinstance(expected_tool_count, int)
        or expected_tool_count < 1
    ):
        raise ValueError("expected_tool_count must be a positive integer.")
    if filament_diameter_mm is not None and (
        isinstance(filament_diameter_mm, bool) or not isinstance(filament_diameter_mm, (int, float))
        or not math.isfinite(float(filament_diameter_mm)) or filament_diameter_mm <= 0
    ):
        raise ValueError("filament_diameter_mm must be finite and positive.")
    if isinstance(bounds_tolerance_mm, bool) or not isinstance(bounds_tolerance_mm, (int, float)) or not math.isfinite(float(bounds_tolerance_mm)) or bounds_tolerance_mm < 0:
        raise ValueError("bounds_tolerance_mm must be finite and non-negative.")
    source = Path(path)
    if not source.is_file() or source.stat().st_size == 0:
        raise ValueError("G-code artifact is missing or empty.")
    size = source.stat().st_size
    line_count = motion_count = extrusion_count = travel_count = layer_count = 0
    estimated_time = filament_used = None
    minima = [math.inf, math.inf, math.inf]
    maxima = [-math.inf, -math.inf, -math.inf]
    position = {"X": None, "Y": None, "Z": None}
    extrusion_position: dict[int, float] = {}
    extrusion_by_tool: dict[int, float] = {}
    retraction_by_tool: dict[int, float] = {}
    retraction_debt_by_tool: dict[int, float] = {}
    out_of_bounds_moves = 0
    current_tool = 0
    max_tool_index = 0
    tool_changes = 0
    unit_scale = 1.0
    units = "mm"
    coordinate_mode = "absolute"
    extrusion_mode = "absolute"
    start_marker = end_marker = False
    command_counts: dict[str, int] = {}
    invalid_values = 0
    token_pattern = re.compile(r"([A-Za-z])([-+]?(?:[0-9]+(?:\.[0-9]*)?|\.[0-9]+))")
    time_pattern = re.compile(r"^;TIME:([0-9]+(?:\.[0-9]+)?)$", re.I)
    filament_pattern = re.compile(r"^;Filament used: ([0-9]+(?:\.[0-9]+)?) ?(mm|m)$", re.I)
    with source.open("r", encoding="utf-8", errors="replace") as stream:
        for raw_line in stream:
            line_count += 1
            line = raw_line.strip()
            upper_line = line.upper()
            if upper_line.startswith((";LAYER:", ";LAYER_CHANGE")):
                layer_count += 1
            if "END OF GCODE" in upper_line or upper_line == ";END":
                end_marker = True
            match = time_pattern.match(line)
            if match and estimated_time is None:
                value = float(match.group(1))
                if math.isfinite(value) and value >= 0:
                    estimated_time = value
            if estimated_time is None and "ESTIMATED PRINTING TIME" in upper_line:
                time_match = re.search(r"([0-9]+(?:\.[0-9]+)?)\s*h", line, re.I)
                minute_match = re.search(r"([0-9]+(?:\.[0-9]+)?)\s*m", line, re.I)
                second_match = re.search(r"([0-9]+(?:\.[0-9]+)?)\s*s", line, re.I)
                if time_match or minute_match or second_match:
                    estimated_time = (
                        (float(time_match.group(1)) * 3600 if time_match else 0)
                        + (float(minute_match.group(1)) * 60 if minute_match else 0)
                        + (float(second_match.group(1)) if second_match else 0)
                    )
            match = filament_pattern.match(line)
            if match and filament_used is None:
                value = float(match.group(1))
                if math.isfinite(value) and value >= 0:
                    filament_used = value * (1000.0 if match.group(2).lower() == "m" else 1.0)
            code = line.split(";", 1)[0].split("*", 1)[0].strip()
            code = re.sub(r"^N[0-9]+\s+", "", code, flags=re.I)
            if not code:
                continue
            for bad_axis in re.findall(r"(?:^|\s)([XYZE])([^\s]+)", code, re.I):
                try:
                    candidate = float(bad_axis[1])
                    if not math.isfinite(candidate):
                        invalid_values += 1
                except ValueError:
                    invalid_values += 1
            tokens = token_pattern.findall(code)
            if not tokens:
                continue
            command_letter, command_number = tokens[0]
            command = command_letter.upper() + str(int(float(command_number)))
            params: dict[str, float] = {}
            for letter, raw_value in tokens[1:]:
                try:
                    value = float(raw_value)
                except ValueError:
                    invalid_values += 1
                    continue
                if not math.isfinite(value):
                    invalid_values += 1
                    continue
                params[letter.upper()] = value
            command_counts[command] = command_counts.get(command, 0) + 1
            if command == "G20":
                unit_scale, units = 25.4, "inch"
            elif command == "G21":
                unit_scale, units = 1.0, "mm"
            elif command == "G90":
                coordinate_mode = "absolute"
            elif command == "G91":
                coordinate_mode = "relative"
            elif command == "M82":
                extrusion_mode = "absolute"
            elif command == "M83":
                extrusion_mode = "relative"
            elif command == "G92":
                if "E" in params:
                    extrusion_position[current_tool] = params["E"] * unit_scale
            elif command_letter.upper() == "T" and command_number:
                new_tool = int(float(command_number))
                if new_tool != current_tool:
                    tool_changes += 1
                    current_tool = new_tool
                    max_tool_index = max(max_tool_index, current_tool)
            if command in {"G28", "M104", "M109", "M140", "M190"}:
                start_marker = True
            if command in {"M2", "M30"}:
                end_marker = True
            if command not in {"G0", "G00", "G1", "G01", "G2", "G02", "G3", "G03"}:
                continue
            motion_count += 1
            for axis in ("X", "Y", "Z"):
                if axis not in params:
                    continue
                value = params[axis] * unit_scale
                if coordinate_mode == "relative" and position[axis] is not None:
                    value += position[axis]
                position[axis] = value
                axis_index = "XYZ".index(axis)
                minima[axis_index] = min(minima[axis_index], value)
                maxima[axis_index] = max(maxima[axis_index], value)
            if build_volume_mm is not None and any(axis in params for axis in ("X", "Y", "Z")) and all(position[axis] is not None for axis in ("X", "Y", "Z")):
                if any(position[axis] < 0 or position[axis] > float(build_volume_mm["XYZ".index(axis)])
                       for axis in ("X", "Y", "Z")):
                    out_of_bounds_moves += 1
            extrusion_delta = 0.0
            if "E" in params:
                e_value = params["E"] * unit_scale
                if extrusion_mode == "relative":
                    extrusion_delta = e_value
                    extrusion_position[current_tool] = extrusion_position.get(current_tool, 0.0) + e_value
                else:
                    previous = extrusion_position.get(current_tool, 0.0)
                    extrusion_delta = e_value - previous
                    extrusion_position[current_tool] = e_value
                if extrusion_delta > 0:
                    extrusion_count += 1
                    debt = retraction_debt_by_tool.get(current_tool, 0.0)
                    recovered = min(debt, extrusion_delta)
                    retraction_debt_by_tool[current_tool] = max(0.0, debt - recovered)
                    deposited = extrusion_delta - recovered
                    if deposited > 0:
                        extrusion_by_tool[current_tool] = extrusion_by_tool.get(current_tool, 0.0) + deposited
                elif extrusion_delta < 0:
                    retraction_by_tool[current_tool] = retraction_by_tool.get(current_tool, 0.0) - extrusion_delta
                    retraction_debt_by_tool[current_tool] = retraction_debt_by_tool.get(current_tool, 0.0) - extrusion_delta
                    travel_count += 1
                else:
                    travel_count += 1
            else:
                travel_count += 1
    bounds_min = tuple(minima) if all(math.isfinite(value) for value in minima) else None
    bounds_max = tuple(maxima) if all(math.isfinite(value) for value in maxima) else None
    warnings = []
    if extrusion_count == 0:
        warnings.append("gcode_has_no_positive_extrusion_moves")
    if not start_marker:
        warnings.append("gcode_start_marker_not_detected")
    if not end_marker:
        warnings.append("gcode_end_marker_not_detected")
    if invalid_values:
        warnings.append("gcode_contains_invalid_numeric_values")
    if out_of_bounds_moves:
        warnings.append("gcode_moves_outside_build_volume")
    if expected_tool_count is not None and current_tool + 1 > expected_tool_count:
        warnings.append("gcode_uses_more_tools_than_profile")
    if any(value > 0.05 for value in retraction_debt_by_tool.values()):
        warnings.append("gcode_has_unrecovered_retraction")
    bounds_within = None if build_volume_mm is None or bounds_min is None else out_of_bounds_moves == 0
    tool_count = max(1, max_tool_index + 1, max(extrusion_position, default=0) + 1)
    tool_match = None if expected_tool_count is None else tool_count <= expected_tool_count
    bounds_match = None
    if expected_bounds_mm is not None:
        if (not isinstance(expected_bounds_mm, tuple) or len(expected_bounds_mm) != 2
                or any(not isinstance(v, tuple) or len(v) != 3 for v in expected_bounds_mm)
                or any(isinstance(value, bool) or not isinstance(value, (int, float))
                       or not math.isfinite(float(value))
                       for bounds in expected_bounds_mm for value in bounds)):
            raise ValueError("expected_bounds_mm must contain finite minimum and maximum XYZ tuples.")
        tolerance = float(bounds_tolerance_mm)
        bounds_match = bounds_min is not None and bounds_max is not None and all(
            abs(bounds_min[i] - expected_bounds_mm[0][i]) <= tolerance
            and abs(bounds_max[i] - expected_bounds_mm[1][i]) <= tolerance
            for i in range(3)
        )
        if not bounds_match:
            warnings.append("gcode_bounds_differ_from_expected")
    material_volume = ()
    if filament_diameter_mm is not None:
        cross_section = math.pi * (float(filament_diameter_mm) / 2.0) ** 2
        material_volume = tuple(
            (tool, length * cross_section) for tool, length in sorted(extrusion_by_tool.items())
        )
    digest = sha256()
    with source.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
    return GCodeArtifactReport(
        size, line_count, motion_count, extrusion_count, layer_count,
        bounds_min, bounds_max, estimated_time, filament_used,
        travel_count, tuple(sorted(extrusion_by_tool.items())), tool_changes,
        tool_count, units,
        coordinate_mode, extrusion_mode, tuple(sorted(command_counts.items())),
        start_marker, end_marker, tuple(warnings),
        tuple(sorted(retraction_by_tool.items())), material_volume, digest.hexdigest(),
        out_of_bounds_moves, bounds_within, tool_match, bounds_match,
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
        artifact = inspect_sliced_gcode(
            temporary_output,
            build_volume_mm=config.build_volume_mm,
            expected_tool_count=config.expected_tool_count,
            filament_diameter_mm=config.filament_diameter_mm,
            expected_bounds_mm=config.expected_bounds_mm,
        )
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
            size, estimate, filament, artifact.warnings, artifact,
        )
    except Exception:
        temporary_output.unlink(missing_ok=True)
        raise



@dataclass(frozen=True)
class SlicerQABundleReport:
    bundle_path: str
    source_sha256: str
    gcode_sha256: str
    bundle_sha256: str
    file_count: int


def _sha256_file(path: Path) -> str:
    digest = sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def build_slicer_qa_bundle(
    input_model_path: str | Path,
    result: SlicerResult,
    output_path: str | Path,
) -> SlicerQABundleReport:
    """Create an atomic ZIP bundle containing the source, G-code, report and hashes."""
    source = Path(input_model_path)
    destination = Path(output_path)
    if not source.is_file():
        raise ValueError("QA bundle source model does not exist.")
    if not isinstance(result, SlicerResult) or not result.success or not result.output_path:
        raise ValueError("QA bundle requires a successful SlicerResult with an output path.")
    gcode = Path(result.output_path)
    if not gcode.is_file() or gcode.stat().st_size == 0:
        raise ValueError("QA bundle G-code output is missing or empty.")
    if destination.resolve() in {source.resolve(), gcode.resolve()}:
        raise ValueError("QA bundle destination must differ from source and G-code files.")
    destination.parent.mkdir(parents=True, exist_ok=True)
    source_hash = _sha256_file(source)
    gcode_hash = _sha256_file(gcode)
    report_bytes = json.dumps(result.to_dict(), sort_keys=True, indent=2).encode("utf-8")
    checksum_text = (
        f"{source_hash}  original/{source.name}\n"
        f"{gcode_hash}  sliced/{gcode.name}\n"
        f"{sha256(report_bytes).hexdigest()}  slicer-result.json\n"
    )
    descriptor, temp_name = tempfile.mkstemp(
        prefix=f".{destination.name}.", suffix=".zip", dir=destination.parent,
    )
    os.close(descriptor)
    temporary = Path(temp_name)
    try:
        with zipfile.ZipFile(temporary, "w", compression=zipfile.ZIP_DEFLATED) as archive:
            archive.write(source, f"original/{source.name}")
            archive.write(gcode, f"sliced/{gcode.name}")
            archive.writestr("slicer-result.json", report_bytes)
            archive.writestr("checksums.sha256", checksum_text)
        os.replace(temporary, destination)
    except Exception:
        temporary.unlink(missing_ok=True)
        raise
    bundle_hash = _sha256_file(destination)
    return SlicerQABundleReport(
        str(destination.resolve()), source_hash, gcode_hash, bundle_hash, 4,
    )
