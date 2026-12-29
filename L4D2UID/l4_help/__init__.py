from gsuid_core.bot import Bot
from gsuid_core.help.utils import register_help
from gsuid_core.logger import logger
from gsuid_core.models import Event
from gsuid_core.sv import SV
from PIL import Image

from .get_help import ICON, get_help

sv_l4_help = SV("l4帮助")


@sv_l4_help.on_fullmatch(("帮助"))
async def send_help_img(bot: Bot, ev: Event):
    logger.info("开始执行[l4帮助]")
    im = await get_help()
    await bot.send(im)


with Image.open(ICON) as icon:
    register_help("L4D2UID", "l4帮助", icon.copy())
