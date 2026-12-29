from gsuid_core.sv import SV, Bot, Event

from ..utils.database.models import L4D2Bind
from ..utils.l4_config import PLATFORMS, l4d2_config

l4_user_bind = SV("L4D2用户绑定")
l4_admin = SV("L4D2管理", pm=2)


@l4_user_bind.on_command(("绑定uid", "绑定UID", "绑定", "切换uid", "切换UID", "删除uid", "删除UID", "删除"), block=True)
async def send_l4_bind_uid_msg(bot: Bot, ev: Event):
    value = ev.text.strip()
    if not value:
        return await bot.send("请输入 Steam32、Steam64 或昵称")
    action = next(op for op in ("绑定", "切换", "删除") if op in ev.command)
    message = await L4D2Bind.change_binding(ev.user_id, ev.bot_id, ev.group_id, action, value)
    await bot.send(f"[L4] {message}")


@l4_user_bind.on_command("切换", block=True)
async def switch_platform(bot: Bot, ev: Event):
    value = ev.text.strip()
    aliases = {"电信": "电信anne", "云": "电信anne", "呆": "呆呆", "默认": ""}
    platform = aliases.get(value, value)
    if not value or (platform and platform not in PLATFORMS):
        return await bot.send("[l4] 可选平台：电信anne / 呆呆 / 58 / 默认")
    await L4D2Bind.insert_data(ev.user_id, ev.bot_id, searchtype=platform)
    await bot.send(f"[l4] 已切换到{platform or '全局默认平台'}")


@l4_admin.on_command(
    ("平台设置"),
    block=True,
)
async def send_l4_set_platform_msg(bot: Bot, ev: Event):
    platform = ev.text.strip()
    if platform not in PLATFORMS:
        return await bot.send(f"[l4] 无效平台！可选: {'/'.join(PLATFORMS)}")
    l4d2_config.set_config("platform", platform)
    return await bot.send(f"[l4] 全局平台已切换为: {platform}")
