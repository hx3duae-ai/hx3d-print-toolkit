"""Rank products by contribution and operating profit from supplied sales data."""
from __future__ import annotations
from dataclasses import dataclass
import math


@dataclass(frozen=True)
class ProductPerformanceInput:
    product_name: str
    units_sold: int
    revenue: float
    variable_costs: float
    allocated_fixed_costs: float = 0.0


@dataclass(frozen=True)
class ProductPerformance:
    product_name: str
    units_sold: int
    revenue: float
    variable_costs: float
    contribution: float
    contribution_margin_percent: float
    allocated_fixed_costs: float
    operating_profit: float
    operating_margin_percent: float
    profit_per_unit: float | None

    def to_dict(self) -> dict[str, str | int | float | None]:
        return {name: getattr(self, name) for name in self.__dataclass_fields__}


@dataclass(frozen=True)
class ProductPortfolioReport:
    products: tuple[ProductPerformance, ...]
    total_revenue: float
    total_contribution: float
    total_operating_profit: float
    most_profitable_product: str | None
    highest_contribution_margin_product: str | None

    def to_dict(self) -> dict[str, object]:
        return {"total_revenue": self.total_revenue, "total_contribution": self.total_contribution,
            "total_operating_profit": self.total_operating_profit,
            "most_profitable_product": self.most_profitable_product,
            "highest_contribution_margin_product": self.highest_contribution_margin_product,
            "products": [x.to_dict() for x in self.products]}


def analyze_product_profitability(products: tuple[ProductPerformanceInput, ...] | list[ProductPerformanceInput]) -> ProductPortfolioReport:
    """Compare products; all monetary values must share currency and reporting period."""
    entries = tuple(products)
    if not entries or len(entries) > 5000: raise ValueError("between 1 and 5000 products are required.")
    names=set(); results=[]
    for i, item in enumerate(entries):
        if not isinstance(item, ProductPerformanceInput): raise ValueError(f"products[{i}] must be ProductPerformanceInput.")
        if not isinstance(item.product_name, str) or not item.product_name.strip(): raise ValueError("product_name must not be empty.")
        name=item.product_name.strip()
        if name.casefold() in names: raise ValueError("product names must be unique.")
        names.add(name.casefold())
        if isinstance(item.units_sold,bool) or not isinstance(item.units_sold,int) or item.units_sold < 0: raise ValueError("units_sold must be a non-negative integer.")
        vals=[]
        for field in ("revenue","variable_costs","allocated_fixed_costs"):
            v=getattr(item,field)
            if isinstance(v,bool) or not isinstance(v,(int,float)): raise ValueError(f"{field} must be finite and non-negative.")
            try: v=float(v)
            except (ValueError,OverflowError): raise ValueError(f"{field} must be finite and non-negative.") from None
            if not math.isfinite(v) or v<0: raise ValueError(f"{field} must be finite and non-negative.")
            vals.append(v)
        revenue, variable, fixed=vals
        contribution=revenue-variable; profit=contribution-fixed
        cm=0.0 if revenue==0 else contribution/revenue*100
        om=0.0 if revenue==0 else profit/revenue*100
        per=None if item.units_sold==0 else profit/item.units_sold
        if not all(math.isfinite(v) for v in (contribution,profit,cm,om)) or (per is not None and not math.isfinite(per)):
            raise ValueError("product profitability exceeds finite numeric range.")
        results.append(ProductPerformance(name,item.units_sold,revenue,variable,contribution,cm,fixed,profit,om,per))
    def total(field): 
        try: x=math.fsum(getattr(p,field) for p in results)
        except OverflowError: raise ValueError("portfolio totals exceed finite numeric range.") from None
        if not math.isfinite(x): raise ValueError("portfolio totals exceed finite numeric range.")
        return x
    ranked=sorted(results,key=lambda x:(-x.operating_profit,x.product_name.casefold()))
    margins=sorted(results,key=lambda x:(-x.contribution_margin_percent,x.product_name.casefold()))
    return ProductPortfolioReport(tuple(ranked),total("revenue"),total("contribution"),total("operating_profit"),
        ranked[0].product_name if ranked else None, margins[0].product_name if margins else None)
