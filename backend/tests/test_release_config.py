from __future__ import annotations

import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path


BACKEND_DIR = Path(__file__).resolve().parents[1]
CHILD = r"""
import sys
from fastapi.testclient import TestClient
from app.main import app
try:
    with TestClient(app):
        pass
except Exception as exc:
    print(type(exc).__name__ + ": " + str(exc))
    sys.exit(2)
print("STARTUP_OK")
"""


def _production_env(**overrides: str) -> dict[str, str]:
    data_dir = tempfile.mkdtemp(prefix="sandplay_release_cfg_")
    env = {
        "APP_ENV": "production",
        "DATA_DIR": data_dir,
        "DATABASE_URL": f"sqlite:///{data_dir}/test.db",
        "PUBLIC_BASE_URL": "https://sandplay.example.com",
        "CORS_ORIGINS": "https://sandplay.example.com",
        "ENABLE_API_DOCS": "false",
        "ENABLE_MANUAL": "false",
        "SEED_DEMO_USERS": "false",
        "ALLOW_DEMO_REPORT": "false",
        "ENABLE_SERVICE_TOKEN": "false",
        "MEDIA_SIGNING_SECRET": "release-test-media-secret-0123456789abcdef",
        "ADMIN_INITIAL_ACCOUNT": "release.admin",
        "ADMIN_INITIAL_PASSWORD": "ReleaseTest123!",
        "MULTIMODAL_API_KEY": "",
    }
    env.update(overrides)
    return env


class ProductionConfigGuardTests(unittest.TestCase):
    def _run(self, **overrides: str) -> subprocess.CompletedProcess[str]:
        env = os.environ.copy()
        env.update(_production_env(**overrides))
        return subprocess.run(
            [sys.executable, "-c", CHILD],
            cwd=BACKEND_DIR,
            env=env,
            capture_output=True,
            text=True,
            timeout=30,
        )

    def test_valid_production_config_starts(self) -> None:
        result = self._run()
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertIn("STARTUP_OK", result.stdout)

    def test_rejects_unknown_app_env(self) -> None:
        result = self._run(APP_ENV="staging")
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("APP_ENV", result.stdout + result.stderr)

    def test_rejects_http_public_base_url(self) -> None:
        result = self._run(PUBLIC_BASE_URL="http://sandplay.example.com")
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("PUBLIC_BASE_URL", result.stdout + result.stderr)

    def test_rejects_http_cors_origin(self) -> None:
        result = self._run(CORS_ORIGINS="http://sandplay.example.com")
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("CORS_ORIGINS", result.stdout + result.stderr)

    def test_rejects_short_media_secret(self) -> None:
        result = self._run(MEDIA_SIGNING_SECRET="short")
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("MEDIA_SIGNING_SECRET", result.stdout + result.stderr)

    def test_rejects_media_secret_reusing_counselor_token(self) -> None:
        shared = "shared-release-token-0123456789abcdef"
        result = self._run(COUNSELOR_TOKEN=shared, MEDIA_SIGNING_SECRET=shared)
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("MEDIA_SIGNING_SECRET", result.stdout + result.stderr)

    def test_rejects_service_token(self) -> None:
        result = self._run(ENABLE_SERVICE_TOKEN="true")
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("ENABLE_SERVICE_TOKEN", result.stdout + result.stderr)

    def test_rejects_demo_report(self) -> None:
        result = self._run(ALLOW_DEMO_REPORT="true")
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("ALLOW_DEMO_REPORT", result.stdout + result.stderr)

    def test_rejects_api_docs(self) -> None:
        result = self._run(ENABLE_API_DOCS="true")
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("ENABLE_API_DOCS", result.stdout + result.stderr)

    def test_rejects_manual(self) -> None:
        result = self._run(ENABLE_MANUAL="true")
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("ENABLE_MANUAL", result.stdout + result.stderr)

    def test_rejects_seed_demo_users(self) -> None:
        result = self._run(SEED_DEMO_USERS="true")
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("SEED_DEMO_USERS", result.stdout + result.stderr)


if __name__ == "__main__":
    unittest.main()
