"""Adopt a matching unversioned V1 schema, then apply additive V2 migration."""

from alembic.config import Config
from alembic import command
from sqlalchemy import create_engine, inspect
from backend.app.models.entities import Base
from backend.app.models import advanced  # noqa: F401
from backend.app.models import v3, v4  # noqa: F401
from backend.app.core.config import settings

LEGACY = {
    "models",
    "model_versions",
    "model_deployments",
    "jobs",
    "datasets",
    "documents",
    "document_chunks",
    "audit_logs",
}
V2_TABLES = LEGACY | {
    value.__tablename__
    for value in vars(advanced).values()
    if isinstance(value, type) and value.__module__ == advanced.__name__ and hasattr(value, "__tablename__")
}
V3_TABLES = V2_TABLES | {
    value.__tablename__
    for value in vars(v3).values()
    if isinstance(value, type) and value.__module__ == v3.__name__ and hasattr(value, "__tablename__")
}


V4_ENGINE_TABLES = V3_TABLES | {"inference_engines", "engine_requests", "engine_metrics", "token_events"}


def safe_upgrade(url=None):
    url = url or settings.database_url
    engine = create_engine(url)
    config = Config("backend/alembic.ini")
    # Migration env consumes the same Settings object; no unrelated database is changed.
    previous = settings.database_url
    settings.database_url = url
    try:
        inspector = inspect(engine)
        tables = set(inspector.get_table_names())
        if "alembic_version" not in tables and tables & set(Base.metadata.tables):
            known = tables & set(Base.metadata.tables)
            if known not in (LEGACY, V2_TABLES, V3_TABLES, V4_ENGINE_TABLES, set(Base.metadata.tables)):
                raise ValueError("Partial/unrecognized schema; manual migration review required")
            for name in known:
                expected = Base.metadata.tables[name]
                actual = {c["name"]: c for c in inspector.get_columns(name)}
                if set(actual) != set(expected.columns.keys()):
                    raise ValueError("Existing columns differ: " + name)
                for column in expected.columns:
                    if str(actual[column.name]["type"]).upper() != str(column.type).upper() or bool(
                        actual[column.name]["nullable"]
                    ) != bool(column.nullable):
                        raise ValueError("Existing type/nullability differs: " + name + "." + column.name)
                if set(inspector.get_pk_constraint(name)["constrained_columns"]) != set(
                    c.name for c in expected.primary_key
                ):
                    raise ValueError("Primary key mismatch: " + name)
                expected_fk = {
                    (
                        tuple(f.parent.name for f in fk.elements),
                        tuple(f.column.table.name + "." + f.column.name for f in fk.elements),
                    )
                    for fk in expected.foreign_key_constraints
                }
                actual_fk = {
                    (
                        tuple(fk["constrained_columns"]),
                        tuple(fk["referred_table"] + "." + c for c in fk["referred_columns"]),
                    )
                    for fk in inspector.get_foreign_keys(name)
                }
                if actual_fk != expected_fk:
                    raise ValueError("Foreign key mismatch: " + name)
            revision = (
                "0001"
                if known == LEGACY
                else "0002_v2"
                if known == V2_TABLES
                else "0003_v3"
                if known == V3_TABLES
                else "0004_v4_engine"
                if known == V4_ENGINE_TABLES
                else "0005_v4_research"
            )
            command.stamp(config, revision)
        command.upgrade(config, "head")
        return {
            "status": "VERIFIED",
            "tables": len(set(inspect(engine).get_table_names()) & set(Base.metadata.tables)),
            "data_deleted": False,
        }
    finally:
        settings.database_url = previous
        engine.dispose()


if __name__ == "__main__":
    import json

    print(json.dumps(safe_upgrade(), indent=2))
