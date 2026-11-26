from __future__ import annotations

import os
from pathlib import Path

try:
    from dotenv import load_dotenv
except Exception:  # pragma: no cover - python-dotenv is optional at runtime
    load_dotenv = None

BASE_DIR = Path(__file__).resolve().parent.parent
if load_dotenv:
    load_dotenv(BASE_DIR / ".env")


def _env(name: str, default: str = "") -> str:
    return os.getenv(name, default).strip()


APP_ENV = _env("APP_ENV", "development").lower()
DATA_DIR = Path(_env("DATA_DIR", str(BASE_DIR / "data"))).resolve()
UPLOAD_DIR = DATA_DIR / "uploads"
DATABASE_URL = _env("DATABASE_URL", f"sqlite:///{DATA_DIR / 'sandplay.db'}")
PUBLIC_BASE_URL = _env("PUBLIC_BASE_URL", "http://127.0.0.1:8000").rstrip("/")

# PostgreSQL 连接池。SQLite 不使用这些参数。
DB_POOL_SIZE = int(_env("DB_POOL_SIZE", "10"))
DB_MAX_OVERFLOW = int(_env("DB_MAX_OVERFLOW", "5"))
DB_POOL_RECYCLE_SECONDS = int(_env("DB_POOL_RECYCLE_SECONDS", "1800"))
DB_POOL_TIMEOUT_SECONDS = int(_env("DB_POOL_TIMEOUT_SECONDS", "30"))
DB_SSLMODE = _env("DB_SSLMODE", "require" if APP_ENV == "production" else "prefer")
# 生产环境多 Worker / 多实例启动时不要在应用内并发建表；改为部署时执行一次 scripts/init_db.py。
INIT_DB_ON_STARTUP = _env(
    "INIT_DB_ON_STARTUP", "false" if APP_ENV == "production" else "true"
).lower() in {"1", "true", "yes", "on"}

# 上传对象存储。生产环境必须使用 OSS；开发环境未配置时回退到本地 UPLOAD_DIR。
OSS_BUCKET = _env("OSS_BUCKET")
OSS_ENDPOINT = _env("OSS_ENDPOINT")
OSS_PUBLIC_ENDPOINT = _env("OSS_PUBLIC_ENDPOINT") or OSS_ENDPOINT
OSS_ACCESS_KEY_ID = _env("OSS_ACCESS_KEY_ID")
OSS_ACCESS_KEY_SECRET = _env("OSS_ACCESS_KEY_SECRET")
OSS_ECS_ROLE_NAME = _env("OSS_ECS_ROLE_NAME")
OSS_KEY_PREFIX = _env("OSS_KEY_PREFIX", "assessments").strip("/")
OSS_SIGNED_URL_TTL_SECONDS = int(_env("OSS_SIGNED_URL_TTL_SECONDS", "3600"))
OSS_CONFIGURED = bool(
    OSS_BUCKET
    and OSS_ENDPOINT
    and (
        (OSS_ACCESS_KEY_ID and OSS_ACCESS_KEY_SECRET)
        or OSS_ECS_ROLE_NAME
    )
)

# 报告任务队列。开发环境默认关闭并退回 FastAPI BackgroundTasks；
# 生产环境默认开启，必须配置 Redis，避免进程重启丢任务。
REDIS_URL = _env("REDIS_URL")
REPORT_QUEUE_ENABLED = _env(
    "REPORT_QUEUE_ENABLED", "true" if APP_ENV == "production" else "false"
).lower() in {"1", "true", "yes", "on"}
REPORT_QUEUE_NAME = _env("REPORT_QUEUE_NAME", "sandplay:reports")
REPORT_WORKER_MAX_JOBS = int(_env("REPORT_WORKER_MAX_JOBS", "50"))
REPORT_JOB_TIMEOUT_SECONDS = int(_env("REPORT_JOB_TIMEOUT_SECONDS", "300"))
REPORT_JOB_MAX_TRIES = int(_env("REPORT_JOB_MAX_TRIES", "3"))

# 服务令牌只用于受控运维脚本。默认关闭，且不再提供任何内置默认值。
COUNSELOR_TOKEN = _env("COUNSELOR_TOKEN")
ENABLE_SERVICE_TOKEN = _env("ENABLE_SERVICE_TOKEN", "false").lower() in {"1", "true", "yes", "on"}

ADMIN_INITIAL_ACCOUNT = _env("ADMIN_INITIAL_ACCOUNT", "admin")
ADMIN_INITIAL_NAME = _env("ADMIN_INITIAL_NAME", "系统管理员")
ADMIN_INITIAL_PASSWORD = _env("ADMIN_INITIAL_PASSWORD")
SEED_DEMO_USERS = _env("SEED_DEMO_USERS", "false").lower() in {"1", "true", "yes", "on"}
ADMIN_SESSION_HOURS = int(_env("ADMIN_SESSION_HOURS", "12"))
ADMIN_MAX_LOGIN_FAILURES = int(_env("ADMIN_MAX_LOGIN_FAILURES", "5"))
ADMIN_LOCK_MINUTES = int(_env("ADMIN_LOCK_MINUTES", "15"))

MULTIMODAL_API_KEY = _env("MULTIMODAL_API_KEY")
MULTIMODAL_BASE_URL = _env("MULTIMODAL_BASE_URL", "https://api.openai.com/v1").rstrip("/")
MULTIMODAL_MODEL = _env("MULTIMODAL_MODEL", "gpt-4o-mini")
MULTIMODAL_TIMEOUT_SECONDS = int(_env("MULTIMODAL_TIMEOUT_SECONDS", "180"))
ALLOW_DEMO_REPORT = _env("ALLOW_DEMO_REPORT", "false").lower() in {"1", "true", "yes", "on"}

# 默认值不再放开全部来源；未显式配置时只允许公开站点自身。
CORS_ORIGINS = [
    item.strip()
    for item in _env("CORS_ORIGINS", PUBLIC_BASE_URL).split(",")
    if item.strip()
]
SHARE_DEFAULT_EXPIRES_DAYS = int(_env("SHARE_DEFAULT_EXPIRES_DAYS", "30"))
ENABLE_API_DOCS = _env("ENABLE_API_DOCS", "true").lower() in {"1", "true", "yes", "on"}
# 内部操作手册含后台截图与示例账号信息，生产环境默认不对公网提供。
ENABLE_MANUAL = _env("ENABLE_MANUAL", "false" if APP_ENV == "production" else "true").lower() in {"1", "true", "yes", "on"}


# 沙盘图与成绩单图片使用短期签名 URL，避免 /media 目录被公开枚举。
# 生产环境必须配置独立随机值；开发环境退化为本地固定值，重启后已发出的旧链接会失效。
_MEDIA_SECRET_CONFIGURED = bool(_env("MEDIA_SIGNING_SECRET") or COUNSELOR_TOKEN)
MEDIA_SIGNING_SECRET_CONFIGURED = _MEDIA_SECRET_CONFIGURED

MEDIA_SIGNING_SECRET = _env("MEDIA_SIGNING_SECRET") or COUNSELOR_TOKEN or "dev-media-signing-only"
MEDIA_SIGNED_URL_TTL_SECONDS = int(_env("MEDIA_SIGNED_URL_TTL_SECONDS", "604800"))



DATA_DIR.mkdir(parents=True, exist_ok=True)
UPLOAD_DIR.mkdir(parents=True, exist_ok=True)
