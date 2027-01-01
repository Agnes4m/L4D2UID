import unittest
from types import SimpleNamespace
from unittest.mock import AsyncMock, patch

from gsuid_core.utils.database import base_models as db
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine


class BindingTests(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        self.engine = create_async_engine("sqlite+aiosqlite://")
        self.addAsyncCleanup(self.engine.dispose)
        self.enterContext(
            patch.multiple(
                db,
                engine=self.engine,
                finally_url="sqlite+aiosqlite://",
                async_maker=async_sessionmaker(self.engine, expire_on_commit=False),
            )
        )
        from gsuid_core.plugins.L4D2UID.L4D2UID import l4_chat, l4_help, l4_info, l4_maps, l4_user

        self.assertTrue(l4_chat and l4_maps and l4_help)
        self.info = l4_info
        self.user = l4_user
        self.model = l4_info.L4D2Bind
        async with self.engine.begin() as conn:
            await conn.run_sync(self.model.__table__.create)
        self.ev = SimpleNamespace(user_id="user", bot_id="bot", group_id="group", at=None, text="")
        self.bot = AsyncMock()
        self.first = "76561198400370567"
        self.second = "76561198400370568"
        self.short = "STEAM_0:1:220052419"

    async def change(self, action, value):
        return await self.model.change_binding("user", "bot", "group", action, value)

    async def row(self):
        return await self.model.select_data("user", "bot")

    async def test_accounts(self):
        await self.change("绑定", self.short)
        self.assertIn("已绑定", await self.change("绑定", self.first))
        self.assertIn("尚未绑定", await self.change("切换", self.second))
        await self.change("绑定", self.second)
        self.assertEqual((await self.row()).uid, f"{self.second}_{self.first}")
        await self.change("切换", self.short)
        self.assertEqual((await self.row()).steam32, "STEAM_1:1:220052419")
        await self.change("删除", self.short)
        self.assertEqual((await self.row()).uid, self.second)
        await self.change("删除", self.second)
        row = await self.row()
        self.assertIsNone(row.uid)
        self.assertEqual(row.steam32, "")

    async def test_invalid(self):
        for value in ["abc:2:123", "STEAM_1:2:123", "123", "11111111111111111", "STEAM_1:0:2147483648"]:
            self.assertIn("格式错误", await self.change("绑定", value))
        self.assertIsNone(await self.row())

    async def test_legacy(self):
        await self.model.insert_data("user", "bot", steam32=self.short, searchtype="云")
        with patch.object(self.info.l4d2_config, "get_config", return_value=SimpleNamespace(data="58")):
            self.assertEqual((await self.info.query_context(self.ev))[0], "58")
        await self.change("绑定", self.second)
        self.assertEqual((await self.row()).uid, f"{self.second}_{self.first}")

    async def test_nickname(self):
        await self.change("绑定", self.first)
        await self.change("绑定", "名字")
        await self.change("删除", "名字")
        self.assertEqual((await self.row()).uid, self.first)

    async def test_explicit(self):
        for platform in ("58", "电信anne"):
            self.ev.text = self.short
            with (
                patch.object(self.info.l4d2_config, "get_config", return_value=SimpleNamespace(data=platform)),
                patch.object(self.info, "get_api58_player_img", AsyncMock()) as api,
                patch.object(self.info, "get_anne_player_img", AsyncMock()) as anne,
                patch.object(self.info, "get_avatar_with_ring", AsyncMock(return_value="avatar")),
            ):
                await self.info.send_l4_info_msg(self.bot, self.ev)
                if platform == "58":
                    api.assert_awaited_once_with(self.first)
                else:
                    anne.assert_awaited_once_with("STEAM_1:1:220052419", "avatar")

    async def test_platform(self):
        self.ev.text = "58"
        await self.user.switch_platform(self.bot, self.ev)
        await self.change("绑定", self.first)
        await self.change("绑定", self.second)
        self.ev.text = ""
        with patch.object(self.info, "get_api58_player_img", AsyncMock()) as api:
            await self.info.send_l4_info_msg(self.bot, self.ev)
            api.assert_awaited_once_with(self.second)
        self.ev.text = "默认"
        await self.user.switch_platform(self.bot, self.ev)
        self.assertEqual((await self.row()).searchtype, "")

    async def test_upgrade_old_table(self):
        from gsuid_core.utils.database.startup import exec_list

        async with self.engine.begin() as conn:
            await conn.run_sync(self.model.__table__.drop)
            await conn.exec_driver_sql(
                "CREATE TABLE L4D2Bind (id INTEGER PRIMARY KEY, user_id TEXT, bot_id TEXT, group_id TEXT, uid TEXT)"
            )
            await conn.exec_driver_sql("INSERT INTO L4D2Bind VALUES (1, 'user', 'bot', 'group', ?)", (self.first,))
            for statement in exec_list:
                if statement.startswith("ALTER TABLE L4D2Bind "):
                    await conn.exec_driver_sql(statement)
        row = await self.row()
        self.assertEqual((row.uid, row.searchtype, row.name), (self.first, "", ""))
        await self.change("切换", self.short)
        self.assertEqual((await self.row()).steam32, "STEAM_1:1:220052419")

    async def test_http_failures(self):
        import httpx
        from gsuid_core.plugins.L4D2UID.L4D2UID.utils.api import request

        api = request.L4D2Api()
        with patch.object(request, "sleep", AsyncMock()), patch.object(request.AsyncClient, "get") as get:
            get.side_effect = [httpx.ReadTimeout("timeout"), httpx.Response(503), httpx.Response(200, content=b"ok")]
            self.assertEqual(await api._l4_request("https://example.org"), b"ok")
            self.assertEqual(get.await_count, 3)
            get.side_effect = httpx.ConnectTimeout("offline")
            self.assertEqual(await api.play_info_58(self.first), -1)
            self.assertEqual(get.await_count, 6)
            get.side_effect = None
            get.return_value = httpx.Response(404)
            self.assertEqual(await api.play_info_58(self.first), 404)
            self.assertEqual(get.await_count, 7)

    async def test_58_payloads(self):
        import httpx
        from gsuid_core.plugins.L4D2UID.L4D2UID.utils.api import request

        with patch.object(request.AsyncClient, "get") as get:
            for payload in (b"not json", b"[]", b'{"code":200,"data":[1]}'):
                get.return_value = httpx.Response(200, content=payload)
                self.assertEqual(await request.L4D2Api().play_info_58(self.first), -2)
            get.return_value = httpx.Response(200, json={"code": 200, "data": {"v5": {}}})
            self.assertEqual(await request.L4D2Api().play_info_58(self.first), {"v5": {}})

    async def test_daidai_cleanup(self):
        from gsuid_core.plugins.L4D2UID.L4D2UID.l4_info import daidai

        with patch.object(daidai, "async_playwright") as factory:
            browser = factory.return_value.__aenter__.return_value.chromium.launch.return_value
            page = browser.new_page.return_value
            page.goto.side_effect = daidai.Error("offline")
            self.assertIn("失败", await daidai.get_daidai_player_img("a&b"))
            self.assertTrue(page.goto.await_args.args[0].endswith("a%26b"))
            browser.close.assert_awaited_once()
            page.goto.side_effect = None
            page.goto.return_value = SimpleNamespace(ok=True)
            page.screenshot.return_value = b"png"
            self.assertEqual(await daidai.get_daidai_player_img("a"), b"png")
            self.assertNotIn("path", page.screenshot.await_args.kwargs)
            self.assertEqual(browser.close.await_count, 2)

    async def test_map_download(self):
        from pathlib import Path
        from tempfile import TemporaryDirectory

        from gsuid_core.plugins.L4D2UID.L4D2UID.l4_maps.api import save_map

        with TemporaryDirectory() as folder:
            path = Path(folder) / "map.zip"
            path.write_bytes(b"previous")
            response = SimpleNamespace(status_code=200, raise_for_status=lambda: None, headers={})
            for body, length in [(b"<html>denied", 12), (b"PK\x03\x04partial", 1024), (b"", 0)]:
                response.headers = {"content-length": str(length)}
                response.iter_content = lambda chunk_size, body=body: [body]
                with self.assertRaises(ValueError):
                    save_map(response, path)
                self.assertEqual(path.read_bytes(), b"previous")
                self.assertEqual(list(path.parent.iterdir()), [path])
            response.headers = {}
            response.iter_content = lambda chunk_size: [b"PK\x03\x04", b"data"]
            self.assertEqual(save_map(response, path), 8)
            self.assertEqual(path.read_bytes(), b"PK\x03\x04data")

    async def test_help_render(self):
        from gsuid_core.plugins.L4D2UID.L4D2UID.l4_help.get_help import get_help

        image = await get_help()
        self.assertIsInstance(image, bytes)
        self.assertGreater(len(image), 1000)

    async def test_cloud(self):
        from gsuid_core.plugins.L4D2UID.L4D2UID.l4_info.status import cloud_rooms, draw_cloud_img

        players = [
            dict(
                server=f"Anne云服#{n}[普通药役][AI:普通][10特16秒]",
                name=f"玩家 {i}",
                score="12,345",
                playtime="1小时20分",
            )
            for n, count in [(12, 4), (2, 3), (30, 1), (42, 2), (99, 5)]
            for i in range(count)
        ]
        players.append(dict(players[0], server="其他服"))
        rooms = cloud_rooms(players)
        self.assertEqual(
            [(n, c, len(rows)) for n, _, c, rows in rooms], [(2, 3, 3), (12, 4, 0), (30, 1, 1), (42, 2, 2), (99, 5, 0)]
        )
        self.assertIsInstance(await draw_cloud_img([]), str)
        self.assertIsInstance(await draw_cloud_img(players), bytes)
        with patch.object(self.info.l4_api, "get_online_players", AsyncMock(return_value=-1)):
            await self.info.send_cloud(self.bot, self.ev)
            self.bot.send.assert_awaited_once_with(self.info.get_error(-1))

    async def test_love_commands(self):
        with patch.object(self.info, "query_love", AsyncMock(return_value="ok")) as query:
            self.ev.text = "排行"
            await self.info.send_love(self.bot, self.ev)
            query.assert_awaited_once_with("", "排行")
            self.ev.text = "记录 " + self.short
            await self.info.send_love(self.bot, self.ev)
            query.assert_awaited_with(self.first, "记录")
            await self.change("绑定", self.second)
            self.ev.text = ""
            await self.info.send_love(self.bot, self.ev)
            query.assert_awaited_with(self.second, "")
            self.ev.text = "bad"
            await self.info.send_love(self.bot, self.ev)
            self.assertEqual(query.await_count, 3)

    async def test_admin(self):
        import httpx
        from gsuid_core.plugins.L4D2UID.L4D2UID.l4_info import love_admin as admin

        self.ev.user_pm = 0
        self.ev.user_type = "group"
        self.assertNotIn("#", await admin.manage(self.ev, "登录"))
        self.ev.user_type = "direct"
        self.ev.user_pm = 2
        self.assertNotIn("#", await admin.manage(self.ev, "登录"))
        self.ev.user_pm = 1
        with patch.dict("os.environ", {"L4D2PLAY_CONSOLE_URL": "https://test/genshinuid"}):
            link, token = (await admin.manage(self.ev, "登录")).splitlines()[-1].split("#")
        expected = "/genshinuid/l4d2play" if admin.LEGACY_ADMIN else "/plugin-pages/l4d2uid/login/"
        self.assertEqual(link, "https://test" + expected)
        self.assertTrue(token)
        if admin.LEGACY_ADMIN:
            app, path = admin.site.fastapi, admin.PATH
        else:
            from gsuid_core.webconsole.app_app import app
            from gsuid_core.webconsole.plugin_page import get_plugin_page
            from gsuid_core.webconsole.web_api import session_store

            self.assertIsNotNone(get_plugin_page("l4d2uid", "login"))
            path = admin.API

        transport = httpx.ASGITransport(app=app)
        async with httpx.AsyncClient(transport=transport, base_url="https://test") as client:
            if admin.LEGACY_ADMIN:
                self.assertEqual((await client.get(path)).status_code, 403)
                self.enterContext(patch.object(admin, "root", AsyncMock()))
                self.assertIn("启动登录", (await client.get(path)).text)
            else:
                self.assertEqual((await client.post(path + "/ticket")).status_code, 401)
                verify = self.enterContext(
                    patch.object(session_store, "verify", return_value={"user": {"role": "user"}})
                )
                client.headers["Authorization"] = "Bearer unit-test"
                headers = {"X-L4-Admin": "1", "Sec-Fetch-Site": "same-origin"}
                self.assertEqual((await client.post(path + "/ticket", headers=headers)).status_code, 403)
                verify.return_value = {"user": {"role": "admin"}}
                self.assertEqual((await client.post(path + "/progress", headers=headers)).status_code, 200)
                headers["Sec-Fetch-Site"] = "cross-site"
                self.assertEqual((await client.post(path + "/ticket", headers=headers)).status_code, 403)
            self.enterContext(patch.object(admin.love, "login", AsyncMock(return_value="ok")))
            self.assertEqual((await client.post(path + "/start")).status_code, 403)
            headers = {"X-L4-Admin": "1", "Sec-Fetch-Site": "same-origin", "X-L4-Ticket": token}

            async def start():
                return (await client.post(path + "/start", headers=headers)).status_code

            self.assertEqual(await start(), 200)
            await admin._task
            self.assertEqual(await start(), 403)
            headers["X-L4-Ticket"] = admin.issue()
            with patch.object(admin, "monotonic", return_value=admin._until + 1):
                self.assertEqual(await start(), 403)
            headers["X-L4-Ticket"] = (await client.post(path + "/ticket", headers=headers)).json()["ticket"]
            with patch.object(admin.love, "logout", AsyncMock(return_value="已退出")):
                self.assertEqual((await client.post(path + "/logout", headers=headers)).status_code, 200)
                progress = (await client.post(path + "/progress", headers=headers)).json()
                self.assertEqual(progress, {"message": "已退出", "running": False})
                self.assertEqual(await start(), 403)
            admin.love.login.assert_awaited_once()

    async def test_anne_snapshot(self):
        import asyncio

        from gsuid_core.plugins.L4D2UID.L4D2UID.utils.api import request

        api = request.L4D2Api()
        html = """<meta charset="utf-8"><div class="global-stats"><div class="gstat">
        <div class="label">当前在线</div><div class="num">1</div></div></div>
        <table><tbody><tr><td>1</td><td>玩家</td><td>模式</td><td>Anne云服#1</td>
        <td>100</td><td>10分</td></tr></tbody></table>""".encode()
        with patch.object(api, "_l4_request", AsyncMock(side_effect=[-1, b"invalid", html, html])) as fetch:
            self.assertEqual(await api.get_online_players(), -1)
            self.assertEqual(await api.get_online_players(), 401)
            status, players = await asyncio.gather(api.get_server_status(), api.get_online_players())
            self.assertEqual(status["online_now"], "1")
            self.assertEqual(players[0]["name"], "玩家")
            players.clear()
            self.assertEqual(len(await api.get_online_players()), 1)
            self.assertEqual(fetch.await_count, 3)
            with patch.object(request, "monotonic", return_value=api._expires):
                await api.get_snapshot()
            self.assertEqual(fetch.await_count, 4)

    async def test_page_retries(self):
        from gsuid_core.plugins.L4D2UID.L4D2UID.utils.api import pages

        with (
            patch.object(pages, "_read", side_effect=[503, TimeoutError(), "ok", 403]) as get,
            patch.object(pages.asyncio, "sleep", AsyncMock()),
        ):
            self.assertEqual(await pages.fetch_html("https://example.org"), "ok")
            self.assertIsNone(await pages.fetch_html("https://example.org"))
            self.assertEqual(get.call_count, 4)

    async def test_map_requests(self):
        from gsuid_core.plugins.L4D2UID.L4D2UID.l4_maps import api, draw

        with patch.object(draw, "_download_thumb", AsyncMock(side_effect=["a", "b"])) as get:
            self.assertEqual(await draw._thumbs(["x", "y", "x", ""]), {"x": "a", "y": "b"})
            self.assertEqual(get.await_count, 2)
        maps = api.GameMapsApi()
        with patch.object(maps, "_fetch_html", AsyncMock(return_value=None)) as fetch:
            self.assertEqual(await maps.search_maps("abc"), -1)
            fetch.return_value = "<html></html>"
            self.assertEqual(await maps.search_maps("abc"), [])

    async def test_complete_ranking(self):
        from gsuid_core.plugins.L4D2UID.L4D2UID.l4_info import rank

        data = dict(board="versus", page=2, max_page=5, rows=list(range(51, 101)))
        self.assertEqual(rank._parse_page("2 对抗"), 2)
        self.ev.text = "对抗2"
        with (
            patch.object(rank.l4_api, "get_ranking", AsyncMock(return_value=data)) as fetch,
            patch.object(rank, "draw_ranking_img", AsyncMock(return_value="ok")) as draw,
        ):
            await rank.send_l4_ranking_msg(self.bot, self.ev)
            fetch.assert_awaited_once_with("versus", 2)
            draw.assert_awaited_once_with(data, "对抗")
            self.assertEqual(len(draw.await_args.args[0]["rows"]), 50)

    async def test_thumb_cache(self):
        import asyncio
        from collections import OrderedDict

        from gsuid_core.plugins.L4D2UID.L4D2UID.l4_maps import draw
        from PIL import Image

        with (
            patch.object(draw, "_cache", OrderedDict()),
            patch.object(draw, "_CACHE_BYTES", 16),
            patch.object(draw, "fetch", AsyncMock(return_value=b"img")) as fetch,
            patch.object(draw, "_decode", return_value=Image.new("RGBA", (2, 2))),
        ):
            await asyncio.gather(draw._download_thumb("a"), draw._download_thumb("a"))
            await draw._download_thumb("a")
            self.assertEqual(fetch.await_count, 1)
            await draw._download_thumb("b")
            self.assertEqual(list(draw._cache), ["b"])
            with patch.object(draw, "monotonic", return_value=draw._cache["b"][0] + 1):
                await draw._download_thumb("b")
            self.assertEqual(fetch.await_count, 3)
            fetch.return_value = None
            await draw._download_thumb("c")
            await draw._download_thumb("c")
            self.assertEqual(fetch.await_count, 5)
            self.assertFalse(draw._pending)
