import re

STEAM_BASE = 76561197960265728
STEAM_MAX = STEAM_BASE + 2**32 - 1


def to_steam64(value: str) -> str:
    if match := re.fullmatch(r"STEAM_[01]:([01]):([0-9]{1,10})", value, re.I):
        number = STEAM_BASE + 2 * int(match[2]) + int(match[1])
    elif re.fullmatch(r"[0-9]{17}", value):
        number = int(value)
    else:
        return ""
    return str(number) if STEAM_BASE < number <= STEAM_MAX else ""


def to_steam32(value: str) -> str:
    uid = to_steam64(value)
    if not uid:
        return ""
    account = int(uid) - STEAM_BASE
    return f"STEAM_1:{account % 2}:{account // 2}"


def is_nickname(value: str) -> bool:
    return bool(value) and not value.isdigit() and ":" not in value and not value.upper().startswith("STEAM_")


def accounts(uid: str | None, steam32: str | None) -> list[str]:
    if not uid:
        legacy = to_steam64(steam32 or "")
        return [legacy] if legacy else []
    values = uid.split("_")
    if not all(to_steam64(item) for item in values):
        raise ValueError("绑定记录中的 SteamID 无效，请联系管理员检查")
    return list(dict.fromkeys(values))


def change_accounts(values: list[str], action: str, uid: str) -> list[str]:
    if action == "绑定":
        if uid in values:
            raise ValueError("该账号已绑定")
        return [uid, *values]
    if uid not in values:
        raise ValueError("尚未绑定该账号")
    others = [item for item in values if item != uid]
    if action == "切换":
        return [uid, *others]
    if action == "删除":
        return others
    raise ValueError("未知操作")
