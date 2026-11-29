"""Synthetic projected operational-profit composition; no guessed costs."""
from dataclasses import dataclass
from decimal import Decimal, ROUND_HALF_UP
@dataclass(frozen=True)
class ProjectedProfitInput:
    forecast_net_revenue_bdt: Decimal|None; product_cost_bdt: Decimal|None; delivery_cost_bdt: Decimal|None; operating_expense_bdt: Decimal|None
@dataclass(frozen=True)
class ProjectedProfitResult:
    state:str; estimated_operational_profit_bdt:Decimal|None; warnings:tuple[str,...]; basis:str
def compose_projected_profit(value:ProjectedProfitInput)->ProjectedProfitResult:
    fields=(('forecast_net_revenue_bdt',value.forecast_net_revenue_bdt),('product_cost_bdt',value.product_cost_bdt),('delivery_cost_bdt',value.delivery_cost_bdt),('operating_expense_bdt',value.operating_expense_bdt))
    missing=tuple(name for name,item in fields if item is None)
    if missing:return ProjectedProfitResult('incomplete',None,tuple(f'missing_{x}' for x in missing),'revenue - product cost - seller delivery cost - recorded operating expense')
    if any(item<0 for _,item in fields): raise ValueError('Projected financial components must be nonnegative.')
    profit=value.forecast_net_revenue_bdt-value.product_cost_bdt-value.delivery_cost_bdt-value.operating_expense_bdt
    return ProjectedProfitResult('estimated',profit.quantize(Decimal('.01'),rounding=ROUND_HALF_UP),(), 'revenue - product cost - seller delivery cost - recorded operating expense')
