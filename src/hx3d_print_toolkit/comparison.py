"""Compare the estimated cost of one G-code job across printer profiles."""

from collections.abc import Iterable
from dataclasses import dataclass
import math

from .gcode import GCodeCostReport, calculate_print_cost_from_gcode


@dataclass(frozen=True)
class PrinterCostProfile:
    """Printer and operating assumptions used for a like-for-like comparison."""

    name: str
    printer_power_watts: float
    electricity_price_per_kwh: float
    filament_price_per_kg: float
    filament_density_g_cm3: float
    filament_diameter_mm: float = 1.75
    filament_waste_percent: float = 0.0
    print_hours: float | None = None
    machine_cost_per_hour: float = 0.0
    labor_minutes: float = 0.0
    labor_rate_per_hour: float = 0.0
    other_costs: float = 0.0
    markup_percent: float = 0.0
    profit_margin_percent: float | None = None
    tax_percent: float = 0.0
    quantity: int = 1


@dataclass(frozen=True)
class PrinterCostComparisonItem:
    rank: int
    printer_name: str
    report: GCodeCostReport
    difference_from_cheapest: float
    savings_vs_most_expensive: float

    def to_dict(self) -> dict[str, object]:
        return {
            "rank": self.rank,
            "printer_name": self.printer_name,
            "difference_from_cheapest": self.difference_from_cheapest,
            "savings_vs_most_expensive": self.savings_vs_most_expensive,
            "report": self.report.to_dict(),
        }


@dataclass(frozen=True)
class PrinterCostComparison:
    items: tuple[PrinterCostComparisonItem, ...]
    cheapest_printer: str
    most_expensive_printer: str
    lowest_customer_total: float
    highest_customer_total: float

    def to_dict(self) -> dict[str, object]:
        return {
            "cheapest_printer": self.cheapest_printer,
            "most_expensive_printer": self.most_expensive_printer,
            "lowest_customer_total": self.lowest_customer_total,
            "highest_customer_total": self.highest_customer_total,
            "items": [item.to_dict() for item in self.items],
        }


def compare_gcode_costs(
    data: str | bytes | bytearray | memoryview,
    *,
    printers: Iterable[PrinterCostProfile],
) -> PrinterCostComparison:
    """Price the same G-code job on multiple printers and rank the results.

    Each profile supplies printer power, electricity tariff, material price
    and density, plus optional machine, labor, waste, and pricing assumptions.
    Slicer time is used unless a profile supplies print_hours. This compares
    costs only; it does not validate printer/G-code compatibility or retime
    the job for different machines.
    """
    if isinstance(printers, (str, bytes, bytearray)):
        raise ValueError("printers must be an iterable of PrinterCostProfile values.")
    try:
        profiles = tuple(printers)
    except TypeError:
        raise ValueError("printers must be an iterable of PrinterCostProfile values.") from None

    if not 2 <= len(profiles) <= 100:
        raise ValueError("Provide between 2 and 100 printer profiles.")

    names: set[str] = set()
    priced: list[tuple[str, GCodeCostReport]] = []
    for index, profile in enumerate(profiles):
        if not isinstance(profile, PrinterCostProfile):
            raise ValueError(f"printers[{index}] must be a PrinterCostProfile.")
        if not isinstance(profile.name, str) or not profile.name.strip():
            raise ValueError(f"printers[{index}].name must not be empty.")
        normalized_name = profile.name.strip().casefold()
        if normalized_name in names:
            raise ValueError("Printer profile names must be unique.")
        names.add(normalized_name)

        report = calculate_print_cost_from_gcode(
            data,
            filament_price_per_kg=profile.filament_price_per_kg,
            printer_power_watts=profile.printer_power_watts,
            electricity_price_per_kwh=profile.electricity_price_per_kwh,
            filament_density_g_cm3=profile.filament_density_g_cm3,
            print_hours=profile.print_hours,
            filament_diameter_mm=profile.filament_diameter_mm,
            labor_minutes=profile.labor_minutes,
            labor_rate_per_hour=profile.labor_rate_per_hour,
            other_costs=profile.other_costs,
            markup_percent=profile.markup_percent,
            machine_cost_per_hour=profile.machine_cost_per_hour,
            quantity=profile.quantity,
            profit_margin_percent=profile.profit_margin_percent,
            tax_percent=profile.tax_percent,
            filament_waste_percent=profile.filament_waste_percent,
        )
        priced.append((profile.name.strip(), report))

    priced.sort(key=lambda pair: (pair[1].cost.customer_total, pair[0].casefold()))
    lowest = priced[0][1].cost.customer_total
    highest = priced[-1][1].cost.customer_total
    if not math.isfinite(lowest) or not math.isfinite(highest):
        raise ValueError("Printer comparison totals must be finite.")

    items = tuple(
        PrinterCostComparisonItem(
            rank=index + 1,
            printer_name=name,
            report=report,
            difference_from_cheapest=report.cost.customer_total - lowest,
            savings_vs_most_expensive=highest - report.cost.customer_total,
        )
        for index, (name, report) in enumerate(priced)
    )
    return PrinterCostComparison(
        items=items,
        cheapest_printer=items[0].printer_name,
        most_expensive_printer=items[-1].printer_name,
        lowest_customer_total=lowest,
        highest_customer_total=highest,
    )
