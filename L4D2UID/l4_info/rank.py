# coding:utf-8
"""排行榜 / 每日 MVP / 封禁查询"""

import re

from gsuid_core.bot import Bot
from gsuid_core.models import Event
from gsuid_core.segment import MessageSegment
from gsuid_core.sv import SV

from ..utils.api.models import AnneMvp
from ..utils.error_reply import get_error
from ..utils.l4_api import l4_api
from .rank_draw import draw_bans_img, draw_mvp_img, draw_ranking_img

l4_rank = SV("L4D2排行榜")

SCORES = {
    "合作": "coop",
    "总积分": "all",
    "对抗": "versus",
    "写实": "realism",
    "生存": "survival",
    "清道夫": "scavenge",
    "写实对抗": "realismversus",
    "突变": "mutations",
}
MODES = {
    "AnneHappy": "annehappy",
    "硬核药役": "hardcore",
    "喷子药役": "shotgun",
    "WitchParty": "witchparty",
    "AllCharger": "allcharger",
    "Alone": "alone",
    "1vht": "1vht",
    **{k: v for k, v in SCORES.items() if v != "all"},
}
RANK_HELP = (
    "l4排行 [榜单] [页码]\n积分榜 · "
    + " / ".join(SCORES)
    + "\nPPM 或 KPM 可加模式 · "
    + " / ".join(MODES)
    + "\n示例 · l4排行 PPM 合作 2、l4排行 季度 2026Q4、l4排行 历史、l4排行 MVP"
)


def parse_rank(arg: str):
    arg = arg.lower().strip().replace("战役", "合作").replace("突变模式", "突变")
    arg = re.sub(r"^([1-9]\d{0,5})页?\s+(.+)$", r"\2 \1", arg)
    page = 1
    match = re.search(r"(?:^|(?<=\s)|(?<=[一-鿿a-z]))第?([1-9]\d{0,5})页?$", arg)
    if match and not re.search(r"q[1-4]$", arg):
        page = int(match[1])
        arg = arg[: match.start()].strip()
    if arg.startswith(("季度", "历史")):
        label = arg[:2]
        metric = "quarter" if label == "季度" else "history"
        if metric == "history" and page > 2:
            return None
        period = arg[2:].strip()
        if not period:
            return metric, "", page, label
        if re.fullmatch(r"20\d{2}q[1-4]", period):
            return metric, period.replace("q", ""), page, f"{label} {period.upper()}"
        return None
    metric = arg[:3] if arg.startswith(("ppm", "kpm")) else "score"
    if metric == "score":
        name = arg or "合作"
        choices = SCORES
    else:
        name = arg[3:].strip() or ("Anne总榜" if metric == "ppm" else "AnneHappy")
        choices = {**MODES, "Anne总榜": "anne_total"} if metric == "ppm" else MODES
    for label, value in choices.items():
        if name.lower() in (label.lower(), value):
            title = label if metric == "score" else f"{metric.upper()} {label}"
            return metric, value, page, title
    return None


def _parse_page(arg: str, default: int = 1) -> int:
    match = re.search(r"(?<![0-9])([0-9]{1,6})页?(?=\s|$)", arg)
    return max(1, int(match[1])) if match else default


async def _send(bot: Bot, result):
    """出图成功发图, 渲染失败(返回文本)退回文本"""
    if isinstance(result, bytes):
        await bot.send(MessageSegment.image(result))
    else:
        await bot.send(result)


@l4_rank.on_command(("排行", "排行榜", "排名"), block=True)
async def send_l4_ranking_msg(bot: Bot, ev: Event):
    arg = ev.text.strip().lower()
    if arg in ("mvp", "日报"):
        return await send_l4_mvp_msg(bot, ev)
    parsed = parse_rank(arg)
    if parsed is None:
        return await bot.send(RANK_HELP)
    metric, mode, page, title = parsed
    if metric == "score":
        data = await l4_api.get_ranking(mode, page)
    else:
        data = await l4_api.get_ranking(mode, page, metric)
    if data == 401:
        return await bot.send(f"Anne · {title}榜第 {page} 页暂无排名，请检查模式、季度或页码")
    if isinstance(data, int):
        return await bot.send(get_error(data))

    if metric in ("quarter", "history") and re.fullmatch(r"20\d{2}[1-4]", data["board"]):
        title = f"{title[:2]} {data['board'][:4]}Q{data['board'][-1]}"
    await _send(bot, await draw_ranking_img(data, title))


@l4_rank.on_command(("mvp", "MVP", "日报"), block=True)
async def send_l4_mvp_msg(bot: Bot, ev: Event):
    data = await l4_api.get_mvp()
    if isinstance(data, int):
        return await bot.send(get_error(data))

    mvp: AnneMvp = data
    await _send(bot, await draw_mvp_img(mvp))


@l4_rank.on_command(("封禁", "bans"), block=True)
async def send_l4_bans_msg(bot: Bot, ev: Event):
    arg = ev.text.strip().lower()
    page = _parse_page(arg)
    data = await l4_api.get_bans(page)
    if isinstance(data, int):
        return await bot.send(get_error(data))

    await _send(bot, await draw_bans_img(data))
