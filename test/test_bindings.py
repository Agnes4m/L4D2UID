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
