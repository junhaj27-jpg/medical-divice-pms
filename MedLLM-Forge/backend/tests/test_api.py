import json
from backend.app.core.config import settings
from backend.app.security.auth import issue_token

HEADERS = {"Authorization": "Bearer test-api-key"}


def test_health_and_ready(client):
    assert client.get("/api/v1/health").json()["status"] == "ok"
    assert client.get("/api/v1/ready").json()["database"] == "ready"


def test_auth_required(client):
    assert client.get("/api/v1/models").status_code == 401
    assert client.get("/api/v1/models", headers={"Authorization": "Bearer invalid"}).status_code == 401


def test_model_registration_version_duplicate_and_allowlist(client):
    payload = {"name": "qwen", "repository": "Qwen/Qwen2.5-0.5B-Instruct", "license": "apache-2.0"}
    response = client.post("/api/v1/models", json=payload, headers=HEADERS)
    assert response.status_code == 201
    assert response.json()["status"] == "registered"
    assert client.post("/api/v1/models", json=payload, headers=HEADERS).status_code == 409
    assert (
        client.post(
            "/api/v1/models", json={**payload, "repository": "untrusted/code"}, headers=HEADERS
        ).status_code
        == 422
    )
    assert (
        client.post("/api/v1/models/" + response.json()["id"] + "/deploy", headers=HEADERS).status_code == 501
    )


def test_rbac(client):
    headers = {"Authorization": "Bearer " + issue_token("viewer", "viewer")}
    assert client.get("/api/v1/models", headers=headers).status_code == 200
    assert (
        client.post(
            "/api/v1/models",
            headers=headers,
            json={"name": "a", "repository": "Qwen/Qwen2.5-0.5B-Instruct", "license": "apache-2.0"},
        ).status_code
        == 403
    )


def test_no_fake_inference(client):
    response = client.post(
        "/api/v1/chat/completions", headers=HEADERS, json={"messages": [{"role": "user", "content": "hi"}]}
    )
    assert response.status_code == 503
    assert client.post("/api/v1/completions", headers=HEADERS, json={"prompt": "hello"}).status_code == 503
    result = client.post(
        "/api/v1/batch/completions",
        headers=HEADERS,
        json={"requests": [{"messages": [{"role": "user", "content": "hi"}]}]},
    )
    assert result.json()["results"][0]["error"]["status"] == 503


def test_tool_endpoint_and_boundaries(client):
    response = client.post(
        "/api/v1/tools/call",
        headers=HEADERS,
        json={"name": "calculate_metrics", "arguments": {"prediction": "CAPA", "reference": "CAPA"}},
    )
    assert response.json()["f1"] == 1
    assert (
        client.post(
            "/api/v1/tools/call", headers=HEADERS, json={"name": "shell", "arguments": {}}
        ).status_code
        == 422
    )
    assert (
        client.post(
            "/api/v1/tools/call",
            headers=HEADERS,
            json={"name": "retrieve_document", "arguments": {"document_id": "missing"}},
        ).status_code
        == 422
    )


def test_upload_search_and_owner_isolation(client):
    response = client.post(
        "/api/v1/documents/upload",
        headers=HEADERS,
        files={"file": ("capa.txt", "CAPA effectiveness verification missing.", "text/plain")},
    )
    assert response.status_code == 201
    query = {"query": "CAPA effectiveness"}
    result = client.post("/api/v1/rag/search", headers=HEADERS, json=query).json()
    assert result["results"][0]["page"] == 1
    other = {"Authorization": "Bearer " + issue_token("other-user", "viewer")}
    assert client.post("/api/v1/rag/search", headers=other, json=query).json()["results"] == []
    assert (
        client.post("/api/v1/rag/query", headers=other, json=query).json()["status"]
        == "insufficient_evidence"
    )


def test_upload_pii_and_invalid_extension(client):
    assert (
        client.post(
            "/api/v1/documents/upload", headers=HEADERS, files={"file": ("x.txt", "contact test@example.com")}
        ).status_code
        == 422
    )
    assert (
        client.post(
            "/api/v1/documents/upload", headers=HEADERS, files={"file": ("x.exe", b"abc")}
        ).status_code
        == 422
    )


def test_dataset_upload_dedup(client):
    row = json.dumps({"instruction": "Extract", "input": "Synthetic CAPA", "output": "{}"})
    response = client.post("/api/v1/datasets", headers=HEADERS, files={"file": ("x.jsonl", row + "\n" + row)})
    assert response.status_code == 201
    assert response.json()["count"] == 1
    assert response.json()["report"]["duplicates_removed"] == 1


def test_rate_limit(client):
    original = settings.rate_limit
    try:
        settings.rate_limit = 1
        assert client.get("/api/v1/models", headers=HEADERS).status_code == 200
        assert client.get("/api/v1/models", headers=HEADERS).status_code == 429
    finally:
        settings.rate_limit = original


def test_schema_validation(client):
    assert (
        client.post(
            "/api/v1/chat/completions", headers=HEADERS, json={"messages": [], "temperature": 4}
        ).status_code
        == 422
    )
    assert (
        client.post(
            "/api/v1/training/jobs", headers=HEADERS, json={"dataset_id": "missing", "method": "shell"}
        ).status_code
        == 422
    )


def test_upload_size(client):
    original = settings.max_upload_bytes
    try:
        settings.max_upload_bytes = 16
        assert (
            client.post(
                "/api/v1/documents/upload", headers=HEADERS, files={"file": ("a.txt", "x" * 17)}
            ).status_code
            == 413
        )
    finally:
        settings.max_upload_bytes = original
