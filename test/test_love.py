import importlib.util
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from playwright.async_api import TimeoutError as BrowserTimeout
from playwright.async_api import async_playwright

spec = importlib.util.spec_from_file_location("love", Path(__file__).parents[1] / "L4D2UID/l4_info/love.py")
love = importlib.util.module_from_spec(spec)
spec.loader.exec_module(love)


class LoveTests(unittest.IsolatedAsyncioTestCase):
    async def test_login_required(self):
        with TemporaryDirectory() as folder, patch.object(love, "PROFILE", Path(folder) / "missing"):
            self.assertEqual(await love.query_love("", "排行"), love.LOGIN)

    async def test_player_and_rank(self):
        async with async_playwright() as pw:
            if not Path(pw.chromium.executable_path).exists():
                self.skipTest("Chromium 未安装")
            browser = await pw.chromium.launch()
            try:
                page = await browser.new_page()
                page.set_default_timeout(1100)
                uid = "76561198400370567"
                await page.set_content(f"""
                    <button>主页</button><button>好友列表</button><button>添加</button>
                    <input placeholder="输入昵称或SteamID搜索...">
                    <div class="search-tab"><div class="friend-item">
                    <button class="user-avatar">玩家</button></div></div>
                    <button onclick="document.querySelector('main').hidden=false">查看资料</button>
                    <main hidden>
                    <div class="profile-hero-section"><span class="stat-value-link">{uid}</span>
                    <div>比赛数据</div></div>
                    <div class="profile-match-section"><div class="history-row">教区</div></div>
                    </main>
                    <button>排行 Ranking</button><button>天梯榜 Rank</button>
                    <button aria-label="打开 玩家 的个人资料">
                    <img alt="玩家"><strong>1234</strong><strong>6.5</strong><strong>55%</strong></button>
                """)
                self.assertTrue((await love.player(page, uid, False)).startswith(b"\x89PNG"))
                self.assertTrue((await love.player(page, uid, True)).startswith(b"\x89PNG"))
                with self.assertRaises(BrowserTimeout):
                    await love.player(page, "76561198400370568", False)
                self.assertIn("玩家  /  1234  /  6.5  /  55%", await love.ranking(page))
                await page.locator(".history-row").evaluate("e => {e.className='';e.innerText='暂无比赛数据'}")
                self.assertIn("暂无", await love.player(page, uid, True))
            finally:
                await browser.close()

    async def test_clear_profile(self):
        with TemporaryDirectory() as folder, patch.object(love, "PROFILE", Path(folder)):
            async with async_playwright() as pw:
                if not Path(pw.chromium.executable_path).exists():
                    self.skipTest("Chromium 未安装")
                for step in range(2):
                    context = await pw.chromium.launch_persistent_context(folder, headless=True)
                    try:
                        page = await context.new_page()
                        await page.route(
                            "**/*", lambda route: route.fulfill(content_type="text/html", body="<p>offline</p>")
                        )
                        await page.goto(love.HOME)
                        if step == 0:
                            await page.evaluate("localStorage.setItem('test','1')")
                            await context.add_cookies([dict(name="test", value="1", url=love.HOME, expires=2100000000)])
                        else:
                            self.assertIsNone(await page.evaluate("localStorage.getItem('test')"))
                            self.assertEqual(await context.cookies(), [])
                    finally:
                        await context.close()
                    if step == 0:
                        self.assertIn("已清除", await love.logout())
