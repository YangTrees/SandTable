from __future__ import annotations

import json
import unittest

from app.student_positive import build_student_positive_report


def _report() -> dict:
    return {
        "meta": {"report_no": "PS-STUDENT-001", "generated_at": "2026-11-26T08:00:00+00:00"},
        "chapter_1_overview": {
            "representative_item_name": "桥",
            "scene_imagery": ["河流从中间穿过，桥把两岸连在一起。"],
        },
        "chapter_2_imagery": {"self_image": {"name": "一盏灯"}},
        "chapter_7_career": {
            "strengths": [
                "该生能主动建立连接，愿意让两岸发生关系。",
                "受测者在沙盘中完成了空间组织。",
                "校园安全需要进一步确认。",
            ],
            "summary": "当前阶段暂缓具体职业定位，优先确认校园安全与支持网络。",
        },
        "chapter_8_training_modules": {
            "modules": [
                {
                    "name": "模块一：专注力与沉浸训练（心流模块）",
                    "active": True,
                    "student_actions": ["每天完成 5 分钟专注小练习。"],
                },
                {
                    "name": "模块六：家庭协同与亲子沟通训练（家长侧）",
                    "active": True,
                    "student_actions": ["不需要刻意配合家长的沟通训练。"],
                },
            ]
        },
        "chapter_9_general_advice": {
            "strength_transfer": ["把空间组织能力迁移到整理学习笔记。"],
            "growth_mindset": ["不用一次就把所有事情做好。"],
        },
        "chapter_5_risk": {
            "dimensions": [{"name": "风险维度", "level": "L3", "detail": "高危风险"}],
        },
        "summary_card": {
            "public": {
                "headline": "你在沙盘里为「桥」留出了位置。",
                "signals": [
                    {"label": "你选择的自我像", "value": "一盏灯", "tone": "resource"},
                    {"label": "需要关注", "value": "校园安全", "tone": "attention"},
                ],
            }
        },
    }


class StudentPositiveReportTests(unittest.TestCase):
    def test_only_positive_sections_are_exposed(self):
        result = build_student_positive_report(_report(), assessment_id="assessment-1")
        keys = [section["key"] for section in result["sections"]]
        self.assertEqual(keys, ["strengths", "resources", "engagement", "relationships", "meaning", "next_steps"])
        self.assertIn("积极心理学", result["kicker"])
        self.assertIn("桥", result["headline"])

    def test_clinical_and_deficit_language_is_filtered(self):
        result = build_student_positive_report(_report(), assessment_id="assessment-1")
        body = json.dumps(result["sections"], ensure_ascii=False)
        for word in ("风险", "高危", "校园安全", "支持网络", "待提升", "缺陷", "该生", "受测者"):
            self.assertNotIn(word, body, word)
        self.assertNotIn("家长", body)

    def test_empty_report_still_returns_student_voice(self):
        result = build_student_positive_report({}, assessment_id="assessment-2")
        self.assertTrue(result["headline"])
        self.assertEqual(len(result["sections"]), 6)
        self.assertIn("你", json.dumps(result["sections"], ensure_ascii=False))


if __name__ == "__main__":
    unittest.main()
