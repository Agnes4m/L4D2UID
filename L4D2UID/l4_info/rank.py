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

_BOARD_ALIAS = {
    "": "coop",
    "合作": "coop",
    "战役": "coop",
    "coop": "coop",
    "对抗": "versus",
    "versus": "versus",
}
_BOARD_NAME = {"coop": "合作", "versus": "对抗"}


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
    board = "coop"
    for key, value in _BOARD_ALIAS.items():
        if key and key in arg:
            board = value
            break

    page = _parse_page(arg)
    data = await l4_api.get_ranking(board, page)
    if isinstance(data, int):
        return await bot.send(get_error(data))

    await _send(bot, await draw_ranking_img(data, _BOARD_NAME[board]))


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
