"""Material and color changeover time, purge, and labor costing."""
from __future__ import annotations
from dataclasses import dataclass
import math


@dataclass(frozen=True)
class MaterialChangeoverRule:
    from_material: str
    to_material: str
    minutes: float
    purge_grams: float = 0.0
    purge_cost_per_kg: float = 0.0
    labor_rate_per_hour: float = 0.0


@dataclass(frozen=True)
class ChangeoverResult:
    from_material: str
    to_material: str
    minutes: float
    purge_grams: float
    purge_cost: float
    labor_cost: float
    total_cost: float


@dataclass(frozen=True)
class ChangeoverReport:
    transitions: tuple[ChangeoverResult,...]
    total_changeover_minutes: float
    total_purge_grams: float
    total_changeover_cost: float

    def to_dict(self) -> dict[str,object]:
        return {"total_changeover_minutes":self.total_changeover_minutes,"total_purge_grams":self.total_purge_grams,
            "total_changeover_cost":self.total_changeover_cost,
            "transitions":[{k:getattr(x,k) for k in x.__dataclass_fields__} for x in self.transitions]}


def analyze_material_changeovers(sequence: tuple[str,...] | list[str], rules: tuple[MaterialChangeoverRule,...] | list[MaterialChangeoverRule]) -> ChangeoverReport:
    """Price adjacent material transitions; missing rules are treated as zero-cost only for identical materials."""
    materials=tuple(sequence); entries=tuple(rules)
    if len(materials)<1 or len(materials)>10000: raise ValueError("between 1 and 10000 materials are required.")
    clean=[]
    for m in materials:
        if not isinstance(m,str) or not m.strip(): raise ValueError("material sequence entries must be non-empty strings.")
        clean.append(m.strip())
    lookup={}
    for r in entries:
        if not isinstance(r,MaterialChangeoverRule) or not r.from_material.strip() or not r.to_material.strip(): raise ValueError("invalid changeover rule.")
        key=(r.from_material.casefold(),r.to_material.casefold())
        if key in lookup: raise ValueError("duplicate changeover rules are not allowed.")
        vals=[]
        for name,v in (("minutes",r.minutes),("purge_grams",r.purge_grams),("purge_cost_per_kg",r.purge_cost_per_kg),("labor_rate_per_hour",r.labor_rate_per_hour)):
            if isinstance(v,bool) or not isinstance(v,(int,float)): raise ValueError(f"{name} must be finite and non-negative.")
            try: v=float(v)
            except (ValueError,OverflowError): raise ValueError(f"{name} must be finite and non-negative.") from None
            if not math.isfinite(v) or v<0: raise ValueError(f"{name} must be finite and non-negative.")
            vals.append(v)
        lookup[key]=(r,vals)
    result=[]
    for a,b in zip(clean,clean[1:]):
        if a.casefold()==b.casefold(): continue
        if (a.casefold(),b.casefold()) not in lookup: raise ValueError(f"missing changeover rule: {a} -> {b}.")
        r,(minutes,grams,price,rate)=lookup[(a.casefold(),b.casefold())]
        purge=grams*price/1000; labor=minutes/60*rate; total=math.fsum((purge,labor))
        if not all(math.isfinite(x) for x in (purge,labor,total)): raise ValueError("changeover cost exceeds finite numeric range.")
        result.append(ChangeoverResult(a,b,minutes,grams,purge,labor,total))
    totals=[math.fsum(getattr(x,f) for x in result) for f in ("minutes","purge_grams","total_cost")]
    return ChangeoverReport(tuple(result),*totals)
