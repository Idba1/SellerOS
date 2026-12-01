"""Synthetic 7-day BDT delivered-net-sales forecasting research."""
from __future__ import annotations
from dataclasses import dataclass
from datetime import date, timedelta
import math
import numpy as np
from sklearn.ensemble import HistGradientBoostingRegressor
from sklearn.linear_model import Ridge
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler

HORIZON_DAYS=7
class RevenueForecastError(ValueError): pass
@dataclass(frozen=True)
class DailyRevenue: day: date; delivered_units: int; known_unit_price_bdt: float; delivered_net_sales_bdt: float
@dataclass(frozen=True)
class RevenueMetrics: mae_bdt: float; rmse_bdt: float; bias_bdt: float; wape_percent: float|None
@dataclass(frozen=True)
class RevenueCandidate: name:str; validation:RevenueMetrics; holdout:RevenueMetrics; chart:tuple[tuple[str,float,float],...]
@dataclass(frozen=True)
class RevenueReport: selected:str; candidates:tuple[RevenueCandidate,...]; limitations:tuple[str,...]

def generate_synthetic_revenue_series(*, start:date=date(2026,1,1), days:int=98, seed:int=20261129)->tuple[DailyRevenue,...]:
    if days<42: raise RevenueForecastError('At least 42 complete synthetic days are required.')
    rng=np.random.default_rng(seed); rows=[]
    for i in range(days):
        units=max(0,int(round(8+(i%7 in (4,5))*4+math.sin(i/8)*2+rng.normal(0,1))))
        price=120.0+(i%3)*15; discount=10.0 if i%11==0 else 0.0
        rows.append(DailyRevenue(start+timedelta(days=i),units,price,max(0.0,units*price-discount)))
    return tuple(rows)

def run_revenue_forecasting_research(series:tuple[DailyRevenue,...])->RevenueReport:
    _validate(series); values=np.asarray([r.delivered_net_sales_bdt for r in series],float)
    units=np.asarray([r.delivered_units for r in series],float); prices=np.asarray([r.known_unit_price_bdt for r in series],float)
    # Last 7 dates are independent holdout; preceding 7 dates tune candidates.
    val_start=len(series)-14; test_start=len(series)-7
    candidates=[]
    for name in ('seasonal_naive','ridge','tree','quantity_known_price'):
        pred_val=_predict(name,values,units,prices,val_start,range(val_start,test_start))
        pred_test=_predict(name,values,units,prices,test_start,range(test_start,len(series)))
        candidates.append(RevenueCandidate(name,_metrics(values[val_start:test_start],pred_val),_metrics(values[test_start:],pred_test),tuple((series[i].day.isoformat(),float(values[i]),float(pred_test[j])) for j,i in enumerate(range(test_start,len(series))))))
    selected=min(candidates,key=lambda c:(c.validation.rmse_bdt,c.name)).name
    return RevenueReport(selected,tuple(candidates),('synthetic_research_only','target_is_bdt_delivered_net_sales_before_reversals','actual_recorded_revenue_not_profit_cash_flow_or_accounting','live_inference_disabled'))

def _predict(name,v,u,p,origin,indices):
    if name=='seasonal_naive': return np.asarray([v[i-7] for i in indices])
    if name=='quantity_known_price': return np.asarray([max(0,u[i-7]*p[i-7]) for i in indices])
    x=np.asarray([[v[i-7],v[i-1],u[i-7],p[i-7],i%7] for i in range(7,origin)])
    y=v[7:origin]
    if len(x)<20: raise RevenueForecastError('Insufficient chronological training rows.')
    model=make_pipeline(StandardScaler(),Ridge(alpha=1.0)) if name=='ridge' else HistGradientBoostingRegressor(max_leaf_nodes=7,max_iter=80,learning_rate=.08,random_state=20261129)
    model.fit(x,y); features=np.asarray([[v[i-7],v[i-1],u[i-7],p[i-7],i%7] for i in indices]); return np.maximum(model.predict(features),0)

def _metrics(actual,predicted):
    if not np.all(np.isfinite(predicted)) or np.any(predicted<0): raise RevenueForecastError('Revenue estimate is invalid.')
    error=predicted-actual; total=float(np.sum(actual)); return RevenueMetrics(float(np.mean(abs(error))),float(np.sqrt(np.mean(error**2))),float(np.mean(error)),None if total==0 else float(np.sum(abs(error))/total*100))
def _validate(series):
    if len(series)<42 or tuple(sorted(r.day for r in series))!=tuple(r.day for r in series) or len({r.day for r in series})!=len(series): raise RevenueForecastError('Revenue series must have unique chronological complete dates.')
    if any(not all(math.isfinite(x) and x>=0 for x in (r.delivered_units,r.known_unit_price_bdt,r.delivered_net_sales_bdt)) for r in series): raise RevenueForecastError('Revenue inputs must be finite and nonnegative.')
