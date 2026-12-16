from backend.app.models.entities import Job
from backend.app.security.auth import issue_token

H = {"Authorization": "Bearer test-api-key"}


def test_real_job_experiment_report_and_owner_acl(client, monkeypatch):
    import backend.app.api.v3 as api_v3
    import backend.app.repositories.db as database
    import backend.app.workers.tasks as tasks

    monkeypatch.setattr(api_v3, "dispatch", lambda identifier: None)
    monkeypatch.setattr(tasks, "Session", database.Session)
    response = client.post(
        "/api/v1/experiments/run",
        headers=H,
        json={"operation": "engine_benchmark", "config": {"repeats": 3, "concurrency": 1}},
    )
    assert response.status_code == 202
    identifier = response.json()["id"]
    tasks.execute.run(identifier)
    result = client.get("/api/v1/jobs/" + identifier, headers=H).json()
    assert result["status"] == "VERIFIED"
    record_id = result["result"]["experiment_record_id"]
    exported = client.post(
        "/api/v1/reports/generate", headers=H, json={"experiment_id": record_id, "format": "markdown"}
    ).json()
    tasks.execute.run(exported["id"])
    report_job = client.get("/api/v1/jobs/" + exported["id"], headers=H).json()
    assert report_job["status"] == "VERIFIED"
    report = client.get(report_job["result"]["download_url"], headers=H)
    assert report.status_code == 200 and "15. 결론" in report.text
    other = {"Authorization": "Bearer " + issue_token("other-owner", "viewer")}
    assert client.get(report_job["result"]["download_url"], headers=other).status_code == 404
    assert client.get("/api/v1/experiments", headers=other).json() == []
    with database.Session() as session:
        assert session.get(Job, identifier).result["metrics"]["kv_bytes_after"] == 0


def test_invalid_experiment_is_not_queued(client):
    assert (
        client.post(
            "/api/v1/experiments/run",
            headers=H,
            json={"operation": "engine_benchmark", "config": {"repeats": 100000}},
        ).status_code
        == 422
    )


def test_exact_cache_api_isolated_by_user_and_risk(client):
    client.post("/api/v1/engine/load", headers=H, json={})
    payload = {
        "prompt": "Synthetic memo color",
        "max_new_tokens": 2,
        "use_exact_cache": True,
        "low_risk_synthetic": True,
    }
    first = client.post("/api/v1/engine/generate", headers=H, json=payload).json()
    second = client.post("/api/v1/engine/generate", headers=H, json=payload).json()
    assert not first.get("cache_hit", False) and second["cache_hit"]
    other = {"Authorization": "Bearer " + issue_token("cache-other", "viewer")}
    assert (
        not client.post("/api/v1/engine/generate", headers=other, json=payload).json().get("cache_hit", False)
    )
    risky = payload | {"prompt": "Approve product for a patient"}
    client.post("/api/v1/engine/generate", headers=H, json=risky)
    assert not client.post("/api/v1/engine/generate", headers=H, json=risky).json().get("cache_hit", False)
    assert client.get("/api/v1/cache/statistics", headers=H).json()["semantic_enabled"] is False
