from __future__ import annotations

from pathlib import Path

from .errors import CardMakerError
from .project import write_json


PUBLIC_LAYER_TEMPLATE = """# 公共层 Prompt 模板

请生成一张中国天文主题卡牌的公共层边框模板，用于后期叠加插画和文字。
这是一张“公共层模板”，不是完整卡牌插画。

卡片规格：
- 竖版 3:5
- 画布尺寸 1800 x 3000 px
- 底部预留主标题区域
- 中部为主插画窗口，保持通透和完整

视觉要求：
- 中国古代天文学、天文图志、仪式绘卷
- {四象}气质
- 主色 {主色}
- 辅色 {辅色}
- 局部纹样使用 {纹样}
- 结构对称，线条干净，适合后期叠加

内容要求：
- 只生成边框、角饰、标题牌匾、底纹、局部纹样
- 中央窗口保持清晰，不要被装饰遮挡
- 不生成人物
- 不生成任何可读文字、编号、logo、水印
"""


ILLUSTRATION_TEMPLATE = """# 插画层 Prompt 模板

请生成一张中国天文主题卡牌的主插画层。
这是一张“插画层”，后期会叠加统一边框和主标题，所以不要生成边框、编号和文字。

卡片信息：
- 牌名：{牌名}
- 所属四象：{四象}
- 核心含义：{核心含义}
- 主体：{主体}
- 动作：{动作}
- 场景：{场景}
- 关键象征：{象征1}、{象征2}、{象征3}
- 配色倾向：{配色}

卡片规格：
- 竖版 3:5
- 画布尺寸 1800 x 3000 px
- 底部预留主标题区域
- 主体集中在中部区域，不要贴边

风格要求：
- 中国古代天文学、天象星宿、仪式绘卷
- 绢本或纸本质感，矿物颜料，墨线，金线细节
- 庄重、古奥、可解读
- {四象风格}

画面要求：
- 只保留一个主叙事主体
- 只保留二到三个强象征
- 为后期边框和标题留出足够留白
- 不生成任何文字、边框、编号、牌匾、logo、水印
"""


def default_project_config():
    return {
        "canvas": {"width": 1800, "height": 3000},
        "ratio": "3:5",
        "title_box": {
            "x": 180,
            "y": 2610,
            "width": 1440,
            "height": 180,
            "font_size": 96,
            "fill": "#F2DEAB",
            "stroke_fill": "#1E140E",
            "stroke_width": 3,
        },
        "title_rules": {"max_chars": 6},
        "font": {"path": "fonts/title-font.ttf"},
        "output": {"format": "png"},
    }


def default_public_manifest(unit_id: str, title: str, layer: str, group):
    return {
        "id": unit_id,
        "kind": "public",
        "layer": layer,
        "title": title,
        "group": group,
        "selected_image": None,
        "prompt_file": "prompt.md",
        "images": [],
    }


def init_project(root: Path) -> None:
    if (root / "project.json").exists():
        raise CardMakerError("project.json already exists in the target directory.")

    for path in [
        root / "templates",
        root / "public",
        root / "cards",
        root / "fonts",
        root / "records" / "compositions",
        root / "reports",
    ]:
        path.mkdir(parents=True, exist_ok=True)

    write_json(root / "project.json", default_project_config())

    (root / "templates" / "public-layer.md").write_text(
        PUBLIC_LAYER_TEMPLATE, encoding="utf-8"
    )
    (root / "templates" / "illustration.md").write_text(
        ILLUSTRATION_TEMPLATE, encoding="utf-8"
    )

    public_units = [
        ("frame-base", "基础边框", "frame", None),
        ("variant-qinglong", "青龙变体", "variant", "qinglong"),
        ("variant-zhuque", "朱雀变体", "variant", "zhuque"),
        ("variant-baihu", "白虎变体", "variant", "baihu"),
        ("variant-xuanwu", "玄武变体", "variant", "xuanwu"),
    ]

    for unit_id, title, layer, group in public_units:
        unit_dir = root / "public" / unit_id
        (unit_dir / "images").mkdir(parents=True, exist_ok=True)
        (unit_dir / "images" / ".gitkeep").write_text("", encoding="utf-8")
        (unit_dir / "prompt.md").write_text("", encoding="utf-8")
        write_json(unit_dir / "manifest.json", default_public_manifest(unit_id, title, layer, group))

    (root / "cards" / ".gitkeep").write_text("", encoding="utf-8")
    (root / "fonts" / ".gitkeep").write_text("", encoding="utf-8")
    (root / "records" / "compositions" / ".gitkeep").write_text("", encoding="utf-8")
    (root / "reports" / ".gitkeep").write_text("", encoding="utf-8")

