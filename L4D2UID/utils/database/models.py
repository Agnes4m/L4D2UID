from typing import Optional

from gsuid_core.utils.database.base_models import Bind, User, with_session
from gsuid_core.utils.database.startup import exec_list
from gsuid_core.webconsole.mount_app import GsAdminModel, PageSchema, site
from sqlmodel import Field, select

from ..steam_convert import accounts, change_accounts, is_nickname, to_steam32, to_steam64

exec_list.extend(
    [
        'ALTER TABLE L4D2Bind ADD COLUMN steam32 TEXT DEFAULT ""',
        'ALTER TABLE L4D2Bind ADD COLUMN searchtype TEXT DEFAULT ""',
        'ALTER TABLE L4D2Bind ADD COLUMN name TEXT DEFAULT ""',
    ]
)


class L4D2Bind(Bind, table=True):
    __table_args__ = {"extend_existing": True}
    uid: Optional[str] = Field(default=None, title="L4D2UID")
    steam32: Optional[str] = Field(default="", title="Steam32")
    searchtype: str = Field(default="", title="搜索类型")
    name: str = Field(default="", title="昵称")

    @classmethod
    @with_session
    async def change_binding(
        cls, session, user_id: str, bot_id: str, group_id: str | None, action: str, value: str
    ) -> str:
        query = select(cls).where(cls.user_id == user_id, cls.bot_id == bot_id).with_for_update()
        row = (await session.execute(query)).scalars().first()
        if row is None:
            row = cls(user_id=user_id, bot_id=bot_id, group_id=group_id)
        uid = to_steam64(value)
        if uid:
            try:
                values = change_accounts(accounts(row.uid, row.steam32), action, uid)
            except ValueError as error:
                return str(error)
            row.uid = "_".join(values) or None
            row.steam32 = to_steam32(values[0]) if values else ""
        elif is_nickname(value):
            if action != "绑定" and row.name != value:
                return "尚未绑定该昵称"
            row.name = "" if action == "删除" else value
        else:
            return "SteamID 格式错误，请输入 STEAM_1:1:220052419 或 17 位 Steam64"
        session.add(row)
        return f"{action}{value}成功！"


class L4D2User(User, table=True):
    __table_args__ = {"extend_existing": True}
    uid: Optional[str] = Field(default=None, title="L4D2UID")


@site.register_admin
class L4D2Bindadmin(GsAdminModel):
    pk_name = "id"
    page_schema = PageSchema(
        label="L4D2绑定管理",
        icon="fa fa-users",
    )  # type: ignore

    model = L4D2Bind


@site.register_admin
class L4D2Useradmin(GsAdminModel):
    pk_name = "id"
    page_schema = PageSchema(
        label="L4D2用户管理",
        icon="fa fa-users",
    )  # type: ignore

    model = L4D2User
