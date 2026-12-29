import json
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


async def get_help_data() -> Dict[str, PluginHelp]:
    async with aiofiles.open(HELP_DATA, "rb") as file:
        return json.loads(await file.read())


async def get_help():
    return await get_new_help(
        plugin_name="L4D2UID",
        plugin_info={f"v{L4D2UID_version}": ""},
        plugin_icon=load_image(ICON),
        plugin_help=await get_help_data(),
        plugin_prefix=PREFIX,
        help_mode="dark",
        banner_bg=load_image(TEXT_PATH / "banner_bg.jpg"),
        banner_sub_text="求生之路2真好玩!",
        help_bg=load_image(TEXT_PATH / "bg.jpg"),
        cag_bg=load_image(TEXT_PATH / "cag_bg.png"),
        icon_path=ICON_PATH,
        footer=load_image(TEXT_PATH / "footer.png"),
        enable_cache=True,
    )
