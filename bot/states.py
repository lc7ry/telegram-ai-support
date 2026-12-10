"""FSM states used by the bot's multi-step flows."""
from aiogram.fsm.state import State, StatesGroup


class AskQuestion(StatesGroup):
    waiting = State()


class UrgentSupport(StatesGroup):
    subject = State()
    details = State()


class AccountRequest(StatesGroup):
    full_name = State()
    phone = State()
    email = State()
    document_type = State()
    passport_front = State()
    passport_back = State()
    national_id_front = State()
    national_id_back = State()
    info_card_front = State()
    info_card_back = State()
    deposit_amount = State()
    deposit_confirmation = State()
    deposit_proof = State()
    trading_account = State()


class CheckStatus(StatesGroup):
    waiting = State()


__all__ = ["AskQuestion", "UrgentSupport", "AccountRequest", "CheckStatus"]
