"""生产部署时执行一次：建表、建索引并初始化管理员账号。

应用进程默认在 production 环境不再执行建表，避免多个 Uvicorn Worker
同时 CREATE INDEX / CREATE TABLE 造成锁竞争。
"""

from __future__ import annotations

from app.admin_api import ensure_admin_seed
from app.db import SessionLocal, init_db


def main() -> None:
    init_db()
    with SessionLocal() as db:
        ensure_admin_seed(db)
    print("数据库初始化完成（表、索引、管理员种子）")


if __name__ == "__main__":
    main()
