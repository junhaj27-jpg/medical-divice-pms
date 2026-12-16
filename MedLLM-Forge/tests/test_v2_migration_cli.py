from alembic.config import Config
from alembic import command
from sqlalchemy import create_engine, inspect
from sqlalchemy.orm import Session
from backend.app.core.config import settings
from backend.app.models.entities import Model
from typer.testing import CliRunner
from llm.cli import app


def test_non_destructive_upgrade_downgrade(tmp_path, monkeypatch):
    url = "sqlite:///" + (tmp_path / "migration.db").as_posix()
    monkeypatch.setattr(settings, "database_url", url)
    config = Config("backend/alembic.ini")
    command.upgrade(config, "0001")
    engine = create_engine(url)
    assert len(set(inspect(engine).get_table_names()) - {"alembic_version"}) == 8
    with Session(engine) as s:
        row = Model(name="preserved", repository="Qwen/Qwen2.5-0.5B-Instruct", license="apache-2.0")
        s.add(row)
        s.commit()
        identifier = row.id
    command.upgrade(config, "0002_v2")
    assert len(set(inspect(engine).get_table_names()) - {"alembic_version"}) == 28
    with Session(engine) as s:
        assert s.get(Model, identifier).name == "preserved"
    command.downgrade(config, "0001")
    with Session(engine) as s:
        assert s.get(Model, identifier).name == "preserved"
    engine.dispose()


def test_cli_help_and_local_report(tmp_path):
    runner = CliRunner()
    assert runner.invoke(app, ["--help"]).exit_code == 0
    assert runner.invoke(app, ["train", "dpo", "--help"]).exit_code == 0
    source = tmp_path / "result.json"
    source.write_text('{"status":"SKIPPED"}')
    output = tmp_path / "report.md"
    result = runner.invoke(app, ["report", "generate", str(source), str(output)])
    assert result.exit_code == 0 and "SKIPPED" in output.read_text()
    assert runner.invoke(app, ["report", "generate", str(source), str(output)]).exit_code != 0


def test_adopt_unversioned_v1_preserves_rows(tmp_path):
    from sqlalchemy import MetaData
    from backend.app.models.entities import Base
    from scripts.migrate_safe import safe_upgrade, LEGACY

    url = "sqlite:///" + (tmp_path / "legacy.db").as_posix()
    engine = create_engine(url)
    metadata = MetaData()
    for name in LEGACY:
        Base.metadata.tables[name].to_metadata(metadata)
    metadata.create_all(engine)
    with Session(engine) as session:
        row = Model(
            name="unversioned-original", repository="Qwen/Qwen2.5-0.5B-Instruct", license="apache-2.0"
        )
        session.add(row)
        session.commit()
        identifier = row.id
    assert safe_upgrade(url)["tables"] == len(Base.metadata.tables)
    with Session(engine) as session:
        assert session.get(Model, identifier).name == "unversioned-original"
    engine.dispose()
