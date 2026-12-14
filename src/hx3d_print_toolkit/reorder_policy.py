"""Material reorder point and suggested purchase quantity with lead-time demand."""
from __future__ import annotations
from dataclasses import dataclass
import math


@dataclass(frozen=True)
class ReorderPolicyResult:
    reorder_point_grams: float
    available_stock_grams: float
    lead_time_demand_grams: float
    safety_stock_grams: float
    should_reorder: bool
    suggested_order_grams: float
    suggested_spools: int
    projected_stock_after_order_grams: float

    def to_dict(self) -> dict[str, float | int | bool]:
        return {name:getattr(self,name) for name in self.__dataclass_fields__}


def calculate_reorder_policy(*, average_daily_usage_grams: float, supplier_lead_time_days: float,
    on_hand_grams: float, reserved_grams: float = 0, safety_stock_grams: float = 0,
    spool_weight_grams: float = 1000, minimum_order_spools: int = 1) -> ReorderPolicyResult:
    """Calculate lead-time reorder threshold and buy enough whole spools to restore buffer."""
    vals={}
    for name,value in (("average_daily_usage_grams",average_daily_usage_grams),("supplier_lead_time_days",supplier_lead_time_days),
        ("on_hand_grams",on_hand_grams),("reserved_grams",reserved_grams),("safety_stock_grams",safety_stock_grams),("spool_weight_grams",spool_weight_grams)):
        if isinstance(value,bool) or not isinstance(value,(int,float)): raise ValueError(f"{name} must be finite and non-negative.")
        try: value=float(value)
        except (ValueError,OverflowError): raise ValueError(f"{name} must be finite and non-negative.") from None
        if not math.isfinite(value) or value<0: raise ValueError(f"{name} must be finite and non-negative.")
        vals[name]=value
    if vals["spool_weight_grams"]<=0: raise ValueError("spool_weight_grams must be greater than zero.")
    if vals["reserved_grams"]>vals["on_hand_grams"]: raise ValueError("reserved_grams cannot exceed on_hand_grams.")
    if isinstance(minimum_order_spools,bool) or not isinstance(minimum_order_spools,int) or minimum_order_spools<=0:
        raise ValueError("minimum_order_spools must be a positive integer.")
    lead=vals["average_daily_usage_grams"]*vals["supplier_lead_time_days"]
    point=math.fsum((lead,vals["safety_stock_grams"]))
    available=vals["on_hand_grams"]-vals["reserved_grams"]
    shortage=max(0.0,point-available)
    ratio=shortage/vals["spool_weight_grams"] if shortage else 0
    if not math.isfinite(ratio) or ratio>10**9: raise ValueError("suggested spool count is too large.")
    spools=0 if shortage==0 else max(math.ceil(ratio),minimum_order_spools)
    order=spools*vals["spool_weight_grams"]
    projected=math.fsum((available,order))
    if not all(math.isfinite(x) for x in (lead,point,shortage,order,projected)): raise ValueError("reorder result exceeds finite numeric range.")
    return ReorderPolicyResult(point,available,lead,vals["safety_stock_grams"],available<=point,order,spools,projected)
