"""FSM states used by the bot's multi-step flows."""
from aiogram.fsm.state import State, StatesGroup


class AskQuestion(StatesGroup):
    waiting = State()


class UrgentSupport(StatesGroup):
    subject = State()
    details = State()


class AccountRequest(StatesGroup):
    subject = State()
    details = State()


class CheckStatus(StatesGroup):
    waiting = State()


__all__ = ["AskQuestion", "UrgentSupport", "AccountRequest", "CheckStatus"]
