"""Dependency-free G-code inspection for common FDM printer workflows."""

from dataclasses import dataclass
import math
from pathlib import Path
import re
from collections.abc import Mapping


MAX_GCODE_BYTES = 128 * 1024 * 1024
_NUMBER = re.compile(r"([A-Za-z])([-+]?(?:\d+(?:\.\d*)?|\.\d+)(?:[eE][-+]?\d+)?)")
_TIME_PATTERNS = (
    re.compile(r";\s*TIME\s*:\s*(\d+(?:\.\d+)?)", re.IGNORECASE),
    re.compile(r";\s*estimated printing time\s*\([^)]*\)\s*=\s*(\d+)\s*h\s*(\d+)\s*m\s*(\d+)\s*s", re.IGNORECASE),
)


@dataclass(frozen=True)
class GCodeToolUsage:
    tool: int
    extrusion_length_mm: float
    retraction_length_mm: float
    net_extrusion_length_mm: float
    extrusion_move_count: int

    def to_dict(self) -> dict[str, int | float]:
        return {
            "tool": self.tool,
            "extrusion_length_mm": self.extrusion_length_mm,
            "retraction_length_mm": self.retraction_length_mm,
            "net_extrusion_length_mm": self.net_extrusion_length_mm,
            "extrusion_move_count": self.extrusion_move_count,
        }


@dataclass(frozen=True)
class GCodeToolMaterial:
    """Material profile assigned to one G-code tool number."""

    name: str
    price_per_kg: float
    density_g_cm3: float
    filament_diameter_mm: float = 1.75
    waste_percent: float = 0.0


@dataclass(frozen=True)
class GCodeAnalysis:
    line_count: int
    command_count: int
    movement_count: int
    extrusion_move_count: int
    travel_move_count: int
    total_xy_distance_mm: float
    total_xyz_distance_mm: float
    total_extrusion_length_mm: float
    total_retraction_length_mm: float
    net_extrusion_length_mm: float
    filament_diameter_mm: float
    filament_volume_mm3: float
    filament_mass_grams: float | None
    layer_count: int
    max_z_height_mm: float
    estimated_time_seconds: float | None
    tools: tuple[GCodeToolUsage, ...]
    command_counts: tuple[tuple[str, int], ...]

    def to_dict(self) -> dict[str, object]:
        """Return a JSON-friendly G-code report."""
        return {
            "line_count": self.line_count,
            "command_count": self.command_count,
            "movement_count": self.movement_count,
            "extrusion_move_count": self.extrusion_move_count,
            "travel_move_count": self.travel_move_count,
            "total_xy_distance_mm": self.total_xy_distance_mm,
            "total_xyz_distance_mm": self.total_xyz_distance_mm,
            "total_extrusion_length_mm": self.total_extrusion_length_mm,
            "total_retraction_length_mm": self.total_retraction_length_mm,
            "net_extrusion_length_mm": self.net_extrusion_length_mm,
            "filament_diameter_mm": self.filament_diameter_mm,
            "filament_volume_mm3": self.filament_volume_mm3,
            "filament_mass_grams": self.filament_mass_grams,
            "layer_count": self.layer_count,
            "max_z_height_mm": self.max_z_height_mm,
            "estimated_time_seconds": self.estimated_time_seconds,
            "tools": [tool.to_dict() for tool in self.tools],
            "command_counts": dict(self.command_counts),
        }


@dataclass(frozen=True)
class GCodeCostReport:
    analysis: GCodeAnalysis
    cost: object

    def to_dict(self) -> dict[str, object]:
        """Return geometry and cost data in one JSON-friendly report."""
        return {
            "gcode": self.analysis.to_dict(),
            "cost": self.cost.to_dict(),
        }


@dataclass(frozen=True)
class GCodeMultiMaterialCostReport:
    analysis: GCodeAnalysis
    materials: object
    cost: object

    def to_dict(self) -> dict[str, object]:
        """Return G-code, per-tool material, and full price reports."""
        return {
            "gcode": self.analysis.to_dict(),
            "materials": self.materials.to_dict(),
            "cost": self.cost.to_dict(),
        }


def _finite(value: float, name: str) -> float:
    if not math.isfinite(value):
        raise ValueError(f"{name} is too large or non-finite to analyze safely.")
    return value


def _distance(dx: float, dy: float, dz: float) -> float:
    return _finite(math.hypot(dx, dy, dz), "movement distance")


def _parse_time(comment: str) -> float | None:
    match = _TIME_PATTERNS[0].search(comment)
    if match:
        return float(match.group(1))
    match = _TIME_PATTERNS[1].search(comment)
    if match:
        hours, minutes, seconds = (int(value) for value in match.groups())
        return float(hours * 3600 + minutes * 60 + seconds)
    return None


def analyze_gcode(
    data: str | bytes | bytearray | memoryview,
    *,
    filament_diameter_mm: float = 1.75,
    filament_density_g_cm3: float | None = None,
) -> GCodeAnalysis:
    """Inspect common G0/G1, G20/G21, G90/G91, M82/M83 and G92 commands.

    The parser tracks XYZ movement and per-tool E positions. It reports
    positive extrusion and retraction separately. It does not simulate firmware,
    acceleration, pressure advance, volumetric extrusion, tool offsets, or
    slicer-specific macros. A time value is reported only when a recognized
    slicer comment provides one.
    """
    if isinstance(data, str):
        raw_size = len(data.encode("utf-8"))
        text = data
    elif isinstance(data, (bytes, bytearray, memoryview)):
        raw = bytes(data)
        raw_size = len(raw)
        try:
            text = raw.decode("utf-8-sig")
        except UnicodeDecodeError:
            raise ValueError("G-code data must be valid UTF-8 text.") from None
    else:
        raise ValueError("data must be text or bytes.")

    if raw_size > MAX_GCODE_BYTES:
        raise ValueError("G-code file is too large to inspect safely.")

    try:
        diameter = float(filament_diameter_mm)
    except (TypeError, ValueError, OverflowError):
        raise ValueError("filament_diameter_mm must be a finite positive number.") from None
    if not math.isfinite(diameter) or diameter <= 0:
        raise ValueError("filament_diameter_mm must be finite and greater than zero.")

    density: float | None = None
    if filament_density_g_cm3 is not None:
        try:
            density = float(filament_density_g_cm3)
        except (TypeError, ValueError, OverflowError):
            raise ValueError("filament_density_g_cm3 must be a finite positive number.") from None
        if not math.isfinite(density) or density <= 0:
            raise ValueError("filament_density_g_cm3 must be finite and greater than zero.")

    position = {"X": 0.0, "Y": 0.0, "Z": 0.0}
    e_positions: dict[int, float] = {0: 0.0}
    extrusion_by_tool: dict[int, float] = {0: 0.0}
    retraction_by_tool: dict[int, float] = {0: 0.0}
    extrusion_moves_by_tool: dict[int, int] = {0: 0}
    absolute_xyz = True
    absolute_e = True
    unit_scale = 1.0
    current_tool = 0
    line_count = 0
    command_count = 0
    movement_count = 0
    extrusion_move_count = 0
    travel_move_count = 0
    xy_distances: list[float] = []
    xyz_distances: list[float] = []
    command_counts: dict[str, int] = {}
    layer_markers: set[int] = set()
    max_z = 0.0
    last_time: float | None = None
    last_layer_z: float | None = None
    detected_layers = 0

    for raw_line in text.splitlines():
        line_count += 1
        line = raw_line.strip()
        if not line:
            continue

        comment = ""
        if ";" in line:
            line, comment = line.split(";", 1)
        if comment:
            layer_match = re.search(r"\bLAYER\s*:\s*(-?\d+)", comment, re.IGNORECASE)
            if layer_match:
                layer_markers.add(int(layer_match.group(1)))
            parsed_time = _parse_time(";" + comment)
            if parsed_time is not None:
                last_time = parsed_time

        line = line.split("(", 1)[0].strip()
        if not line:
            continue
        line = re.sub(r"\*\s*\d+\s*$", "", line).strip()
        line = re.sub(r"^N\d+\s+", "", line, flags=re.IGNORECASE)
        if not line:
            continue

        words = _NUMBER.findall(line.upper())
        if not words:
            continue
        values: dict[str, float] = {}
        command_letter, command_value = words[0]
        if command_letter not in ("G", "M", "T"):
            continue
        command = f"{command_letter}{int(float(command_value))}"
        command_count += 1
        command_counts[command] = command_counts.get(command, 0) + 1

        for letter, number in words[1:]:
            try:
                values[letter] = float(number)
            except ValueError:
                continue

        if command == "G20":
            unit_scale = 25.4
            continue
        if command == "G21":
            unit_scale = 1.0
            continue
        if command == "G90":
            absolute_xyz = True
            continue
        if command == "G91":
            absolute_xyz = False
            continue
        if command == "M82":
            absolute_e = True
            continue
        if command == "M83":
            absolute_e = False
            continue
        if command == "G92":
            for axis in ("X", "Y", "Z"):
                if axis in values:
                    position[axis] = values[axis] * unit_scale
            if "E" in values:
                e_positions[current_tool] = values["E"] * unit_scale
            continue
        if command_letter == "T":
            current_tool = int(float(command_value))
            if current_tool < 0:
                raise ValueError("G-code tool numbers cannot be negative.")
            e_positions.setdefault(current_tool, 0.0)
            extrusion_by_tool.setdefault(current_tool, 0.0)
            retraction_by_tool.setdefault(current_tool, 0.0)
            extrusion_moves_by_tool.setdefault(current_tool, 0)
            continue
        if command not in ("G0", "G1"):
            continue

        old_position = position.copy()
        for axis in ("X", "Y", "Z"):
            if axis not in values:
                continue
            coordinate = values[axis] * unit_scale
            position[axis] = coordinate if absolute_xyz else position[axis] + coordinate
            _finite(position[axis], f"{axis} position")

        dx = position["X"] - old_position["X"]
        dy = position["Y"] - old_position["Y"]
        dz = position["Z"] - old_position["Z"]
        xy_distance = _distance(dx, dy, 0.0)
        xyz_distance = _distance(dx, dy, dz)
        has_xyz = any(axis in values for axis in ("X", "Y", "Z"))
        delta_e = 0.0
        if "E" in values:
            e_value = values["E"] * unit_scale
            previous_e = e_positions.get(current_tool, 0.0)
            new_e = e_value if absolute_e else previous_e + e_value
            delta_e = new_e - previous_e
            e_positions[current_tool] = new_e
            _finite(new_e, "extruder position")

        if has_xyz:
            movement_count += 1
            xy_distances.append(xy_distance)
            xyz_distances.append(xyz_distance)
            if delta_e == 0:
                travel_move_count += 1

        if delta_e > 0:
            extrusion_move_count += 1
            extrusion_moves_by_tool[current_tool] += 1

            extrusion_by_tool[current_tool] += delta_e
            _finite(extrusion_by_tool[current_tool], "total extrusion")
        elif delta_e < 0:
            retraction_by_tool[current_tool] += abs(delta_e)
            _finite(retraction_by_tool[current_tool], "total retraction")

        max_z = max(max_z, position["Z"])
        if position["Z"] > 0 and (
            last_layer_z is None or position["Z"] > last_layer_z + 1e-6
        ):
            detected_layers += 1
            last_layer_z = position["Z"]

    try:
        total_extrusion = math.fsum(extrusion_by_tool.values())
        total_retraction = math.fsum(retraction_by_tool.values())
        total_xy = math.fsum(xy_distances)
        total_xyz = math.fsum(xyz_distances)
    except OverflowError:
        raise ValueError("G-code totals are too large to analyze safely.") from None
    _finite(total_extrusion, "total extrusion")
    _finite(total_retraction, "total retraction")
    _finite(total_xy, "total XY distance")
    _finite(total_xyz, "total XYZ distance")

    try:
        filament_area = math.pi * (diameter / 2) ** 2
    except OverflowError:
        raise ValueError("Filament cross-sectional area is too large.") from None
    _finite(filament_area, "filament cross-sectional area")
    volume = _finite(total_extrusion * filament_area, "filament volume")
    mass = None if density is None else _finite(volume * density / 1000, "filament mass")

    tools = tuple(
        GCodeToolUsage(
            tool=tool,
            extrusion_length_mm=extrusion_by_tool[tool],
            retraction_length_mm=retraction_by_tool[tool],
            net_extrusion_length_mm=extrusion_by_tool[tool] - retraction_by_tool[tool],
            extrusion_move_count=extrusion_moves_by_tool[tool],
        )
        for tool in sorted(extrusion_by_tool)
    )

    return GCodeAnalysis(
        line_count=line_count,
        command_count=command_count,
        movement_count=movement_count,
        extrusion_move_count=extrusion_move_count,
        travel_move_count=travel_move_count,
        total_xy_distance_mm=total_xy,
        total_xyz_distance_mm=total_xyz,
        total_extrusion_length_mm=total_extrusion,
        total_retraction_length_mm=total_retraction,
        net_extrusion_length_mm=total_extrusion - total_retraction,
        filament_diameter_mm=diameter,
        filament_volume_mm3=volume,
        filament_mass_grams=mass,
        layer_count=len(layer_markers) if layer_markers else detected_layers,
        max_z_height_mm=max_z,
        estimated_time_seconds=last_time,
        tools=tools,
        command_counts=tuple(sorted(command_counts.items())),
    )


def analyze_gcode_file(
    path: str | Path,
    *,
    filament_diameter_mm: float = 1.75,
    filament_density_g_cm3: float | None = None,
) -> GCodeAnalysis:
    """Read and inspect a G-code file from disk."""
    try:
        file_path = Path(path)
        size = file_path.stat().st_size
    except (OSError, TypeError, ValueError):
        raise ValueError("Unable to read the requested G-code file.") from None
    if size > MAX_GCODE_BYTES:
        raise ValueError("G-code file is too large to inspect safely.")
    try:
        data = file_path.read_bytes()
    except (OSError, TypeError, ValueError):
        raise ValueError("Unable to read the requested G-code file.") from None
    return analyze_gcode(
        data,
        filament_diameter_mm=filament_diameter_mm,
        filament_density_g_cm3=filament_density_g_cm3,
    )


def calculate_print_cost_from_gcode(
    data: str | bytes | bytearray | memoryview,
    *,
    filament_price_per_kg: float,
    printer_power_watts: float,
    electricity_price_per_kwh: float,
    filament_density_g_cm3: float,
    print_hours: float | None = None,
    filament_diameter_mm: float = 1.75,
    labor_minutes: float = 0,
    labor_rate_per_hour: float = 0,
    other_costs: float = 0,
    markup_percent: float = 0,
    machine_cost_per_hour: float = 0,
    quantity: int = 1,
    profit_margin_percent: float | None = None,
    tax_percent: float = 0,
    additional_material_cost: float = 0,
    filament_waste_percent: float = 0,
) -> GCodeCostReport:
    """Analyze G-code and feed estimated filament grams into the cost engine.

    The caller must supply the filament density for the actual material.
    When print_hours is omitted, a recognized slicer time comment is required.
    The result is an estimate based on G-code extrusion and caller-supplied
    material properties, not a firmware-exact prediction.
    """
    analysis = analyze_gcode(
        data,
        filament_diameter_mm=filament_diameter_mm,
        filament_density_g_cm3=filament_density_g_cm3,
    )
    duration_hours = print_hours
    if duration_hours is None:
        if analysis.estimated_time_seconds is None:
            raise ValueError(
                "print_hours is required when G-code has no recognized slicer time."
            )
        duration_hours = analysis.estimated_time_seconds / 3600

    from .cost import calculate_print_cost

    cost = calculate_print_cost(
        filament_grams=analysis.filament_mass_grams,
        filament_price_per_kg=filament_price_per_kg,
        print_hours=duration_hours,
        printer_power_watts=printer_power_watts,
        electricity_price_per_kwh=electricity_price_per_kwh,
        labor_minutes=labor_minutes,
        labor_rate_per_hour=labor_rate_per_hour,
        other_costs=other_costs,
        markup_percent=markup_percent,
        machine_cost_per_hour=machine_cost_per_hour,
        quantity=quantity,
        profit_margin_percent=profit_margin_percent,
        tax_percent=tax_percent,
        additional_material_cost=additional_material_cost,
        filament_waste_percent=filament_waste_percent,
    )
    return GCodeCostReport(analysis=analysis, cost=cost)


def calculate_multi_material_print_cost_from_gcode(
    data: str | bytes | bytearray | memoryview,
    *,
    tool_materials: Mapping[int, GCodeToolMaterial],
    printer_power_watts: float,
    electricity_price_per_kwh: float,
    print_hours: float | None = None,
    labor_minutes: float = 0,
    labor_rate_per_hour: float = 0,
    other_costs: float = 0,
    markup_percent: float = 0,
    machine_cost_per_hour: float = 0,
    quantity: int = 1,
    profit_margin_percent: float | None = None,
    tax_percent: float = 0,
) -> GCodeMultiMaterialCostReport:
    """Calculate per-tool filament costs from a multi-material G-code job.

    Every tool that extrudes material must have a GCodeToolMaterial profile.
    Each tool's filament diameter and density are used independently.
    """
    if not isinstance(tool_materials, Mapping) or not tool_materials:
        raise ValueError("tool_materials must be a non-empty mapping.")

    analysis = analyze_gcode(data)
    profiles: dict[int, GCodeToolMaterial] = {}
    for tool_number, profile in tool_materials.items():
        if isinstance(tool_number, bool) or not isinstance(tool_number, int) or tool_number < 0:
            raise ValueError("tool_materials keys must be non-negative integer tool numbers.")
        if not isinstance(profile, GCodeToolMaterial):
            raise ValueError(f"tool_materials[{tool_number}] must be a GCodeToolMaterial.")
        if not isinstance(profile.name, str) or not profile.name.strip():
            raise ValueError(f"tool_materials[{tool_number}].name must not be empty.")
        profiles[tool_number] = profile

    from .materials import FilamentMaterial, calculate_multi_material_cost
    material_lines = []
    for usage in analysis.tools:
        if usage.extrusion_length_mm <= 0:
            continue
        if usage.tool not in profiles:
            raise ValueError(f"Missing material profile for G-code tool {usage.tool}.")
        profile = profiles[usage.tool]
        try:
            diameter = _finite(float(profile.filament_diameter_mm), "filament diameter")
            density = _finite(float(profile.density_g_cm3), "filament density")
            price = _finite(float(profile.price_per_kg), "filament price")
            waste = _finite(float(profile.waste_percent), "filament waste percentage")
        except (TypeError, ValueError, OverflowError):
            raise ValueError(f"Invalid numeric material properties for G-code tool {usage.tool}.") from None
        if diameter <= 0 or density <= 0 or price < 0 or waste < 0:
            raise ValueError(f"Invalid material properties for G-code tool {usage.tool}.")
        try:
            area = _finite(math.pi * (diameter / 2) ** 2, "filament area")
        except OverflowError:
            raise ValueError(f"Filament diameter for G-code tool {usage.tool} is too large.") from None
        volume = _finite(usage.extrusion_length_mm * area, "tool filament volume")
        grams = _finite(volume * density / 1000, "tool filament mass")
        material_lines.append(
            FilamentMaterial(
                name=profile.name,
                filament_grams=grams,
                price_per_kg=price,
                waste_percent=waste,
            )
        )

    if not material_lines:
        raise ValueError("G-code contains no positive filament extrusion to price.")

    material_report = calculate_multi_material_cost(material_lines)
    duration_hours = print_hours
    if duration_hours is None:
        if analysis.estimated_time_seconds is None:
            raise ValueError(
                "print_hours is required when G-code has no recognized slicer time."
            )
        duration_hours = analysis.estimated_time_seconds / 3600

    from .cost import calculate_print_cost
    cost = calculate_print_cost(
        filament_grams=0,
        filament_price_per_kg=0,
        print_hours=duration_hours,
        printer_power_watts=printer_power_watts,
        electricity_price_per_kwh=electricity_price_per_kwh,
        labor_minutes=labor_minutes,
        labor_rate_per_hour=labor_rate_per_hour,
        other_costs=other_costs,
        markup_percent=markup_percent,
        machine_cost_per_hour=machine_cost_per_hour,
        quantity=quantity,
        profit_margin_percent=profit_margin_percent,
        tax_percent=tax_percent,
        additional_material_cost=material_report.total_material_cost,
    )
    return GCodeMultiMaterialCostReport(
        analysis=analysis,
        materials=material_report,
        cost=cost,
    )
