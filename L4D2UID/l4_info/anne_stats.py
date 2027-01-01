from asyncio import Lock, to_thread
from dataclasses import dataclass
from time import monotonic
from urllib.parse import parse_qsl, urlsplit

from bs4 import BeautifulSoup

from ..utils.api.api import ANNEAPIHOST
from ..utils.error_reply import get_error
from ..utils.l4_api import l4_api
from .poster import report


@dataclass
class StatsReport:
    role: int
    title: str
    subtitle: str
    rows: list
    note: str = ""
    columns: tuple[str, ...] = ()

    async def render(self):
        return await to_thread(report, self.role, self.title, self.subtitle, self.rows, self.note, self.columns)


HELP = "电信 Anne · l4统计\n荣誉（默认） / 全服 / 武器 / 地图\n示例 · l4统计 武器 AK47 7天、l4统计 地图 c1m1"
_cache = {}
_locks = {}


async def load_page(path, params):
    key = (path, tuple(params.items()))
    async with _locks.setdefault(key, Lock()):
        saved = _cache.get(key)
        if saved and saved[0] > monotonic():
            return saved[1]
        raw = await l4_api._l4_request(f"{ANNEAPIHOST}/{path}/", params=params)
        if not isinstance(raw, bytes):
            return raw if isinstance(raw, int) else -2
        parse = weapon_rows if path == "weapons" else campaign_rows
        result = await to_thread(lambda: parse(BeautifulSoup(raw, "lxml")))
        if not result:
            return -2
        _cache[key] = (monotonic() + 300, result)
        return result


def weapon_rows(soup):
    for table in soup.select("table.aw-table"):
        headers = [th.get_text(strip=True) for th in table.select("th")]
        if not {"武器", "持有占比", "上靶命中率", "持有每秒DPS"} <= set(headers):
            continue
        rows = []
        for tr in table.select("tr"):
            cells = [td.get_text(" ", strip=True) for td in tr.select("td")]
            if len(cells) == len(headers):
                rows.append(dict(zip(headers, cells, strict=True)))
        return rows
    return []


async def weapons(args):
    days = "14"
    if args and args[-1].removesuffix("天").isdigit():
        days = args.pop().removesuffix("天")
        if days not in ("7", "14", "30", "90"):
            return "武器统计支持 7、14、30、90 天，例如 l4统计 武器 AK47 7天"
    rows = await load_page("weapons", {"days": days})
    if isinstance(rows, int):
        return get_error(rows)
    term = " ".join(args).lower()
    matches = [r for r in rows if term in r["武器"].lower()]
    exact = [r for r in matches if term in r["武器"].lower().rsplit(" ", 1)]
    rows = exact or matches
    if not rows:
        return "未找到该武器，可用 l4统计 武器 查看名称"
    sub = f"近 {days} 天   /   不含友伤"
    if len(rows) == 1:
        return StatsReport(3, "武器档案", sub, list(rows[0].items()))
    data = [(r["武器"].rsplit(" ", 1)[0], r["持有占比"], r["上靶命中率"], r["持有每秒DPS"]) for r in rows]
    return StatsReport(
        3,
        "武器实战",
        sub,
        data,
        "单枪详情   /   l4统计 武器 AK47 7天",
        ("武器", "持有占比", "命中率", "持有每秒 DPS"),
    )


def campaign_rows(soup):
    rows = []
    for section in soup.select(".campaign-section"):
        name = section.select_one(".campaign-name")
        total = section.select_one(".campaign-time")
        if not name:
            continue
        maps = []
        for link in section.select("a.map-row[href]"):
            url = urlsplit(link["href"])
            if not url.path.endswith("/map_detail.php"):
                continue
            params = dict(parse_qsl(url.query))
            best = link.select_one(".map-time")
            if params.get("map") and best:
                maps.append((params, best.get_text(strip=True)))
        if maps:
            rows.append((name.get_text(strip=True), total.get_text(strip=True) if total else "—", maps))
    return rows


async def campaigns(term):
    rows = await load_page("campaigns", {})
    if isinstance(rows, int):
        return get_error(rows)
    term = term.lower()
    lines = []
    matches = []
    for name, total, maps in rows:
        selected = [(p, t) for p, t in maps if term in name.lower() or term in p["map"].lower()]
        if selected:
            lines.append((f"{name} · 总耗时 {total}",))
            lines.extend((p["map"], t) for p, t in selected)
            matches.extend(p for p, t in selected)
    if not matches:
        return "官网默认竞速规则下未找到该地图，请用 l4统计 地图 查看列表"
    exact = [p for p in matches if term in (p["map"].lower(), p["map"].lower().split("_")[0])]
    if not term or len(exact or matches) != 1:
        return StatsReport(4, "地图竞速", "官网默认筛选", lines, "单图详情   /   l4统计 地图 c1m1")
    params = (exact or matches)[0]
    raw = await l4_api._l4_request(f"{ANNEAPIHOST}/campaigns/map_detail.php", params=params)
    if not isinstance(raw, bytes):
        return get_error(raw if isinstance(raw, int) else -2)
    soup = BeautifulSoup(raw, "lxml")
    config = soup.select_one(".map-config")
    records = soup.select(".record-card")
    if not config or not records:
        return get_error(-2)
    rules = [part.strip() for part in " ".join(config.stripped_strings).split("|")]
    lines = ["   /   ".join(rules[i : i + 3]) for i in range(0, len(rules), 3)]
    for index, record in enumerate(records[:5], 1):
        time = record.select_one(".r-time-val")
        if not time:
            lines.append(" ".join(record.stripped_strings))
            continue
        stamp = record.select_one(".r-date")
        date = stamp.get_text(strip=True) if stamp else ""
        lines.append((f"#{index:02}    {time.get_text(strip=True)}       {date}",))
        players = [tag.get_text(strip=True) for tag in record.select(".player-tag")]
        if players:
            lines.append("   /   ".join(players))
    return StatsReport(4, "竞速纪录", params["map"], lines)


async def statistics(arg):
    topic, *args = arg.split()
    if topic in ("武器", "枪械"):
        return await weapons(args)
    if topic in ("地图", "竞速"):
        return await campaigns(" ".join(args))
    if arg not in ("全服", "数据"):
        return HELP
    s = await l4_api.get_statistics()
    if isinstance(s, int):
        return get_error(s)
    rows = [
        ("建服累计",),
        ("击杀丧尸", s["total_zombie_kills"]),
        ("近战击杀", s["total_melee_kills"]),
        ("爆头数", s["total_headshots"]),
        ("平均爆头率", s["avg_headshot_rate"]),
        ("特感击杀",),
        *((key.title(), s[key]) for key in ("smoker", "boomer", "hunter", "spitter", "jockey", "charger")),
        (f"积分快照   /   {s['snapshot']}   /   {s['rank_players']} 人",),
        ("中位数", s["rank_p50"]),
        ("前 10% 门槛", s["rank_p90"]),
        ("前 1% 门槛", s["rank_p99"]),
        ("最高分", s["rank_max"]),
    ]
    return StatsReport(2, "全服统计", "感染者击杀   /   积分分布", rows)
