"""Rule-based G-code diagnostics; findings are hints, not print guarantees."""

from dataclasses import dataclass
import math

from .gcode import GCodeAnalysis, analyze_gcode


@dataclass(frozen=True)
class GCodeFinding:
    code: str
    severity: str
    message: str
    measured_value: float | int | None = None
    threshold: float | int | None = None

    def to_dict(self) -> dict[str, object]:
        return {
            "code": self.code,
            "severity": self.severity,
            "message": self.message,
            "measured_value": self.measured_value,
            "threshold": self.threshold,
        }


@dataclass(frozen=True)
class GCodeQualityReport:
    status: str
    findings: tuple[GCodeFinding, ...]
    analysis: GCodeAnalysis

    @property
    def warning_count(self) -> int:
        return sum(item.severity == "warning" for item in self.findings)

    @property
    def info_count(self) -> int:
        return sum(item.severity == "info" for item in self.findings)

    def to_dict(self) -> dict[str, object]:
        return {
            "status": self.status,
            "warning_count": self.warning_count,
            "info_count": self.info_count,
            "findings": [item.to_dict() for item in self.findings],
            "analysis": self.analysis.to_dict(),
        }


def _threshold(name: str, value: float) -> float:
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise ValueError(f"{name} must be a finite number.")
    try:
        result = float(value)
    except (OverflowError, ValueError):
        raise ValueError(f"{name} must be between 0 and 1.") from None
    if not math.isfinite(result) or not 0 <= result <= 1:
        raise ValueError(f"{name} must be between 0 and 1.")
    return result


def analyze_gcode_quality(
    data: str | bytes | bytearray | memoryview,
    *,
    max_retraction_to_extrusion_ratio: float = 0.5,
    max_travel_move_ratio: float = 0.95,
) -> GCodeQualityReport:
    """Run conservative structural checks over common FDM G-code.

    A warning means that an application or operator may want to inspect the
    file. It is not a prediction of print failure and does not replace slicing,
    previewing, machine compatibility checks, or physical inspection.
    """
    retraction_limit = _threshold(
        "max_retraction_to_extrusion_ratio",
        max_retraction_to_extrusion_ratio,
    )
    travel_limit = _threshold("max_travel_move_ratio", max_travel_move_ratio)
    analysis = analyze_gcode(data)
    findings: list[GCodeFinding] = []

    if analysis.extrusion_move_count == 0 or analysis.total_extrusion_length_mm <= 0:
        findings.append(GCodeFinding(
            "NO_EXTRUSION", "warning",
            "No positive filament extrusion was detected.",
            analysis.total_extrusion_length_mm, 0,
        ))
    if analysis.layer_count == 0:
        findings.append(GCodeFinding(
            "NO_LAYER_EVIDENCE", "info",
            "No layer markers or increasing positive Z levels were detected.",
            analysis.layer_count, 1,
        ))
    if analysis.max_z_height_mm <= 0:
        findings.append(GCodeFinding(
            "NO_POSITIVE_Z", "warning",
            "No positive Z height was detected; check whether the file contains a complete print.",
            analysis.max_z_height_mm, 0,
        ))
    if analysis.estimated_time_seconds is None:
        findings.append(GCodeFinding(
            "NO_SLICER_TIME", "info",
            "No recognized slicer time comment was found.",
        ))
    if analysis.total_extrusion_length_mm > 0:
        ratio = analysis.total_retraction_length_mm / analysis.total_extrusion_length_mm
        if ratio > retraction_limit:
            findings.append(GCodeFinding(
                "HIGH_RETRACTION_RATIO", "warning",
                "Retraction length is high relative to positive extrusion; inspect slicer settings and G-code.",
                ratio, retraction_limit,
            ))
    if analysis.movement_count > 0:
        ratio = analysis.travel_move_count / analysis.movement_count
        if ratio > travel_limit:
            findings.append(GCodeFinding(
                "HIGH_TRAVEL_MOVE_RATIO", "info",
                "Most linear moves are travel moves; verify that the file is a complete print rather than a partial or travel-only file.",
                ratio, travel_limit,
            ))

    status = "warning" if any(item.severity == "warning" for item in findings) else "ok"
    return GCodeQualityReport(status, tuple(findings), analysis)
