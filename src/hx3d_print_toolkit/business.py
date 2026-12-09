"""Small-business break-even and production-profit planning helpers."""

from dataclasses import dataclass
import math


def _amount(name: str, value: float) -> float:
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise ValueError(f"{name} must be a number.")
    try:
        result = float(value)
    except (OverflowError, ValueError):
        raise ValueError(f"{name} must be finite.") from None
    if not math.isfinite(result) or result < 0:
        raise ValueError(f"{name} must be finite and non-negative.")
    return result


def _quantity(value: int) -> int:
    if isinstance(value, bool) or not isinstance(value, int) or value < 0:
        raise ValueError("quantity must be a non-negative integer.")
    try:
        if not math.isfinite(float(value)):
            raise ValueError
    except OverflowError:
        raise ValueError("quantity is too large to calculate safely.") from None
    return value


@dataclass(frozen=True)
class BreakEvenReport:
    fixed_costs: float
    selling_price_per_item: float
    variable_cost_per_item: float
    contribution_per_item: float
    contribution_margin_percent: float
    break_even_quantity: int
    break_even_revenue: float

    def to_dict(self) -> dict[str, int | float]:
        return {
            "fixed_costs": self.fixed_costs,
            "selling_price_per_item": self.selling_price_per_item,
            "variable_cost_per_item": self.variable_cost_per_item,
            "contribution_per_item": self.contribution_per_item,
            "contribution_margin_percent": self.contribution_margin_percent,
            "break_even_quantity": self.break_even_quantity,
            "break_even_revenue": self.break_even_revenue,
        }


@dataclass(frozen=True)
class ProfitProjection:
    quantity: int
    revenue: float
    variable_costs: float
    fixed_costs: float
    total_costs: float
    profit: float
    profit_margin_percent: float

    def to_dict(self) -> dict[str, int | float]:
        return {
            "quantity": self.quantity,
            "revenue": self.revenue,
            "variable_costs": self.variable_costs,
            "fixed_costs": self.fixed_costs,
            "total_costs": self.total_costs,
            "profit": self.profit,
            "profit_margin_percent": self.profit_margin_percent,
        }


def calculate_break_even(
    *,
    fixed_costs: float,
    selling_price_per_item: float,
    variable_cost_per_item: float,
) -> BreakEvenReport:
    """Return the minimum whole-unit sales needed to cover fixed and variable costs.

    All monetary values must use the same currency. Variable cost per item
    should include all costs that change with each item; fixed costs should
    cover the period or batch being planned.
    """
    fixed = _amount("fixed_costs", fixed_costs)
    price = _amount("selling_price_per_item", selling_price_per_item)
    variable = _amount("variable_cost_per_item", variable_cost_per_item)
    contribution = price - variable
    if contribution <= 0:
        raise ValueError(
            "selling_price_per_item must exceed variable_cost_per_item."
        )
    ratio = contribution / price if price else 0.0
    units_needed = 0.0 if fixed == 0 else fixed / contribution
    if not math.isfinite(units_needed):
        raise ValueError("break_even_quantity is too large to calculate safely.")
    quantity = math.ceil(units_needed)
    revenue = quantity * price
    if not math.isfinite(revenue):
        raise ValueError("break_even_revenue is too large to calculate safely.")
    return BreakEvenReport(
        fixed_costs=fixed,
        selling_price_per_item=price,
        variable_cost_per_item=variable,
        contribution_per_item=contribution,
        contribution_margin_percent=ratio * 100,
        break_even_quantity=quantity,
        break_even_revenue=revenue,
    )


def project_profit(
    *,
    quantity: int,
    selling_price_per_item: float,
    variable_cost_per_item: float,
    fixed_costs: float = 0,
) -> ProfitProjection:
    """Project revenue, total costs, and profit for a planned unit quantity."""
    units = _quantity(quantity)
    price = _amount("selling_price_per_item", selling_price_per_item)
    variable = _amount("variable_cost_per_item", variable_cost_per_item)
    fixed = _amount("fixed_costs", fixed_costs)
    revenue = units * price
    variable_total = units * variable
    total_costs = variable_total + fixed
    profit = revenue - total_costs
    if not all(math.isfinite(value) for value in (
        revenue, variable_total, total_costs, profit
    )):
        raise ValueError("Profit projection is too large to calculate safely.")
    margin = 0.0 if revenue == 0 else profit / revenue * 100
    if not math.isfinite(margin):
        raise ValueError("profit_margin_percent is too large to calculate safely.")
    return ProfitProjection(
        quantity=units,
        revenue=revenue,
        variable_costs=variable_total,
        fixed_costs=fixed,
        total_costs=total_costs,
        profit=profit,
        profit_margin_percent=margin,
    )
