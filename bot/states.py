"""FSM states used by the bot's multi-step flows."""
from aiogram.fsm.state import State, StatesGroup


class AskQuestion(StatesGroup):
    subject = State()
    waiting = State()


class UrgentSupport(StatesGroup):
    subject = State()
    waiting = State()


class AccountRequest(StatesGroup):
    subject = State()
    details = State()


class CheckStatus(StatesGroup):
    waiting = State()


class CustomerFeedbackState(StatesGroup):
    waiting_comment = State()


__all__ = ["AskQuestion", "UrgentSupport", "AccountRequest", "CheckStatus", "CustomerFeedbackState"]
