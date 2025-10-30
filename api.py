# api.py
from __future__ import annotations

from aiohttp import web
from datetime import datetime, timezone
from typing import List

from aiogram import Bot
from models import Article, Order, OrderItem, GroupConfig
from repo import Repo
from auth import validate_init_data_and_role
from roles import Role, has_role


def require_roles(ctx_role: Role, allowed: List[Role]) -> None:
    if not has_role(ctx_role, allowed):
        raise web.HTTPForbidden(
            text='{"ok": false, "error": "forbidden"}',
            content_type="application/json",
        )


def now_utc() -> datetime:
    return datetime.now(timezone.utc)


def make_app(bot: Bot, repo: Repo) -> web.Application:
    app = web.Application()
    app["bot"] = bot
    app["repo"] = repo

    async def health(_: web.Request) -> web.Response:
        return web.json_response({"ok": True})

    async def get_initial(request: web.Request) -> web.Response:
        body = await request.json()
        init_data = body.get("init_data", "")
        bot_: Bot = request.app["bot"]
        repo_: Repo = request.app["repo"]
        try:
            ctx = validate_init_data_and_role(bot_, init_data)
        except Exception:
            raise web.HTTPUnauthorized(
                text='{"ok": false, "error": "unauthorized"}',
                content_type="application/json",
            )

        cfg = repo_.get_group_config(ctx.scoped.chat_instance)
        articles = repo_.list_articles(ctx.scoped.chat_instance)
        order = repo_.get_order(ctx.scoped)
        readonly = False
        if cfg:
            readonly = cfg.frozen or (datetime.now(timezone.utc) >= cfg.deadline.replace(tzinfo=timezone.utc))

        return web.json_response(
            {
                "ok": True,
                "data": {
                    "user": {
                        "user_id": ctx.scoped.user_id,
                        "first_name": ctx.first_name,
                        "last_name": ctx.last_name,
                        "username": ctx.username,
                        "role": ctx.role.name,
                    },
                    "chat_instance": ctx.scoped.chat_instance,
                    "articles": [a.model_dump() for a in articles],
                    "order": order.model_dump() if order else None,
                    "deadline": cfg.deadline.isoformat() if cfg else None,
                    "readonly": readonly,
                },
            }
        )

    async def upsert_order(request: web.Request) -> web.Response:
        body = await request.json()
        init_data = body.get("init_data", "")
        bot_: Bot = request.app["bot"]
        repo_: Repo = request.app["repo"]
        try:
            ctx = validate_init_data_and_role(bot_, init_data)
        except Exception:
            raise web.HTTPUnauthorized(
                text='{"ok": false, "error": "unauthorized"}',
                content_type="application/json",
            )

        require_roles(ctx.role, [Role.USER, Role.ADMIN])

        cfg = repo_.get_group_config(ctx.scoped.chat_instance)
        if cfg and (cfg.frozen or now_utc() >= cfg.deadline.replace(tzinfo=timezone.utc)):
            return web.json_response({"ok": False, "error": "deadline_passed"}, status=403)

        payload = body.get("order", {})
        order = Order(
            user_id=ctx.scoped.user_id,
            first_name=ctx.first_name,
            last_name=ctx.last_name,
            username=ctx.username,
            order_items=[OrderItem(**i) for i in payload.get("order_items", [])],
            timestamp=now_utc(),
        )
        repo_.upsert_order(ctx.scoped, order)
        return web.json_response({"ok": True})

    async def delete_order(request: web.Request) -> web.Response:
        body = await request.json()
        init_data = body.get("init_data", "")
        bot_: Bot = request.app["bot"]
        repo_: Repo = request.app["repo"]
        try:
            ctx = validate_init_data_and_role(bot_, init_data)
        except Exception:
            raise web.HTTPUnauthorized(
                text='{"ok": false, "error": "unauthorized"}',
                content_type="application/json",
            )

        require_roles(ctx.role, [Role.USER, Role.ADMIN])

        cfg = repo_.get_group_config(ctx.scoped.chat_instance)
        if cfg and (cfg.frozen or now_utc() >= cfg.deadline.replace(tzinfo=timezone.utc)):
            return web.json_response({"ok": False, "error": "deadline_passed"}, status=403)

        repo_.delete_order(ctx.scoped)
        return web.json_response({"ok": True})

    # Admin endpoints (role-gated; accept init_data in body)
    async def admin_set_articles(request: web.Request) -> web.Response:
        body = await request.json()
        init_data = body.get("init_data", "")
        bot_: Bot = request.app["bot"]
        repo_: Repo = request.app["repo"]
        try:
            ctx = validate_init_data_and_role(bot_, init_data)
        except Exception:
            raise web.HTTPUnauthorized(
                text='{"ok": false, "error": "unauthorized"}',
                content_type="application/json",
            )
        require_roles(ctx.role, [Role.ADMIN])

        chat_instance = body["chat_instance"]
        articles = [Article(**a) for a in body["articles"]]
        repo_.set_articles(chat_instance, articles)
        return web.json_response({"ok": True})

    async def admin_get_orders(request: web.Request) -> web.Response:
        body = await request.json()
        init_data = body.get("init_data", "")
        bot_: Bot = request.app["bot"]
        repo_: Repo = request.app["repo"]
        try:
            ctx = validate_init_data_and_role(bot_, init_data)
        except Exception:
            raise web.HTTPUnauthorized(
                text='{"ok": false, "error": "unauthorized"}',
                content_type="application/json",
            )
        require_roles(ctx.role, [Role.ADMIN])

        chat_instance = body["chat_instance"]
        orders = repo_.list_orders(chat_instance)
        return web.json_response({"ok": True, "orders": [o.model_dump() for o in orders]})

    async def admin_set_deadline(request: web.Request) -> web.Response:
        body = await request.json()
        init_data = body.get("init_data", "")
        bot_: Bot = request.app["bot"]
        repo_: Repo = request.app["repo"]
        try:
            ctx = validate_init_data_and_role(bot_, init_data)
        except Exception:
            raise web.HTTPUnauthorized(
                text='{"ok": false, "error": "unauthorized"}',
                content_type="application/json",
            )
        require_roles(ctx.role, [Role.ADMIN])

        deadline = datetime.fromisoformat(body["deadline"])
        frozen = bool(body.get("frozen", False))
        chat_instance = body["chat_instance"]
        repo_.upsert_group_config(GroupConfig(chat_instance=chat_instance, deadline=deadline, frozen=frozen))
        return web.json_response({"ok": True})

    async def admin_get_deadline(request: web.Request) -> web.Response:
        body = await request.json()
        init_data = body.get("init_data", "")
        bot_: Bot = request.app["bot"]
        repo_: Repo = request.app["repo"]
        try:
            ctx = validate_init_data_and_role(bot_, init_data)
        except Exception:
            raise web.HTTPUnauthorized(
                text='{"ok": false, "error": "unauthorized"}',
                content_type="application/json",
            )
        require_roles(ctx.role, [Role.ADMIN])

        chat_instance = body["chat_instance"]
        cfg = repo_.get_group_config(chat_instance)
        return web.json_response(
            {"ok": True, "deadline": cfg.deadline.isoformat() if cfg else None, "frozen": cfg.frozen if cfg else None}
        )

    app.add_routes(
        [
            web.get("/health", health),
            web.post("/api/initial", get_initial),
            web.post("/api/order", upsert_order),
            web.post("/api/order/delete", delete_order),
            web.post("/admin/articles", admin_set_articles),
            web.post("/admin/orders", admin_get_orders),
            web.post("/admin/deadline", admin_set_deadline),
            web.post("/admin/deadline/get", admin_get_deadline),
        ]
    )
    return app
