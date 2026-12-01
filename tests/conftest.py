from unittest.mock import patch

import pytest

from BOOKzMA.config import DatabaseSettings, Settings


def pytest_configure(config):
    """Run tests without loading the developer's private .env file.

    DB tests still opt in through the explicitly exported TEST_DATABASE_URL.
    Run before collection: some modules instantiate Settings at import time.
    """
    for patcher in (
        patch("dotenv.load_dotenv", return_value=False),
        patch.dict(DatabaseSettings.model_config, {"env_file": None}),
        patch.dict(Settings.model_config, {"env_file": None}),
    ):
        patcher.start()
        config.add_cleanup(patcher.stop)


@pytest.fixture(scope="session")
def bot_dispatcher():
    """یک Dispatcher مشترک برای همهٔ تست‌های flow.

    ``get_router()`` فقط یک‌بار در هر session قابل فراخوانی است، چون routerهای
    ماژولی (books، insights، …) singleton هستند و بار دوم قابل اتصال مجدد
    نیستند؛ به همین دلیل ساخت آن اینجا و یک‌بار انجام می‌شود.
    """
    from aiogram import BaseMiddleware, Dispatcher
    from aiogram.fsm.storage.memory import SimpleEventIsolation

    from BOOKzMA.handlers import get_router

    root = get_router()

    class ObserveHandler(BaseMiddleware):
        async def __call__(self, handler, event, data):
            if data.get("capture_only"):
                return data["handler"].callback.__name__
            return await handler(event, data)

    root.message.middleware(ObserveHandler())
    root.callback_query.middleware(ObserveHandler())
    dp = Dispatcher(events_isolation=SimpleEventIsolation())
    dp.include_router(root)
    return dp
