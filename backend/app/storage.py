from __future__ import annotations

import logging
from pathlib import Path
from typing import Any
from urllib.parse import urlparse

from .config import (
    DATA_DIR,
    OSS_ACCESS_KEY_ID,
    OSS_ACCESS_KEY_SECRET,
    OSS_BUCKET,
    OSS_CONFIGURED,
    OSS_ECS_ROLE_NAME,
    OSS_ENDPOINT,
    OSS_KEY_PREFIX,
    OSS_PUBLIC_ENDPOINT,
    OSS_SIGNED_URL_TTL_SECONDS,
    UPLOAD_DIR,
)

logger = logging.getLogger(__name__)

_OSS_SCHEME = "oss://"


def _object_key(assessment_id: str, filename: str) -> str:
    return f"{OSS_KEY_PREFIX}/{assessment_id}/{filename}".strip("/")


class ObjectStorage:
    """上传对象存储适配层。

    开发环境没有 OSS 配置时，继续写本地 `UPLOAD_DIR`，让原有单机调试不受影响。
    生产环境由 `_validate_release_config()` 强制要求 OSS 配置，避免误把图片写进
    容器本地盘而无法在多台应用节点之间共享。
    """

    def __init__(self) -> None:
        self._bucket: Any | None = None
        self._public_bucket: Any | None = None

    @property
    def configured(self) -> bool:
        return OSS_CONFIGURED

    def _get_auth(self) -> Any:
        import oss2

        if OSS_ECS_ROLE_NAME:
            # ECS 实例 RAM 角色：从实例元数据服务动态取 STS 凭证，避免把 AK/SK 写进环境变量。
            role_url = (
                "http://100.100.100.200/latest/meta-data/ram/security-credentials/"
                f"{OSS_ECS_ROLE_NAME}"
            )
            provider = oss2.EcsRamRoleCredentialsProvider(role_url)
            return oss2.ProviderAuth(provider)
        return oss2.Auth(OSS_ACCESS_KEY_ID, OSS_ACCESS_KEY_SECRET)

    def _get_bucket(self, public: bool = False) -> Any:
        if not self.configured:
            raise RuntimeError("未配置 OSS_BUCKET / OSS_ENDPOINT / OSS 鉴权信息")
        if public:
            if self._public_bucket is None:
                import oss2  # 延迟导入：未配置 OSS 的开发环境不需要安装 oss2

                self._public_bucket = oss2.Bucket(
                    self._get_auth(),
                    OSS_PUBLIC_ENDPOINT or OSS_ENDPOINT,
                    OSS_BUCKET,
                )
            return self._public_bucket
        if self._bucket is None:
            import oss2

            self._bucket = oss2.Bucket(self._get_auth(), OSS_ENDPOINT, OSS_BUCKET)
        return self._bucket

    def store_bytes(self, assessment_id: str, filename: str, content: bytes) -> str:
        if self.configured:
            key = _object_key(assessment_id, filename)
            self._get_bucket().put_object(
                key,
                content,
                headers={"Content-Type": "image/png"},
            )
            return f"{_OSS_SCHEME}{OSS_BUCKET}/{key}"
        directory = UPLOAD_DIR / assessment_id
        directory.mkdir(parents=True, exist_ok=True)
        path = directory / filename
        path.write_bytes(content)
        return str(path)

    def _parse_ref(self, stored_ref: str) -> tuple[str, str] | None:
        if not stored_ref.startswith(_OSS_SCHEME):
            return None
        parsed = urlparse(stored_ref)
        bucket = parsed.netloc
        key = parsed.path.lstrip("/")
        if not bucket or not key:
            return None
        return bucket, key

    def read_bytes(
        self,
        stored_ref: str | None,
        assessment_id: str,
        filename: str,
    ) -> bytes:
        if stored_ref:
            parsed = self._parse_ref(stored_ref)
            if parsed:
                bucket, key = parsed
                if bucket != OSS_BUCKET:
                    raise FileNotFoundError(f"对象不属于当前 OSS Bucket: {bucket}")
                return self._get_bucket().get_object(key).read()
            path = Path(stored_ref)
            if path.is_file():
                return path.read_bytes()

        # 新记录尚未写入路径、或历史记录只有相对路径时，按标准 OSS key 再试一次。
        if self.configured:
            key = _object_key(assessment_id, filename)
            if self._get_bucket().object_exists(key):
                return self._get_bucket().get_object(key).read()

        # 兼容旧版本只存了相对路径的情况。
        legacy = UPLOAD_DIR / assessment_id / filename
        if legacy.is_file():
            return legacy.read_bytes()
        relative = DATA_DIR / assessment_id / filename
        if relative.is_file():
            return relative.read_bytes()
        raise FileNotFoundError(f"图片不存在: {stored_ref or legacy}")

    def exists(self, stored_ref: str | None, assessment_id: str, filename: str) -> bool:
        try:
            self.read_bytes(stored_ref, assessment_id, filename)
            return True
        except FileNotFoundError:
            return False

    def signed_url(
        self,
        stored_ref: str | None,
        assessment_id: str,
        filename: str,
        expires: int | None = None,
    ) -> str:
        """为 OSS 私有对象签发短期 GET URL；本地存储返回空字符串。"""
        if not self.configured:
            return ""
        key = _object_key(assessment_id, filename)
        if stored_ref:
            parsed = self._parse_ref(stored_ref)
            if parsed:
                _, key = parsed
        ttl = max(60, expires or OSS_SIGNED_URL_TTL_SECONDS)
        return self._get_bucket(public=True).sign_url("GET", key, ttl, slash_safe=True)

    def delete(self, stored_ref: str | None, assessment_id: str, filename: str) -> None:
        if self.configured:
            key = _object_key(assessment_id, filename)
            if stored_ref:
                parsed = self._parse_ref(stored_ref)
                if parsed:
                    _, key = parsed
            self._get_bucket().delete_object(key)
            return
        for path in (Path(stored_ref or ""), UPLOAD_DIR / assessment_id / filename):
            try:
                if path.is_file():
                    path.unlink()
            except OSError:
                logger.warning("删除本地图片失败: %s", path, exc_info=True)


storage = ObjectStorage()
