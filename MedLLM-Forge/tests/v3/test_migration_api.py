from alembic import command
from alembic.config import Config
from sqlalchemy import create_engine, inspect
from sqlalchemy.orm import Session
from backend.app.models.entities import Model
from backend.app.models.advanced import ResearchExperiment
from backend.app.core.config import settings


def test_v2_v3_preserve_rows_and_downgrade(tmp_path, monkeypatch):
    url = "sqlite:///" + (tmp_path / "v3.db").as_posix()
    monkeypatch.setattr(settings, "database_url", url)
    config = Config("backend/alembic.ini")
    command.upgrade(config, "0002_v2")
    engine = create_engine(url)
    with Session(engine) as s:
        a = Model(name="preserve-v1", repository="fixture", license="synthetic")
        b = ResearchExperiment(
            owner="a", name="preserve-v2", hypothesis="test", configuration={}, command="test"
        )
        s.add_all([a, b])
        s.commit()
        aid, bid = a.id, b.id
    command.upgrade(config, "0003_v3")
    assert len(set(inspect(engine).get_table_names()) - {"alembic_version"}) == 52
    with Session(engine) as s:
        assert s.get(Model, aid).name == "preserve-v1"
        assert s.get(ResearchExperiment, bid).name == "preserve-v2"
    command.downgrade(config, "0002_v2")
    assert len(set(inspect(engine).get_table_names()) - {"alembic_version"}) == 28
    with Session(engine) as s:
        assert s.get(ResearchExperiment, bid).name == "preserve-v2"
    engine.dispose()


def test_inspect_meta_and_validation(client):
    headers = {"Authorization": "Bearer test-api-key"}
    response = client.get("/api/v3/transformer/inspect", headers=headers)
    assert response.status_code == 200
    assert response.json()["parameters"] > 0
    assert client.get("/api/v3/transformer/inspect?preset=unknown", headers=headers).status_code == 422
    assert (
        client.post("/api/v3/transformer/train", headers=headers, json={"texts": ["x" * 200]}).status_code
        == 422
    )
