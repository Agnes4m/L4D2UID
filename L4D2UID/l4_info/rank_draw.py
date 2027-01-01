import re
from asyncio import to_thread
from math import cos, sin

from PIL import ImageDraw

from ..utils.api.models import AnneBans, AnneMvp, AnneRanking
from .pil_utils import plain_text
from .poster import GOLD, HEADER, INK, MINT, MUTED, PAPER, RED, canvas, finish, label, report, slash, wrap


def _laurel(draw, y):
    for side in (-1, 1):
        for i in range(6):
            angle = i * 0.21
            x = 89 + side * (42 + 18 * sin(angle))
            cy = y + 28 - 10 * i
            draw.polygon([(x, cy), (x + side * 10, cy - 4), (x + side * 13, cy - 14), (x + side * 3, cy - 9)], GOLD)
            draw.line((x, cy, x + side * 5 * cos(angle), cy - 12), GOLD, 2)


def _board(title, sub, rows, note, sections=(), page=1):
    extras = []
    for heading, records in sections:
        lines = [line for record in records for line in wrap(record)]
        if lines:
            extras.append((heading, lines))
    if not rows and not extras:
        return "Anne · 暂无排名或通关记录"
    height = HEADER + 120 + len(rows) * 57 + sum(66 + 37 * len(lines) for _, lines in extras)
    image = canvas(0, title, sub, height)
    d = ImageDraw.Draw(image)
    y = HEADER + 6
    for i, row in enumerate(rows):
        match = re.search(r"\d+(?:,\d{3})*", row["rank"])
        rank = int(match[0].replace(",", "")) if match else (page - 1) * 50 + i + 1
        winner = rank == 1
        h = 92 if winner else 57
        cy = y + h // 2
        info = row.get("play_time", "")
        if winner:
            slash(d, -12, y, 926, h - 2, RED)
            _laurel(d, cy)
        else:
            slash(d, 32, y + 7, 111, 42, PAPER)
            slash(d, 134, y + 7, 20, 42, RED)
            d.line((28, y + h - 1, 872, y + h - 1), "#706258")
        label(d, (88, cy - 2), f"{rank:02}", 43 if winner else 27, PAPER if winner else INK, 79, "mm", True)
        name = plain_text(row["name"]) or "未知玩家"
        label(d, (167, cy - 2), name, 40 if winner else 30, "white", 277 if info else 473, bold=winner)
        if info:
            label(d, (669, cy), info, 18, PAPER if winner else MUTED, 211, "rm")
        label(d, (859, cy - 1), row["score"], 41 if winner else 31, MINT, 177 if info else 208, "rm", True)
        y += h
    for heading, lines in extras:
        slash(d, 22, y + 8, 850, 46, RED)
        label(d, (50, y + 29), heading, 25, PAPER, 795)
        y += 66
        for line in lines:
            label(d, (44, y + 16), line, 23, "white", 812)
            y += 37
    return finish(image, y + 12, note)


async def draw_ranking_img(ranking: AnneRanking, board_name: str) -> str | bytes:
    if not ranking["rows"]:
        return f"[l4] {board_name}排行榜第 {ranking['page']} 页没有数据"
    page = ranking["page"]
    sub = f"第 {page} 页   /   {ranking['columns']}"
    note = f"l4排行 {board_name} <页码>" if ranking["max_page"] > 1 else "玩家排行榜"
    return await to_thread(
        _board,
        board_name + "榜" if not board_name.endswith("榜") else board_name,
        sub,
        ranking["rows"],
        note,
        page=page,
    )


async def draw_mvp_img(mvp: AnneMvp) -> str | bytes:
    sections = (("6 特以上纪录刷新", mvp["records"]), ("10 特以上通关", mvp["clears"]))
    return await to_thread(
        _board, "每日 MVP", mvp["date"] or "今日", mvp["scores"], "今日得分榜   /   l4排行 MVP", sections
    )


async def draw_bans_img(bans: AnneBans) -> str | bytes:
    if not bans["rows"]:
        return f"[l4] 封禁列表第 {bans['page']} 页没有数据"
    rows = []
    for row in bans["rows"]:
        rows.extend(
            [
                (row["player"], row["status"]),
                "   /   ".join([row["identity"], row["duration"], row["created"]]),
                f"原因  {row['reason']}",
            ]
        )
    return await to_thread(report, 2, "封禁记录", f"第 {bans['page']} 页", rows, "l4封禁 <页码>")
