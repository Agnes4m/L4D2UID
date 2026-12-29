import asyncio
import re
from pathlib import Path

from playwright.async_api import Error, Page, async_playwright
from playwright.async_api import TimeoutError as BrowserTimeout

HOME = "https://www.l4d2play.com/home"
PROFILE = Path.home() / ".l4d2uid" / "l4d2play"
LOGIN = "L4D2PLAY 未登录或登录已过期，请联系机器人管理员私聊发送 l4药抗登录"
_lock = asyncio.Lock()


async def _interactive_login():
    PROFILE.mkdir(mode=0o700, parents=True, exist_ok=True)
    async with async_playwright() as pw:
        context = await pw.chromium.launch_persistent_context(PROFILE, headless=False)
        try:
            page = await context.new_page()
            await page.goto("https://www.l4d2play.com/", wait_until="domcontentloaded")
            print("请在专用浏览器登录 L4D2PLAY。")
            await page.get_by_role("button", name="好友列表").wait_for(timeout=300000)
            print("已进入大厅。正在重启浏览器验证登录状态。")
        finally:
            await context.close()


async def login():
    async with _lock, asyncio.timeout(300):
        await _interactive_login()
    return await query_love("", "状态")


async def logout():
    if not PROFILE.is_dir():
        return LOGIN
    if _lock.locked():
        return "浏览器正在使用，请稍后再退出"
    try:
        async with _lock, asyncio.timeout(30), async_playwright() as pw:
            context = await pw.chromium.launch_persistent_context(PROFILE, headless=True)
            try:
                page = await context.new_page()
                session = await context.new_cdp_session(page)
                await session.send(
                    "Storage.clearDataForOrigin", {"origin": "https://www.l4d2play.com", "storageTypes": "all"}
                )
                await context.clear_cookies()
            finally:
                await context.close()
        return "已清除专用浏览器的平台登录数据"
    except (Error, TimeoutError):
        return "退出未完成，请关闭专用浏览器后重试"


async def ranking(page: Page) -> str:
    await page.get_by_role("button", name="排行 Ranking").click()
    await page.get_by_role("button", name="天梯榜 Rank").click()
    rows = page.get_by_role("button", name=re.compile(r"^打开 .+ 的个人资料$"))
    await rows.first.wait_for()
    lines = ["L4D2PLAY 天梯榜 · 当前赛季", "排名  玩家  /  段位分  /  RatingPro  /  胜率"]
    for rank, row in enumerate((await rows.all())[:10], 1):
        stats = await row.locator("strong").all_inner_texts()
        name = await row.locator("img[alt]").first.get_attribute("alt")
        if name and len(stats) >= 3:
            score, pro, rate = stats[:3]
            lines.append(f"{rank}. {name}  /  {score}  /  {pro}  /  {rate}")
    return "\n".join(lines) if len(lines) > 2 else "天梯榜暂时无法解析"


async def player(page: Page, uid: str, history: bool) -> str | bytes:
    if not re.fullmatch(r"[0-9]{17}", uid):
        return "请输入有效的 SteamID"
    await page.get_by_role("button", name="主页", exact=True).wait_for()
    own_id = page.get_by_text(uid, exact=True)
    if await own_id.count() and await own_id.first.is_visible():
        await page.get_by_role("button", name="主页", exact=True).click()
    else:
        await page.get_by_role("button", name="好友列表").click()
        await page.get_by_role("button", name="添加", exact=True).click()
        field = page.get_by_placeholder("输入昵称或SteamID搜索...")
        await field.fill(uid)
        await field.press("Enter")
        results = page.locator(".search-tab .friend-item .user-avatar")
        try:
            await results.first.wait_for(timeout=8000)
        except BrowserTimeout:
            return "未找到该玩家或搜索超时，请确认已在 L4D2PLAY 绑定 Steam"
        if await results.count() != 1:
            return "搜索结果不唯一，无法确认玩家"
        await results.click()
        await page.get_by_role("button", name="查看资料", exact=True).click()
    hero = page.locator(".profile-hero-section")
    await hero.locator(".stat-value-link").filter(has_text=re.compile(f"^{uid}$")).wait_for()
    await hero.get_by_text("比赛数据", exact=True).wait_for()
    section = hero
    if history:
        section = page.locator(".profile-match-section")
        rows = section.locator(".history-row")
        empty = section.get_by_text("暂无比赛数据", exact=True)
        await rows.first.or_(empty).first.wait_for()
        if not await rows.count():
            return "该玩家本赛季暂无比赛数据"
    return await section.screenshot(animations="disabled")


async def query_love(uid: str, mode: str = "") -> str | bytes:
    if not PROFILE.is_dir():
        return LOGIN
    if _lock.locked():
        return "药抗查询进行中，请稍后重试"
    try:
        async with _lock, asyncio.timeout(45), async_playwright() as pw:
            context = await pw.chromium.launch_persistent_context(
                PROFILE, headless=True, viewport={"width": 1600, "height": 1200}
            )
            try:
                page = await context.new_page()
                page.set_default_timeout(12000)
                await page.goto(HOME, wait_until="domcontentloaded")
                lobby = page.get_by_role("button", name="好友列表")
                signin = page.get_by_role("button", name="开始游戏", exact=True)
                await lobby.or_(signin).first.wait_for()
                if not await lobby.is_visible():
                    return LOGIN
                if mode == "状态":
                    return "L4D2PLAY 已登录"
                if mode == "排行":
                    return await ranking(page)
                return await player(page, uid, mode == "记录")
            finally:
                await context.close()
    except (BrowserTimeout, TimeoutError):
        return "药抗查询超时或玩家身份未能核实，请稍后重试"
    except Error:
        return "L4D2PLAY 页面不可用，请检查 Chromium 安装和登录状态"


if __name__ == "__main__":
    import sys

    if sys.argv[1:] == ["login"]:
        print(asyncio.run(login()))
