"""Calculate dimensional/billable shipping weight from package dimensions."""
from __future__ import annotations
from dataclasses import dataclass
import math


@dataclass(frozen=True)
class DimensionalWeightReport:
    volume_cm3: float
    actual_weight_kg: float
    dimensional_weight_kg: float
    billable_weight_kg: float
    weight_basis: str
    divisor_cm3_per_kg: float

    def to_dict(self) -> dict[str,float | str]:
        return {k:getattr(self,k) for k in self.__dataclass_fields__}


def calculate_dimensional_weight(*, length_cm: float, width_cm: float, height_cm: float,
    actual_weight_kg: float, divisor_cm3_per_kg: float = 5000,
    rounding_increment_kg: float = 0.5) -> DimensionalWeightReport:
    """Estimate billable weight; carrier divisor and rounding are explicit inputs."""
    vals={}
    for name,v in (("length_cm",length_cm),("width_cm",width_cm),("height_cm",height_cm),
        ("actual_weight_kg",actual_weight_kg),("divisor_cm3_per_kg",divisor_cm3_per_kg),("rounding_increment_kg",rounding_increment_kg)):
        if isinstance(v,bool) or not isinstance(v,(int,float)): raise ValueError(f"{name} must be finite and non-negative.")
        try: v=float(v)
        except (ValueError,OverflowError): raise ValueError(f"{name} must be finite and non-negative.") from None
        if not math.isfinite(v) or v<0: raise ValueError(f"{name} must be finite and non-negative.")
        vals[name]=v
    if any(vals[x]<=0 for x in ("length_cm","width_cm","height_cm","divisor_cm3_per_kg","rounding_increment_kg")):
        raise ValueError("dimensions, divisor, and rounding increment must be greater than zero.")
    volume=vals["length_cm"]*vals["width_cm"]*vals["height_cm"]
    dim=volume/vals["divisor_cm3_per_kg"]
    raw=max(vals["actual_weight_kg"],dim)
    billable=math.ceil(raw/vals["rounding_increment_kg"]-1e-12)*vals["rounding_increment_kg"]
    if not all(math.isfinite(x) for x in (volume,dim,billable)): raise ValueError("dimensional weight exceeds finite numeric range.")
    return DimensionalWeightReport(volume,vals["actual_weight_kg"],dim,billable,
        "dimensional" if dim>vals["actual_weight_kg"] else "actual",vals["divisor_cm3_per_kg"])
