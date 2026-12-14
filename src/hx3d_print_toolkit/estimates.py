"""Compare slicer estimates with values extracted from G-code."""
from __future__ import annotations

from dataclasses import dataclass
import math

from .gcode import GCodeAnalysis


@dataclass(frozen=True)
class EstimateDifference:
    metric: str
    slicer_value: float
    analyzed_value: float
    difference: float
    difference_percent: float | None
    within_tolerance: bool

    def to_dict(self) -> dict[str, str | float | bool | None]:
        return {
            "metric": self.metric,
            "slicer_value": self.slicer_value,
            "analyzed_value": self.analyzed_value,
            "difference": self.difference,
            "difference_percent": self.difference_percent,
            "within_tolerance": self.within_tolerance,
        }


@dataclass(frozen=True)
class PrintEstimateComparison:
    filament: EstimateDifference | None
    time: EstimateDifference | None
    tolerance_percent: float

    @property
    def mismatch_count(self) -> int:
        return sum(
            item is not None and not item.within_tolerance
            for item in (self.filament, self.time)
        )

    @property
    def status(self) -> str:
        return "warning" if self.mismatch_count else "passed"

    def to_dict(self) -> dict[str, object]:
        return {
            "status": self.status,
            "mismatch_count": self.mismatch_count,
            "tolerance_percent": self.tolerance_percent,
            "filament": None if self.filament is None else self.filament.to_dict(),
            "time": None if self.time is None else self.time.to_dict(),
        }


def _valid_non_negative(name: str, value: float) -> float:
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise ValueError(f"{name} must be a finite non-negative number.")
    try:
        result = float(value)
    except (TypeError, ValueError, OverflowError):
        raise ValueError(f"{name} must be a finite non-negative number.") from None
    if not math.isfinite(result) or result < 0:
        raise ValueError(f"{name} must be a finite non-negative number.")
    return result


def _difference(metric: str, slicer: float, analyzed: float, tolerance: float) -> EstimateDifference:
    delta = analyzed - slicer
    percent = None if slicer == 0 else abs(delta) / slicer * 100
    return EstimateDifference(
        metric=metric,
        slicer_value=slicer,
        analyzed_value=analyzed,
        difference=delta,
        difference_percent=percent,
        within_tolerance=(delta == 0 if slicer == 0 else abs(delta) <= slicer * tolerance / 100),
    )


def compare_print_estimates(
    analysis: GCodeAnalysis,
    *,
    slicer_filament_grams: float | None = None,
    slicer_time_seconds: float | None = None,
    tolerance_percent: float = 5,
) -> PrintEstimateComparison:
    """Compare supplied slicer estimates with G-code-derived values.

    Filament comparison is available only when G-code analysis contains a
    mass estimate (which requires caller-supplied density). Time comparison
    is available only when recognized slicer time metadata exists in G-code.
    This is a consistency check, not a firmware-accurate simulation.
    """
    if not isinstance(analysis, GCodeAnalysis):
        raise ValueError("analysis must be a GCodeAnalysis.")
    tolerance = _valid_non_negative("tolerance_percent", tolerance_percent)
    if tolerance > 1000:
        raise ValueError("tolerance_percent must not exceed 1000.")
    filament = None
    if slicer_filament_grams is not None:
        baseline = _valid_non_negative("slicer_filament_grams", slicer_filament_grams)
        if analysis.filament_mass_grams is not None:
            filament = _difference("filament_grams", baseline, analysis.filament_mass_grams, tolerance)
    time = None
    if slicer_time_seconds is not None:
        baseline = _valid_non_negative("slicer_time_seconds", slicer_time_seconds)
        if analysis.estimated_time_seconds is not None:
            time = _difference("time_seconds", baseline, analysis.estimated_time_seconds, tolerance)
    return PrintEstimateComparison(filament, time, tolerance)
