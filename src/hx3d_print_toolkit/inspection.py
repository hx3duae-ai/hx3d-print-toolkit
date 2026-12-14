"""Plan production inspection sample sizes, labor, and defect-detection likelihood."""
from __future__ import annotations
from dataclasses import dataclass
import math


@dataclass(frozen=True)
class InspectionPlan:
    lot_quantity: int
    sample_percent: float
    sample_quantity: int
    inspection_minutes_per_unit: float
    total_inspection_hours: float
    labor_rate_per_hour: float
    estimated_inspection_cost: float
    assumed_defect_prevalence_percent: float
    probability_detect_at_least_one_defect_percent: float

    def to_dict(self) -> dict[str,int | float]:
        return {k:getattr(self,k) for k in self.__dataclass_fields__}


def plan_quality_inspection(*, lot_quantity: int, sample_percent: float,
    inspection_minutes_per_unit: float, labor_rate_per_hour: float = 0,
    minimum_sample_quantity: int = 1, assumed_defect_prevalence_percent: float = 0) -> InspectionPlan:
    """Estimate random-sample inspection effort and detection chance under independent defects."""
    if isinstance(lot_quantity,bool) or not isinstance(lot_quantity,int) or lot_quantity<=0: raise ValueError("lot_quantity must be a positive integer.")
    if isinstance(minimum_sample_quantity,bool) or not isinstance(minimum_sample_quantity,int) or minimum_sample_quantity<=0: raise ValueError("minimum_sample_quantity must be a positive integer.")
    vals={}
    for name,v in (("sample_percent",sample_percent),("inspection_minutes_per_unit",inspection_minutes_per_unit),
        ("labor_rate_per_hour",labor_rate_per_hour),("assumed_defect_prevalence_percent",assumed_defect_prevalence_percent)):
        if isinstance(v,bool) or not isinstance(v,(int,float)): raise ValueError(f"{name} must be finite and non-negative.")
        try: v=float(v)
        except (ValueError,OverflowError): raise ValueError(f"{name} must be finite and non-negative.") from None
        if not math.isfinite(v) or v<0: raise ValueError(f"{name} must be finite and non-negative.")
        vals[name]=v
    if not 0<vals["sample_percent"]<=100 or vals["assumed_defect_prevalence_percent"]>100: raise ValueError("sample_percent must be above 0 and at most 100; prevalence cannot exceed 100%.")
    sample=min(lot_quantity,max(minimum_sample_quantity,math.ceil(lot_quantity*vals["sample_percent"]/100)))
    hours=sample*vals["inspection_minutes_per_unit"]/60
    cost=hours*vals["labor_rate_per_hour"]
    prevalence=vals["assumed_defect_prevalence_percent"]/100
    detection=(1-(1-prevalence)**sample)*100
    if not all(math.isfinite(x) for x in (hours,cost,detection)): raise ValueError("inspection plan exceeds finite numeric range.")
    return InspectionPlan(lot_quantity,vals["sample_percent"],sample,vals["inspection_minutes_per_unit"],
        hours,vals["labor_rate_per_hour"],cost,vals["assumed_defect_prevalence_percent"],detection)
