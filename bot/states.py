"""FSM states used by the bot's multi-step flows."""
from aiogram.fsm.state import State, StatesGroup


class AskQuestion(StatesGroup):
    subject = State()
    waiting = State()


class UrgentSupport(StatesGroup):
    subject = State()
    waiting = State()


class CheckStatus(StatesGroup):
    waiting = State()


__all__ = ["AskQuestion", "UrgentSupport", "CheckStatus"]
