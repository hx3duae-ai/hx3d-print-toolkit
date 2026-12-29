"""Profile-aware slicer adapters and supplementary production QA helpers.

This module deliberately keeps vendor CLI construction explicit: callers supply
the executable path and optional fixed prefix, while each adapter owns only its
documented argument shape. No shell is used and no executable is downloaded.
"""
from __future__ import annotations

from dataclasses import dataclass
from hashlib import sha256
import json
import math
import os
from pathlib import Path
import re
import subprocess
import tempfile
import threading
import time
from typing import Callable, Mapping, Sequence

from .slicer import ExternalSlicerConfig


@dataclass(frozen=True)
class SlicerAdapter:
    name: str
    config: ExternalSlicerConfig
    capabilities: tuple[str, ...]
    version_min: str | None = None
    version_max: str | None = None


@dataclass(frozen=True)
class ProfileFinding:
    code: str
    severity: str
    message: str


@dataclass(frozen=True)
class ZProgressionReport:
    layer_z_values_mm: tuple[float, ...]
    suspicious_jumps: tuple[tuple[int, float, float], ...]
    non_monotonic_steps: tuple[tuple[int, float, float], ...]
    warnings: tuple[str, ...]


@dataclass(frozen=True)
class MaterialUsage:
    grams: float | None
    volume_cm3: float | None


@dataclass(frozen=True)
class ProfileSnapshot:
    sha256: str
    canonical_json: str


def _version_tuple(value: str) -> tuple[int, ...]:
    match = re.search(r"\d+(?:\.\d+){0,3}", value)
    if not match:
        return ()
    parts = [int(part) for part in match.group(0).split(".")]
    return tuple((parts + [0, 0, 0, 0])[:4])


def make_slicer_adapter(
    name: str,
    executable: str,
    *,
    command_prefix: Sequence[str] = (),
    timeout_seconds: float = 600.0,
    version_min: str | None = None,
    version_max: str | None = None,
    maximum_output_bytes: int = 536870912,
) -> SlicerAdapter:
    """Build a conservative CLI adapter for CuraEngine, Bambu, or SuperSlicer.

    The returned flags are explicit templates, not a claim that every vendor
    release supports every option. Version-specific variants can override them
    by constructing ExternalSlicerConfig directly.
    """
    key = name.strip().lower().replace("-", "").replace("_", "").replace(" ", "")
    command = tuple(str(part) for part in (*command_prefix, executable))
    if not executable or not executable.strip():
        raise ValueError("executable must be a non-empty path or command name.")
    if key in {"cura", "curaengine"}:
        config = ExternalSlicerConfig(
            command=command, version_args=("--version",),
            export_args=("slice",), output_args=("-o",), profile_args=("-j",),
            timeout_seconds=timeout_seconds, maximum_output_bytes=maximum_output_bytes,
        )
        capabilities = ("version", "gcode-export", "machine-definition-json")
        canonical = "curaengine"
    elif key in {"bambu", "bambustudio"}:
        config = ExternalSlicerConfig(
            command=command, version_args=("--version",),
            export_args=("--export-gcode",), output_args=("--output",),
            profile_args=("--load",), timeout_seconds=timeout_seconds,
            maximum_output_bytes=maximum_output_bytes,
        )
        capabilities = ("version", "gcode-export", "profile-load")
        canonical = "bambu-studio"
    elif key in {"superslicer", "super"}:
        config = ExternalSlicerConfig(
            command=command, version_args=("--version",),
            export_args=("--export-gcode",), output_args=("--output",),
            profile_args=("--load",), timeout_seconds=timeout_seconds,
            maximum_output_bytes=maximum_output_bytes,
        )
        capabilities = ("version", "gcode-export", "profile-load", "prusaslicer-compatible")
        canonical = "superslicer"
    else:
        raise ValueError("name must identify CuraEngine, Bambu Studio, or SuperSlicer.")
    for label, version in (("version_min", version_min), ("version_max", version_max)):
        if version is not None and not _version_tuple(version):
            raise ValueError(f"{label} must contain a numeric version.")
    if version_min and version_max and _version_tuple(version_min) > _version_tuple(version_max):
        raise ValueError("version_min must not exceed version_max.")
    return SlicerAdapter(canonical, config, capabilities, version_min, version_max)


def check_adapter_version(adapter: SlicerAdapter, version_text: str) -> tuple[ProfileFinding, ...]:
    """Return warnings when a detected version is outside the adapter range."""
    actual = _version_tuple(version_text)
    if not actual:
        return (ProfileFinding("slicer_version_unparseable", "warning",
                               "The slicer version could not be parsed; range checks were skipped."),)
    findings = []
    if adapter.version_min and actual < _version_tuple(adapter.version_min):
        findings.append(ProfileFinding("slicer_version_below_minimum", "error",
                                       f"Detected version {version_text} is below {adapter.version_min}."))
    if adapter.version_max and actual > _version_tuple(adapter.version_max):
        findings.append(ProfileFinding("slicer_version_above_maximum", "error",
                                       f"Detected version {version_text} is above {adapter.version_max}."))
    return tuple(findings)


def validate_profile_compatibility(
    profile: Mapping[str, object],
    *,
    printer: Mapping[str, object] | None = None,
    filament: Mapping[str, object] | None = None,
) -> tuple[ProfileFinding, ...]:
    """Validate common machine, nozzle, filament, bed, and tool constraints."""
    printer = printer or {}
    filament = filament or {}
    findings: list[ProfileFinding] = []

    def number(source: Mapping[str, object], key: str) -> float | None:
        value = source.get(key)
        if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(float(value)):
            return None
        return float(value)

    nozzle = number(profile, "nozzle_diameter_mm")
    if nozzle is None:
        nozzle = number(printer, "nozzle_diameter_mm")
    filament_diameter = number(profile, "filament_diameter_mm")
    if filament_diameter is None:
        filament_diameter = number(filament, "diameter_mm")
    layer = number(profile, "layer_height_mm")
    width = number(profile, "line_width_mm")
    if nozzle is not None:
        if nozzle <= 0:
            findings.append(ProfileFinding("profile_nozzle_diameter_invalid", "error", "Nozzle diameter must be positive."))
        if layer is not None and (layer <= 0 or layer > nozzle * 0.8):
            findings.append(ProfileFinding("profile_layer_height_out_of_range", "error",
                                           "Layer height must be positive and no greater than 80% of nozzle diameter."))
        if width is not None and (width <= 0 or width < nozzle * 0.8 or width > nozzle * 1.5):
            findings.append(ProfileFinding("profile_line_width_out_of_range", "warning",
                                           "Line width is outside the conservative 0.8–1.5× nozzle range."))
    if filament_diameter is not None and not 1.0 <= filament_diameter <= 3.0:
        findings.append(ProfileFinding("profile_filament_diameter_unusual", "warning",
                                       "Filament diameter is outside the common 1.0–3.0 mm range."))
    tools = profile.get("extruder_count", printer.get("extruder_count"))
    if tools is not None and (isinstance(tools, bool) or not isinstance(tools, int) or tools < 1):
        findings.append(ProfileFinding("profile_extruder_count_invalid", "error", "Extruder count must be a positive integer."))
    for key, low_key, high_key, label in (
        ("nozzle_temperature_c", "nozzle_min_c", "nozzle_max_c", "nozzle"),
        ("bed_temperature_c", "bed_min_c", "bed_max_c", "bed"),
    ):
        requested = number(profile, key)
        low = number((filament if label == "nozzle" and (low_key in filament or high_key in filament) else printer), low_key)
        high = number((filament if label == "nozzle" and (low_key in filament or high_key in filament) else printer), high_key)
        if requested is not None and low is not None and requested < low:
            findings.append(ProfileFinding(f"profile_{label}_temperature_below_range", "error",
                                           f"Requested {label} temperature is below the supplied minimum."))
        if requested is not None and high is not None and requested > high:
            findings.append(ProfileFinding(f"profile_{label}_temperature_above_range", "error",
                                           f"Requested {label} temperature exceeds the supplied maximum."))
    bed = profile.get("bed_shape")
    if bed is not None and (not isinstance(bed, (list, tuple)) or len(bed) < 3):
        findings.append(ProfileFinding("profile_bed_shape_invalid", "error",
                                       "Bed shape must contain at least three coordinate points."))
    if profile.get("support_material") not in (None, True, False, "enabled", "disabled", "auto"):
        findings.append(ProfileFinding("profile_support_mode_unknown", "warning",
                                       "Support-generation mode is not a recognized simple value."))
    if profile.get("support_interface_layers") is not None:
        value = profile["support_interface_layers"]
        if isinstance(value, bool) or not isinstance(value, int) or value < 0:
            findings.append(ProfileFinding("profile_support_interface_invalid", "error",
                                           "Support interface layers must be a non-negative integer."))
    return tuple(findings)


def parse_material_usage(text: str) -> MaterialUsage:
    """Parse common slicer comments for filament mass and volume."""
    grams = volume = None
    patterns = (
        (r"(?:filament|material)\s+used\s*[:=]\s*([0-9]+(?:\.[0-9]+)?)\s*g\b", "g"),
        (r"(?:filament|material)\s+used\s*[:=]\s*([0-9]+(?:\.[0-9]+)?)\s*cm(?:\^?3|³)\b", "cm3"),
    )
    for line in text.splitlines():
        for pattern, unit in patterns:
            match = re.search(pattern, line, re.I)
            if match:
                value = float(match.group(1))
                if math.isfinite(value) and value >= 0:
                    if unit == "g" and grams is None:
                        grams = value
                    elif unit == "cm3" and volume is None:
                        volume = value
    return MaterialUsage(grams, volume)


def analyze_z_progression(
    path: str | Path, *, maximum_layer_height_mm: float = 2.0,
    tolerance_mm: float = 0.02,
) -> ZProgressionReport:
    """Detect large Z discontinuities and descending layer progression."""
    if (isinstance(maximum_layer_height_mm, bool) or not math.isfinite(maximum_layer_height_mm)
            or maximum_layer_height_mm <= 0):
        raise ValueError("maximum_layer_height_mm must be finite and positive.")
    if isinstance(tolerance_mm, bool) or not math.isfinite(tolerance_mm) or tolerance_mm < 0:
        raise ValueError("tolerance_mm must be finite and non-negative.")
    source = Path(path)
    if not source.is_file() or source.stat().st_size == 0:
        raise ValueError("G-code artifact is missing or empty.")
    absolute = True
    unit_scale = 1.0
    current_z: float | None = None
    values: list[float] = []
    jumps: list[tuple[int, float, float]] = []
    backwards: list[tuple[int, float, float]] = []
    token = re.compile(r"(?:^|\s)Z([-+]?(?:\d+(?:\.\d*)?|\.\d+))", re.I)
    with source.open("r", encoding="utf-8", errors="replace") as stream:
        for raw in stream:
            code = raw.split(";", 1)[0].strip()
            upper = re.sub(r"^N\d+\s+", "", code.upper())
            if re.match(r"^G20\b", upper):
                unit_scale = 25.4
                continue
            if re.match(r"^G21\b", upper):
                unit_scale = 1.0
                continue
            if re.match(r"^G90\b", upper):
                absolute = True
                continue
            if re.match(r"^G91\b", upper):
                absolute = False
                continue
            if not re.match(r"^G0?1\b", upper):
                continue
            match = token.search(code)
            if not match:
                continue
            z = float(match.group(1)) * unit_scale
            if not math.isfinite(z):
                continue
            if not absolute and current_z is not None:
                z += current_z
            previous = current_z
            current_z = z
            if previous is None or abs(z - previous) <= tolerance_mm:
                continue
            values.append(z)
            if z < previous - tolerance_mm:
                backwards.append((len(values), previous, z))
            if z - previous > maximum_layer_height_mm:
                jumps.append((len(values), previous, z))
    warnings = []
    if jumps:
        warnings.append("gcode_suspicious_z_jump")
    if backwards:
        warnings.append("gcode_non_monotonic_layer_progression")
    return ZProgressionReport(tuple(values), tuple(jumps), tuple(backwards), tuple(warnings))


def parse_slicer_log(text: str) -> tuple[tuple[str, str], ...]:
    """Extract normalized severity/message pairs from common slicer log lines."""
    result = []
    pattern = re.compile(r"\b(ERROR|FATAL|WARNING|WARN|INFO|DEBUG)\b\s*[:\]-]?\s*(.*)", re.I)
    for line in text.splitlines():
        match = pattern.search(line)
        if match:
            severity = match.group(1).upper()
            if severity == "WARN":
                severity = "WARNING"
            result.append((severity, match.group(2).strip()))
    return tuple(result)


def redact_slicer_log(text: str, *, redact_paths: bool = True,
                      redact_profile_values: bool = True) -> str:
    """Redact local paths and common credential/profile key-value material."""
    value = text
    if redact_profile_values:
        value = re.sub(r"(?i)\b(api[_-]?key|token|password|secret)\s*([=:])\s*([^\s,;]+)",
                       r"\1\2[REDACTED]", value)
    if redact_paths:
        value = re.sub(r"(?i)(?:[A-Z]:\\|/home/|/Users/|/root/)[^\s\"']+",
                       "[PATH]", value)
    return value


def snapshot_profile(profile: Mapping[str, object]) -> ProfileSnapshot:
    """Create deterministic canonical JSON and SHA-256 for profile snapshots."""
    canonical = json.dumps(profile, sort_keys=True, separators=(",", ":"),
                           ensure_ascii=False, allow_nan=False)
    return ProfileSnapshot(sha256(canonical.encode("utf-8")).hexdigest(), canonical)


def compare_profile_snapshots(old: ProfileSnapshot, new: ProfileSnapshot) -> tuple[str, ...]:
    """Return key-level migration diagnostics between deterministic snapshots."""
    before = json.loads(old.canonical_json)
    after = json.loads(new.canonical_json)
    diagnostics = []
    for key in sorted(set(before) | set(after)):
        if key not in after:
            diagnostics.append(f"removed:{key}")
        elif key not in before:
            diagnostics.append(f"added:{key}")
        elif before[key] != after[key]:
            diagnostics.append(f"changed:{key}")
    return tuple(diagnostics)


@dataclass(frozen=True)
class SlicerProcessReport:
    return_code: int
    stdout: str
    stderr: str
    elapsed_seconds: float
    cancelled: bool
    isolated_working_directory: bool
    progress_percentages: tuple[int, ...]

    @property
    def failure_code(self) -> str | None:
        if self.cancelled:
            return "slicer_cancelled"
        if self.return_code != 0:
            return "slicer_process_failed"
        return None


@dataclass(frozen=True)
class ProfileMigrationDiagnostics:
    old_version: str
    new_version: str
    profile_changes: tuple[str, ...]
    warnings: tuple[str, ...]


def diagnose_profile_migration(
    old_version: str,
    new_version: str,
    old_profile: ProfileSnapshot,
    new_profile: ProfileSnapshot,
) -> ProfileMigrationDiagnostics:
    """Summarize profile drift across slicer versions without rewriting values."""
    changes = compare_profile_snapshots(old_profile, new_profile)
    warnings = []
    old_parts = _version_tuple(old_version)
    new_parts = _version_tuple(new_version)
    if not old_parts or not new_parts:
        warnings.append("slicer_version_unparseable")
    elif old_parts != new_parts:
        warnings.append("slicer_version_changed_review_profile")
    if changes:
        warnings.append("profile_settings_changed_review_compatibility")
    return ProfileMigrationDiagnostics(old_version, new_version, changes, tuple(warnings))


def run_slicer_process(
    command: Sequence[str],
    *,
    timeout_seconds: float = 600.0,
    cancellation_requested: Callable[[], bool] | None = None,
    progress_callback: Callable[[int], None] | None = None,
    isolated_working_directory: bool = False,
    maximum_log_characters: int = 200000,
) -> SlicerProcessReport:
    """Run an arbitrary slicer command with cancellation and bounded log capture.

    Cancellation is polled while the child runs. On POSIX, the entire child
    process group is terminated; on Windows, the process is terminated. The
    temporary working directory, when requested, is removed on return.
    """
    if not isinstance(command, (tuple, list)) or not command or any(
        not isinstance(part, str) or not part.strip() for part in command
    ):
        raise ValueError("command must be a non-empty sequence of strings.")
    if isinstance(timeout_seconds, bool) or not isinstance(timeout_seconds, (int, float)) or not math.isfinite(float(timeout_seconds)) or timeout_seconds <= 0:
        raise ValueError("timeout_seconds must be finite and positive.")
    if isinstance(maximum_log_characters, bool) or not isinstance(maximum_log_characters, int) or maximum_log_characters <= 0:
        raise ValueError("maximum_log_characters must be a positive integer.")

    progress_values: list[int] = []
    stdout_buffer = bytearray()
    stderr_buffer = bytearray()
    truncated = {"stdout": False, "stderr": False}
    buffer_limit = maximum_log_characters * 4
    temp_context = tempfile.TemporaryDirectory(prefix="hx3d-slicer-") if isolated_working_directory else None
    cwd = temp_context.name if temp_context else None
    started = time.monotonic()
    creationflags = getattr(subprocess, "CREATE_NEW_PROCESS_GROUP", 0) if os.name == "nt" else 0
    try:
        process = subprocess.Popen(
            list(command), stdout=subprocess.PIPE, stderr=subprocess.PIPE,
            stdin=subprocess.DEVNULL, shell=False, cwd=cwd,
            start_new_session=(os.name != "nt"), creationflags=creationflags,
        )
        lock = threading.Lock()

        def drain(pipe, buffer: bytearray, name: str) -> None:
            pending = b""
            while True:
                chunk = pipe.read(4096)
                if not chunk:
                    break
                with lock:
                    remaining = buffer_limit - len(buffer)
                    if remaining > 0:
                        buffer.extend(chunk[:remaining])
                    if len(chunk) > max(remaining, 0):
                        truncated[name] = True
                pending += chunk
                while b"\n" in pending:
                    line, pending = pending.split(b"\n", 1)
                    match = re.search(rb"(?i)(?:progress\s*[:=]?\s*|\b)(100|[0-9]{1,2})\s*%", line)
                    if match:
                        value = int(match.group(1))
                        with lock:
                            if not progress_values or progress_values[-1] != value:
                                progress_values.append(value)
                        if progress_callback:
                            progress_callback(value)

        readers = [
            threading.Thread(target=drain, args=(process.stdout, stdout_buffer, "stdout"), daemon=True),
            threading.Thread(target=drain, args=(process.stderr, stderr_buffer, "stderr"), daemon=True),
        ]
        for reader in readers:
            reader.start()
        cancelled = False
        while process.poll() is None:
            if cancellation_requested is not None and cancellation_requested():
                cancelled = True
                if os.name == "nt":
                    process.terminate()
                else:
                    try:
                        os.killpg(process.pid, 15)
                    except ProcessLookupError:
                        pass
                try:
                    process.wait(timeout=2.0)
                except subprocess.TimeoutExpired:
                    if os.name == "nt":
                        process.kill()
                    else:
                        try:
                            os.killpg(process.pid, 9)
                        except ProcessLookupError:
                            pass
                    process.wait()
                break
            if time.monotonic() - started > timeout_seconds:
                if os.name == "nt":
                    process.kill()
                else:
                    try:
                        os.killpg(process.pid, 9)
                    except ProcessLookupError:
                        pass
                process.wait()
                raise TimeoutError("Slicer process exceeded the configured timeout.")
            time.sleep(0.02)
        for reader in readers:
            reader.join()
        stdout = stdout_buffer.decode("utf-8", errors="replace")
        stderr = stderr_buffer.decode("utf-8", errors="replace")
        if truncated["stdout"]:
            stdout = stdout[:maximum_log_characters] + "\n...[truncated]"
        if truncated["stderr"]:
            stderr = stderr[:maximum_log_characters] + "\n...[truncated]"
        return SlicerProcessReport(
            process.returncode if process.returncode is not None else -1,
            stdout, stderr, time.monotonic() - started, cancelled,
            isolated_working_directory, tuple(progress_values),
        )
    except OSError:
        raise ValueError("Unable to start the configured slicer executable.") from None
    finally:
        if temp_context is not None:
            temp_context.cleanup()


def classify_slicer_error(error: BaseException) -> str:
    """Map common slicer exceptions to stable machine-readable failure codes."""
    if isinstance(error, TimeoutError):
        return "slicer_timeout"
    if isinstance(error, FileNotFoundError):
        return "slicer_input_or_profile_missing"
    if isinstance(error, PermissionError):
        return "slicer_permission_denied"
    if isinstance(error, OSError):
        return "slicer_io_or_process_start_failed"
    if isinstance(error, ValueError):
        message = str(error).lower()
        if "executable" in message or "start" in message:
            return "slicer_executable_unavailable"
        if "profile" in message:
            return "slicer_profile_invalid"
        if "output" in message or "g-code" in message or "gcode" in message:
            return "slicer_output_invalid"
        if "extension" in message or "model" in message:
            return "slicer_model_invalid"
        return "slicer_validation_failed"
    return "slicer_unexpected_error"
