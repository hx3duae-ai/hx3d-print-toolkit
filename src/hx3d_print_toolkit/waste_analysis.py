"""Analyze material waste sources and rank them by mass and cost."""
from __future__ import annotations
from dataclasses import dataclass
import math


@dataclass(frozen=True)
class WasteObservation:
    source: str
    waste_grams: float
    material_cost_per_kg: float


@dataclass(frozen=True)
class WasteSourceResult:
    source: str
    waste_grams: float
    estimated_cost: float
    mass_percent: float
    cost_percent: float
    cumulative_cost_percent: float


@dataclass(frozen=True)
class WasteAnalysisReport:
    total_waste_grams: float
    total_waste_cost: float
    sources: tuple[WasteSourceResult,...]
    highest_cost_source: str | None

    def to_dict(self) -> dict[str, object]:
        return {"total_waste_grams":self.total_waste_grams,"total_waste_cost":self.total_waste_cost,
            "highest_cost_source":self.highest_cost_source,
            "sources":[{k:getattr(x,k) for k in x.__dataclass_fields__} for x in self.sources]}


def analyze_material_waste(observations: tuple[WasteObservation,...] | list[WasteObservation]) -> WasteAnalysisReport:
    """Aggregate waste by source; prices are supplied for each observation."""
    entries=tuple(observations)
    if not entries or len(entries)>10000: raise ValueError("between 1 and 10000 waste observations are required.")
    groups={}
    for i,item in enumerate(entries):
        if not isinstance(item,WasteObservation): raise ValueError(f"observations[{i}] must be WasteObservation.")
        if not isinstance(item.source,str) or not item.source.strip(): raise ValueError("waste source must not be empty.")
        vals=[]
        for field in ("waste_grams","material_cost_per_kg"):
            v=getattr(item,field)
            if isinstance(v,bool) or not isinstance(v,(int,float)): raise ValueError(f"{field} must be finite and non-negative.")
            try: v=float(v)
            except (ValueError,OverflowError): raise ValueError(f"{field} must be finite and non-negative.") from None
            if not math.isfinite(v) or v<0: raise ValueError(f"{field} must be finite and non-negative.")
            vals.append(v)
        grams,price=vals; key=item.source.strip().casefold()
        if key not in groups: groups[key]=[item.source.strip(),[],[]]
        groups[key][1].append(grams); groups[key][2].append(grams*price/1000)
    rows=[]
    for name,grams_list,cost_list in groups.values():
        grams=math.fsum(grams_list); cost=math.fsum(cost_list)
        if not math.isfinite(grams) or not math.isfinite(cost): raise ValueError("waste totals exceed finite numeric range.")
        rows.append([name,grams,cost])
    total_g=math.fsum(x[1] for x in rows); total_c=math.fsum(x[2] for x in rows)
    rows.sort(key=lambda x:(-x[2],-x[1],x[0].casefold())); cum=0; result=[]
    for name,grams,cost in rows:
        mp=0 if total_g==0 else grams/total_g*100
        cp=0 if total_c==0 else cost/total_c*100; cum+=cp
        result.append(WasteSourceResult(name,grams,cost,mp,cp,cum))
    if not all(math.isfinite(x) for x in (total_g,total_c,cum)): raise ValueError("waste report exceeds finite numeric range.")
    top=rows[0][0] if rows and rows[0][2]>0 else None
    return WasteAnalysisReport(total_g,total_c,tuple(result),top)
