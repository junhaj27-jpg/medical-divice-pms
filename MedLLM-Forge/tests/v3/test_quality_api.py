H = {"Authorization": "Bearer test-api-key"}


def test_prompt_versions_render_and_reviewed_feedback(client):
    payload = {
        "name": "Synthetic review",
        "content": "Review {document}",
        "variables": {"document": "string"},
    }
    created = client.post("/api/v3/prompts", headers=H, json=payload)
    assert created.status_code == 201
    identifier = created.json()["template"]["id"]
    assert (
        client.post(f"/api/v3/prompts/{identifier}/render", headers=H, json={"document": "S1"}).json()["text"]
        == "Review S1"
    )
    assert (
        client.post(f"/api/v3/prompts/{identifier}/render", headers=H, json={"wrong": "S1"}).status_code
        == 422
    )
    version = client.post(
        f"/api/v3/prompts/{identifier}/versions",
        headers=H,
        json={**payload, "content": "Expert review {document}"},
    )
    assert version.json()["version"] == 2
    assert (
        client.get(f"/api/v3/prompts/{identifier}/versions", headers=H).json()[0]["content"]
        == payload["content"]
    )
    feedback = client.post(
        "/api/v3/feedback",
        headers=H,
        json={
            "rating": 5,
            "corrected_answer": "Synthetic evidence requires review",
            "source": "synthetic:S1",
        },
    ).json()
    assert feedback["status"] == "PENDING_REVIEW"
    assert client.get("/api/v3/feedback/export", headers=H).json()["candidates"] == []
    assert (
        client.post(
            f"/api/v3/feedback/{feedback['id']}/review",
            headers=H,
            json={"approve": True, "quality_verified": True},
        ).json()["status"]
        == "APPROVED"
    )
    assert len(client.get("/api/v3/feedback/export", headers=H).json()["candidates"]) == 1


def test_multimodal_redacts_sources_and_tables_and_voice_blocks(client):
    response = client.post(
        "/api/v3/multimodal/extract",
        headers=H,
        data={"rights_confirmed": "true"},
        files={"file": ("synthetic.csv", b"id,contact\n1,test@example.com\n", "text/csv")},
    )
    assert response.status_code == 200
    assert "test@example.com" not in response.text
    with client.websocket_connect("/api/v3/ws/audio") as ws:
        ws.send_json({"token": "test-api-key", "consent": True, "sample_rate": 16000})
        assert ws.receive_json()["status"] == "BLOCKED"
