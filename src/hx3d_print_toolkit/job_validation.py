"""Unified read-only validation for print settings and financial results."""
from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Mapping

from .profiles import FilamentProfile, PrinterProfile, SlicerConfig
from .validation import (
    ValidationFinding,
    ValidationReport,
    validate_cost_assumptions,
    validate_cost_breakdown,
    validate_print_configuration,
)


@dataclass(frozen=True)
class PrintJobValidationReport:
    """Combined configuration, assumptions, and cost-integrity checks."""

    configuration: ValidationReport
    assumptions: ValidationReport
    cost_integrity: ValidationReport

    @property
    def findings(self) -> tuple[ValidationFinding, ...]:
        return (
            self.configuration.findings
            + self.assumptions.findings
            + self.cost_integrity.findings
        )

    @property
    def blocks_calculation(self) -> bool:
        return any(item.blocks_calculation for item in self.findings)

    @property
    def critical_count(self) -> int:
        return sum(item.severity == "critical" for item in self.findings)

    @property
    def warning_count(self) -> int:
        return sum(item.severity == "warning" for item in self.findings)

    @property
    def info_count(self) -> int:
        return sum(item.severity == "info" for item in self.findings)

    @property
    def status(self) -> str:
        if self.blocks_calculation:
            return "blocked"
        if self.warning_count:
            return "warning"
        return "passed"

    def to_dict(self) -> dict[str, Any]:
        return {
            "status": self.status,
            "blocks_calculation": self.blocks_calculation,
            "critical_count": self.critical_count,
            "warning_count": self.warning_count,
            "info_count": self.info_count,
            "finding_count": len(self.findings),
            "configuration": self.configuration.to_dict(),
            "assumptions": self.assumptions.to_dict(),
            "cost_integrity": self.cost_integrity.to_dict(),
            "findings": [item.to_dict() for item in self.findings],
        }


def validate_print_job(
    *,
    printer: PrinterProfile | None = None,
    filament: FilamentProfile | None = None,
    config: SlicerConfig | None = None,
    layer_height_mm: float | None = None,
    nozzle_temperature_c: float | None = None,
    bed_temperature_c: float | None = None,
    build_volume_mm: tuple[float, float, float] | None = None,
    cost_assumptions: Mapping[str, Any] | None = None,
    cost_report: object | None = None,
    allow_builtin_heuristics: bool = True,
) -> PrintJobValidationReport:
    """Run all applicable print-setting and financial checks in one call.

    Checks use only supplied profiles, declared assumptions, and the provided
    cost report. Missing values are not guessed. An empty subreport means
    there was no corresponding input to inspect, not that the item was certified.
    """
    configuration = validate_print_configuration(
        printer=printer,
        filament=filament,
        config=config,
        layer_height_mm=layer_height_mm,
        nozzle_temperature_c=nozzle_temperature_c,
        bed_temperature_c=bed_temperature_c,
        build_volume_mm=build_volume_mm,
        allow_builtin_heuristics=allow_builtin_heuristics,
    )
    assumptions = (
        validate_cost_assumptions(cost_assumptions)
        if cost_assumptions is not None
        else ValidationReport()
    )
    cost_integrity = (
        validate_cost_breakdown(cost_report)
        if cost_report is not None
        else ValidationReport()
    )
    return PrintJobValidationReport(configuration, assumptions, cost_integrity)
