"""Demand forecasting with a transparent weighted moving average."""
from __future__ import annotations
from dataclasses import dataclass
import math


@dataclass(frozen=True)
class DemandForecast:
    historical_demand: tuple[float, ...]
    weights: tuple[float, ...]
    weighted_average_per_period: float
    trend_per_period: float
    forecast: tuple[float, ...]
    total_forecast_demand: float

    def to_dict(self) -> dict[str, object]:
        return {"historical_demand":list(self.historical_demand),"weights":list(self.weights),
            "weighted_average_per_period":self.weighted_average_per_period,"trend_per_period":self.trend_per_period,
            "forecast":list(self.forecast),"total_forecast_demand":self.total_forecast_demand}


def forecast_demand(history: tuple[float,...] | list[float], *, periods_ahead: int = 1,
    weights: tuple[float,...] | list[float] | None = None, trend_factor: float = 0.0) -> DemandForecast:
    """Forecast using supplied non-negative weights and a capped additive linear trend factor."""
    values=tuple(history)
    if not values or len(values)>500: raise ValueError("between 1 and 500 historical periods are required.")
    if isinstance(periods_ahead,bool) or not isinstance(periods_ahead,int) or not 1<=periods_ahead<=500:
        raise ValueError("periods_ahead must be an integer from 1 to 500.")
    clean=[]
    for v in values:
        if isinstance(v,bool) or not isinstance(v,(int,float)): raise ValueError("history must contain finite non-negative numbers.")
        try: v=float(v)
        except (ValueError,OverflowError): raise ValueError("history must contain finite non-negative numbers.") from None
        if not math.isfinite(v) or v<0: raise ValueError("history must contain finite non-negative numbers.")
        clean.append(v)
    w=tuple(float(x) for x in weights) if weights is not None else tuple(range(1,len(clean)+1))
    if len(w)!=len(clean) or any(not math.isfinite(x) or x<0 for x in w) or math.fsum(w)<=0:
        raise ValueError("weights must be finite, non-negative, match history, and have a positive sum.")
    if isinstance(trend_factor,bool) or not isinstance(trend_factor,(int,float)) or not math.isfinite(float(trend_factor)) or trend_factor<0:
        raise ValueError("trend_factor must be finite and non-negative.")
    average=math.fsum(x*y for x,y in zip(clean,w))/math.fsum(w)
    trend=0.0 if len(clean)<2 else (clean[-1]-clean[0])/(len(clean)-1)*float(trend_factor)
    forecast=tuple(max(0.0,average+trend*step) for step in range(1,periods_ahead+1))
    total=math.fsum(forecast)
    if not all(math.isfinite(x) for x in (average,trend,total,*forecast)): raise ValueError("forecast exceeds finite numeric range.")
    return DemandForecast(tuple(clean),w,average,trend,forecast,total)
