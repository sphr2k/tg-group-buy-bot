# main.py
import asyncio
import logging
import ssl
from aiohttp import web
from aiogram import Bot, Dispatcher, F
from aiogram.enums import ParseMode
from aiogram.client.default import DefaultBotProperties
from aiogram.types import (
    Message,
    InlineKeyboardMarkup,
    InlineKeyboardButton,
    WebAppInfo,
    Update,
    WebAppData,
)
from aiogram.webhook.aiohttp_server import SimpleRequestHandler, setup_application
from pathlib import Path
from aiohttp import web

from settings import settings
from repo import Repo
from api import make_app

WEBHOOK_PATH = "/webhook"
WEBHOOK_SECRET = "10a9289c-1667-498e-80f7-0b019aa6a574"


def configure_logging() -> None:
    # Map string level to numeric safely
    level = getattr(logging, settings.log_level.upper(), logging.INFO)
    logging.basicConfig(
        level=level,
        format="%(asctime)s %(levelname)s %(name)s: %(message)s",
        datefmt="%Y-%m-%d %H:%M:%S",
        force=True,  # override prior configs so logs actually appear
    )
    # Verbose for frameworks (tune as needed)
    logging.getLogger("aiohttp.access").setLevel(level)
    logging.getLogger("aiohttp.server").setLevel(level)
    logging.getLogger("aiohttp.web").setLevel(level)
    logging.getLogger("aiogram").setLevel(level)


async def on_startup(bot: Bot) -> None:
    logging.info("Bot started")


def build_bot_app(bot: Bot, dp: Dispatcher) -> web.Application:
    app = web.Application()
    webhook_requests_handler = SimpleRequestHandler(
        dispatcher=dp, bot=bot, secret_token=WEBHOOK_SECRET
    )
    webhook_requests_handler.register(app, path=WEBHOOK_PATH)
    setup_application(app, dp, bot=bot)
    return app


def make_inline_keyboard(webapp_url: str) -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [
                InlineKeyboardButton(
                    text="Open Pre-Order", web_app=WebAppInfo(url=webapp_url)
                )
            ]
        ]
    )


def create_dispatcher(repo: Repo, webapp_url: str) -> Dispatcher:
    dp = Dispatcher()

    @dp.message(F.text == "/start")
    async def start_cmd(m: Message, bot: Bot):
        await m.answer(
            "Open the Mini App to place or edit your pre-order:",
            reply_markup=make_inline_keyboard(webapp_url),
        )

    # Optional: handle keyboard-button sendData (WebAppData) if you ever use that simple flow
    @dp.message(F.web_app_data)
    async def handle_web_app_data(m: Message, bot: Bot):
        data = m.web_app_data.data  # up to 4KB string
        await m.answer(f"Received: {data}")

    return dp


async def serve():
    configure_logging()
    log = logging.getLogger("app")

    log.info("Initializing bot and repositories...")
    bot = Bot(token=settings.bot_token, default=DefaultBotProperties(parse_mode=ParseMode.HTML))
    repo = Repo(settings.db_path)

    webapp_public_url = settings.public_webapp_url
    dp = create_dispatcher(repo, webapp_public_url)

    # Single app approach
    static_dir = Path(__file__).parent / "frontend"
    app = make_app(bot, repo)
    app.add_routes([web.static("/miniapp", static_dir, show_index=False)])
    webhook_handler = SimpleRequestHandler(dispatcher=dp, bot=bot, secret_token=WEBHOOK_SECRET)
    webhook_handler.register(app, path="/bot/webhook")
    setup_application(app, dp, bot=bot)

    runner = web.AppRunner(app)
    await runner.setup()
    site = web.TCPSite(runner, host="0.0.0.0", port=8080)
    await site.start()
    log.info("HTTP server started on http://0.0.0.0:8080")
    log.info("Webhook endpoint mounted at /bot/webhook")
    log.info("Mini App public URL: %s", webapp_public_url)

    # Optional: set webhook and log result
    # await bot.set_webhook("https://your-domain.com/bot/webhook", secret_token=WEBHOOK_SECRET)
    # log.info("Webhook configured at Telegram")

    while True:
        await asyncio.sleep(3600)

if __name__ == "__main__":
    asyncio.run(serve())
