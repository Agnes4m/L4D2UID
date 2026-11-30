STEAM_BASE = 76561197960265728


def to_steam64(steam32: str) -> str:
    """STEAM_1:1:220052419 -> 76561198400370567"""
    parts = steam32.split(":")
    if len(parts) != 3 or not parts[1].isdigit() or not parts[2].isdigit():
        return ""
    return str(STEAM_BASE + (int(parts[2]) * 2) + int(parts[1]))


def to_steam32(steam64: str) -> str:
    """76561198400370567 -> STEAM_1:1:220052419

    Anne 站点只认宇宙位为 1 的格式，STEAM_0 会 404。
    """
    z = int(steam64) - STEAM_BASE
    return f"STEAM_1:{z % 2}:{z // 2}"


def normalize_steam32(steam32: str) -> str:
    """把历史遗留的 STEAM_0 数据统一改写成站点可用的 STEAM_1 形式。"""
    steam64 = to_steam64(steam32)
    if not steam64:
        return steam32
    return to_steam32(steam64)
