import unittest
from unittest.mock import AsyncMock, patch


class AnneTests(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        from gsuid_core.plugins.L4D2UID.L4D2UID.l4_info import anne

        self.anne = anne

    async def test_failed_profile_skips_quarter(self):
        with patch.object(self.anne.l4_api, "play_info", AsyncMock(return_value=-1)) as fetch:
            result = await self.anne.get_anne_player_img("id", None)
            self.assertEqual(result, self.anne.get_error(-1))
            fetch.assert_awaited_once_with("id")

    async def test_missing_quarter_keeps_history(self):
        profile = {"info": {"name": "test"}}
        with (
            patch.object(self.anne.l4_api, "play_info", AsyncMock(side_effect=[profile, 401])),
            patch.object(self.anne, "draw_anne_player_img", AsyncMock()) as render,
        ):
            await self.anne.get_anne_player_img("id", None)
            render.assert_awaited_once_with(profile, None, None, "")

    async def test_empty_search(self):
        with patch.object(self.anne.l4_api, "search_player", AsyncMock(return_value=[])):
            result = await self.anne.get_anne_search_img("test")
            self.assertEqual(result, self.anne.get_error(401))

    async def test_rank_options(self):
        from gsuid_core.plugins.L4D2UID.L4D2UID.l4_info.rank import parse_rank

        self.assertEqual(parse_rank("2 对抗"), parse_rank("对抗2"))
        self.assertEqual(parse_rank("")[:3], ("score", "coop", 1))
        self.assertEqual(parse_rank("写实对抗 2")[:3], ("score", "realismversus", 2))
        self.assertEqual(parse_rank("季度 2026Q4 2")[:3], ("quarter", "20264", 2))
        self.assertEqual(parse_rank("KPM 1vht")[:3], ("kpm", "1vht", 1))
        self.assertIsNone(parse_rank("未知"))

    async def test_rank_columns_and_fallback(self):
        raw = """
        <meta charset="utf-8"><a class="sub-tab active" href="?board=ppm">PPM</a>
        <a class="sub-tab active" href="?board=ppm&mode=coop"></a>
        <table class="rank-index-table">
        <tr><th>#</th><th>玩家</th><th>PPM</th><th>总积分</th><th>游戏时间</th></tr>
        <tr><td>1</td><td>A</td><td>3.00</td><td>60</td><td>20分</td></tr></table>"""
        api = self.anne.l4_api
        with patch.object(api, "_l4_request", AsyncMock(return_value=raw.encode())):
            result = await api.get_ranking("coop", 1, "ppm")
            self.assertEqual(result["rows"][0]["play_time"], "60 · 20分")
            self.assertEqual(await api.get_ranking("versus", 1, "ppm"), 401)

    async def test_weapon_selection(self):
        from gsuid_core.plugins.L4D2UID.L4D2UID.l4_info import anne_stats

        rows = [{"武器": "消音冲锋枪 smg_silenced"}, {"武器": "乌兹冲锋枪 smg"}]
        with patch.object(anne_stats, "load_page", AsyncMock(return_value=rows)) as fetch:
            result = await anne_stats.statistics("武器 smg 7天")
            self.assertEqual(result.rows, [("武器", "乌兹冲锋枪 smg")])
            fetch.assert_awaited_once_with("weapons", {"days": "7"})

    async def test_map_detail_preserves_rules(self):
        from gsuid_core.plugins.L4D2UID.L4D2UID.l4_info import anne_stats

        params = {"map": "c1m1_hotel", "players": "4", "version": "v1"}
        rows = [("Dead Center", "20:00", [(params, "4:50")])]
        raw = b'<div class="map-config">4p</div><div class="record-card">4:50</div>'
        with (
            patch.object(anne_stats, "load_page", AsyncMock(return_value=rows)),
            patch.object(self.anne.l4_api, "_l4_request", AsyncMock(return_value=raw)) as fetch,
        ):
            self.assertIn("4:50", (await anne_stats.statistics("地图 c1m1")).rows)
            self.assertEqual(fetch.await_args.kwargs["params"], params)

    async def test_score_subtab_overrides_total_tab(self):
        raw = """
        <meta charset="utf-8">
        <a class="sub-tab active" href="?board=score&type=all">总积分</a>
        <a class="sub-tab active" href="?board=score&type=coop">战役</a>
        <table class="rank-index-table"><tr><th>#</th><th>玩家</th><th>积分</th><th>游戏时间</th></tr>
        <tr><td>1</td><td>A</td><td>123</td><td>20分</td></tr></table>"""
        api = self.anne.l4_api
        with patch.object(api, "_l4_request", AsyncMock(return_value=raw.encode())):
            result = await api.get_ranking()
            self.assertEqual(result["rows"][0]["score"], "123")
            self.assertEqual(await api.get_ranking("all"), 401)

    async def test_history_second_page(self):
        raw = """
        <meta charset="utf-8"><a class="sub-tab active" href="?quarter=20264">2026 Q4</a>
        <table class="rank-history-table"><tr><th>#</th><th>玩家</th><th>季度积分</th><th>保存时间</th></tr>"""
        raw += "".join(f"<tr><td>{n}</td><td>A</td><td>99</td><td>00:51</td></tr>" for n in range(1, 101))
        api = self.anne.l4_api
        with patch.object(api, "_l4_request", AsyncMock(return_value=raw.encode())):
            result = await api.get_ranking("20264", 2, "history")
            self.assertEqual(result["rows"][0]["rank"], "51")
            self.assertEqual(len(result["rows"]), 50)

    async def test_mvp_with_long_record_and_empty_sections(self):
        from io import BytesIO

        from gsuid_core.plugins.L4D2UID.L4D2UID.l4_info.rank_draw import draw_mvp_img
        from PIL import Image

        data = {
            "scores": [{"rank": "1", "name": "测试" * 40, "score": "+12,345"}],
            "date": "2027.01.01",
            "records": [],
            "clears": [],
        }
        with Image.open(BytesIO(await draw_mvp_img(data))) as first:
            size = first.size
            first.load()
        data["records"] = ["死亡中心 4:50.08 " * 14]
        with Image.open(BytesIO(await draw_mvp_img(data))) as second:
            second.load()
            self.assertEqual(second.width, size[0])
            self.assertGreater(second.height, size[1] + 100)

    async def test_status_filters(self):
        from io import BytesIO

        from gsuid_core.plugins.L4D2UID.L4D2UID.l4_info.status import draw_server_status_img
        from PIL import Image

        stats = {"online_now": "1"}
        player = dict(rank="1", name="测试", mode="战役", score="100", playtime="1小时", server="Anne云服#10[战役]")
        self.assertEqual(await draw_server_status_img(stats, [player], "缺人"), "当前没有标记缺人的房间")
        self.assertIn("未找到", await draw_server_status_img(stats, [player], "1"))
        marked = [dict(player, server="Anne云服#10[战役][缺人]")] * 4
        for data, arg in [([], ""), (marked, "缺人"), (marked, "#10")]:
            with Image.open(BytesIO(await draw_server_status_img(stats, data, arg))) as img:
                img.load()
                self.assertGreater(img.height, 300)
