"""What-if pricing and volume scenarios for print businesses."""
from __future__ import annotations

from dataclasses import dataclass
import math


def _number(name: str, value: float) -> float:
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise ValueError(f"{name} must be a finite non-negative number.")
    try:
        result = float(value)
    except (TypeError, ValueError, OverflowError):
        raise ValueError(f"{name} must be finite and non-negative.") from None
    if not math.isfinite(result) or result < 0:
        raise ValueError(f"{name} must be finite and non-negative.")
    return result


def _positive_int(name: str, value: int) -> int:
    if isinstance(value, bool) or not isinstance(value, int) or value <= 0:
        raise ValueError(f"{name} must be a positive integer.")
    try:
        if not math.isfinite(float(value)):
            raise ValueError
    except OverflowError:
        raise ValueError(f"{name} is too large to calculate safely.") from None
    return value


@dataclass(frozen=True)
class PricingScenario:
    quantity: int
    selling_price_per_item: float
    revenue: float
    variable_costs: float
    fixed_costs: float
    payment_fee: float
    tax_amount: float
    total_business_cost: float
    profit: float
    profit_margin_percent: float
    break_even_quantity: int | None

    def to_dict(self) -> dict[str, int | float | None]:
        return {
            "quantity": self.quantity,
            "selling_price_per_item": self.selling_price_per_item,
            "revenue": self.revenue,
            "variable_costs": self.variable_costs,
            "fixed_costs": self.fixed_costs,
            "payment_fee": self.payment_fee,
            "tax_amount": self.tax_amount,
            "total_business_cost": self.total_business_cost,
            "profit": self.profit,
            "profit_margin_percent": self.profit_margin_percent,
            "break_even_quantity": self.break_even_quantity,
        }


@dataclass(frozen=True)
class PricingScenarioComparison:
    scenarios: tuple[PricingScenario, ...]
    best_profit_scenario_index: int
    best_margin_scenario_index: int

    def to_dict(self) -> dict[str, object]:
        return {
            "best_profit_scenario_index": self.best_profit_scenario_index,
            "best_margin_scenario_index": self.best_margin_scenario_index,
            "scenarios": [item.to_dict() for item in self.scenarios],
        }


def compare_pricing_scenarios(
    *,
    unit_variable_cost: float,
    quantities: tuple[int, ...] | list[int],
    selling_prices: tuple[float, ...] | list[float],
    fixed_costs: float = 0,
    payment_fee_percent: float = 0,
    tax_percent: float = 0,
) -> PricingScenarioComparison:
    """Compare a bounded grid of order quantities and selling prices.

    Tax is calculated for customer checkout totals but excluded from business
    revenue and profit. Payment fees are business costs on gross merchandise
    revenue. No currency conversion or rounding is performed.
    """
    unit_cost = _number("unit_variable_cost", unit_variable_cost)
    fixed = _number("fixed_costs", fixed_costs)
    fee_pct = _number("payment_fee_percent", payment_fee_percent)
    tax_pct = _number("tax_percent", tax_percent)
    if fee_pct > 1000 or tax_pct > 1000:
        raise ValueError("fee and tax percentages must not exceed 1000.")
    if isinstance(quantities, (str, bytes)) or isinstance(selling_prices, (str, bytes)):
        raise ValueError("quantities and selling_prices must be numeric sequences.")
    try:
        qs = tuple(quantities)
        prices = tuple(selling_prices)
    except TypeError:
        raise ValueError("quantities and selling_prices must be iterable.") from None
    if not qs or not prices:
        raise ValueError("at least one quantity and one selling price are required.")
    if len(qs) * len(prices) > 500:
        raise ValueError("scenario grid cannot exceed 500 combinations.")

    scenarios: list[PricingScenario] = []
    for quantity_value in qs:
        quantity = _positive_int("quantity", quantity_value)
        for price_value in prices:
            price = _number("selling_price", price_value)
            revenue = quantity * price
            variable = quantity * unit_cost
            fee = revenue * fee_pct / 100
            tax = revenue * tax_pct / 100
            total_cost = variable + fixed + fee
            profit = revenue - total_cost
            if not all(math.isfinite(x) for x in (revenue, variable, fee, tax, total_cost, profit)):
                raise ValueError("scenario result is too large to calculate safely.")
            margin = 0.0 if revenue == 0 else profit / revenue * 100
            if not math.isfinite(margin):
                raise ValueError("scenario margin is too large to calculate safely.")
            contribution = price - unit_cost - price * fee_pct / 100
            if contribution > 0:
                raw = fixed / contribution
                if not math.isfinite(raw):
                    raise ValueError("break-even quantity is too large to calculate safely.")
                breakeven = math.ceil(raw)
            else:
                breakeven = None
            scenarios.append(PricingScenario(
                quantity=quantity, selling_price_per_item=price,
                revenue=revenue, variable_costs=variable, fixed_costs=fixed,
                payment_fee=fee, tax_amount=tax, total_business_cost=total_cost,
                profit=profit, profit_margin_percent=margin,
                break_even_quantity=breakeven,
            ))
    best_profit = max(range(len(scenarios)), key=lambda i: scenarios[i].profit)
    best_margin = max(range(len(scenarios)), key=lambda i: scenarios[i].profit_margin_percent)
    return PricingScenarioComparison(
        scenarios=tuple(scenarios),
        best_profit_scenario_index=best_profit,
        best_margin_scenario_index=best_margin,
    )
