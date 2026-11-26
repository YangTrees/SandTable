from __future__ import annotations

import argparse
import os
from pathlib import Path

from sqlalchemy import create_engine, select, text
from sqlalchemy.dialects.postgresql import insert as pg_insert

from app.db import Base


SKIP_TABLES = {"admin_sessions"}  # 旧会话 token 不应跨环境复制


def _pg_url(value: str) -> str:
    if value.startswith("postgres://"):
        return "postgresql+psycopg://" + value.removeprefix("postgres://")
    if value.startswith("postgresql://"):
        return "postgresql+psycopg://" + value.removeprefix("postgresql://")
    return value


def main() -> None:
    parser = argparse.ArgumentParser(description="把 SQLite 数据迁移到 PostgreSQL")
    parser.add_argument("--sqlite", default="data/sandplay.db", help="SQLite 文件路径")
    parser.add_argument(
        "--postgres",
        default=os.getenv("DATABASE_URL", ""),
        help="PostgreSQL URL，默认读取 DATABASE_URL",
    )
    parser.add_argument("--batch-size", type=int, default=500)
    args = parser.parse_args()

    sqlite_path = Path(args.sqlite).resolve()
    if not sqlite_path.is_file():
        raise SystemExit(f"SQLite 文件不存在: {sqlite_path}")
    if not args.postgres:
        raise SystemExit("必须传 --postgres 或设置 DATABASE_URL")

    sqlite_engine = create_engine(f"sqlite:///{sqlite_path.as_posix()}", future=True)
    pg_engine = create_engine(_pg_url(args.postgres), future=True, pool_pre_ping=True)

    # 先在目标库建表；已有表不会删除。
    Base.metadata.create_all(bind=pg_engine)
    tables = [table for table in Base.metadata.sorted_tables if table.name not in SKIP_TABLES]

    with sqlite_engine.connect() as source, pg_engine.begin() as target:
        for table in tables:
            rows = [dict(row._mapping) for row in source.execute(select(table))]
            if not rows:
                print(f"{table.name}: 0")
                continue
            copied = 0
            for start in range(0, len(rows), args.batch_size):
                batch = rows[start : start + args.batch_size]
                stmt = pg_insert(table).values(batch).on_conflict_do_nothing()
                target.execute(stmt)
                copied += len(batch)
            print(f"{table.name}: {copied}")

        # 复合索引不在模型里声明，迁移后补一次，保证后台/学生端查询走索引。
        for name, target_sql in (
            ("ix_assessments_student_school_time", "assessments (student_no, school_name, created_at DESC)"),
            ("ix_assessments_status_created", "assessments (status, created_at DESC)"),
            ("ix_assessments_school_class_status", "assessments (school_name, class_name, status, created_at DESC)"),
        ):
            target.execute(text(f"CREATE INDEX IF NOT EXISTS {name} ON {target_sql}"))

    print("迁移完成。旧会话未迁移；请让用户重新登录。")


if __name__ == "__main__":
    main()
