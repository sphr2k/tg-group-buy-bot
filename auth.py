# auth.py (updated)
from __future__ import annotations
from dataclasses import dataclass
from typing import Optional

from aiogram import Bot
from aiogram.utils.web_app import safe_parse_webapp_init_data

from models import ScopedUser
from roles import Role
from settings import settings

@dataclass(frozen=True)
class WebUserCtx:
    scoped: ScopedUser
    first_name: str
    last_name: Optional[str]
    username: Optional[str]
    query_id: Optional[str]
    role: Role

def validate_init_data_and_role(bot: Bot, init_data: str) -> WebUserCtx:
    data = safe_parse_webapp_init_data(token=bot.token, init_data=init_data)
    chat_instance = data.chat_instance or "sender"
    user = data.user
    role = Role.ADMIN if user.id == settings.admin_id else Role.USER
    return WebUserCtx(
        scoped=ScopedUser(chat_instance=chat_instance, user_id=user.id),
        first_name=user.first_name,
        last_name=user.last_name,
        username=user.username,
        query_id=data.query_id,
        role=role,
    )
