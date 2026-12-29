from urllib.parse import quote

from gsuid_core.logger import logger
from playwright.async_api import Error, async_playwright

from ..utils.api.api import DAIDAIPLAYERAPI


async def get_daidai_player_img(keyword: str) -> str | bytes:
    try:
        async with async_playwright() as playwright:
            browser = await playwright.chromium.launch(timeout=15000)
            try:
                page = await browser.new_page(viewport={"width": 900, "height": 1200})
                response = await page.goto(
                    DAIDAIPLAYERAPI + quote(keyword, safe=""), timeout=15000, wait_until="domcontentloaded"
                )
                if response is None or not response.ok:
                    return "呆呆服页面暂时不可用，请稍后重试"
                return await page.screenshot(timeout=10000)
            finally:
                await browser.close()
    except Error as exc:
        logger.warning(f"[l4] 呆呆服截图失败 {type(exc).__name__}")
        return "呆呆服查询失败，请稍后重试或切换平台"
