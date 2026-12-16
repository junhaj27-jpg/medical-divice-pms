from decimal import Decimal
from typing import Literal
from pydantic import BaseModel, Field


def summarize_costs(records, observed_days):
    if not 1 <= observed_days <= 366:
        raise ValueError("Observed days must be 1..366")
    groups = {}
    for row in records:
        value = row.result
        key = value["currency"]
        group = groups.setdefault(key, {"total": Decimal(0), "daily": {}, "unknown": 0, "requests": 0})
        group["requests"] += 1
        cost = value.get("cost_per_request")
        if cost is None:
            group["unknown"] += 1
            continue
        amount = Decimal(str(cost))
        group["total"] += amount
        day = row.created_at.date().isoformat()
        group["daily"][day] = group["daily"].get(day, Decimal(0)) + amount
    return {
        "mode": "estimated_cost_allocation",
        "date_basis": "UTC",
        "observed_days": observed_days,
        "currencies": {
            currency: {
                "allocated_total": float(g["total"]),
                "daily": {d: float(v) for d, v in g["daily"].items()},
                "monthly_estimated_cost": float(g["total"] / observed_days * 30),
                "requests": g["requests"],
                "unknown_requests": g["unknown"],
            }
            for currency, g in groups.items()
        },
        "limitations": "30-day projection; not a measured invoice; currencies are not summed",
    }


class CostInput(BaseModel):
    input_tokens: int = Field(ge=0)
    output_tokens: int = Field(ge=0)
    operating_seconds: Decimal = Field(ge=0)
    gpu_hourly_cost: Decimal = Field(default=Decimal("0"), ge=0)
    power_watts: Decimal | None = Field(default=None, ge=0)
    electricity_per_kwh: Decimal = Field(default=Decimal("0"), ge=0)
    exchange_rate: Decimal = Field(default=Decimal("1"), gt=0)
    currency: str = Field(default="USD", pattern="^[A-Z]{3}$")
    accounting: Literal["cloud", "on_prem"] = "cloud"
    include_cloud_electricity: bool = False
    token_mode: Literal["measured", "user_input", "estimated"] = "user_input"
    time_mode: Literal["measured", "user_input", "estimated"] = "user_input"


def calculate_cost(v: CostInput):
    hours = v.operating_seconds / Decimal(3600)
    gpu = v.gpu_hourly_cost * hours
    energy = hours * v.power_watts / 1000 * v.electricity_per_kwh if v.power_watts is not None else None
    if v.accounting == "cloud":
        total = gpu + (energy or Decimal(0) if v.include_cloud_electricity else Decimal(0))
    else:
        total = gpu + energy if energy is not None else None
    tokens = v.input_tokens + v.output_tokens

    def convert(x):
        return float(x * v.exchange_rate) if x is not None else None

    return {
        "total_tokens": tokens,
        "gpu_cost": convert(gpu),
        "electricity_cost": convert(energy),
        "cost_per_request": convert(total),
        "cost_per_1000_tokens": convert(total * 1000 / tokens) if tokens and total is not None else None,
        "cost_per_million_tokens": convert(total * 1_000_000 / tokens)
        if tokens and total is not None
        else None,
        "currency": v.currency,
        "accounting": v.accounting,
        "provenance": {
            "tokens": v.token_mode,
            "duration": v.time_mode,
            "prices": "user_input",
            "calculated_cost": "estimated_allocation",
        },
        "daily_cost": None,
        "monthly_estimated_cost": None,
        "limitations": "Per-request time allocation; shared GPU overlap must be allocated separately; on-prem hourly cost is depreciation/operation input",
    }
