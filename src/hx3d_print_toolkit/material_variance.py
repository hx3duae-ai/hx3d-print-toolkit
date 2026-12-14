"""Compare planned and actual filament consumption by material."""
from __future__ import annotations
from dataclasses import dataclass
import math


@dataclass(frozen=True)
class MaterialConsumptionInput:
    material_name: str
    planned_grams: float
    actual_grams: float
    price_per_kg: float


@dataclass(frozen=True)
class MaterialConsumptionVariance:
    material_name: str
    planned_grams: float
    actual_grams: float
    variance_grams: float
    variance_percent: float | None
    cost_variance: float
    status: str


@dataclass(frozen=True)
class MaterialVarianceReport:
    materials: tuple[MaterialConsumptionVariance,...]
    planned_grams: float
    actual_grams: float
    excess_grams: float
    total_cost_variance: float

    def to_dict(self) -> dict[str, object]:
        return {"planned_grams":self.planned_grams,"actual_grams":self.actual_grams,"excess_grams":self.excess_grams,
            "total_cost_variance":self.total_cost_variance,"materials":[{k:getattr(x,k) for k in x.__dataclass_fields__} for x in self.materials]}


def compare_material_consumption(items: tuple[MaterialConsumptionInput,...] | list[MaterialConsumptionInput]) -> MaterialVarianceReport:
    """Positive cost variance means actual material spend exceeded plan."""
    entries=tuple(items)
    if not entries or len(entries)>1000: raise ValueError("between 1 and 1000 material entries are required.")
    seen=set(); result=[]
    for i,item in enumerate(entries):
        if not isinstance(item,MaterialConsumptionInput): raise ValueError(f"items[{i}] must be MaterialConsumptionInput.")
        if not isinstance(item.material_name,str) or not item.material_name.strip() or item.material_name.casefold() in seen: raise ValueError("material names must be non-empty and unique.")
        seen.add(item.material_name.casefold()); vals=[]
        for field in ("planned_grams","actual_grams","price_per_kg"):
            value=getattr(item,field)
            if isinstance(value,bool) or not isinstance(value,(int,float)): raise ValueError(f"{field} must be finite and non-negative.")
            try: value=float(value)
            except (ValueError,OverflowError): raise ValueError(f"{field} must be finite and non-negative.") from None
            if not math.isfinite(value) or value<0: raise ValueError(f"{field} must be finite and non-negative.")
            vals.append(value)
        planned,actual,price=vals; variance=actual-planned
        pct=None if planned==0 else variance/planned*100
        cost=variance*price/1000
        if not all(math.isfinite(x) for x in (variance,cost)) or (pct is not None and not math.isfinite(pct)): raise ValueError("material variance exceeds finite numeric range.")
        result.append(MaterialConsumptionVariance(item.material_name.strip(),planned,actual,variance,pct,cost,"over" if variance>0 else "under" if variance<0 else "on_plan"))
    p=math.fsum(x.planned_grams for x in result); a=math.fsum(x.actual_grams for x in result); c=math.fsum(x.cost_variance for x in result)
    if not all(math.isfinite(x) for x in (p,a,c)): raise ValueError("material totals exceed finite numeric range.")
    return MaterialVarianceReport(tuple(result),p,a,max(0,a-p),c)
