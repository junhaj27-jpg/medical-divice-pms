import json
from sqlalchemy import select
from backend.app.models.v4 import EngineRequestRecord, TokenEvent
from backend.app.security.auth import issue_token

H = {"Authorization": "Bearer test-api-key"}


def test_actual_generation_streaming_persistence_and_sensitive_exclusion(client):
    assert client.post("/api/v1/engine/load", headers=H, json={}).status_code == 200
    result = client.post(
        "/api/v1/engine/generate",
        headers=H,
        json={"prompt": "Synthetic evidence", "max_new_tokens": 4, "save_tokens": True},
    )
    assert result.status_code == 200
    output = result.json()
    assert output["state"] == "COMPLETED" and output["output_tokens"] > 0
    assert output["tokens"][0]["probability_scope"].startswith("raw model")
    response = client.post(
        "/api/v1/engine/stream", headers=H, json={"prompt": "Synthetic stream", "max_new_tokens": 3}
    )
    events = [json.loads(line[6:]) for line in response.text.splitlines() if line.startswith("data: ")]
    assert events[-1]["state"] == "COMPLETED"
    assert events[0]["type"] == "token" and "X-Request-ID" in response.headers
    sensitive = client.post(
        "/api/v1/engine/generate",
        headers=H,
        json={"prompt": "test@example.com", "max_new_tokens": 2, "save_tokens": True},
    ).json()
    from backend.app.repositories.db import Session

    with Session() as s:
        assert s.scalars(select(TokenEvent).where(TokenEvent.request_id == output["id"])).all()
        row = s.get(EngineRequestRecord, sensitive["id"])
        assert row.sensitive and "test@example.com" not in json.dumps(row.config)
        assert not s.scalars(select(TokenEvent).where(TokenEvent.request_id == sensitive["id"])).all()
    assert client.get("/api/v1/engine/metrics", headers=H).json()["kv_cache_bytes"] == 0
    assert client.post("/api/v1/engine/unload", headers=H).status_code == 200


def test_context_validation_and_owner_acl(client):
    client.post("/api/v1/engine/load", headers=H, json={})
    assert (
        client.post(
            "/api/v1/engine/generate", headers=H, json={"prompt": "x" * 125, "max_new_tokens": 16}
        ).status_code
        == 422
    )
    result = client.post(
        "/api/v1/engine/generate", headers=H, json={"prompt": "private owner", "max_new_tokens": 2}
    ).json()
    other = {"Authorization": "Bearer " + issue_token("other", "viewer")}
    assert (
        client.post("/api/v1/engine/cancel", headers=other, json={"request_id": result["id"]}).status_code
        == 404
    )
    assert client.get("/api/v1/engine/requests", headers=other).json() == []
