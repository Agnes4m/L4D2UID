# coding:utf-8

import json

from gsuid_core.bot import Bot
from gsuid_core.logger import logger
from gsuid_core.models import Event
from gsuid_core.sv import SV
from gsuid_core.utils.image.image_tools import get_avatar_with_ring

from ..utils.database.models import L4D2Bind
from ..utils.error_reply import get_error
from ..utils.l4_api import l4_api
from ..utils.l4_config import PLATFORMS, l4d2_config
from ..utils.steam_convert import accounts, is_nickname, to_steam32, to_steam64
from .anne import get_anne_player_img, get_anne_search_img
from .api58 import get_api58_player_img
from .daidai import get_daidai_player_img
from .love import query_love
from .love_admin import manage
from .rank import l4_rank  # noqa: F401
from .status import draw_awards_img, draw_cloud_img, draw_server_status_img

l4_user_info = SV("L4D2用户信息查询")


async def query_context(ev: Event):
    row = await L4D2Bind.select_data(ev.at or ev.user_id, ev.bot_id)
    platform = row.searchtype if row else None
    if platform not in PLATFORMS:
        platform = l4d2_config.get_config("platform").data
    return platform, row


@l4_user_info.on_command("查询", block=True)
async def send_l4_info_msg(bot: Bot, ev: Event):
    platform, row = await query_context(ev)
    arg = ev.text.strip()
    if not arg and row:
        try:
            values = accounts(row.uid, row.steam32)
        except ValueError as error:
            return await bot.send(str(error))
        arg = values[0] if values else ""
        if not arg and platform == "呆呆":
            arg = row.name or ""
    if not arg:
        return await bot.send(get_error(-51 if platform == "呆呆" else 302))

    uid = to_steam64(arg)
    if platform == "呆呆" and is_nickname(arg):
        return await bot.send(await get_daidai_player_img(arg))
    if not uid:
        return await bot.send("SteamID 格式错误，请输入 Steam32 或 Steam64")
    if platform == "58":
        return await bot.send(await get_api58_player_img(uid))
    if platform == "呆呆":
        return await bot.send(await get_daidai_player_img(to_steam32(uid)))
    await bot.send(await get_anne_player_img(to_steam32(uid), await get_avatar_with_ring(ev)))


@l4_user_info.on_command("搜索", block=True)
async def search_l4_info_msg(bot: Bot, ev: Event):
    arg = ev.text.strip()
    tag, _ = await query_context(ev)
    if not arg:
        return await bot.send("请输入要搜索的玩家昵称或 STEAM ID")
    if tag != "电信anne":
        return await bot.send(f"当前数据源（{tag}）暂不支持搜索，请先使用「l4切换 电信anne」")
    logger.info(f"[l4]正在搜索服务器{tag}用户")
    search_msg = await get_anne_search_img(arg)
    await bot.send(search_msg)


@l4_user_info.on_command(("药抗", "love", "Love", "LOVE"), block=True)
async def send_love(bot: Bot, ev: Event):
    arg = ev.text.strip()
    if arg in ("登录", "登录状态", "退出"):
        return await bot.send(await manage(ev, arg))
    if arg in ("排行", "排行榜"):
        return await bot.send(await query_love("", "排行"))
    history = arg.startswith("记录")
    if history:
        arg = arg.removeprefix("记录").strip()
    if not arg:
        row = await L4D2Bind.select_data(ev.at or ev.user_id, ev.bot_id)
        try:
            values = accounts(row.uid, row.steam32) if row else []
        except ValueError as error:
            return await bot.send(str(error))
        if not values:
            return await bot.send(get_error(302))
        arg = values[0]
    uid = to_steam64(arg)
    if not uid:
        return await bot.send("请输入有效的 Steam32 或 Steam64")
    await bot.send(await query_love(uid, "记录" if history else ""))


@l4_user_info.on_fullmatch(("云", "l4云"), block=True, prefix=False)
async def send_cloud(bot: Bot, ev: Event):
    players = await l4_api.get_online_players()
    await bot.send(get_error(players) if isinstance(players, int) else await draw_cloud_img(players))


@l4_user_info.on_command(("状态"), block=True)
async def send_server_status_msg(bot: Bot, ev: Event):
    status = await l4_api.get_server_status()
    if isinstance(status, int):
        return await bot.send(get_error(status))
    players = await l4_api.get_online_players()
    if isinstance(players, int):
        return await bot.send(get_error(players))
    logger.info(f"状态数据: {json.dumps(status, ensure_ascii=False)}")
    logger.info(f"在线玩家: {json.dumps(players[:3], ensure_ascii=False)}")
    out_msg = await draw_server_status_img(status, players)
    await bot.send(out_msg)


@l4_user_info.on_command(("统计"), block=True)
async def send_statistics_msg(bot: Bot, ev: Event):
    awards = await l4_api.get_awards()
    if isinstance(awards, int):
        return await bot.send(get_error(awards))
    logger.info(f"荣誉数据: {json.dumps(awards[:3], ensure_ascii=False)}...")
    out_msg = await draw_awards_img(awards)
    await bot.send(out_msg)
