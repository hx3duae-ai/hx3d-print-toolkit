"""Read-only inspection and comparison of slicer configuration exports.

This module intentionally preserves raw setting values. It does not write
configuration files, infer unsupported semantics, or apply profiles to printers.
"""
from __future__ import annotations

from dataclasses import dataclass
import json
import math
import re
from typing import Any, Iterable, Mapping


@dataclass(frozen=True)
class ConfigFinding:
    code: str
    severity: str
    message: str
    key: str | None = None

    def to_dict(self) -> dict[str, str | None]:
        return {"code": self.code, "severity": self.severity,
                "message": self.message, "key": self.key}


@dataclass(frozen=True)
class SlicerConfig:
    format: str
    settings: tuple[tuple[str, str], ...]
    sections: tuple[str, ...]
    findings: tuple[ConfigFinding, ...] = ()

    @property
    def setting_count(self) -> int:
        return len(self.settings)

    def get(self, key: str, default: str | None = None) -> str | None:
        wanted = _normalise_key(key)
        for name, value in reversed(self.settings):
            if _normalise_key(name) == wanted:
                return value
        return default

    def to_dict(self) -> dict[str, Any]:
        return {
            "format": self.format,
            "setting_count": self.setting_count,
            "sections": list(self.sections),
            "settings": dict(self.settings),
            "findings": [item.to_dict() for item in self.findings],
        }


@dataclass(frozen=True)
class ConfigDifference:
    key: str
    left_value: str | None
    right_value: str | None
    kind: str

    def to_dict(self) -> dict[str, str | None]:
        return {"key": self.key, "left_value": self.left_value,
                "right_value": self.right_value, "kind": self.kind}


@dataclass(frozen=True)
class ConfigComparison:
    left_format: str
    right_format: str
    differences: tuple[ConfigDifference, ...]

    @property
    def conflict_count(self) -> int:
        return sum(item.kind == "different" for item in self.differences)

    @property
    def missing_count(self) -> int:
        return sum(item.kind != "different" for item in self.differences)

    def to_dict(self) -> dict[str, Any]:
        return {"left_format": self.left_format, "right_format": self.right_format,
                "conflict_count": self.conflict_count,
                "missing_count": self.missing_count,
                "differences": [item.to_dict() for item in self.differences]}


@dataclass(frozen=True)
class PrinterProfile:
    name: str | None
    model: str | None
    nozzle_diameter_mm: float | None
    filament_diameter_mm: float | None
    bed_size_mm: tuple[float, ...] | None
    max_print_height_mm: float | None
    source_format: str

    def to_dict(self) -> dict[str, Any]:
        return {"name": self.name, "model": self.model,
                "nozzle_diameter_mm": self.nozzle_diameter_mm,
                "filament_diameter_mm": self.filament_diameter_mm,
                "bed_size_mm": list(self.bed_size_mm) if self.bed_size_mm else None,
                "max_print_height_mm": self.max_print_height_mm,
                "source_format": self.source_format}


@dataclass(frozen=True)
class FilamentProfile:
    name: str | None
    material_type: str | None
    diameter_mm: float | None
    nozzle_temperature_c: tuple[float, ...] | None
    bed_temperature_c: tuple[float, ...] | None
    density_g_cm3: float | None
    source_format: str

    def to_dict(self) -> dict[str, Any]:
        return {"name": self.name, "material_type": self.material_type,
                "diameter_mm": self.diameter_mm,
                "nozzle_temperature_c": list(self.nozzle_temperature_c) if self.nozzle_temperature_c else None,
                "bed_temperature_c": list(self.bed_temperature_c) if self.bed_temperature_c else None,
                "density_g_cm3": self.density_g_cm3,
                "source_format": self.source_format}


def _normalise_key(key: str) -> str:
    return re.sub(r"[^a-z0-9]+", "_", key.strip().lower()).strip("_")


def _json_scalar(value: Any) -> str:
    if isinstance(value, (dict, list)):
        return json.dumps(value, ensure_ascii=False, separators=(",", ":"), sort_keys=True)
    if value is None:
        return "null"
    if isinstance(value, bool):
        return "true" if value else "false"
    return str(value)


def _flatten_json(value: Any, prefix: str = "") -> list[tuple[str, str]]:
    rows: list[tuple[str, str]] = []
    if isinstance(value, dict):
        for key, child in value.items():
            name = f"{prefix}.{key}" if prefix else str(key)
            if isinstance(child, dict):
                rows.extend(_flatten_json(child, name))
            else:
                rows.append((name, _json_scalar(child)))
    else:
        raise ValueError("JSON configuration must have an object at its root.")
    return rows


def parse_slicer_config(data: str | bytes, *, format: str = "auto",
                        max_bytes: int = 2_000_000) -> SlicerConfig:
    """Parse a JSON profile export or INI-style slicer config without modifying it.

    INI syntax supports section headers and key=value entries. Duplicate keys
    are retained (last value wins in get()) and reported as findings.
    """
    if isinstance(data, bytes):
        if len(data) > max_bytes:
            raise ValueError("Configuration is too large to inspect.")
        try:
            text = data.decode("utf-8-sig")
        except UnicodeDecodeError:
            raise ValueError("Configuration must be UTF-8 text.") from None
    elif isinstance(data, str):
        text = data.lstrip("\ufeff")
        if len(text.encode("utf-8")) > max_bytes:
            raise ValueError("Configuration is too large to inspect.")
    else:
        raise ValueError("data must be text or bytes.")
    if not isinstance(format, str) or format.lower() not in {"auto", "json", "ini", "bambu", "orca", "prusa"}:
        raise ValueError("format must be auto, json, ini, bambu, orca, or prusa.")

    selected = format.lower()
    if selected == "auto":
        selected = "json" if text.lstrip().startswith("{") else "ini"
    if selected in {"bambu", "orca", "prusa"}:
        selected_format = selected
        parser_kind = "json" if selected == "bambu" and text.lstrip().startswith("{") else "ini"
    else:
        selected_format = selected
        parser_kind = selected

    findings: list[ConfigFinding] = []
    sections: list[str] = []
    settings: list[tuple[str, str]] = []
    if parser_kind == "json":
        try:
            parsed = json.loads(text)
        except (json.JSONDecodeError, RecursionError):
            raise ValueError("Invalid JSON configuration.") from None
        settings = _flatten_json(parsed)
        if not settings:
            findings.append(ConfigFinding("EMPTY_CONFIG", "info", "No scalar settings were found."))
    else:
        current = ""
        seen: set[tuple[str, str]] = set()
        for line_number, raw in enumerate(text.splitlines(), 1):
            line = raw.strip()
            if not line or line.startswith(("#", ";")):
                continue
            if line.startswith("[") and line.endswith("]"):
                current = line[1:-1].strip()
                if not current:
                    findings.append(ConfigFinding("EMPTY_SECTION", "warning",
                                                   f"Empty section header on line {line_number}."))
                elif current not in sections:
                    sections.append(current)
                continue
            if "=" not in line:
                findings.append(ConfigFinding("UNPARSED_LINE", "warning",
                                               f"Could not parse line {line_number}."))
                continue
            key, value = line.split("=", 1)
            key = key.strip()
            if not key:
                findings.append(ConfigFinding("EMPTY_KEY", "warning",
                                               f"Empty setting name on line {line_number}."))
                continue
            full_key = f"{current}.{key}" if current else key
            identity = (current.lower(), key.lower())
            if identity in seen:
                findings.append(ConfigFinding("DUPLICATE_KEY", "warning",
                                               f"Setting '{full_key}' appears more than once.", full_key))
            seen.add(identity)
            settings.append((full_key, value.strip()))
        if not settings:
            findings.append(ConfigFinding("EMPTY_CONFIG", "info", "No settings were parsed."))

    return SlicerConfig(selected_format, tuple(settings), tuple(sections), tuple(findings))


def compare_slicer_configs(left: SlicerConfig, right: SlicerConfig) -> ConfigComparison:
    """Compare matching keys, preserving raw values and reporting missing keys."""
    if not isinstance(left, SlicerConfig) or not isinstance(right, SlicerConfig):
        raise ValueError("left and right must be SlicerConfig instances.")
    a = {_normalise_key(k): (k, v) for k, v in left.settings}
    b = {_normalise_key(k): (k, v) for k, v in right.settings}
    differences: list[ConfigDifference] = []
    for normal in sorted(set(a) | set(b)):
        if normal not in a:
            key, value = b[normal]
            differences.append(ConfigDifference(key, None, value, "left_missing"))
        elif normal not in b:
            key, value = a[normal]
            differences.append(ConfigDifference(key, value, None, "right_missing"))
        else:
            key_a, value_a = a[normal]
            key_b, value_b = b[normal]
            if value_a.strip().casefold() != value_b.strip().casefold():
                differences.append(ConfigDifference(key_a or key_b, value_a, value_b, "different"))
    return ConfigComparison(left.format, right.format, tuple(differences))


def _lookup(config: SlicerConfig, *keys: str) -> str | None:
    for key in keys:
        value = config.get(key)
        if value is not None:
            return value
    # Slicer INI exports commonly place generic keys inside named sections.
    suffixes = tuple("." + _normalise_key(key) for key in keys)
    for name, value in reversed(config.settings):
        normal = _normalise_key(name)
        if any(normal.endswith(suffix) for suffix in suffixes):
            return value
    return None


def _bed_dimensions(config: SlicerConfig) -> tuple[float, ...] | None:
    shape = _lookup(config, "bed_shape", "printable_area")
    if shape:
        pairs = re.findall(r"([-+]?(?:\d+(?:\.\d*)?|\.\d+))\s*[xX]\s*([-+]?(?:\d+(?:\.\d*)?|\.\d+))", shape)
        if pairs:
            xs = [float(pair[0]) for pair in pairs]
            ys = [float(pair[1]) for pair in pairs]
            width, depth = max(xs) - min(xs), max(ys) - min(ys)
            if math.isfinite(width) and math.isfinite(depth) and width > 0 and depth > 0:
                return (width, depth)
    return _number_list(_lookup(config, "bed_size", "machine_bed_size"))


def _number(value: str | None, field: str) -> float | None:
    if value is None:
        return None
    match = re.match(r"^\s*([-+]?(?:\d+(?:\.\d*)?|\.\d+)(?:[eE][-+]?\d+)?)", value)
    if not match:
        return None
    try:
        result = float(match.group(1))
    except (ValueError, OverflowError):
        return None
    return result if math.isfinite(result) and result > 0 else None


def _number_list(value: str | None) -> tuple[float, ...] | None:
    if value is None:
        return None
    pieces = re.findall(r"[-+]?(?:\d+(?:\.\d*)?|\.\d+)(?:[eE][-+]?\d+)?", value)
    numbers: list[float] = []
    for piece in pieces:
        try:
            number = float(piece)
        except (ValueError, OverflowError):
            return None
        if not math.isfinite(number) or number <= 0:
            return None
        numbers.append(number)
    return tuple(numbers) if numbers else None


def extract_printer_profile(config: SlicerConfig) -> PrinterProfile:
    """Extract a conservative subset of common printer fields; unknowns stay raw."""
    if not isinstance(config, SlicerConfig):
        raise ValueError("config must be a SlicerConfig.")
    bed = _bed_dimensions(config)
    return PrinterProfile(
        name=_lookup(config, "name", "printer_settings_id", "printer_name"),
        model=_lookup(config, "printer_model", "model", "printer_model_id"),
        nozzle_diameter_mm=_number(_lookup(config, "nozzle_diameter", "nozzle_diameter[0]", "machine_nozzle_size"), "nozzle"),
        filament_diameter_mm=_number(_lookup(config, "filament_diameter", "filament_diameter[0]"), "filament"),
        bed_size_mm=bed,
        max_print_height_mm=_number(_lookup(config, "max_print_height", "machine_max_height", "printable_height"), "height"),
        source_format=config.format,
    )


def extract_filament_profile(config: SlicerConfig) -> FilamentProfile:
    """Extract common material settings without assuming missing physical properties."""
    if not isinstance(config, SlicerConfig):
        raise ValueError("config must be a SlicerConfig.")
    return FilamentProfile(
        name=_lookup(config, "name", "filament_settings_id", "filament_name"),
        material_type=_lookup(config, "filament_type", "material", "filament_material"),
        diameter_mm=_number(_lookup(config, "filament_diameter", "diameter"), "diameter"),
        nozzle_temperature_c=_number_list(_lookup(config, "nozzle_temperature", "nozzle_temperature_range", "temperature")),
        bed_temperature_c=_number_list(_lookup(config, "hot_plate_temp", "bed_temperature", "bed_temperature_range", "hot_plate_temp_initial_layer")),
        density_g_cm3=_number(_lookup(config, "filament_density", "density"), "density"),
        source_format=config.format,
    )
