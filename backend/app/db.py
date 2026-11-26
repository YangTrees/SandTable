from __future__ import annotations

from pathlib import Path

from sqlalchemy import create_engine, inspect, text
from sqlalchemy.orm import DeclarativeBase, sessionmaker

from .config import (
    DATABASE_URL,
    DATA_DIR,
    DB_MAX_OVERFLOW,
    DB_POOL_RECYCLE_SECONDS,
    DB_POOL_SIZE,
    DB_POOL_TIMEOUT_SECONDS,
    DB_SSLMODE,
)


def _normalise_database_url(url: str) -> str:
    if url.startswith("sqlite:///"):
        raw = url.removeprefix("sqlite:///")
        path = Path(raw)
        if not path.is_absolute():
            path = (DATA_DIR.parent / path).resolve()
        path.parent.mkdir(parents=True, exist_ok=True)
        return f"sqlite:///{path.as_posix()}"
    # 阿里云 RDS / 常见 PaaS 常给出 postgres://，统一成 psycopg 驱动。
    if url.startswith("postgres://"):
        return "postgresql+psycopg://" + url.removeprefix("postgres://")
    if url.startswith("postgresql://"):
        return "postgresql+psycopg://" + url.removeprefix("postgresql://")
    return url


class Base(DeclarativeBase):
    pass


DATABASE_URL_RESOLVED = _normalise_database_url(DATABASE_URL)
if DATABASE_URL_RESOLVED.startswith("sqlite"):
    engine_kwargs = {
        "connect_args": {"check_same_thread": False},
    }
else:
    engine_kwargs = {
        "pool_size": DB_POOL_SIZE,
        "max_overflow": DB_MAX_OVERFLOW,
        "pool_recycle": DB_POOL_RECYCLE_SECONDS,
        "pool_timeout": DB_POOL_TIMEOUT_SECONDS,
        "connect_args": {"sslmode": DB_SSLMODE} if DB_SSLMODE else {},
    }
engine = create_engine(
    DATABASE_URL_RESOLVED,
    future=True,
    pool_pre_ping=True,
    **engine_kwargs,
)
SessionLocal = sessionmaker(bind=engine, autoflush=False, autocommit=False, expire_on_commit=False)


def init_db() -> None:
    from . import models  # noqa: F401  (register mappers)

    Base.metadata.create_all(bind=engine)
    _migrate_legacy_schema()
    _ensure_indexes()


def _ensure_indexes() -> None:
    """给已存在的库补复合索引；新库由 create_all 建表后再补一次。

    这些索引服务两类高频查询：
    - 学生端按学号/学校查上一份报告；
    - 后台按状态/时间倒序列报告。
    """
    indexes = (
        (
            "ix_assessments_student_school_time",
            "assessments (student_no, school_name, created_at DESC)",
        ),
        (
            "ix_assessments_status_created",
            "assessments (status, created_at DESC)",
        ),
        (
            "ix_assessments_school_class_status",
            "assessments (school_name, class_name, status, created_at DESC)",
        ),
    )
    with engine.begin() as connection:
        for name, target in indexes:
            connection.execute(
                text(f"CREATE INDEX IF NOT EXISTS {name} ON {target}")
            )


def _migrate_legacy_schema() -> None:
    """SQLite / PostgreSQL 通用的轻量迁移。

    create_all 不会给已存在的表补列。这里只做向后兼容的 ADD COLUMN，
    不删除、不重命名任何历史数据。
    """
    migrations = {
        "assessments": [
            ("school_name", "VARCHAR(120) DEFAULT ''"),
            ("class_name", "VARCHAR(80) DEFAULT ''"),
            ("seat_no", "VARCHAR(40) DEFAULT ''"),
            ("contact_phone", "VARCHAR(80) DEFAULT ''"),
            ("academic_scores_json", "TEXT DEFAULT '{}'"),
            ("self_image", "VARCHAR(120) DEFAULT ''"),
            ("self_image_note", "TEXT"),
            ("report_revision", "INTEGER DEFAULT 0"),
        ],
        "report_reviews": [
            ("ai_report_json", "TEXT"),
            ("draft_report_json", "TEXT"),
            ("draft_note", "TEXT DEFAULT ''"),
            ("draft_updated_at", "TIMESTAMP"),
            ("review_applied_at", "TIMESTAMP"),
        ],
        "admin_users": [
            ("password_hash", "VARCHAR(255) DEFAULT ''"),
            ("last_login_at", "TIMESTAMP"),
            ("login_failed_count", "INTEGER DEFAULT 0"),
            ("locked_until", "TIMESTAMP"),
        ],
    }
    inspector = inspect(engine)
    existing_tables = set(inspector.get_table_names())
    with engine.begin() as connection:
        for table, columns in migrations.items():
            if table not in existing_tables:
                continue
            existing_columns = {column["name"] for column in inspector.get_columns(table)}
            for name, ddl in columns:
                if name in existing_columns:
                    continue
                connection.execute(text(f"ALTER TABLE {table} ADD COLUMN {name} {ddl}"))


def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()
