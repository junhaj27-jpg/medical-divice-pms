from alembic import command
from alembic.config import Config
from sqlalchemy import create_engine, inspect, text
from sqlalchemy.orm import Session
from backend.app.core.config import settings
from backend.app.models.entities import Model
from backend.app.models.v3 import CustomModelConfig


def test_v4_additive_migration_preserves_prior_rows(tmp_path, monkeypatch):
    url = "sqlite:///" + (tmp_path / "v4.db").as_posix()
    monkeypatch.setattr(settings, "database_url", url)
    config = Config("backend/alembic.ini")
    command.upgrade(config, "0003_v3")
    engine = create_engine(url)
    with Session(engine) as session:
        model = Model(name="original", repository="original", license="synthetic")
        custom = CustomModelConfig(owner="owner", name="original-config", config={"keep": True})
        session.add_all([model, custom])
        session.commit()
        ids = model.id, custom.id
    command.upgrade(config, "head")
    assert len(set(inspect(engine).get_table_names()) - {"alembic_version"}) == 74
    with Session(engine) as session:
        assert session.get(Model, ids[0]).name == "original"
        assert session.get(CustomModelConfig, ids[1]).config == {"keep": True}
        session.execute(text("PRAGMA foreign_keys=ON"))
        assert session.execute(text("PRAGMA foreign_key_check")).all() == []
    command.downgrade(config, "0003_v3")
    assert len(set(inspect(engine).get_table_names()) - {"alembic_version"}) == 52
    with Session(engine) as session:
        assert session.get(CustomModelConfig, ids[1]).config["keep"]
    engine.dispose()
