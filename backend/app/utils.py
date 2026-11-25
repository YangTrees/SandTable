from __future__ import annotations

import base64
import hashlib
import hmac
import json
import re
import secrets
import time
from datetime import datetime, timezone
from typing import Any

from .config import MEDIA_SIGNED_URL_TTL_SECONDS, MEDIA_SIGNING_SECRET


def new_id(prefix: str = "") -> str:
    return f"{prefix}{secrets.token_hex(8)}"


def new_share_token() -> str:
    return secrets.token_urlsafe(32)


def iso_utc(value: datetime | None) -> str | None:
    if value is None:
        return None
    if value.tzinfo is None:
        value = value.replace(tzinfo=timezone.utc)
    return value.astimezone(timezone.utc).isoformat().replace("+00:00", "Z")


_MEDIA_URL_RE = re.compile(r"(/media/([A-Za-z0-9_-]+)/([A-Za-z0-9_.-]+))(?:\?[^\s\"'<>]*)?")
_MEDIA_ID_RE = re.compile(r"^[A-Za-z0-9_-]+$")
_MEDIA_NAME_RE = re.compile(r"^[A-Za-z0-9_.-]+$")


def media_signature(assessment_id: str, filename: str, expires: int) -> str:
    message = f"{assessment_id}/{filename}:{expires}".encode("utf-8")
    digest = hmac.new(MEDIA_SIGNING_SECRET.encode("utf-8"), message, hashlib.sha256).digest()
    return base64.urlsafe_b64encode(digest).decode("ascii").rstrip("=")


def signed_media_url(base_url: str, assessment_id: str, filename: str) -> str:
    if not _MEDIA_ID_RE.fullmatch(str(assessment_id)) or not _MEDIA_NAME_RE.fullmatch(str(filename)):
        return ""
    expires = int(time.time()) + max(60, MEDIA_SIGNED_URL_TTL_SECONDS)
    signature = media_signature(assessment_id, filename, expires)
    return f"{base_url.rstrip('/')}/media/{assessment_id}/{filename}?exp={expires}&sig={signature}"


def sign_report_media(value: Any, assessment_id: str) -> Any:
    """给报告中的沙盘图 / 成绩单地址追加短期签名，避免公开静态目录被枚举。"""
    if isinstance(value, dict):
        return {key: sign_report_media(item, assessment_id) for key, item in value.items()}
    if isinstance(value, list):
        return [sign_report_media(item, assessment_id) for item in value]
    if isinstance(value, str):
        def replace(match: re.Match[str]) -> str:
            path, owner, filename = match.group(1), match.group(2), match.group(3)
            if owner != assessment_id:
                return match.group(0)
            expires = int(time.time()) + max(60, MEDIA_SIGNED_URL_TTL_SECONDS)
            signature = media_signature(owner, filename, expires)
            return f"{path}?exp={expires}&sig={signature}"

        return _MEDIA_URL_RE.sub(replace, value)
    return value


def clean_json_text(text: str) -> str:
    """容忍模型返回的 Markdown 代码围栏。"""
    text = text.strip()
    text = re.sub(r"^```(?:json)?\s*", "", text, flags=re.IGNORECASE)
    text = re.sub(r"\s*```$", "", text)
    start = text.find("{")
    end = text.rfind("}")
    if start >= 0 and end > start:
        return text[start : end + 1]
    return text


def parse_json_object(text: str) -> Any:
    """解析模型返回的 JSON 对象，忽略对象结束后的附加说明或第二段内容。"""
    cleaned = clean_json_text(text)
    try:
        return json.loads(cleaned)
    except json.JSONDecodeError:
        start = cleaned.find("{")
        if start < 0:
            raise
        value, _ = json.JSONDecoder().raw_decode(cleaned, start)
        return value


def report_chapter_count(report: dict[str, Any]) -> int:
    return sum(1 for key in report if re.fullmatch(r"chapter_[1-9]_[a-z_]+", key))


_PUBLIC_INTERNAL_PREFIXES = (
    "process_", "terrain_", "heightmap_", "quality_", "sample_",
    "generation_", "review_", "counselor_", "risk_",
)
_PUBLIC_INTERNAL_KEYS = {
    "teacher_observation", "teacher_note", "teacher_notes", "teacher_actions",
    "decision_basis", "item_category_stats", "item_subcategory_stats", "item_theme_stats",
    "internal_note", "internal_notes", "process", "quality", "heightmap",
}
_PUBLIC_PROCESS_TEXT_MARKERS = (
    "制作过程", "操作数据", "操作时序", "拖拽", "停顿", "撤销",
    "推沙", "挖水", "挖出", "笔触", "动作密度", "耗时",
    "静默", "反复操作", "操作精力", "操作过程", "创作过程",
    "沙具共", "留白占比", "空白区域占比", "占比达", "高程差",
    "投影面积", "沙具使用数据", "地形高度图", "画面分区空间分布",
    "深度酝酿", "慢输出", "长时酝酿", "沙具投射量", "投射量",
    "花费大量精力", "最终水域", "精细化校准",
)


def _public_strip_process_tree(value: Any) -> Any:
    if isinstance(value, dict):
        return {key: _public_strip_process_tree(item) for key, item in value.items()}
    if isinstance(value, list):
        return [_public_strip_process_tree(item) for item in value]
    if isinstance(value, str):
        return _public_strip_process_sentences(value)
    return value


def _public_process_text(value: Any) -> bool:
    text = str(value or "")
    return any(marker in text for marker in _PUBLIC_PROCESS_TEXT_MARKERS)


def _public_strip_process_sentences(value: str) -> str:
    """Remove whole sentences that describe operation telemetry, keep the rest."""
    if not _public_process_text(value):
        return value
    parts = re.split(r"(?<=[。；;])", value)
    return "".join(part for part in parts if not _public_process_text(part)).strip()


def _public_redact_identifiers(value: Any, identifiers: list[tuple[str, str]]) -> Any:
    """Remove direct identifiers that a model may have copied into narrative text."""
    if isinstance(value, dict):
        return {key: _public_redact_identifiers(item, identifiers) for key, item in value.items()}
    if isinstance(value, list):
        return [_public_redact_identifiers(item, identifiers) for item in value]
    if isinstance(value, str):
        text = value
        for source, replacement in identifiers:
            if source and len(source) >= 2:
                text = text.replace(source, replacement)
        return text
    return value


def _public_clean_chapter_one(data: dict[str, Any]) -> None:
    """公开版第一章只保留现象描述，不复述沙具数量、留白比例、高程差等过程指标。"""
    chapter = data.get("chapter_1_overview")
    if not isinstance(chapter, dict):
        return
    for field in ("clusters", "blank_areas", "terrain_observation"):
        value = chapter.get(field)
        if isinstance(value, str):
            chapter[field] = _public_strip_process_sentences(value)
    imagery = chapter.get("scene_imagery")
    if isinstance(imagery, list):
        chapter["scene_imagery"] = [
            _public_strip_process_sentences(item) if isinstance(item, str) else item
            for item in imagery
        ]
    if not chapter.get("clusters"):
        chapter["clusters"] = "画面分区布局整体较为松散，中心人物是视觉核心。"
    if not chapter.get("blank_areas"):
        chapter["blank_areas"] = "整体画面留白较多，仍有较多未被填满的空间。"


def _public_scrub(value: Any) -> Any:
    """Recursively remove counselor-only payloads and algorithm-facing wording."""
    if isinstance(value, dict):
        out: dict[str, Any] = {}
        for key, item in value.items():
            lowered = str(key).lower()
            if lowered in {"nine_grid_distribution", "grid_distribution", "heightmap"}:
                continue
            if lowered in _PUBLIC_INTERNAL_KEYS or lowered.startswith(_PUBLIC_INTERNAL_PREFIXES):
                continue
            if lowered.startswith("counselor") or lowered in {"risk_level", "risk_summary", "risk_overview"}:
                continue
            out[key] = _public_scrub(item)
        return out
    if isinstance(value, list):
        return [_public_scrub(item) for item in value]
    if isinstance(value, str):
        return (
            value.replace("九宫格", "画面分区")
            .replace("宫格", "区域")
            .replace("挖出", "做出")
            .replace("最终水域", "水域")
            .replace("九维风险紧迫度", "紧迫度")
            .replace("风险紧迫度", "紧迫度")
            .replace("风险研判", "评估研判")
            .replace("风险分级", "评估结果")
            .replace("风险等级", "评估结果")
            .replace("决算", "筛选")
            .replace("Top 1-2", "1-2")
            .replace("低投射量样本", "样本信息有限")
            .replace("上次为样本信息有限", "上次样本信息有限")
            .replace("沙具数量少、留白多", "沙盘线索有限")
            .replace("压缩酝酿到输出的过渡时间", "提升任务输出效率")
            .replace("认知酝酿", "理解")
        )
    return value


def public_copy(report: dict[str, Any]) -> dict[str, Any]:
    """家长/学生端序列化层：强制剔除第五章及咨询师内部字段。"""
    import copy

    data = copy.deepcopy(report)
    banner = data.get("priority_banner") or {}
    level = str(banner.get("level") or "").upper()
    l4_guard = "L4" in level
    meta = data.get("meta") if isinstance(data.get("meta"), dict) else {}
    holistic_high = str(meta.get("holistic_screen_risk") or "").lower() == "high"
    identity_replacements = [
        (str(meta.get("student_name") or "").strip(), "受测者"),
        (str(meta.get("student_no") or "").strip(), ""),
        (str(meta.get("school_name") or "").strip(), ""),
        (str(meta.get("class_name") or "").strip(), ""),
        (str(meta.get("contact_phone") or "").strip(), ""),
    ]
    data.pop("chapter_5_risk", None)
    data.pop("counselor_only", None)
    data.pop("risk_level", None)
    data.pop("risk_summary", None)
    data.pop("priority_banner", None)
    data.pop("risk_banner", None)
    data.pop("raw_record_echo", None)
    data.pop("longitudinal_comparison", None)
    summary_card = data.get("summary_card")
    if isinstance(summary_card, dict):
        public_summary = summary_card.get("public")
        if isinstance(public_summary, dict):
            data["summary_card"] = _public_scrub(public_summary)
        else:
            data.pop("summary_card", None)
    else:
        data.pop("summary_card", None)
    if isinstance(meta, dict):
        meta.pop("counselor_note", None)
        meta.pop("review_note", None)
        meta.pop("client_inputs", None)
        meta.pop("holistic_screen", None)
        meta.pop("holistic_screen_risk", None)
        meta.pop("previous_assessment", None)
        public_meta_blocked_prefixes = (
            "student_", "school_", "class_", "teacher_", "guardian_",
            "heightmap_", "terrain_", "sample_", "client_", "generation_",
            "counselor_", "risk_",
        )
        public_meta_blocked_keys = {
            "self_image", "self_image_note", "engine", "engine_note",
            "quality_flags", "quality_warnings", "quality_level", "process_metrics",
            "school", "class_name", "phone", "email", "account", "user_id",
        }
        for key in list(meta.keys()):
            lowered = str(key).lower()
            if lowered in public_meta_blocked_keys or lowered.startswith(public_meta_blocked_prefixes):
                meta.pop(key, None)
    chapter1 = data.get("chapter_1_overview")
    if isinstance(chapter1, dict):
        chapter1.pop("process_observation", None)
        chapter1.pop("holistic_visual_check", None)
        if holistic_high:
            for field in ("clusters", "blank_areas", "scene_imagery"):
                value = chapter1.get(field)
                if isinstance(value, list):
                    chapter1[field] = [
                        "整体构图出现需专业核查的高危文字/符号" if any(
                            term in str(item) for term in ("死", "自杀", "诀别", "永别", "SOS", "求救", "救命")
                        ) else item
                        for item in value
                    ]
                elif isinstance(value, str) and any(
                    term in value for term in ("死", "自杀", "诀别", "永别", "SOS", "求救", "救命")
                ):
                    chapter1[field] = "整体构图出现需专业核查的高危文字/符号"
    chapter6 = data.get("chapter_6_interview")
    if isinstance(chapter6, dict):
        items = chapter6.get("items")
        if isinstance(items, list):
            chapter6["items"] = [
                item for item in items
                if not (isinstance(item, dict) and str(item.get("target") or "").strip() in {"教师", "老师", "班主任"})
            ]
    if l4_guard:
        chapter8 = data.get("chapter_8_training_modules")
        if isinstance(chapter8, dict):
            chapter8["intro"] = "本阶段训练模块暂缓，具体安排以心理老师的沟通为准。"
    data = _public_scrub(data)
    data = _public_strip_process_tree(data)
    _public_clean_chapter_one(data)
    chapter7 = data.get("chapter_7_career")
    if isinstance(chapter7, dict) and not chapter7.get("career_exploration"):
        chapter7["career_exploration"] = "暂以现有沙盘线索梳理保护性资源，职业优势排序待补充信息后再确认。"
    if isinstance(chapter7, dict) and not chapter7.get("summary"):
        chapter7["summary"] = "暂以现有沙盘线索梳理保护性资源，职业优势排序待补充信息后再确认。"
    data = _public_redact_identifiers(data, identity_replacements)
    # 递归字段黑名单只能删除结构化过程数据；模型正文仍可能把过程指标写进
    # assessment_basis / 六维佐证。公开报告不应复述“停顿、拖拽、推沙”等操作细节。
    public_meta = data.get("meta") if isinstance(data.get("meta"), dict) else {}
    basis = public_meta.get("assessment_basis")
    if isinstance(basis, list):
        public_meta["assessment_basis"] = [item for item in basis if item and not _public_process_text(item)]
    elif isinstance(basis, str):
        public_meta["assessment_basis"] = _public_strip_process_sentences(basis)
    dimensions = (
        data.get("chapter_3_six_dimensions", {}).get("dimensions")
        if isinstance(data.get("chapter_3_six_dimensions"), dict)
        else None
    )
    if isinstance(dimensions, list):
        for dimension in dimensions:
            if not isinstance(dimension, dict):
                continue
            evidence = dimension.get("evidence")
            if isinstance(evidence, list):
                dimension["evidence"] = [item for item in evidence if item and not _public_process_text(item)]
            elif _public_process_text(evidence):
                dimension.pop("evidence", None)
            for field in ("judgement", "assessment_result", "conclusion"):
                if isinstance(dimension.get(field), str):
                    dimension[field] = _public_strip_process_sentences(dimension[field])
                    if not dimension[field]:
                        dimension[field] = "暂以现有沙盘与成绩线索作探索性判断，需结合访谈确认。"
    if l4_guard:
        data["share_guard"] = {
            "blocked": False,
            "title": "建议家长先与心理老师沟通",
            "message": (
                "本报告为发展性评估参考。建议家长先联系学校心理老师沟通后再解读；"
                "如报告涉及需要优先关注的线索，心理老师会按学校流程单独与家长沟通。"
            ),
            "note": "家长版已隐藏咨询师内部研判与风险分级，仅保留发展性建议。",
        }
    data["share_visibility"] = "student_guardian"
    data["redacted_chapters"] = ["chapter_5_risk", "priority_banner"]
    return data
