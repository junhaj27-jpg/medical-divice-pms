from types import SimpleNamespace
from datetime import datetime, timezone
from backend.app.services.costs import summarize_costs


def test_cost_aggregation_keeps_currency_and_unknowns_separate():
    now = datetime.now(timezone.utc)
    rows = [
        SimpleNamespace(created_at=now, result={"currency": "USD", "cost_per_request": 2}),
        SimpleNamespace(created_at=now, result={"currency": "KRW", "cost_per_request": 100}),
        SimpleNamespace(created_at=now, result={"currency": "USD", "cost_per_request": None}),
    ]
    result = summarize_costs(rows, 2)
    assert result["currencies"]["USD"]["monthly_estimated_cost"] == 30
    assert result["currencies"]["KRW"]["allocated_total"] == 100
    assert result["currencies"]["USD"]["unknown_requests"] == 1
