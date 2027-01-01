import json
from asyncio import to_thread
from functools import lru_cache
from pathlib import Path
from typing import Dict

import aiofiles
from gsuid_core.help.draw_new_plugin_help import get_new_help
from gsuid_core.help.model import PluginHelp
from gsuid_core.sv import get_plugin_available_prefix
from PIL import Image

from ..version import L4D2UID_version

HELP_DATA = Path(__file__).parent / "help.json"
ICON_PATH = Path(__file__).parent / "icon_path"
TEXT_PATH = Path(__file__).parent / "texture2d"
ICON = TEXT_PATH / "icon.png"

PREFIX = get_plugin_available_prefix("L4D2UID")


def load_image(path: Path):
    with Image.open(path) as image:
        return image.copy()


@lru_cache(maxsize=1)
def command_icons() -> dict[str, Image.Image]:
    names = (
        "查询",
        "排行",
        "状态",
        "统计",
        "绑定",
        "搜索",
        "切换uid",
        "删除uid",
        "帮助",
        "云",
        "聊天",
        "封禁",
        "地图",
        "地图详情",
        "地图下载",
        "药抗",
        "切换电信anne",
        "切换呆呆",
        "切换58",
        "平台设置",
    )
    icons = {}
    with Image.open(TEXT_PATH / "gear.png") as atlas:
        for index, name in enumerate(names):
            row, col = divmod(index, 4)
            left, top = col * atlas.width // 4, row * atlas.height // 5
            right, bottom = (col + 1) * atlas.width // 4, (row + 1) * atlas.height // 5
            icons[name] = atlas.crop((left, top, right, bottom)).resize((256, 256), Image.Resampling.LANCZOS)
    return icons


async def get_help_data() -> Dict[str, PluginHelp]:
    async with aiofiles.open(HELP_DATA, "rb") as file:
        groups = json.loads(await file.read())
    icons = await to_thread(command_icons)
    for group in groups.values():
        for command in group["data"]:
            command["icon"] = icons.get(command["name"], icons["帮助"])
    return groups


@lru_cache(maxsize=1)
def help_banner() -> Image.Image:
    with Image.open(TEXT_PATH / "night.png") as art:
        return art.convert("RGB").resize((1545,515), Image.Resampling.LANCZOS)


async def get_help():
    return await get_new_help(
        plugin_name="L4D2UID",
        plugin_info={f"v{L4D2UID_version}": ""},
        plugin_icon=load_image(ICON),
        plugin_help=await get_help_data(),
        plugin_prefix=PREFIX,
        help_mode="dark",
        banner_bg=await to_thread(help_banner),
        banner_sub_text="求生之路 2   /   战绩、服务器与地图",
        help_bg=load_image(TEXT_PATH / "bg.jpg"),
        cag_bg=load_image(TEXT_PATH / "cag_bg.png"),
        icon_path=ICON_PATH,
        footer=load_image(TEXT_PATH / "footer.png"),
        enable_cache=True,
    )
