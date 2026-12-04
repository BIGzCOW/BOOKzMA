import asyncio
from types import SimpleNamespace
from unittest.mock import AsyncMock

from aiogram import Router
from aiogram.fsm.storage.memory import SimpleEventIsolation
from pydantic import SecretStr

from BOOKzMA import bot as bot_module
from BOOKzMA.config import Settings


def test_polling_does_not_override_uvicorn_signal_handlers(monkeypatch):
    polling_options = {}
    isolation = []
    command_menu_calls = []

    class StubBot:
        def __init__(self, **kwargs):
            self.session = SimpleNamespace(close=AsyncMock())

        async def set_my_commands(self, commands, *args, **kwargs):
            command_menu_calls.append(list(commands))
            return None

        async def set_chat_menu_button(self, menu_button=None):
            pass

    async def idle_loop(*args):
        await asyncio.Event().wait()

    async def fake_start_polling(self, bot, **kwargs):
        polling_options.update(kwargs)
        isolation.append(self.fsm.events_isolation)
        await asyncio.Event().wait()

    monkeypatch.setattr(bot_module, "Bot", StubBot)
    monkeypatch.setattr(bot_module, "get_router", Router)
    monkeypatch.setattr(bot_module.Dispatcher, "start_polling", fake_start_polling)
    monkeypatch.setattr(bot_module, "reminder_loop", idle_loop)
    monkeypatch.setattr(bot_module, "mesbak_reminder_loop", idle_loop)
    monkeypatch.setattr(bot_module, "broadcast_loop", idle_loop)
    monkeypatch.setattr(bot_module, "risk_alert_loop", idle_loop)

    async def run_startup():
        settings = Settings(bot_token=SecretStr("test-token"))
        _, tasks = await bot_module.start_bot(settings, object())
        await asyncio.sleep(0)
        for task in tasks:
            task.cancel()
        await asyncio.gather(*tasks, return_exceptions=True)

    asyncio.run(run_startup())

    assert polling_options == {"handle_signals": False}
    assert len(isolation) == 1
    assert isinstance(isolation[0], SimpleEventIsolation)
    # The command menu is cleared (handlers stay registered) so the Mini App link
    # can occupy the menu button; every set_my_commands call registers no commands.
    assert command_menu_calls and all(batch == [] for batch in command_menu_calls)


def test_user_command_menu_exposes_only_start():
    # Commands remain defined as handlers even though the menu is hidden.
    assert [command.command for command in bot_module.COMMANDS] == ["start"]
