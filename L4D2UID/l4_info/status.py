import re
from asyncio import to_thread
from collections import Counter, defaultdict
from typing import Dict, List, Tuple, Union

from PIL import ImageDraw

from ..utils.api.models import AnneAward, AnneOnlinePlayer, AnneStatus
from ..utils.l4_font import l4_font_16, l4_font_20, l4_font_22, l4_font_24
from .panel_redesign import MARGIN_X, draw_dark_stat_card
from .pil_utils import Colors, ellipsis, plain_text
from .poster import HEADER, MINT, PAPER, RED, canvas, finish, label, slash

STAT_CARDS = [
    ("总玩家数", "total_players", Colors.ACCENT_CYAN),
    ("总击杀数", "total_kills", Colors.ACCENT_RED),
    ("总爆头数", "total_headshots", Colors.ACCENT_YELLOW),
    ("当前在线", "online_now", Colors.ACCENT_GREEN),
    ("今日在线过", "today_online", Colors.ACCENT_TEAL),
    ("30天活跃", "active_30d", Colors.ACCENT_PURPLE),
]


def _extract_room_key(p: AnneOnlinePlayer) -> Tuple[str, str]:
    """提取房间标识 (完整服务器名, 模式)"""
    raw = p.get("server", "")
    if not raw or raw.strip() == "":
        return ("连接中...", p.get("mode", ""))
    return (raw.strip(), p.get("mode", ""))


def _wrap_two_lines(draw: ImageDraw.ImageDraw, text: str, font, max_w: int) -> Tuple[str, str]:
    """按像素宽度折成两行，第二行超出补省略号。"""
    if draw.textlength(text, font=font) <= max_w:
        return text, ""
    line1 = ""
    rest = text
    for i in range(1, len(text) + 1):
        if draw.textlength(text[:i], font=font) > max_w:
            line1 = text[: i - 1]
            rest = text[i - 1 :]
            break
    else:
        line1, rest = text, ""
    return line1, ellipsis(draw, rest, font, max_w)


def cloud_rooms(players: list[AnneOnlinePlayer]):
    rooms: dict[int, list[AnneOnlinePlayer]] = defaultdict(list)
    for player in players:
        if match := re.match(r"Anne云服\s*#\s*(\d+)", player["server"].strip(), re.I):
            rooms[int(match[1])].append(player)
    return [
        (number, group[0]["server"], len(group), group if len(group) < 4 else [])
        for number, group in sorted(rooms.items())
    ]


async def draw_cloud_img(players: list[AnneOnlinePlayer]) -> str | bytes:
    return await to_thread(_render_cloud, players)


def _render_cloud(players: list[AnneOnlinePlayer]) -> str | bytes:
    rooms = cloud_rooms(players)
    if not rooms:
        return "当前没有可显示的 Anne 云服在线记录"
    height = HEADER + 120 + sum(58 + 34 * len(rows) for _, _, _, rows in rooms)
    summary = f"{len(rooms)} 个房间   /   {sum(room[2] for room in rooms)} 人在线"
    img = canvas(2, "云服状态", summary, height)
    draw = ImageDraw.Draw(img)
    white = (240, 246, 255)
    muted = (205, 190, 172)
    draw.text((60, HEADER + 10), "服务器  /  玩家", font=l4_font_20, fill=muted)
    for x, caption in [(508, "积分"), (690, "游玩时间"), (840, "人数")]:
        draw.text((x, HEADER + 10), caption, font=l4_font_20, fill=muted, anchor="ra")
    y = HEADER + 46
    for number, server, count, rows in rooms:
        accent = Colors.ACCENT_GREEN if rows else muted
        draw.rounded_rectangle((40, y, 860, y + 46 + 34 * len(rows)), radius=10, fill=(39, 34, 33))
        draw.rounded_rectangle((40, y + 9, 45, y + 37), radius=2, fill=accent)
        details = plain_text(server[server.find("[") :]) if "[" in server else ""
        title = ellipsis(draw, f"#{number}   {details}", l4_font_22, 690)
        draw.text((60, y + 23), title, font=l4_font_22, fill=white, anchor="lm")
        draw.text((840, y + 23), f"{count} 人", font=l4_font_22, fill=accent, anchor="rm")
        y += 46
        for player in rows:
            draw.line((60, y, 840, y), fill=(40, 54, 75))
            name = ellipsis(draw, plain_text(player["name"]) or "匿名玩家", l4_font_20, 300)
            draw.text((83, y + 16), name, font=l4_font_20, fill=white, anchor="lm")
            draw.text((508, y + 16), player["score"], font=l4_font_20, fill=Colors.ACCENT_CYAN, anchor="rm")
            draw.text((690, y + 16), player["playtime"], font=l4_font_20, fill=muted, anchor="rm")
            y += 34
        y += 12
    return finish(img, y, "仅展开不足 4 人的房间")


async def draw_server_status_img(
    status: AnneStatus, players: List[AnneOnlinePlayer], arg: str = ""
) -> Union[str, bytes]:
    return await to_thread(_render_server_status, status, players, arg.strip())


def _room_number(name):
    match = re.search(r"#\s*(\d+)", name)
    return int(match[1]) if match else 0


def _room_mode(name, mode):
    tags = re.findall(r"\[([^]]+)\]", name)
    return next((t for t in tags if t != "缺人"), mode or "未分类")


def _overview(status, rooms):
    active = [(name, mode, len(group)) for (name, mode), group in rooms.items() if name != "连接中..."]
    recruiting = sorted((r for r in active if "缺人" in r[0]), key=lambda r: _room_number(r[0]))
    counts = Counter(_room_mode(name, mode) for name, mode, _ in active)
    modes = counts.most_common(5)
    if len(counts) > 5:
        modes.append(("其他玩法", len(active) - sum(n for _, n in modes)))
    listed = recruiting or sorted(active, key=lambda r: _room_number(r[0]))
    shown = listed[:8]
    grid_height = 231 * ((len(shown) + 1) // 2) if shown else 54
    height = HEADER + 420 + 47 * len(modes) + grid_height
    img = canvas(2, "服务器状态", "电信 Anne   /   在线概览", height)
    d = ImageDraw.Draw(img)
    for i, (text, value, color) in enumerate(
        [
            ("官网在线", status["online_now"], MINT),
            ("活跃房间", len(active), PAPER),
            ("标记缺人", len(recruiting), "#ff8058"),
        ]
    ):
        x = 33 + i * 282
        d.rounded_rectangle((x, HEADER + 18, x + 269, HEADER + 136), 10, "#292427")
        label(d, (x + 135, HEADER + 56), value, 46, color, 240, "mm", True)
        label(d, (x + 135, HEADER + 109), text, 22, "white", 240, "mm")
    y = HEADER + 156
    slash(d, 22, y, 855, 51, RED)
    label(d, (52, y + 24), "缺人房间" if recruiting else "活跃房间", 27, PAPER, 265, bold=True)
    label(
        d,
        (842, y + 24),
        f"{len(shown)} / {len(listed)} 间   ·   玩家昵称  /  累计游玩时间",
        20,
        "white",
        510,
        "rm",
    )
    y += 60
    if not shown:
        label(d, (44, y + 23), "暂无在线玩家记录", 23, PAPER, 790)
    for index, (name, mode, n) in enumerate(shown):
        x = 32 + index % 2 * 424
        top = y + index // 2 * 231
        d.rounded_rectangle((x, top, x + 412, top + 218), 10, "#282426", outline="#5c4640")
        num = _room_number(name)
        play = _room_mode(name, mode)
        tags = re.findall(r"\[([^]]+)\]", name)
        rules = "  ".join(t for t in tags if t not in ("缺人", play)) or mode
        label(d, (x + 13, top + 23), f"#{num}" if num else name, 24, MINT, 76)
        label(d, (x + 92, top + 23), play, 23, "white", 216)
        label(d, (x + 397, top + 23), f"{n} 人", 21, MINT, 76, "rm")
        label(d, (x + 15, top + 55), rules, 18, PAPER, 380)
        d.line((x + 13, top + 74, x + 399, top + 74), "#65524d")
        members = rooms[name, mode]
        for i in range(4):
            cy = top + 94 + 34 * i
            label(d, (x + 15, cy), f"{i + 1}", 18, PAPER if i < n else "#827776", 24)
            if i >= n:
                label(d, (x + 50, cy), "—", 18, "#827776", 40)
                continue
            player = members[i]
            label(d, (x + 50, cy), plain_text(player["name"]) or "匿名玩家", 21, "white", 212)
            label(d, (x + 397, cy), player["playtime"] or "—", 19, MINT, 127, "rm")
    y += grid_height
    y += 16
    slash(d, 22, y, 855, 51, RED)
    label(d, (52, y + 24), "玩法分布", 27, PAPER, 280, bold=True)
    label(d, (842, y + 24), "按活跃房间数统计", 20, "white", 392, "rm")
    y += 61
    for mode, n in modes:
        label(d, (45, y + 23), mode, 22, PAPER, 271)
        d.rounded_rectangle((325, y + 16, 723, y + 30), 7, "#433a37")
        d.rounded_rectangle((325, y + 16, 325 + 398 * n / modes[0][1], y + 30), 6, MINT)
        label(d, (850, y + 22), f"{n} 间", 22, "white", 105, "rm")
        y += 47
    if not modes:
        label(d, (45, y + 20), "暂无活跃房间", 22, PAPER, 765)
        y += 43
    example = next((_room_number(r[0]) for r in recruiting + active if _room_number(r[0])), 1)
    return finish(img, y + 16, f"查单房  l4状态 {example}     /     缺人  l4状态 缺人    /    全部  l4状态 详情")


def _render_server_status(status, players, arg=""):
    rooms = defaultdict(list)
    for p in players:
        rooms[_extract_room_key(p)].append(p)
    if not arg:
        return _overview(status, rooms)
    if arg == "缺人":
        rooms = {k: v for k, v in rooms.items() if "缺人" in k[0]}
    elif re.fullmatch(r"#?[1-9]\d{0,6}", arg):
        rooms = {k: v for k, v in rooms.items() if _room_number(k[0]) == int(arg.lstrip("#"))}
    elif arg not in ("详情", "全部"):
        return "用法：l4状态、l4状态 缺人、l4状态 房间号、l4状态 详情"
    if not rooms and arg not in ("详情", "全部"):
        return "当前没有标记缺人的房间" if arg == "缺人" else "在线列表未找到该房间"
    count = sum(map(len, rooms.values()))
    height = HEADER + 377 + 48 * len(rooms) + 30 * count
    img = canvas(2, "服务器状态", f"{len(rooms)} 个房间   /   {count} 条在线记录", height)
    draw = ImageDraw.Draw(img, "RGBA")
    w = img.width
    card_w, card_h, hgap, vgap = 210, 95, 50, 25
    cards_total = 3 * card_w + 2 * hgap
    cards_x = (w - cards_total) // 2
    for i, (caption, key, color) in enumerate(STAT_CARDS if arg in ("详情", "全部") else []):
        x = cards_x + (i % 3) * (card_w + hgap)
        y = HEADER + 20 + (i // 3) * (card_h + vgap)
        draw_dark_stat_card(draw, (x, y), (card_w, card_h), caption, str(status[key]), color)

    # 排序：连接中... 排最后，其余按房间名排序
    sorted_rooms = sorted(
        rooms.items(),
        key=lambda item: (
            1 if item[0][0] == "连接中..." else 0,
            _room_number(item[0][0]),
            item[0][0].lower(),
        ),
    )

    y = HEADER + (265 if arg in ("详情", "全部") else 38)
    for x, text in [(43, "序号"), (125, "在线玩家"), (548, "游戏时间"), (766, "积分")]:
        label(draw, (x, y), text, 20, PAPER, 220)
    y += 25
    for (server, mode), members in sorted_rooms:
        slash(draw, 23, y, 855, 38, RED)
        label(draw, (49, y + 18), f"{server}   {mode}", 21, "white", 702)
        label(draw, (848, y + 18), f"{len(members)} 人", 20, PAPER, 85, "rm")
        y += 40
        for i, player in enumerate(members):
            if i % 2 == 0:
                draw.rectangle((31, y, 869, y + 29), fill="#262323")
            label(draw, (44, y + 14), str(i + 1), 17, PAPER, 74)
            label(draw, (125, y + 14), plain_text(player["name"]) or "匿名玩家", 18, "white", 400)
            label(draw, (548, y + 14), player["playtime"], 17, PAPER, 185)
            label(draw, (846, y + 14), player["score"], 18, MINT, 106, "rm")
            y += 30
        y += 8
    return finish(img, y + 10)


async def draw_awards_img(awards: List[AnneAward]) -> Union[str, bytes]:
    return await to_thread(_render_awards, awards)


def _render_awards(awards: List[AnneAward]) -> Union[str, bytes]:
    categories: Dict[str, List[AnneAward]] = {}
    for a in awards:
        categories.setdefault(a["category"], []).append(a)

    cw, ch, cgap = 265, 123, 12
    y = HEADER + 15
    height = y + 90 + sum(47 + (len(group) + 2) // 3 * (ch + cgap) for group in categories.values())
    img = canvas(0, "荣誉殿堂", f"{len(categories)} 个类别   /   {len(awards)} 项荣誉", height)
    draw = ImageDraw.Draw(img, "RGBA")
    for cat, items in categories.items():
        draw.text((MARGIN_X, y), plain_text(cat), font=l4_font_24, fill=Colors.ACCENT_CYAN + (240,))
        y += 32
        for idx, a in enumerate(items):
            col = idx % 3
            row = idx // 3
            cx = MARGIN_X + col * (cw + cgap)
            cy = y + row * (ch + cgap)
            draw.rounded_rectangle(
                [cx, cy, cx + cw, cy + ch],
                radius=8,
                fill=Colors.PROFESSIONAL_BG + (220,),
                outline=Colors.PROFESSIONAL_BORDER + (100,),
                width=1,
            )
            draw.text((cx + 10, cy + 8), plain_text(a["title"]), font=l4_font_22, fill=Colors.ACCENT_CYAN + (240,))
            d1, d2 = _wrap_two_lines(draw, plain_text(a["desc"]), l4_font_16, cw - 20)
            draw.text((cx + 10, cy + 32), d1, font=l4_font_16, fill=Colors.TEXT_LIGHT_GRAY + (180,))
            draw.text((cx + 10, cy + 50), d2, font=l4_font_16, fill=Colors.TEXT_LIGHT_GRAY + (180,))
            winner = ellipsis(draw, plain_text(a["winner"]), l4_font_20, cw - 20)
            draw.text((cx + 10, cy + 70), winner, font=l4_font_20, fill=Colors.TEXT_DARK + (240,))
            draw.text((cx + 10, cy + 94), f"成绩: {a['score']}", font=l4_font_20, fill=Colors.TEXT_LIGHT_GRAY + (200,))
        y += ((len(items) + 2) // 3) * (ch + cgap) + 15

    return finish(img, y + 5)
