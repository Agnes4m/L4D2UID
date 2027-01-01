import asyncio
import os
import secrets
from html import escape
from pathlib import Path
from time import monotonic
from urllib.parse import urlsplit

from fastapi import Depends, HTTPException, Request
from fastapi.responses import HTMLResponse
from gsuid_core.config import core_config
from gsuid_core.server import on_core_shutdown
from gsuid_core.webconsole import mount_app
from gsuid_core.webconsole.mount_app import PageSchema, site

from . import love

LEGACY_ADMIN = (
    hasattr(mount_app, "GsAdminPage")
    and hasattr(mount_app, "Page")
    and hasattr(site, "fastapi")
    and hasattr(site, "auth")
)
PATH = "/l4d2play" if LEGACY_ADMIN else "/plugin-pages/l4d2uid/login/"
API = "/api/l4d2uid/l4d2play"
_ticket = ""
_until = 0.0
_task: asyncio.Task | None = None
_state = "尚未检查"


def address(name, default=""):
    value = os.getenv(name, default).rstrip("/")
    parsed = urlsplit(value)
    if (
        parsed.hostname
        and not parsed.username
        and not parsed.password
        and (
            parsed.scheme == "https"
            or (parsed.scheme == "http" and parsed.hostname in {"localhost", "127.0.0.1", "::1"})
        )
    ):
        return value
    return ""


def issue():
    global _ticket, _until
    _ticket = secrets.token_urlsafe(32)
    _until = monotonic() + 300
    return _ticket


def consume(value):
    global _ticket
    if not _ticket or monotonic() >= _until or not value.isascii() or not secrets.compare_digest(value, _ticket):
        raise HTTPException(403, "链接已失效，请重新申请")
    _ticket = ""


async def manage(ev, action):
    if ev.user_type != "direct" or ev.user_pm not in (0, 1):
        return "仅限机器人主人或超级管理员私聊使用"
    if action == "登录":
        origin = f"http://127.0.0.1:{core_config.get_config('PORT')}"
        base = address("L4D2PLAY_CONSOLE_URL", origin + ("/genshinuid" if LEGACY_ADMIN else ""))
        if not base or urlsplit(base).query or urlsplit(base).fragment:
            return "请检查 L4D2PLAY_CONSOLE_URL 配置"
        if not LEGACY_ADMIN:
            base = base.removesuffix("/genshinuid").removesuffix("/app")
        return f"请先以管理员身份登录 WebConsole，再打开五分钟内有效的一次性链接，勿转发。\n{base}{PATH}#{issue()}"
    if action == "退出":
        return await logout()
    return await love.query_love("", "状态")


async def run_login():
    global _state
    try:
        _state = await love.login()
    except (TimeoutError, love.BrowserTimeout):
        _state = "登录超时，请重新申请"
    except (love.Error, OSError):
        _state = "无法完成登录，请检查 Chromium、桌面环境和目录权限"


@on_core_shutdown
async def stop_login():
    if _task and not _task.done():
        _task.cancel()
        await asyncio.gather(_task, return_exceptions=True)


async def logout():
    global _ticket, _state
    _ticket = ""
    await stop_login()
    _state = await love.logout()
    return _state


async def root(request):
    if not await site.auth.requires(roles="root", response=False)(request):
        raise HTTPException(403, "请先使用 root 登录 WebConsole")


async def control(request: Request, action: str):
    global _task, _state
    if LEGACY_ADMIN:
        await root(request)
    if request.headers.get("x-l4-admin") != "1" or request.headers.get("sec-fetch-site") != "same-origin":
        raise HTTPException(403)
    if action == "settings":
        return {"desktop": address("L4D2PLAY_DESKTOP_URL")}
    if action == "ticket":
        return {"ticket": issue()}
    if action == "progress":
        return {"message": _state, "running": bool(_task and not _task.done())}
    if action == "status":
        return {"message": await love.query_love("", "状态")}
    if action == "logout":
        return {"message": await logout()}
    if action != "start":
        raise HTTPException(404)
    if love._lock.locked() or (_task and not _task.done()):
        raise HTTPException(409, "浏览器正忙，请稍后重试")
    consume(request.headers.get("x-l4-ticket", ""))
    _state = "请在机器人专用桌面完成登录，最长等待五分钟"
    _task = asyncio.create_task(run_login())
    return {"message": _state, "running": True}


async def console(request: Request):
    await root(request)
    desktop = address("L4D2PLAY_DESKTOP_URL")
    link = f'<a href="{escape(desktop)}" rel="noreferrer" target="_blank">打开受保护的远程桌面</a>' if desktop else ""
    nonce = secrets.token_urlsafe(20)
    html = (
        Path(__file__)
        .with_name("love_admin.html")
        .read_text(encoding="utf8")
        .replace("$NONCE", nonce)
        .replace("$DESKTOP", link)
    )
    return HTMLResponse(
        html,
        headers={
            "Cache-Control": "no-store",
            "Referrer-Policy": "no-referrer",
            "Content-Security-Policy": (
                f"default-src 'none'; script-src 'nonce-{nonce}'; style-src 'unsafe-inline'; "
                "connect-src 'self'; frame-ancestors 'none'; base-uri 'none'"
            ),
        },
    )


if LEGACY_ADMIN:
    from gsuid_core.webconsole.mount_app import GsAdminPage, Page

    site.fastapi.post(PATH + "/{action}", include_in_schema=False)(control)
    site.fastapi.get(PATH, include_in_schema=False)(console)

    @site.register_admin
    class LoveAdmin(GsAdminPage):
        page_schema = PageSchema(label="药抗登录管理", icon="fa fa-gamepad", url="/loveAdmin")

        async def get_page(self, request: Request):
            return Page(
                body=[
                    {
                        "type": "link",
                        "href": f"{site.settings.site_path}{PATH}",
                        "body": "打开 L4D2PLAY 登录管理",
                        "blank": True,
                    }
                ]
            )

else:
    from gsuid_core.webconsole.app_app import app
    from gsuid_core.webconsole.plugin_page import register_plugin_page
    from gsuid_core.webconsole.web_api import require_admin_header

    register_plugin_page(
        plugin="L4D2UID",
        page_id="login",
        title="药抗登录管理",
        description="管理 L4D2PLAY 专用浏览器的登录会话",
        static_dir=Path(__file__).with_name("web"),
        title_i18n={"en-US": "L4D2PLAY login", "ja-JP": "L4D2PLAY ログイン"},
    )
    app.post(
        API + "/{action}",
        dependencies=[Depends(require_admin_header)],
        include_in_schema=False,
    )(control)
