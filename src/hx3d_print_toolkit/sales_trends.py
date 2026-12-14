"""Summarize revenue, cost, profit, and growth across ordered sales periods."""
from __future__ import annotations
from dataclasses import dataclass
import math


@dataclass(frozen=True)
class SalesPeriod:
    label: str
    revenue: float
    costs: float
    units_sold: int


@dataclass(frozen=True)
class SalesTrendReport:
    periods: tuple[SalesPeriod,...]
    total_revenue: float
    total_costs: float
    total_profit: float
    overall_margin_percent: float
    average_revenue_per_period: float
    revenue_growth_percent: float | None
    unit_growth_percent: float | None
    best_period: str
    worst_period: str

    def to_dict(self) -> dict[str,object]:
        return {"total_revenue":self.total_revenue,"total_costs":self.total_costs,"total_profit":self.total_profit,
            "overall_margin_percent":self.overall_margin_percent,"average_revenue_per_period":self.average_revenue_per_period,
            "revenue_growth_percent":self.revenue_growth_percent,"unit_growth_percent":self.unit_growth_percent,
            "best_period":self.best_period,"worst_period":self.worst_period,
            "periods":[{k:getattr(x,k) for k in x.__dataclass_fields__} for x in self.periods]}


def analyze_sales_trends(periods: tuple[SalesPeriod,...] | list[SalesPeriod]) -> SalesTrendReport:
    """Analyze periods in supplied chronological order; no missing period is inferred."""
    entries=tuple(periods)
    if len(entries)<2 or len(entries)>500: raise ValueError("between 2 and 500 sales periods are required.")
    labels=set(); clean=[]
    for p in entries:
        if not isinstance(p,SalesPeriod) or not isinstance(p.label,str) or not p.label.strip(): raise ValueError("invalid sales period.")
        if p.label.casefold() in labels: raise ValueError("period labels must be unique.")
        labels.add(p.label.casefold())
        vals=[]
        for name,v in (("revenue",p.revenue),("costs",p.costs)):
            if isinstance(v,bool) or not isinstance(v,(int,float)) or not math.isfinite(float(v)) or v<0: raise ValueError(f"{name} must be finite and non-negative.")
            vals.append(float(v))
        if isinstance(p.units_sold,bool) or not isinstance(p.units_sold,int) or p.units_sold<0: raise ValueError("units_sold must be a non-negative integer.")
        clean.append(SalesPeriod(p.label.strip(),vals[0],vals[1],p.units_sold))
    rev=math.fsum(x.revenue for x in clean); costs=math.fsum(x.costs for x in clean); profit=rev-costs
    margin=0 if rev==0 else profit/rev*100
    growth=lambda a,b: None if a==0 else (b-a)/a*100
    rg=growth(clean[0].revenue,clean[-1].revenue); ug=growth(float(clean[0].units_sold),float(clean[-1].units_sold))
    if not all(math.isfinite(x) for x in (rev,costs,profit,margin)) or any(x is not None and not math.isfinite(x) for x in (rg,ug)):
        raise ValueError("sales trend exceeds finite numeric range.")
    return SalesTrendReport(tuple(clean),rev,costs,profit,margin,rev/len(clean),rg,ug,
        max(clean,key=lambda x:(x.revenue,x.label)).label,min(clean,key=lambda x:(x.revenue,x.label)).label)
