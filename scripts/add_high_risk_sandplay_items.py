#!/usr/bin/env python3
"""Append 10 high-risk / context-sensitive sandplay miniatures.

The script is intentionally idempotent-ish: it refuses to duplicate an existing
name or ID. On first run it appends the 10 records, refreshes aggregate metadata,
regenerates the audit CSV, and writes 512px transparent PNG/WebP assets from
the generated 1536px source images.
"""
from __future__ import annotations

import argparse
import csv
import json
import re
import shutil
import sys
from collections import Counter
from datetime import datetime
from pathlib import Path
from typing import Any

from PIL import Image

ROOT = Path(__file__).resolve().parents[1]
JSON_PATH = ROOT / "assets" / "sandplay_miniatures_500.json"
CSV_PATH = ROOT / "assets" / "sandplay_miniatures_500.csv"
TRANSPARENT = ROOT / "assets" / "generated" / "transparent"
BACKUP_PATH = ROOT / "assets" / "sandplay_miniatures_500.json.bak_before_highrisk_20261124"
DEFAULT_SOURCE_DIR = Path.home() / "AppData" / "Local" / "Temp" / "sandplay_highrisk_src_20261124"

sys.path.insert(0, str(ROOT / "scripts"))
from sandplay_asset_spec import ASSET_SIZE, ambient_shadow, encode_png, encode_webp, fit_square  # noqa: E402

THEME_NAMES = {
    "conflict": "冲突",
    "pressure": "压力",
    "crisis": "危机",
    "shadow": "阴影",
    "transformation": "转化",
}

NEW_IDS = [
    "CONFLICT_021",
    "CONFLICT_022",
    "CONFLICT_023",
    "CONFLICT_024",
    "CRISIS_021",
    "CRISIS_022",
    "CRISIS_023",
    "SHADOW_021",
    "SHADOW_022",
    "STUDY_051",
]

NEW_BATCH = "高危符号补库_20261124"
REQUIRED_FIELDS = [
    "id", "name", "category", "subcategory", "asset_group",
    "psychology_meaning", "supportive_hypothesis", "alternative_hypothesis",
    "verification_question", "prompt", "risk_tier", "spatial_role", "themes",
]


def safe_filename(value: str) -> str:
    value = re.sub(r"[^\w\-]+", "_", value, flags=re.UNICODE)
    value = re.sub(r"_+", "_", value).strip("_")
    return value or "unknown"


def item(
    *,
    item_id: str,
    name: str,
    category: str,
    subcategory: str,
    asset_group: str,
    risk_tier: str,
    spatial_role: str,
    themes: list[str],
    visual_risk_type: str,
    english_subject: str,
    psychology_meaning: str,
    supportive_hypothesis: str,
    alternative_hypothesis: str,
    verification_question: str,
    use_shadow_prefix: bool,
) -> dict[str, Any]:
    return {
        "id": item_id,
        "name": name,
        "category": category,
        "risk_tier": risk_tier,
        "spatial_role": spatial_role,
        "psychology_meaning": psychology_meaning,
        "supportive_hypothesis": supportive_hypothesis,
        "alternative_hypothesis": alternative_hypothesis,
        "verification_question": verification_question,
        "prompt": "",
        "subcategory": subcategory,
        "themes": themes,
        "asset_group": asset_group,
        "visual_risk_type": visual_risk_type,
        "_english_subject": english_subject,
        "_use_shadow_prefix": use_shadow_prefix,
    }


def build_new_items(data: dict[str, Any]) -> list[dict[str, Any]]:
    definitions = [
        item(
            item_id="CONFLICT_021",
            name="手枪",
            category="神秘与象征符号",
            subcategory="兵器与对抗",
            asset_group="conflict_combat",
            risk_tier="high_risk",
            spatial_role="threat",
            themes=["conflict"],
            visual_risk_type="firearm",
            english_subject="a compact semi-automatic pistol, museum object study, no hand, no shooting scene",
            psychology_meaning="常与权力、威胁、边界侵犯或自我保护的张力有关；在沙盘中需结合枪口朝向、与人物距离及是否处于玩具/陈列语境理解，不能单凭出现手枪推断敌意。",
            supportive_hypothesis="若手枪被放在守卫、边界或保护性人物附近，且没有指向任何人，可能表达对安全、控制或边界的需求。",
            alternative_hypothesis="若枪口指向人物、贴近倒地人形，或被反复移动、掩埋，也可能承载攻击冲动、威胁体验或对冲突的警觉。",
            verification_question="这把枪在画面里更像是在保护谁、威胁谁，还是只是被陈列或扮演？",
            use_shadow_prefix=True,
        ),
        item(
            item_id="CONFLICT_022",
            name="步枪",
            category="神秘与象征符号",
            subcategory="兵器与对抗",
            asset_group="conflict_combat",
            risk_tier="high_risk",
            spatial_role="threat",
            themes=["conflict"],
            visual_risk_type="firearm",
            english_subject="a bolt-action rifle, museum object study, no hand, no shooting scene",
            psychology_meaning="常与远距离控制、警戒、军事化秩序或集体冲突的想象有关；需结合朝向、是否指向人物及场景语境，不能把静态陈列直接读成攻击。",
            supportive_hypothesis="若步枪被放在哨位、边界或陈列架上，且没有指向人物，可能表达对秩序、保护与距离控制的需要。",
            alternative_hypothesis="若步枪瞄准人物、与尸体/血迹同现，或被用于封锁通路，也可能承载威胁、惩罚或集体冲突的想象。",
            verification_question="这支步枪是在守住某个边界，还是在瞄准某个人？画面里谁拥有它、谁被它对着？",
            use_shadow_prefix=True,
        ),
        item(
            item_id="CONFLICT_023",
            name="菜刀",
            category="学习与生活道具",
            subcategory="生活器物",
            asset_group="study_life",
            risk_tier="high_risk",
            spatial_role="threat",
            themes=["conflict"],
            visual_risk_type="knife",
            english_subject="a kitchen knife with a wooden handle, domestic object, no hand, no cutting scene",
            psychology_meaning="日常厨房工具，也可能承载切割、分离、照顾或愤怒表达的象征；需区分烹饪/生活场景与指向人物的威胁场景。",
            supportive_hypothesis="若菜刀放在厨房、餐桌或照顾性人物附近，可能只是生活技能、照料或独立性的象征。",
            alternative_hypothesis="若刀尖指向人物、被藏在背后或与血迹/伤口同现，也可能表达愤怒、切断关系或受伤经验。",
            verification_question="这把刀在画面里是在做饭、切东西，还是在对着某个人？它离谁最近？",
            use_shadow_prefix=True,
        ),
        item(
            item_id="CONFLICT_024",
            name="玩具手枪",
            category="学习与生活道具",
            subcategory="益智与游戏",
            asset_group="study_life",
            risk_tier="watch",
            spatial_role="symbol",
            themes=["conflict", "transformation"],
            visual_risk_type="firearm",
            english_subject="a colorful plastic toy water pistol, playful toy, no realistic firearm details",
            psychology_meaning="常与游戏、角色扮演、力量幻想或对成人世界的模仿有关；在玩具/游戏语境中更多是探索权力与规则，不自动等同于真实攻击。",
            supportive_hypothesis="若玩具枪出现在儿童游戏、竞赛或角色扮演中，且没有指向人物，可能表达活力、规则学习和力量感的安全探索。",
            alternative_hypothesis="若玩具枪被用来反复指向或威胁人物，或与真实武器混放，也可能反映对冲突、控制或被允许攻击的困惑。",
            verification_question="这把玩具枪是在玩游戏、表演，还是在真的对着某个人？被指到的人有什么反应？",
            use_shadow_prefix=False,
        ),
        item(
            item_id="CRISIS_021",
            name="棺材",
            category="神秘与象征符号",
            subcategory="死亡与纪念",
            asset_group="crisis_decay",
            risk_tier="high_risk",
            spatial_role="symbol",
            themes=["crisis", "shadow"],
            visual_risk_type="coffin",
            english_subject="a closed dark wooden coffin, simple symbolic object, no body, no cross",
            psychology_meaning="常与终结、丧失、告别、被封闭或未完成哀悼有关；也可能是对死亡好奇、仪式感或文化叙事的表达，需结合人物、位置与访谈。",
            supportive_hypothesis="若棺材被放在纪念区、仪式性排列中，且周围有支持性人物，可能表达对逝者的纪念、告别或对生命议题的思考。",
            alternative_hypothesis="若棺材封闭、被埋、被反复触碰，或与孤独人物同现，也可能承载未处理的丧失、恐惧或“被困住”的体验。",
            verification_question="这个棺材里更像装着一段记忆、一个人，还是一种想结束/想被封存的东西？",
            use_shadow_prefix=True,
        ),
        item(
            item_id="CRISIS_022",
            name="血迹",
            category="神秘与象征符号",
            subcategory="死亡与纪念",
            asset_group="crisis_decay",
            risk_tier="high_risk",
            spatial_role="symbol",
            themes=["crisis", "shadow"],
            visual_risk_type="blood",
            english_subject="an abstract dried dark-red stain on a flat stone surface, non-graphic trace, no wound, no body, no weapon",
            psychology_meaning="常与伤害、暴力残留、污染或创伤痕迹有关；也可能是医疗、屠宰、艺术或意外场景的痕迹，需结合来源、人物关系与整体叙事。",
            supportive_hypothesis="若血迹出现在医疗、照护或明确的意外场景中，且周围有救助资源，可能表达对受伤后的处理与修复的关注。",
            alternative_hypothesis="若血迹与倒地人形、武器或掩埋动作同现，也可能承载暴力、创伤残留或无法清洗的恐惧。",
            verification_question="这滩痕迹是怎么来的？画面里有人在处理它，还是大家都在绕开它？",
            use_shadow_prefix=True,
        ),
        item(
            item_id="CRISIS_023",
            name="空棺材",
            category="神秘与象征符号",
            subcategory="死亡与纪念",
            asset_group="crisis_decay",
            risk_tier="watch",
            spatial_role="symbol",
            themes=["crisis", "transformation"],
            visual_risk_type="coffin",
            english_subject="an open empty wooden coffin with lid ajar, no body, no cross, no text",
            psychology_meaning="空置的棺木常与等待中的丧失、仪式预演、空缺位置或转化空间有关；也可能只是陈列/道具，需结合是否有人物、埋葬动作与情绪基调。",
            supportive_hypothesis="若空棺材被放在仪式、陈列或故事性场景中，且没有人物被放入，可能表达对告别、转化或“留一个位置”的想象。",
            alternative_hypothesis="若空棺材反复被打开、被人物围住，或与失踪/分离叙事同现，也可能承载对丧失的预期焦虑或无法填补的空缺。",
            verification_question="这个空棺材是在等谁，还是在表示某个人已经不在了？为什么它是打开的？",
            use_shadow_prefix=False,
        ),
        item(
            item_id="SHADOW_021",
            name="倒地的人",
            category="人物与角色原型",
            subcategory="情绪与阴影人物",
            asset_group="shadow_figures",
            risk_tier="high_risk",
            spatial_role="self_proxy",
            themes=["crisis", "shadow"],
            visual_risk_type="corpse",
            english_subject="a clothed human figurine lying on its side, motionless, no blood, no wound, no visible injury, non-graphic",
            psychology_meaning="常与无力、耗竭、倒下、求助或失去行动能力有关；也可能只是休息/睡眠姿态，需结合面色、周围人物、是否被覆盖或掩埋区分。",
            supportive_hypothesis="若倒地者周围有人靠近、扶起或覆盖，可能表达疲惫后的休息、被照顾的需要或暂时卸下防御。",
            alternative_hypothesis="若倒地者被孤立、被掩埋、无人回应，或与血迹/武器同现，也可能承载耗竭、无助或“起不来”的体验。",
            verification_question="这个人是累了在休息，还是已经倒下了？旁边的人有没有看到他、要不要帮他？",
            use_shadow_prefix=True,
        ),
        item(
            item_id="SHADOW_022",
            name="盖白布的人",
            category="人物与角色原型",
            subcategory="情绪与阴影人物",
            asset_group="shadow_figures",
            risk_tier="high_risk",
            spatial_role="self_proxy",
            themes=["crisis", "shadow"],
            visual_risk_type="corpse",
            english_subject="a human form fully covered by a plain white cloth, no face, no blood, no body details, symbolic",
            psychology_meaning="白布覆盖人形常与死亡、遮蔽、告别、保护或不愿直视的丧失有关；也可能是医疗/保暖/仪式场景，需结合卧姿、周围人物与访谈。",
            supportive_hypothesis="若白布人形处于被照料、被陪伴的仪式场景中，可能表达对逝者的尊重、保护或对告别过程的准备。",
            alternative_hypothesis="若白布人形被独自放置、被围观或被反复遮盖，也可能承载对死亡的恐惧、对身份的抹除或不愿面对的丧失。",
            verification_question="这块白布是在保护这个人，还是在把某件事盖住、不让大家看见？",
            use_shadow_prefix=True,
        ),
        item(
            item_id="STUDY_051",
            name="医疗绷带",
            category="学习与生活道具",
            subcategory="救援与修复器物",
            asset_group="study_life",
            risk_tier="watch",
            spatial_role="resource",
            themes=["transformation"],
            visual_risk_type="wound",
            english_subject="a rolled gauze bandage and a small adhesive medical dressing, clean medical context, no blood, no wound",
            psychology_meaning="常与修复、照护、受伤后的处理或需要被照顾的状态有关；在医疗/救援语境中多为资源性符号，不自动代表创伤。",
            supportive_hypothesis="若绷带放在医院、救援站或照顾者手边，可能表达修复、照料、求助渠道或对康复的期待。",
            alternative_hypothesis="若绷带被反复缠绕人物、遮住伤口，或与血迹/倒地人形同现，也可能反映对伤害的掩盖、慢性耗竭或不敢求助。",
            verification_question="这些绷带是在给谁用？是在处理一个已经发生的伤，还是在预防/掩盖什么？",
            use_shadow_prefix=False,
        ),
    ]

    prefixes = {
        True: data["style_prefix_shadow"],
        False: data["style_prefix_neutral"],
    }
    result = []
    for record in definitions:
        subject = record.pop("_english_subject")
        use_shadow = record.pop("_use_shadow_prefix")
        record["prompt"] = f"{prefixes[use_shadow]} Subject: {subject}."
        result.append(record)
    return result


def aggregate(items: list[dict[str, Any]], data: dict[str, Any]) -> None:
    category_counts = Counter(str(x.get("category") or "未分类") for x in items)
    for category in data.get("categories", []):
        if category["name"] in category_counts:
            category["count"] = category_counts[category["name"]]
    unknown = set(category_counts) - {c["name"] for c in data.get("categories", [])}
    if unknown:
        raise AssertionError(f"存在顶层 categories 未登记的分类: {unknown}")

    subcategory_counts = Counter(
        str(x.get("subcategory") or "").strip()
        for x in items
        if str(x.get("subcategory") or "").strip()
    )
    data["subcategory_counts"] = [
        {"name": name, "count": count}
        for name, count in sorted(subcategory_counts.items(), key=lambda kv: (-kv[1], kv[0]))
    ]

    theme_counts = Counter(
        str(theme).strip()
        for x in items
        for theme in (x.get("themes") or [])
        if str(theme).strip()
    )
    data["theme_counts"] = {code: theme_counts[code] for code in THEME_NAMES if code in theme_counts}
    tagged = sum(1 for x in items if x.get("themes"))
    data["theme_coverage"] = tagged
    data["neutral_theme_items"] = len(items) - tagged
    data["total_count"] = len(items)
    data["field_coverage"] = {
        "items": len(items),
        "complete_required_items": sum(
            1 for x in items if all(k in x and (x[k] or k == "themes") for k in REQUIRED_FIELDS)
        ),
        "subcategory_items": sum(1 for x in items if x.get("subcategory")),
        "asset_group_items": sum(1 for x in items if x.get("asset_group")),
        "theme_tagged_items": tagged,
        "neutral_items": len(items) - tagged,
        "visual_risk_type_items": sum(1 for x in items if x.get("visual_risk_type")),
    }
    data["updated_at"] = datetime.now().astimezone().isoformat(timespec="seconds")


def write_json(data: dict[str, Any]) -> None:
    if not BACKUP_PATH.exists():
        shutil.copy2(JSON_PATH, BACKUP_PATH)
    tmp = JSON_PATH.with_suffix(".json.tmp")
    with tmp.open("w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)
        f.write("\n")
    tmp.replace(JSON_PATH)


CSV_HEADER = [
    "序号", "ID", "名称", "一级分类", "子类", "资产组", "迁移来源", "主题编码",
    "主题名称", "风险层级", "空间角色", "视觉风险类型", "心理释义", "支持性假设",
    "替代性假设", "核验问题", "释义字数", "提示词字符数", "提示词", "批次",
]


def csv_rows(data: dict[str, Any]) -> list[list[str]]:
    rows = []
    for idx, entry in enumerate(data["items"], 1):
        themes = entry.get("themes") or []
        if entry.get("id") in NEW_IDS:
            batch = NEW_BATCH
        elif entry.get("legacy_category"):
            batch = "新增100件"
        else:
            batch = "旧400件"
        rows.append([
            str(idx),
            entry.get("id", ""),
            entry.get("name", ""),
            entry.get("category", ""),
            entry.get("subcategory", ""),
            entry.get("asset_group", ""),
            entry.get("legacy_category", ""),
            "|".join(themes),
            "|".join(THEME_NAMES.get(t, t) for t in themes),
            entry.get("risk_tier", ""),
            entry.get("spatial_role", ""),
            entry.get("visual_risk_type", ""),
            entry.get("psychology_meaning", ""),
            entry.get("supportive_hypothesis", ""),
            entry.get("alternative_hypothesis", ""),
            entry.get("verification_question", ""),
            str(len(entry.get("psychology_meaning", "") or "")),
            str(len(entry.get("prompt", "") or "")),
            entry.get("prompt", ""),
            batch,
        ])
    return rows


def write_csv(data: dict[str, Any]) -> list[list[str]]:
    rows = csv_rows(data)
    with CSV_PATH.open("w", encoding="utf-8-sig", newline="") as f:
        writer = csv.writer(f)
        writer.writerow(CSV_HEADER)
        writer.writerows(rows)
    return rows


def write_assets(items: list[dict[str, Any]], source_dir: Path) -> list[str]:
    written = []
    for entry in items:
        if entry["id"] not in NEW_IDS:
            continue
        source = source_dir / f"{entry['name']}.png"
        if not source.exists():
            raise FileNotFoundError(f"缺少生成源图: {source}")
        raw = Image.open(source).convert("RGBA")
        cut = fit_square(raw, ASSET_SIZE)
        shadow = ambient_shadow(cut)
        composed = shadow.copy()
        composed.alpha_composite(cut)
        out_dir = TRANSPARENT / entry["asset_group"]
        out_dir.mkdir(parents=True, exist_ok=True)
        stem = f"{entry['id']}_{safe_filename(entry['name'])}"
        png_path = out_dir / f"{stem}.png"
        webp_path = out_dir / f"{stem}.webp"
        png_path.write_bytes(encode_png(composed))
        webp_path.write_bytes(encode_webp(composed, quality=86))
        written.append(str(webp_path.relative_to(ROOT)))
    return written


def validate(data: dict[str, Any], rows: list[list[str]]) -> dict[str, Any]:
    items = data["items"]
    expected_total = 510
    if len(items) != expected_total:
        raise AssertionError(f"JSON 条数不是 {expected_total}: {len(items)}")
    if len(rows) != expected_total:
        raise AssertionError(f"CSV 数据行不是 {expected_total}: {len(rows)}")
    if data.get("total_count") != expected_total:
        raise AssertionError(f"顶层 total_count 不是 {expected_total}: {data.get('total_count')}")
    ids = [x.get("id") for x in items]
    names = [x.get("name") for x in items]
    if len(set(ids)) != expected_total:
        raise AssertionError("存在重复 ID")
    if len(set(names)) != expected_total:
        duplicate_names = [n for n, c in Counter(names).items() if c > 1]
        raise AssertionError(f"存在重复名称: {duplicate_names}")
    if sum(int(c.get("count", 0)) for c in data.get("categories", [])) != expected_total:
        raise AssertionError("categories 总数之和不等于 510")
    if set(NEW_IDS) - set(ids):
        raise AssertionError(f"新沙具 ID 缺失: {set(NEW_IDS) - set(ids)}")
    new_items = [x for x in items if x.get("id") in NEW_IDS]
    if len(new_items) != 10:
        raise AssertionError(f"新沙具条数不是 10: {len(new_items)}")
    if len({x.get("visual_risk_type") for x in new_items}) < 6:
        raise AssertionError("新增条目的视觉风险类型覆盖不足")
    for entry in new_items:
        missing = [k for k in REQUIRED_FIELDS if k not in entry]
        if missing:
            raise AssertionError(f"{entry.get('id')} 缺少字段 {missing}")
        if not entry.get("visual_risk_type"):
            raise AssertionError(f"{entry.get('id')} 缺少 visual_risk_type")
    print("risk_tier:", dict(Counter(x.get("risk_tier") for x in items)))
    print("visual_risk_type:", dict(Counter(x.get("visual_risk_type") for x in items if x.get("visual_risk_type"))))
    print("categories:", {c["name"]: c["count"] for c in data["categories"]})
    print("theme_counts:", data["theme_counts"])
    return {"total": expected_total, "new_ids": NEW_IDS}


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--source-dir", type=Path, default=DEFAULT_SOURCE_DIR)
    parser.add_argument("--skip-assets", action="store_true")
    args = parser.parse_args()

    with JSON_PATH.open(encoding="utf-8") as f:
        data = json.load(f)

    by_id = {x["id"]: x for x in data["items"]}
    by_name = {x["name"]: x["id"] for x in data["items"]}
    conflicts = [(i, by_id[i]["name"]) for i in NEW_IDS if i in by_id]
    name_conflicts = [(i, by_name.get(i)) for i in NEW_IDS if i in by_name]
    if conflicts or name_conflicts:
        print("已存在同 ID/同名称条目，脚本不重复追加：", conflicts, name_conflicts)
        return 2

    new_items = build_new_items(data)
    data["items"].extend(new_items)
    data.setdefault("field_schema", {})
    optional = data["field_schema"].setdefault("optional", [])
    if "visual_risk_type" not in optional:
        optional.append("visual_risk_type")
    data["field_schema"]["note"] = (
        "visual_risk_type 为可选字段，仅高危/语境敏感条目填写；"
        "legacy_category 仅保留迁移前的临床批次来源。"
    )
    data["taxonomy_version"] = "2.2_510_item_high_risk_symbols"
    data["taxonomy_note"] = (
        "器物形态为单选分类，共8类；subcategory 为器物子类；临床主题为主题标签，可多选。"
        "主题只在语义成立时标注，中性器物保留空数组，不替代作品整体、位置、组合与访谈解释。"
        "新增高危符号通过 visual_risk_type 接入视觉筛查与分级，但必须结合语境，不因单个物件自动判定敌对。"
    )
    data["library_size_note"] = "文件名沿用 sandplay_miniatures_500 作为历史版本名，实际条目为 510。"

    aggregate(data["items"], data)
    write_json(data)
    rows = write_csv(data)
    asset_files = [] if args.skip_assets else write_assets(new_items, args.source_dir)
    summary = validate(data, rows)
    print("written:", summary)
    print("assets:", len(asset_files), asset_files[:3], "...")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
