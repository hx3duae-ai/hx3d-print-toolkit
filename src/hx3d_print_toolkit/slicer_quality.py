"""Additional deterministic G-code safety and QA-bundle verification tools."""
from __future__ import annotations

from configparser import ConfigParser
from dataclasses import dataclass
from hashlib import sha256
import json
import math
from pathlib import Path
import re
import zipfile
from typing import Mapping


@dataclass(frozen=True)
class GCodeSafetyReport:
    file_bytes: int
    line_count: int
    command_count: int
    max_nozzle_temperature_c: float | None
    max_bed_temperature_c: float | None
    min_feedrate_mm_min: float | None
    max_feedrate_mm_min: float | None
    dwell_seconds: float
    duplicate_motion_lines: int
    layer_z_values_mm: tuple[float, ...]
    unknown_commands: tuple[tuple[str, int], ...]
    warnings: tuple[str, ...]
    gcode_sha256: str


@dataclass(frozen=True)
class ProfileFileReport:
    values: dict[str, object]
    format: str
    warnings: tuple[str, ...]


@dataclass(frozen=True)
class EstimateComparison:
    time_difference_seconds: float | None
    time_within_tolerance: bool | None
    material_difference_grams: float | None
    material_within_tolerance: bool | None
    warnings: tuple[str, ...]


@dataclass(frozen=True)
class QABundleVerification:
    valid: bool
    file_count: int
    verified_files: tuple[str, ...]
    warnings: tuple[str, ...]


@dataclass(frozen=True)
class LayerStatistics:
    layer_index: int
    z_mm: float | None
    motion_commands: int
    extrusion_commands: int


def _finite_positive(value: float | None, name: str, *, allow_zero: bool = False) -> None:
    if value is None:
        return
    if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(float(value)):
        raise ValueError(f"{name} must be finite.")
    if value < 0 if allow_zero else value <= 0:
        raise ValueError(f"{name} must be {'non-negative' if allow_zero else 'positive'}.")


def analyze_gcode_safety(
    path: str | Path,
    *,
    maximum_nozzle_temperature_c: float | None = None,
    maximum_bed_temperature_c: float | None = None,
    maximum_feedrate_mm_min: float | None = None,
    maximum_dwell_seconds: float = 300.0,
    allowed_commands: set[str] | None = None,
) -> GCodeSafetyReport:
    """Inspect common G-code temperature, feedrate, dwell, duplicate, and command risks."""
    for name, value in (
        ("maximum_nozzle_temperature_c", maximum_nozzle_temperature_c),
        ("maximum_bed_temperature_c", maximum_bed_temperature_c),
        ("maximum_feedrate_mm_min", maximum_feedrate_mm_min),
        ("maximum_dwell_seconds", maximum_dwell_seconds),
    ):
        _finite_positive(value, name, allow_zero=(name == "maximum_dwell_seconds"))
    source = Path(path)
    if not source.is_file() or source.stat().st_size == 0:
        raise ValueError("G-code artifact is missing or empty.")
    digest = sha256()
    line_count = command_count = duplicate_motion = 0
    max_nozzle = max_bed = None
    feedrates: list[float] = []
    dwell = 0.0
    layer_z: list[float] = []
    unknown: dict[str, int] = {}
    warnings: list[str] = []
    previous_motion = None
    token = re.compile(r"([A-Za-z])([-+]?(?:[0-9]+(?:\.[0-9]*)?|\.[0-9]+))")
    with source.open("rb") as raw:
        for binary_line in raw:
            digest.update(binary_line)
            line_count += 1
            line = binary_line.decode("utf-8", errors="replace").strip()
            upper = line.upper()
            if upper.startswith(";LAYER_CHANGE") or upper.startswith(";LAYER:"):
                z_match = re.search(r"(?i)\bZ\s*[:=]?\s*([-+]?(?:\d+(?:\.\d*)?|\.\d+))", line)
                if z_match:
                    z = float(z_match.group(1))
                    if math.isfinite(z):
                        layer_z.append(z)
            code = line.split(";", 1)[0].split("*", 1)[0].strip()
            code = re.sub(r"^N\d+\s+", "", code, flags=re.I)
            if not code:
                continue
            command_match = re.match(r"^([GMT])\s*([0-9]+)", code, re.I)
            if not command_match:
                continue
            command = command_match.group(1).upper() + str(int(command_match.group(2)))
            command_count += 1
            params = {letter.upper(): float(value) for letter, value in token.findall(code)[1:]}
            if command in {"M104", "M109"} and "S" in params:
                max_nozzle = params["S"] if max_nozzle is None else max(max_nozzle, params["S"])
            if command in {"M140", "M190"} and "S" in params:
                max_bed = params["S"] if max_bed is None else max(max_bed, params["S"])
            if command in {"G0", "G1", "G2", "G3"}:
                if "F" in params and params["F"] > 0:
                    feedrates.append(params["F"])
                normalized = re.sub(r"\s+", " ", code.upper())
                if normalized == previous_motion:
                    duplicate_motion += 1
                previous_motion = normalized
            elif command == "G4":
                dwell += (params.get("P", 0.0) / 1000.0) + params.get("S", 0.0)
            else:
                previous_motion = None
            if allowed_commands is not None and command not in allowed_commands:
                unknown[command] = unknown.get(command, 0) + 1
    if maximum_nozzle_temperature_c is not None and max_nozzle is not None and max_nozzle > maximum_nozzle_temperature_c:
        warnings.append("gcode_nozzle_temperature_exceeds_limit")
    if maximum_bed_temperature_c is not None and max_bed is not None and max_bed > maximum_bed_temperature_c:
        warnings.append("gcode_bed_temperature_exceeds_limit")
    max_feed = max(feedrates) if feedrates else None
    if maximum_feedrate_mm_min is not None and max_feed is not None and max_feed > maximum_feedrate_mm_min:
        warnings.append("gcode_feedrate_exceeds_limit")
    if dwell > maximum_dwell_seconds:
        warnings.append("gcode_excessive_dwell_time")
    if duplicate_motion:
        warnings.append("gcode_duplicate_consecutive_motion")
    if unknown:
        warnings.append("gcode_contains_commands_outside_allowlist")
    return GCodeSafetyReport(
        source.stat().st_size, line_count, command_count, max_nozzle, max_bed,
        min(feedrates) if feedrates else None, max_feed, dwell, duplicate_motion,
        tuple(layer_z), tuple(sorted(unknown.items())), tuple(warnings), digest.hexdigest(),
    )


def parse_slicer_profile_file(path: str | Path, *, maximum_bytes: int = 2_000_000) -> ProfileFileReport:
    """Parse a JSON or INI slicer profile without executing or importing it."""
    source = Path(path)
    if not source.is_file():
        raise ValueError("Profile file does not exist.")
    if isinstance(maximum_bytes, bool) or not isinstance(maximum_bytes, int) or maximum_bytes <= 0:
        raise ValueError("maximum_bytes must be a positive integer.")
    if source.stat().st_size > maximum_bytes:
        raise ValueError("Profile file exceeds the configured size limit.")
    text = source.read_text(encoding="utf-8-sig")
    if source.suffix.lower() == ".json":
        payload = json.loads(text)
        if not isinstance(payload, dict):
            raise ValueError("JSON profile root must be an object.")
        return ProfileFileReport(payload, "json", ())
    if source.suffix.lower() in {".ini", ".cfg"}:
        parser = ConfigParser()
        parser.read_string("[default]\n" + text if not re.search(r"(?m)^\s*\[", text) else text)
        values: dict[str, object] = dict(parser.defaults())
        for section in parser.sections():
            for key, value in parser.items(section):
                values[f"{section}.{key}"] = value
        return ProfileFileReport(values, "ini", ())
    raise ValueError("Only JSON, INI, and CFG profile files are supported.")


def compare_slicer_estimates(
    *,
    estimated_time_seconds: float | None,
    actual_time_seconds: float | None,
    estimated_material_grams: float | None,
    actual_material_grams: float | None,
    time_tolerance_percent: float = 10.0,
    material_tolerance_percent: float = 10.0,
) -> EstimateComparison:
    """Compare estimates with observed values using explicit percentage tolerances."""
    for name, value in (
        ("estimated_time_seconds", estimated_time_seconds),
        ("actual_time_seconds", actual_time_seconds),
        ("estimated_material_grams", estimated_material_grams),
        ("actual_material_grams", actual_material_grams),
        ("time_tolerance_percent", time_tolerance_percent),
        ("material_tolerance_percent", material_tolerance_percent),
    ):
        _finite_positive(value, name, allow_zero=True)
    time_diff = None if estimated_time_seconds is None or actual_time_seconds is None else actual_time_seconds - estimated_time_seconds
    material_diff = None if estimated_material_grams is None or actual_material_grams is None else actual_material_grams - estimated_material_grams
    time_ok = None if time_diff is None else abs(time_diff) <= max(estimated_time_seconds, 1e-9) * time_tolerance_percent / 100
    material_ok = None if material_diff is None else abs(material_diff) <= max(estimated_material_grams, 1e-9) * material_tolerance_percent / 100
    warnings = []
    if time_ok is False:
        warnings.append("slicer_time_estimate_outside_tolerance")
    if material_ok is False:
        warnings.append("slicer_material_estimate_outside_tolerance")
    return EstimateComparison(time_diff, time_ok, material_diff, material_ok, tuple(warnings))


def verify_slicer_qa_bundle(path: str | Path, *, maximum_uncompressed_bytes: int = 1_000_000_000) -> QABundleVerification:
    """Verify ZIP integrity, safe member paths, and every SHA-256 manifest entry."""
    source = Path(path)
    if not source.is_file():
        raise ValueError("QA bundle does not exist.")
    if isinstance(maximum_uncompressed_bytes, bool) or not isinstance(maximum_uncompressed_bytes, int) or maximum_uncompressed_bytes <= 0:
        raise ValueError("maximum_uncompressed_bytes must be a positive integer.")
    warnings: list[str] = []
    verified: list[str] = []
    try:
        with zipfile.ZipFile(source) as archive:
            names = archive.namelist()
            if len(names) != len(set(names)):
                warnings.append("qa_bundle_duplicate_member_names")
            total = sum(info.file_size for info in archive.infolist())
            if total > maximum_uncompressed_bytes:
                return QABundleVerification(False, len(names), (), ("qa_bundle_uncompressed_size_limit",))
            for name in names:
                normalized = Path(name)
                if normalized.is_absolute() or ".." in normalized.parts or "\\\\" in name:
                    warnings.append("qa_bundle_unsafe_member_path")
            if archive.testzip() is not None:
                warnings.append("qa_bundle_crc_failure")
            if "checksums.sha256" not in names:
                warnings.append("qa_bundle_checksum_manifest_missing")
            else:
                manifest = archive.read("checksums.sha256").decode("utf-8", errors="replace")
                for line in manifest.splitlines():
                    match = re.fullmatch(r"([0-9a-fA-F]{64})\s+\*?(.+)", line)
                    if not match:
                        warnings.append("qa_bundle_checksum_manifest_invalid")
                        continue
                    expected, member = match.groups()
                    if member not in names:
                        warnings.append("qa_bundle_checksum_member_missing")
                        continue
                    actual = sha256(archive.read(member)).hexdigest()
                    if actual.lower() != expected.lower():
                        warnings.append("qa_bundle_checksum_mismatch")
                    else:
                        verified.append(member)
    except (zipfile.BadZipFile, OSError):
        return QABundleVerification(False, 0, (), ("qa_bundle_invalid_zip",))
    return QABundleVerification(not warnings and bool(verified), len(names), tuple(verified), tuple(dict.fromkeys(warnings)))


def analyze_layer_statistics(path: str | Path) -> tuple[LayerStatistics, ...]:
    """Count motion and extrusion commands between explicit layer markers."""
    source = Path(path)
    if not source.is_file() or source.stat().st_size == 0:
        raise ValueError("G-code artifact is missing or empty.")
    records: list[dict[str, object]] = []
    current: dict[str, object] | None = None
    for raw in source.read_text(encoding="utf-8", errors="replace").splitlines():
        line = raw.strip()
        upper = line.upper()
        if upper.startswith(";LAYER:") or upper.startswith(";LAYER_CHANGE"):
            current = {"z": None, "motion": 0, "extrusion": 0}
            records.append(current)
        code = line.split(";", 1)[0].strip()
        match = re.match(r"^(?:N\d+\s+)?G(?:0|1)\b(.*)", code, re.I)
        if match and current is not None:
            current["motion"] = int(current["motion"]) + 1
            params = dict((key.upper(), value) for key, value in re.findall(r"([A-Za-z])([-+]?[0-9]*\.?[0-9]+)", match.group(1)))
            if "E" in params and float(params["E"]) > 0:
                current["extrusion"] = int(current["extrusion"]) + 1
            if "Z" in params:
                current["z"] = float(params["Z"])
    return tuple(
        LayerStatistics(index, record["z"], int(record["motion"]), int(record["extrusion"]))
        for index, record in enumerate(records)
    )
