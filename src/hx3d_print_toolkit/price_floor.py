"""Calculate a minimum selling price after costs, fees, and target margin."""
from __future__ import annotations
from dataclasses import dataclass
import math


@dataclass(frozen=True)
class PriceFloorReport:
    direct_cost: float
    allocated_overhead: float
    fixed_fees_per_unit: float
    percentage_fee_total: float
    target_margin_percent: float
    minimum_pre_tax_price: float
    estimated_percentage_fees: float
    estimated_profit: float
    estimated_profit_margin_percent: float
    tax_amount: float
    customer_total: float

    def to_dict(self) -> dict[str,float]:
        return {k:getattr(self,k) for k in self.__dataclass_fields__}


def calculate_price_floor(*, direct_cost: float, allocated_overhead: float = 0,
    fixed_fees_per_unit: float = 0, payment_fee_percent: float = 0,
    marketplace_fee_percent: float = 0, target_margin_percent: float = 0,
    tax_percent: float = 0) -> PriceFloorReport:
    """Solve for pre-tax price with percent fees and target margin on selling price."""
    vals={}
    for name,v in (("direct_cost",direct_cost),("allocated_overhead",allocated_overhead),("fixed_fees_per_unit",fixed_fees_per_unit),
        ("payment_fee_percent",payment_fee_percent),("marketplace_fee_percent",marketplace_fee_percent),
        ("target_margin_percent",target_margin_percent),("tax_percent",tax_percent)):
        if isinstance(v,bool) or not isinstance(v,(int,float)): raise ValueError(f"{name} must be finite and non-negative.")
        try: v=float(v)
        except (ValueError,OverflowError): raise ValueError(f"{name} must be finite and non-negative.") from None
        if not math.isfinite(v) or v<0: raise ValueError(f"{name} must be finite and non-negative.")
        vals[name]=v
    pct=vals["payment_fee_percent"]+vals["marketplace_fee_percent"]
    if pct>=100 or vals["target_margin_percent"]>=100 or vals["tax_percent"]>1000:
        raise ValueError("fee total and target margin must be below 100%; tax cannot exceed 1000%.")
    denominator=1-(pct+vals["target_margin_percent"])/100
    if denominator<=0: raise ValueError("fees plus target margin leave no positive price denominator.")
    cost=math.fsum((vals["direct_cost"],vals["allocated_overhead"],vals["fixed_fees_per_unit"]))
    price=cost/denominator
    fees=price*pct/100
    profit=price-cost-fees
    margin=0 if price==0 else profit/price*100
    tax=price*vals["tax_percent"]/100; customer=price+tax
    if not all(math.isfinite(x) for x in (cost,price,fees,profit,margin,tax,customer)): raise ValueError("price floor exceeds finite numeric range.")
    return PriceFloorReport(vals["direct_cost"],vals["allocated_overhead"],vals["fixed_fees_per_unit"],pct,
        vals["target_margin_percent"],price,fees,profit,margin,tax,customer)
