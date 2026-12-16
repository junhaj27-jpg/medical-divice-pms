from backend.tests.test_api import HEADERS
from backend.app.security.auth import issue_token

SHAPE = {"parameters": 500_000_000, "layers": 24, "attention_heads": 16, "kv_heads": 2, "hidden_size": 1024}


def test_v2_auth_and_simulation(client):
    assert client.get("/api/v2/hardware").status_code == 401
    response = client.post("/api/v2/kv/simulate", headers=HEADERS, json={"shape": SHAPE, "lengths": [17]})
    assert response.status_code == 200 and response.json()["mode"] == "simulation"
    assert (
        client.post(
            "/api/v2/kv/simulate", headers=HEADERS, json={"shape": SHAPE, "lengths": [-1]}
        ).status_code
        == 422
    )


def test_trace_id_propagates_and_owner_isolated(client):
    parent = "00-1234567890abcdef1234567890abcdef-1234567890abcdef-01"
    response = client.get("/api/v2/costs", headers={**HEADERS, "traceparent": parent})
    assert response.headers["x-trace-id"] == "1234567890abcdef1234567890abcdef"
    traces = client.get("/api/v2/traces/1234567890abcdef1234567890abcdef", headers=HEADERS)
    assert traces.status_code == 200
    assert any(s["stage"] == "gateway" for s in traces.json())
    assert "Bearer" not in str(traces.json())
    other = {"Authorization": "Bearer " + issue_token("other", "viewer")}
    assert client.get("/api/v2/traces/1234567890abcdef1234567890abcdef", headers=other).status_code == 404


def test_cost_persistence_and_cross_owner(client):
    data = {"input_tokens": 100, "output_tokens": 100, "operating_seconds": "3600", "gpu_hourly_cost": "1.25"}
    result = client.post("/api/v2/costs", headers=HEADERS, json=data)
    assert result.json()["cost_per_request"] == 1.25
    other = {"Authorization": "Bearer " + issue_token("other", "viewer")}
    assert client.get("/api/v2/costs", headers=other).json() == []


def test_research_exports_and_access(client):
    response = client.post(
        "/api/v2/research/experiments",
        headers=HEADERS,
        json={
            "name": "=SUM(A1)",
            "hypothesis": "KV estimate",
            "configuration": SHAPE,
            "command": "python -m llm.cli doctor",
            "mode": "estimated",
        },
    )
    assert response.status_code == 201
    id = response.json()["id"]
    assert (
        client.get(f"/api/v2/research/experiments/{id}/export?format=csv", headers=HEADERS).status_code == 200
    )
    assert "'=SUM" in client.get(f"/api/v2/research/experiments/{id}/export?format=csv", headers=HEADERS).text
    viewer = {"Authorization": "Bearer " + issue_token("viewer", "viewer")}
    assert client.get(f"/api/v2/research/experiments/{id}/export", headers=viewer).status_code == 404
    assert client.post("/api/v2/profiler/jobs", headers=viewer).status_code == 403


def test_unmeasured_inspector_router_and_incidents(client):
    assert client.get("/api/v2/serving/inspector", headers=HEADERS).json()["status"] == "SKIPPED"
    assert (
        client.post("/api/v2/router/decide", headers=HEADERS, json={"request": {}}).json()["status"]
        == "BLOCKED"
    )
    result = client.post("/api/v2/incidents/analyze", headers=HEADERS, json={"text": "CUDA out of memory"})
    assert result.json()["commands_executed"] is False


def test_job_delivery_idempotence(client):
    from backend.app.repositories.db import Session
    from backend.app.models.entities import Job
    from backend.app.workers.tasks import execute
    import backend.app.workers.tasks as task_module

    original = task_module.Session
    task_module.Session = Session
    try:
        with Session() as session:
            row = Job(
                owner="local-admin",
                kind="evaluation",
                config={"pairs": [{"prediction": "a", "reference": "a"}]},
            )
            session.add(row)
            session.commit()
            identifier = row.id
        execute.run(identifier)
        assert execute.run(identifier) is None
        with Session() as session:
            row = session.get(Job, identifier)
            assert row.status == "VERIFIED" and row.result["metrics"][0]["f1"] == 1
    finally:
        task_module.Session = original


def test_deployment_validation_rollback_is_not_production(client):
    payload = {"name": "deploy-base", "repository": "Qwen/Qwen2.5-0.5B-Instruct", "license": "apache-2.0"}
    model = client.post("/api/v1/models", headers=HEADERS, json=payload).json()
    versions = client.get("/api/v2/models/" + model["id"] + "/versions", headers=HEADERS).json()
    proposal = client.post(
        "/api/v2/deployments",
        headers=HEADERS,
        json={"model_id": model["id"], "candidate_version_id": versions[0]["id"]},
    ).json()
    path = "/api/v2/deployments/" + proposal["id"]
    evidence = {
        "measurements": {
            "integrity_verified": True,
            "healthy": True,
            "warmed": True,
            "quality": 0.9,
            "samples": 30,
            "error_rate": 0,
            "latency_s": 1,
            "memory_bytes": 100,
            "observed_seconds": 60,
        },
        "available_bytes": 300,
        "old_bytes": 100,
        "new_bytes": 100,
    }
    assert client.post(path + "/validate", headers=HEADERS, json=evidence).json()["state"] == "VALIDATED"
    assert (
        client.post(
            path + "/transition",
            headers=HEADERS,
            json={"event": "observe", "expected_generation": 1, "execute_production": True},
        ).status_code
        == 501
    )
    assert (
        client.post(
            path + "/transition", headers=HEADERS, json={"event": "observe", "expected_generation": 1}
        ).json()["state"]
        == "OBSERVING"
    )
    assert (
        client.post(
            path + "/transition", headers=HEADERS, json={"event": "breach", "expected_generation": 2}
        ).json()["state"]
        == "ROLLED_BACK"
    )
    assert (
        client.post(
            path + "/transition", headers=HEADERS, json={"event": "promote", "expected_generation": 2}
        ).status_code
        == 409
    )
