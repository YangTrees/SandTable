"""学生端积极心理学成长报告。

临床/风险内容只留在咨询师报告。本模块从既有报告里提取可被学生理解的正向材料，
重新组织为优势、资源、投入、关系、意义和下一步，不对能力或人格下结论。
"""

from __future__ import annotations

import re
from typing import Any

_RISK_WORDS = (
    "风险", "高危", "自杀", "自伤", "伤害", "霸凌", "欺凌", "孤立", "排斥",
    "危机", "创伤", "应激", "症状", "障碍", "抑郁", "焦虑", "恐惧", "绝望",
    "死亡", "丧失", "暴力", "攻击", "缺陷", "不足", "薄弱", "待提升", "需关注",
    "异常", "偏差", "问题", "病理", "安全", "保护性", "情绪稳定", "支持网络",
    "耗竭", "压力", "负面", "困境", "脆弱", "高负荷", "困难", "调节", "干预",
    "修复", "出路", "失眠", "低落", "悲观", "尸", "棺", "骷髅", "骨", "血",
    "刀", "枪", "囚", "牢", "白布", "绳", "炸弹", "坦克", "匕首", "毒", "针",
    "恢复", "变故", "调整", "消耗", "自我保护", "退缩", "封闭", "重大", "其在",
    "消极", "沮丧", "情绪困扰", "心理问题", "临床", "抱膝", "蜷缩", "蹲坐",
    "倒地", "躺", "哭泣", "眼泪", "伤",
)

_STUDENT_VOICE = {
    "受测者": "你",
    "该生": "你",
    "该同学": "你",
    "个体": "你",
    "本报告": "这份报告",
    "联盟": "关系",
}


def _text(value: Any, limit: int = 180) -> str:
    text = re.sub(r"\s+", " ", str(value or "")).strip()
    for source, target in _STUDENT_VOICE.items():
        text = text.replace(source, target)
    if len(text) > limit:
        text = text[:limit].rstrip("，。；、 ") + "…"
    return text


def _safe(value: Any) -> bool:
    text = str(value or "")
    return bool(text.strip()) and not any(word in text for word in _RISK_WORDS)


def _unique(items: list[str], limit: int = 4) -> list[str]:
    result: list[str] = []
    for item in items:
        text = _text(item)
        if text and text not in result:
            result.append(text)
        if len(result) >= limit:
            break
    return result


def _strength_title(text: str) -> str:
    rules = (
        ("表达", "愿意表达"),
        ("说出", "愿意表达"),
        ("叙述", "愿意表达"),
        ("组织", "组织与空间感"),
        ("空间", "组织与空间感"),
        ("布局", "组织与空间感"),
        ("安排", "组织与空间感"),
        ("连接", "连接他人的能力"),
        ("沟通", "连接他人的能力"),
        ("支持", "连接他人的能力"),
        ("陪伴", "连接他人的能力"),
        ("稳定", "自我稳定与主动性"),
        ("掌控", "自我稳定与主动性"),
        ("主动", "自我稳定与主动性"),
        ("选择", "自我稳定与主动性"),
        ("兴趣", "投入与兴趣"),
        ("投入", "投入与兴趣"),
        ("专注", "投入与兴趣"),
        ("沉浸", "投入与兴趣"),
        ("观察", "观察与好奇"),
        ("好奇", "观察与好奇"),
        ("探索", "观察与好奇"),
        ("学习", "学习与思考"),
        ("记忆", "学习与思考"),
        ("理解", "学习与思考"),
        ("思考", "学习与思考"),
    )
    for keyword, title in rules:
        if keyword in text:
            return title
    return "你的独特资源"


def _items_from_strings(values: Any, limit: int = 4) -> list[dict[str, str]]:
    """只借用原文判断力量主题，不把临床叙述原样搬给学生。"""
    items: list[dict[str, str]] = []
    if not isinstance(values, list):
        return items
    seen: set[str] = set()
    for value in values:
        if not isinstance(value, str) or not _safe(value):
            continue
        title = _strength_title(_text(value, 180))
        if title in seen:
            continue
        seen.add(title)
        items.append({
            "title": title,
            "detail": f"你在这幅作品里展现出「{title}」的迹象。它更像一种可以继续使用的经验，而不是需要被评价的标签。",
        })
        if len(items) >= limit:
            break
    return items


def _module_actions(modules: Any, *, relationship_only: bool = False) -> list[str]:
    actions: list[str] = []
    if not isinstance(modules, list):
        return actions
    for module in modules:
        if not isinstance(module, dict):
            continue
        name = str(module.get("name") or "")
        if relationship_only and not any(word in name for word in ("人际", "家庭", "亲子", "沟通", "关系")):
            continue
        for action in module.get("student_actions") or []:
            if isinstance(action, str) and _safe(action) and "家长" not in action and "亲子" not in action:
                actions.append(_text(action, 160))
    return _unique(actions, 3)


def build_student_positive_report(
    report: dict[str, Any] | None,
    *,
    assessment_id: str = "",
    created_at: str = "",
) -> dict[str, Any]:
    """把完整报告压缩成学生可见的积极心理学版本。

    不读取 chapter_5_risk、priority_banner、咨询师备注或任何短板清单。
    """
    report = report if isinstance(report, dict) else {}
    meta = report.get("meta") if isinstance(report.get("meta"), dict) else {}
    chapter1 = report.get("chapter_1_overview") if isinstance(report.get("chapter_1_overview"), dict) else {}
    chapter2 = report.get("chapter_2_imagery") if isinstance(report.get("chapter_2_imagery"), dict) else {}
    chapter7 = report.get("chapter_7_career") if isinstance(report.get("chapter_7_career"), dict) else {}
    chapter8 = report.get("chapter_8_training_modules") if isinstance(report.get("chapter_8_training_modules"), dict) else {}
    chapter9 = report.get("chapter_9_general_advice") if isinstance(report.get("chapter_9_general_advice"), dict) else {}
    summary = report.get("summary_card") if isinstance(report.get("summary_card"), dict) else {}
    public = summary.get("public") if isinstance(summary.get("public"), dict) else {}
    signals = public.get("signals") if isinstance(public.get("signals"), list) else []

    representative = _text(chapter1.get("representative_item_name"), 60)
    if representative and not _safe(representative):
        representative = ""
    self_image = ""
    candidate = chapter2.get("self_image")
    if isinstance(candidate, dict):
        self_image = _text(candidate.get("name"), 60)
    if not self_image:
        self_image = _text(report.get("self_image"), 60)
    if not self_image:
        for signal in signals:
            if isinstance(signal, dict) and "自我像" in str(signal.get("label") or ""):
                self_image = _text(signal.get("value"), 60)
                break
    if self_image and not _safe(self_image):
        self_image = ""

    headline = _text(public.get("headline") or summary.get("headline"), 220)
    if headline and not _safe(headline):
        headline = ""
    if not headline:
        if representative:
            headline = f"你在沙盘里为「{representative}」留出了位置。"
        elif self_image:
            headline = f"你用「{self_image}」代表此刻的自己。"
        else:
            headline = "你完成了一次属于自己的沙盘表达。"

    strength_items = _items_from_strings(chapter7.get("strengths"), 4)
    strength_items += _items_from_strings(chapter9.get("strength_transfer"), 4)
    merged_strengths: list[dict[str, str]] = []
    seen_titles: set[str] = set()
    for item in strength_items:
        if item["title"] in seen_titles:
            continue
        seen_titles.add(item["title"])
        merged_strengths.append(item)
    strength_items = merged_strengths[:3]
    if not strength_items:
        strength_items = [
            {"title": "愿意表达", "detail": "你完成了这次沙盘创作，并愿意把它交给老师，这是一次主动的自我表达。"},
            {"title": "有自己的选择", "detail": f"你选择了「{representative or '一件代表自己的沙具'}」放进作品，这说明你有自己的关注点。"},
        ]

    resource_values: list[str] = []
    for signal in signals:
        if isinstance(signal, dict) and str(signal.get("tone") or "") == "resource":
            value = _text(signal.get("value"), 80)
            if _safe(value):
                resource_values.append(value)
    resource_values = _unique(resource_values, 3)
    if not resource_values:
        resource_values = ["你愿意把作品交给老师，这说明你身边至少有一个人可以听你说。"]
    resource_items = [{"title": "可以借助的资源", "detail": value} for value in resource_values]

    engagement_items: list[dict[str, str]] = []
    if representative:
        engagement_items.append({
            "title": "你选择的核心意象",
            "detail": f"「{representative}」是你这次作品里很重要的一个位置，它让你愿意停下来、把它放进去。",
        })
    for line in chapter1.get("scene_imagery") or []:
        if isinstance(line, str) and _safe(line):
            engagement_items.append({"title": "让你投入的画面", "detail": _text(line, 170)})
    for module in chapter8.get("modules") or []:
        if isinstance(module, dict) and module.get("active"):
            name = _text(module.get("name"), 90)
            if name and _safe(name) and not any(word in name for word in ("家长", "亲子", "家庭")):
                engagement_items.append({
                    "title": "可能让你投入的方向",
                    "detail": f"像「{name}」这样的任务，可能更容易让你进入专注状态。",
                })
    engagement_items = engagement_items[:3]
    if not engagement_items:
        engagement_items = [{"title": "你的投入", "detail": "你愿意花时间完成一件作品，这本身就是投入的开始。"}]

    relationship_actions = _module_actions(chapter8.get("modules"), relationship_only=True)
    relationship_items = [
        {"title": "可以靠近的连接", "detail": action}
        for action in relationship_actions
    ]
    if not relationship_items:
        relationship_items = [{
            "title": "你已经在建立连接",
            "detail": "你愿意把作品分享给老师，说明你身边至少有一个人可以听你说；需要时，可以主动找这个人聊一聊。",
        }]

    meaning_values: list[str] = []
    if self_image:
        meaning_values.append(f"你用「{self_image}」代表此刻的自己，这本身就是一次对“我在哪里、我想去哪里”的思考。")
    if not meaning_values:
        meaning_values = ["你正在用自己的方式，为“我想成为什么样的人”积累线索。"]
    meaning_items = [{"title": "你想去的地方", "detail": value} for value in _unique(meaning_values, 3)]

    action_values = _module_actions(chapter8.get("modules"))
    action_values += [
        _text(item, 150)
        for item in (chapter9.get("growth_mindset") or [])
        if isinstance(item, str) and _safe(item)
    ]
    action_values = _unique(action_values, 3)
    if not action_values:
        action_values = [
            "下一次创作前，先选一件最能代表你的沙具，并说出选择它的理由。",
            "每周记录一件“我做到的小事”，不用等它变得很厉害才算数。",
        ]
    action_items = [{"title": "下一小步", "detail": value} for value in action_values]

    highlights: list[dict[str, str]] = []
    if representative:
        highlights.append({"label": "你的核心意象", "value": representative})
    if self_image:
        highlights.append({"label": "你的自我像", "value": self_image})
    if strength_items:
        highlights.append({"label": "你已经拥有的力量", "value": strength_items[0]["title"]})
    if action_items:
        highlights.append({"label": "你的下一步", "value": _text(action_items[0]["detail"], 90)})

    return {
        "assessment_id": assessment_id,
        "report_no": _text(meta.get("report_no"), 60),
        "created_at": created_at or _text(meta.get("generated_at"), 60),
        "kicker": "POSITIVE PSYCHOLOGY / 积极心理学成长报告",
        "headline": headline,
        "intro": "这份报告只关注三件事：你已经拥有的力量、可以借用的资源，以及愿意迈出的下一小步。它不评价你“够不够好”，也不给你贴标签。",
        "highlights": highlights[:4],
        "sections": [
            {"key": "strengths", "title": "你的优势", "note": "从作品和你的表达里能看到的力量", "items": strength_items},
            {"key": "resources", "title": "你的资源", "note": "你已经拥有、可以继续使用的支持", "items": resource_items},
            {"key": "engagement", "title": "让你投入的线索", "note": "那些让你愿意停下来、放进去的东西", "items": engagement_items},
            {"key": "relationships", "title": "你与人的连接", "note": "你可以靠近的支持关系", "items": relationship_items},
            {"key": "meaning", "title": "你想去的地方", "note": "关于兴趣、意义和下一步方向", "items": meaning_items},
            {"key": "next_steps", "title": "下一小步", "note": "不用一次做很多，只选一件开始", "items": action_items},
        ],
        "affirmation": "你不需要一次就把所有事情做好。你已经在表达、选择和尝试，这些都可以成为下一步的基础。",
        "disclaimer": "这是一份基于沙盘作品的成长性反馈，不是诊断、评分或标签。它不替代心理老师的专业判断；如果你愿意，可以和信任的老师多聊聊。",
    }
