# coding:utf-8
"""排行榜 / 每日 MVP / 封禁名单 的图片渲染"""

import re
from pathlib import Path
from typing import List, Union

from gsuid_core.utils.image.convert import convert_img
from PIL import Image, ImageDraw

from ..utils.api.models import AnneBans, AnneMvp, AnneRanking
from ..utils.l4_font import l4_font_16, l4_font_20, l4_font_22, l4_font_24, l4_font_30
from .pil_utils import Colors, prepare_bg

TEXTURED = Path(__file__).parent / "texture2d" / "anne"
W = 900
MARGIN_X = 40
CONTENT_W = W - MARGIN_X * 2

# 中文字体缺 emoji 与泰文/塔纳等异体字, 绘图前先过滤掉会渲染成方块的字符
_FONT_SAFE_RE = re.compile(
    "[^"
    "\u0020-\u007e"
    "\u00a0-\u04ff"
    "\u2000-\u206f"
    "\u2100-\u214f"
    "\u2190-\u21ff"
    "\u2460-\u24ff"
    "\u25a0-\u25ff"
    "\u2605\u2606\u266a\u266b"
    "\u3000-\u303f"
    "\u3041-\u3096"
    "\u30a1-\u30fa"
    "\u3400-\u4dbf"
    "\u4e00-\u9fff"
    "\uff01-\uff5e"
    "]"
)

RANK_COLORS = [
    (250, 204, 21),
    (203, 213, 225),
    (251, 146, 60),
]


def _plain(text: str) -> str:
    return _FONT_SAFE_RE.sub("", text).strip()


_RANK_NO_RE = re.compile(r"(\d+)")


def _rank_number(raw: str) -> int:
    match = _RANK_NO_RE.search(raw)
    return int(match.group(1)) if match else 0


def _rank_label(raw: str, fallback: int) -> str:
    """站点给的 rank 是「金 #1」这种, 只取数字部分画徽章。"""
    rank_num = _rank_number(raw)
    return str(rank_num or fallback)


def _ellipsis(draw: ImageDraw.ImageDraw, text: str, font, max_w: float) -> str:
    if draw.textlength(text, font=font) <= max_w:
        return text
    while text and draw.textlength(text + "…", font=font) > max_w:
        text = text[:-1]
    return text + "…"


def _wrap(draw: ImageDraw.ImageDraw, text: str, font, max_w: float) -> List[str]:
    lines: List[str] = []
    line = ""
    for ch in text:
        if draw.textlength(line + ch, font=font) > max_w and line:
            lines.append(line)
            line = ch
        else:
            line += ch
    if line:
        lines.append(line)
    return lines


def _canvas(h: int) -> Image.Image:
    return prepare_bg(TEXTURED / "bg", W, h)


def _header(draw: ImageDraw.ImageDraw, title: str, subtitle: str = "") -> int:
    draw.rectangle([(0, 0), (W, 96)], fill=(10, 14, 23))
    draw.rectangle([(0, 92), (W, 96)], fill=(56, 189, 248))
    draw.text((MARGIN_X, 22), title, font=l4_font_30, fill=(255, 255, 255, 235))
    if subtitle:
        draw.text((MARGIN_X, 62), subtitle, font=l4_font_20, fill=(148, 163, 184))
    return 120


def _footer(draw: ImageDraw.ImageDraw, y: int, source: str) -> int:
    draw.rounded_rectangle(
        [MARGIN_X, y, W - MARGIN_X, y + 40],
        radius=8,
        fill=(17, 24, 39),
        outline=Colors.PROFESSIONAL_BORDER,
        width=1,
    )
    draw.text(
        (MARGIN_X + 15, y + 9),
        f"数据来源: {source}",
        font=l4_font_20,
        fill=(148, 163, 184),
    )
    return y + 40


def _section_title(draw: ImageDraw.ImageDraw, y: int, text: str) -> int:
    draw.rectangle([(MARGIN_X, y + 3), (MARGIN_X + 4, y + 25)], fill=(56, 189, 248))
    draw.text((MARGIN_X + 14, y), text, font=l4_font_24, fill=(226, 232, 240))
    return y + 38


async def draw_ranking_img(ranking: AnneRanking, board_name: str) -> Union[str, bytes]:
    rows = ranking["rows"]
    if not rows:
        return f"[l4] {board_name}排行榜第 {ranking['page']} 页没有数据"

    row_h = 46
    title_h = 120
    est = title_h + 40 + len(rows) * row_h + 120
    img = _canvas(est)
    draw = ImageDraw.Draw(img)

    y = _header(
        draw,
        f"Anne 电信服 · {board_name}排行榜",
        f"第 {ranking['page']}/{ranking['max_page']} 页 · 本页 {len(rows)} 名",
    )
    y += 10

    for idx, row in enumerate(rows):
        top = y + idx * row_h
        fill = (26, 34, 46) if idx % 2 == 0 else (21, 28, 38)
        draw.rounded_rectangle(
            [MARGIN_X, top, W - MARGIN_X, top + row_h - 6],
            radius=8,
            fill=fill,
            outline=(42, 52, 66),
            width=1,
        )

        rank_text = _rank_label(row["rank"], idx + 1)
        rank_num = _rank_number(row["rank"])
        rank_color = RANK_COLORS[rank_num - 1] if 1 <= rank_num <= 3 else (148, 163, 184)
        if rank_num and rank_num <= 3:
            draw.rounded_rectangle(
                [MARGIN_X + 10, top + 8, MARGIN_X + 58, top + row_h - 14],
                radius=6,
                fill=(35, 46, 60),
                outline=rank_color,
                width=1,
            )
        draw.text(
            (MARGIN_X + 34, top + 8),
            rank_text,
            font=l4_font_20,
            fill=rank_color + (255,),
            anchor="mt",
        )

        name = _plain(row["name"]) or "未知玩家"
        name = _ellipsis(draw, name, l4_font_22, CONTENT_W - 300)
        draw.text((MARGIN_X + 72, top + 10), name, font=l4_font_22, fill=(226, 232, 240))

        play_time = _plain(row["play_time"])
        if play_time:
            draw.text(
                (W - MARGIN_X - 150, top + 12),
                play_time,
                font=l4_font_16,
                fill=(130, 146, 166),
                anchor="rt",
            )
        draw.text(
            (W - MARGIN_X - 18, top + 8),
            _plain(row["score"]) or "0",
            font=l4_font_22,
            fill=(56, 189, 248),
            anchor="rt",
        )

    y += len(rows) * row_h + 14
    if ranking["max_page"] > 1:
        draw.text(
            (MARGIN_X, y),
            f"翻页：l4排行 {board_name} <页码> · 完整榜单见 anne.trygek.com",
            font=l4_font_16,
            fill=(130, 146, 166),
        )
        y += 30

    footer_y = _footer(draw, y + 16, "anne.trygek.com/stats/ranking/")
    return await convert_img(img.crop((0, 0, W, min(footer_y + 40, img.size[1]))))


async def draw_mvp_img(mvp: AnneMvp) -> Union[str, bytes]:
    scores = mvp["scores"]
    records = mvp["records"]
    clears = mvp["clears"]

    score_h = 44
    line_h = 30
    est = 130 + 50 + max(1, len(scores)) * score_h + 60
    est += 50 + max(1, len(records)) * line_h + 50
    est += 50 + max(1, len(clears)) * line_h + 130
    img = _canvas(est)
    draw = ImageDraw.Draw(img)

    y = _header(draw, "Anne 每日 MVP", _plain(mvp["date"]) or "今日")
    y += 8

    y = _section_title(draw, y, "今日得分榜")
    if not scores:
        draw.text((MARGIN_X + 14, y), "暂无数据", font=l4_font_20, fill=(130, 146, 166))
        y += 40
    else:
        for idx, item in enumerate(scores):
            top = y + idx * score_h
            fill = (26, 34, 46) if idx % 2 == 0 else (21, 28, 38)
            draw.rounded_rectangle(
                [MARGIN_X, top, W - MARGIN_X, top + score_h - 6],
                radius=8,
                fill=fill,
                outline=(42, 52, 66),
                width=1,
            )
            rank_text = _plain(item["rank"]) or str(idx + 1)
            rank_num = int(rank_text) if rank_text.isdigit() else 0
            rank_color = RANK_COLORS[rank_num - 1] if 1 <= rank_num <= 3 else (148, 163, 184)
            draw.text((MARGIN_X + 30, top + 8), rank_text, font=l4_font_20, fill=rank_color + (255,), anchor="mt")
            name = _ellipsis(draw, _plain(item["name"]) or "未知玩家", l4_font_22, CONTENT_W - 260)
            draw.text((MARGIN_X + 72, top + 9), name, font=l4_font_22, fill=(226, 232, 240))
            draw.text(
                (W - MARGIN_X - 18, top + 8),
                _plain(item["score"]) or "0",
                font=l4_font_22,
                fill=(56, 189, 248),
                anchor="rt",
            )
        y += len(scores) * score_h + 14

    y = _section_title(draw, y, "6 特以上纪录刷新")
    if not records:
        draw.text((MARGIN_X + 14, y), "今天还没有 6 特以上的纪录刷新", font=l4_font_20, fill=(130, 146, 166))
        y += 38
    else:
        for text in records:
            for line in _wrap(draw, _plain(text), l4_font_20, CONTENT_W - 20):
                draw.text((MARGIN_X + 14, y), line, font=l4_font_20, fill=(226, 232, 240))
                y += line_h
        y += 12

    y = _section_title(draw, y + 6, "10 特以上通关")
    if not clears:
        draw.text((MARGIN_X + 14, y), "今天还没有 10 特以上的通关", font=l4_font_20, fill=(130, 146, 166))
        y += 38
    else:
        for text in clears:
            for line in _wrap(draw, _plain(text), l4_font_20, CONTENT_W - 20):
                draw.text((MARGIN_X + 14, y), line, font=l4_font_20, fill=(226, 232, 240))
                y += line_h
        y += 12

    footer_y = _footer(draw, y + 16, "anne.trygek.com/stats/mvp.php")
    return await convert_img(img.crop((0, 0, W, min(footer_y + 40, img.size[1]))))


async def draw_bans_img(bans: AnneBans) -> Union[str, bytes]:
    rows = bans["rows"]
    if not rows:
        return f"[l4] 封禁列表第 {bans['page']} 页没有数据"

    row_h = 96
    est = 120 + 40 + len(rows) * row_h + 130
    img = _canvas(est)
    draw = ImageDraw.Draw(img)

    y = _header(
        draw,
        "Anne 服务器封禁名单",
        f"第 {bans['page']}/{bans['max_page']} 页 · 本页 {len(rows)} 条",
    )
    y += 10

    for idx, row in enumerate(rows):
        top = y + idx * row_h
        status = _plain(row["status"])
        active = "生效" in status
        accent = (251, 113, 133) if active else (130, 146, 166)
        draw.rounded_rectangle(
            [MARGIN_X, top, W - MARGIN_X, top + row_h - 8],
            radius=8,
            fill=(26, 34, 46),
            outline=(42, 52, 66),
            width=1,
        )
        draw.rounded_rectangle(
            [MARGIN_X + 2, top + 8, MARGIN_X + 6, top + row_h - 16],
            radius=2,
            fill=accent,
        )

        player = _ellipsis(draw, _plain(row["player"]) or "未知玩家", l4_font_22, CONTENT_W - 220)
        draw.text((MARGIN_X + 18, top + 10), player, font=l4_font_22, fill=(226, 232, 240))

        badge = status or "未知"
        badge_w = draw.textlength(badge, font=l4_font_16) + 18
        draw.rounded_rectangle(
            [W - MARGIN_X - badge_w - 14, top + 12, W - MARGIN_X - 14, top + 38],
            radius=6,
            fill=(35, 46, 60),
            outline=accent,
            width=1,
        )
        draw.text(
            (W - MARGIN_X - badge_w - 5, top + 16),
            badge,
            font=l4_font_16,
            fill=accent + (255,),
        )

        meta = " | ".join(_plain(v) for v in (row["identity"], row["duration"], row["created"]) if _plain(v))
        draw.text(
            (MARGIN_X + 18, top + 44),
            _ellipsis(draw, meta, l4_font_16, CONTENT_W - 40),
            font=l4_font_16,
            fill=(130, 146, 166),
        )

        reason = _ellipsis(draw, f"原因：{_plain(row['reason'])}", l4_font_16, CONTENT_W - 40)
        draw.text((MARGIN_X + 18, top + 68), reason, font=l4_font_16, fill=(148, 163, 184))

    y += len(rows) * row_h + 14
    if bans["max_page"] > 1:
        draw.text(
            (MARGIN_X, y),
            "翻页：l4封禁 <页码> · 完整名单见 anne.trygek.com/sourcebans.php",
            font=l4_font_16,
            fill=(130, 146, 166),
        )
        y += 30

    footer_y = _footer(draw, y + 16, "anne.trygek.com/sourcebans.php")
    return await convert_img(img.crop((0, 0, W, min(footer_y + 40, img.size[1]))))
