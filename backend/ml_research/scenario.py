"""Pure, non-persistent fixed-volume scenario arithmetic."""

from decimal import Decimal, ROUND_HALF_UP


def simulate(
    price: Decimal,
    unit_cost: Decimal,
    volume: Decimal,
    discount: Decimal = Decimal("0"),
    delivery: Decimal = Decimal("0"),
    expense: Decimal = Decimal("0"),
) -> dict[str, Decimal]:
    """Return a hypothetical BDT result without reading or writing business data."""

    values = (price, unit_cost, volume, discount, delivery, expense)
    if any(not value.is_finite() or value < 0 for value in values):
        raise ValueError("Scenario values must be finite and nonnegative.")

    gross_revenue = price * volume
    if discount > gross_revenue:
        raise ValueError("Discount cannot exceed gross revenue.")

    revenue = gross_revenue - discount
    cost = (unit_cost * volume) + delivery + expense
    quantize = lambda amount: amount.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
    return {
        "revenue_bdt": quantize(revenue),
        "cost_bdt": quantize(cost),
        "estimated_profit_bdt": quantize(revenue - cost),
    }
