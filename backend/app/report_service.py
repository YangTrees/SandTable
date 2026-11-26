from __future__ import annotations

import json
import logging
from typing import Any

from sqlalchemy.orm import Session

from .config import PUBLIC_BASE_URL
from .db import SessionLocal
from .models import Assessment
from .report_engine import generate_report
from .storage import storage
from .utils import iso_utc, signed_media_url

logger = logging.getLogger(__name__)


def previous_assessment_context(db: Session, row: Assessment) -> dict[str, Any]:
    """同一学生上一份已完成报告的轻量摘要，不复制整份历史报告。"""
    student_no = str(row.student_no or "").strip()
    if not student_no:
        return {}
    previous = (
        db.query(Assessment)
        .filter(
            Assessment.student_no == student_no,
            Assessment.school_name == (row.school_name or ""),
            Assessment.id != row.id,
            Assessment.report_json.isnot(None),
            Assessment.status == "completed",
            Assessment.created_at <= row.created_at,
        )
        .order_by(Assessment.created_at.desc())
        .first()
    )
    if not previous:
        return {}
    try:
        report = json.loads(previous.report_json or "{}")
    except json.JSONDecodeError:
        return {}
    chapter5 = report.get("chapter_5_risk") if isinstance(report.get("chapter_5_risk"), dict) else {}
    risk_dimensions = [
        {
            "key": str(item.get("key") or ""),
            "name": str(item.get("name") or ""),
            "level": str(item.get("level") or "L1").upper(),
            "label": str(item.get("label") or ""),
        }
        for item in (chapter5.get("dimensions") or [])
        if isinstance(item, dict)
    ]
    sample = ((report.get("meta") or {}).get("sample_quality") or {}) if isinstance(report.get("meta"), dict) else {}
    return {
        "assessment_id": previous.id,
        "report_no": str((report.get("meta") or {}).get("report_no") or f"PS-{previous.id[:8].upper()}"),
        "created_at": iso_utc(previous.created_at),
        "generated_at": str((report.get("meta") or {}).get("generated_at") or ""),
        "engine": str(previous.report_engine or ""),
        "lean_only": bool(sample.get("low_projection")),
        "representative_item_name": str(previous.representative_item_name or ""),
        "self_image": str(getattr(previous, "self_image", "") or ""),
        "risk_dimensions": risk_dimensions,
    }


def _load_report_inputs(row: Assessment, db: Session) -> tuple[dict[str, Any], bytes, bytes | None, str, str | None]:
    try:
        payload = json.loads(row.input_payload or "{}")
    except json.JSONDecodeError as exc:
        raise ValueError("原始测评数据损坏，无法生成报告") from exc
    if not isinstance(payload, dict):
        raise ValueError("原始测评数据不是 JSON 对象")

    previous = previous_assessment_context(db, row)
    if previous:
        payload["_previous_assessment"] = previous

    sandplay_bytes = storage.read_bytes(row.sandplay_image_path, row.id, "sandplay.png")
    transcript_bytes: bytes | None = None
    if row.transcript_image_path:
        try:
            transcript_bytes = storage.read_bytes(row.transcript_image_path, row.id, "transcript.png")
        except FileNotFoundError:
            logger.warning("成绩单图片不存在，按无成绩单继续生成 assessment_id=%s", row.id)

    image_url = signed_media_url(PUBLIC_BASE_URL, row.id, "sandplay.png")
    transcript_url = signed_media_url(PUBLIC_BASE_URL, row.id, "transcript.png") if transcript_bytes else None
    return payload, sandplay_bytes, transcript_bytes, image_url, transcript_url


def _set_status(assessment_id: str, status: str) -> None:
    with SessionLocal() as db:
        row = db.get(Assessment, assessment_id)
        if row is None or row.status == "completed":
            return
        row.status = status
        db.commit()


async def generate_and_store_report(
    assessment_id: str,
    *,
    attempt: int = 1,
    max_tries: int = 1,
    allow_demo_fallback: bool | None = None,
) -> bool:
    """读取评估记录和 OSS 图片，生成报告并写回数据库。

    该函数同时服务于 Redis Worker 和开发环境的 BackgroundTasks：
    - 成功返回 True；
    - 图片丢失/数据损坏等永久错误返回 False，避免无意义重试；
    - 模型临时失败在 attempt < max_tries 时抛出异常，交给 arq 重试；
    - 最后一次失败返回 False，并把状态标记为 failed。
    """
    with SessionLocal() as db:
        row = db.get(Assessment, assessment_id)
        if row is None:
            logger.warning("报告任务找不到测评记录 assessment_id=%s", assessment_id)
            return False
        if row.status == "completed" and row.report_json:
            return True
        try:
            payload, sandplay_bytes, transcript_bytes, image_url, transcript_url = _load_report_inputs(row, db)
        except FileNotFoundError:
            logger.exception("报告任务缺少原始沙盘图片 assessment_id=%s", assessment_id)
            row.status = "failed"
            db.commit()
            return False
        except ValueError:
            logger.exception("报告任务原始数据损坏 assessment_id=%s", assessment_id)
            row.status = "failed"
            db.commit()
            return False
        row.status = "running"
        db.commit()

    try:
        report, engine = await generate_report(
            payload,
            sandplay_image=sandplay_bytes,
            transcript_image=transcript_bytes,
            image_url=image_url,
            transcript_url=transcript_url,
            allow_demo_fallback=allow_demo_fallback,
        )
    except Exception:
        logger.exception("生成测评报告失败 assessment_id=%s attempt=%s/%s", assessment_id, attempt, max_tries)
        if attempt >= max_tries:
            _set_status(assessment_id, "failed")
            return False
        _set_status(assessment_id, "queued")
        raise

    with SessionLocal() as db:
        row = db.get(Assessment, assessment_id)
        if row is None:
            logger.warning("报告生成完成但测评记录不存在 assessment_id=%s", assessment_id)
            return False
        if row.status == "completed" and row.report_json:
            return True
        row.report_json = json.dumps(report, ensure_ascii=False)
        row.report_engine = engine
        row.status = "completed"
        db.commit()
    logger.info("报告生成完成 assessment_id=%s engine=%s", assessment_id, engine)
    return True
