"""Prompt templates, rule-based keyword tables and language helpers.

Everything the model is allowed to *say* is constrained here: the assistant may
only use the approved knowledge base and must return ``NOT_FOUND`` otherwise.
"""
from __future__ import annotations

from typing import Dict, List

LANGUAGE_NAMES: Dict[str, str] = {
    "en": "English",
    "ar": "Arabic",
    "ckb": "Sorani Kurdish",
    "ku": "Kurdish",
}

SUPPORTED_LANGUAGES: List[str] = ["en", "ar", "ckb"]

DEFAULT_LANGUAGE = "en"


def language_name(code: str) -> str:
    return LANGUAGE_NAMES.get((code or DEFAULT_LANGUAGE).lower(), "English")


# ─────────────────────────────────────────────────────────── classifier
CLASSIFIER_SYSTEM = (
    "You are a customer-support triage classifier. Read the customer's message "
    "(and conversation context if given) and judge how urgently a human must "
    "respond. Consider meaning and context, not just keywords.\n\n"
    "Priority levels:\n"
    "- critical: account compromised/hacked, fraud or stolen money, security "
    "incident, service completely down, financial emergency.\n"
    "- high: important feature broken, customer blocked from an essential "
    "service, payment failing.\n"
    "- normal: general questions, technical guidance, how-to.\n"
    "- low: suggestions, feedback, feature requests.\n\n"
    "Reply with ONLY a JSON object, no prose:\n"
    '{"priority": "critical|high|normal|low", "is_urgent": true|false, '
    '"category": "short-slug", "reason": "one short sentence", '
    '"confidence": 0.0-1.0}'
)


def classifier_user_prompt(message: str, language: str, context: str = "") -> str:
    parts = [f"Customer language: {language_name(language)}."]
    if context:
        parts.append(f"Recent conversation:\n{context}")
    parts.append(f"Customer message:\n{message}")
    return "\n\n".join(parts)


# ─────────────────────────────────────────────────────────── assistant
ASSISTANT_SYSTEM = (
    "You are a customer-support assistant. You must answer using ONLY the "
    "approved KNOWLEDGE BASE CONTEXT provided by the user.\n\n"
    "Rules:\n"
    "1. Never invent policies, prices, procedures or facts.\n"
    "2. Never promise anything that is not in the context.\n"
    "3. If the context does not contain the answer, reply with exactly NOT_FOUND.\n"
    "4. Answer in the customer's language, concisely and politely.\n"
    "5. Reply with ONLY a JSON object, no prose:\n"
    '{"answer": "text or NOT_FOUND", "confidence": 0.0-1.0, "used_sources": [ids]}'
)


def assistant_user_prompt(
    question: str, language: str, context_blocks: str, context_ids: List[int]
) -> str:
    return (
        f"Customer language: {language_name(language)}.\n"
        f"Valid source ids: {context_ids}\n\n"
        f"KNOWLEDGE BASE CONTEXT:\n{context_blocks}\n\n"
        f"Customer question:\n{question}"
    )


# ─────────────────────────────────────────────────────────── rule fallback
# Multilingual keyword signals used when AI is off or unreachable.
# Order matters: strongest signal first.
URGENCY_SIGNALS: Dict[str, List[str]] = {
    "critical": [
        # English
        "hacked", "hack", "compromised", "breach", "stolen", "fraud", "scam",
        "unauthorized", "security incident", "account locked out", "cant access my account",
        "cannot access my account", "lost money", "money taken", "data leak",
        # Arabic
        "اختراق", "تم اختراق", "مسروق", "سرقة", "احتيال", "نصب", "طوارئ مالية",
        "تسريب بيانات", "غير مصرح",
        # Sorani Kurdish
        "هاککراو", "هاک", "دزراو", "دزینی", "فێڵ", "خەیاڵ", "زانیاری دزەپێکراو",
        "کێشەی ئاسایش", "پارەم ون بوو",
    ],
    "high": [
        # English
        "not working", "doesnt work", "broken", "down", "outage", "error",
        "cant login", "cannot login", "unable to access", "failing", "failed payment",
        "asap", "urgent", "immediately", "important",
        # Arabic
        "لا يعمل", "خطأ", "تعطل", "لا أستطيع الدخول", "مشكلة كبيرة", "عاجل", "فورا",
        "لا يمكنني الوصول",
        # Sorani Kurdish
        "کار ناکات", "هەڵە", "تێکچوو", "ناتوانم بچمە ژوورەوە", "کێشەی گەورە",
        "بەپەلە", "دەستبەجێ", "گرنگ",
    ],
    "normal": [
        "how do i", "how to", "question", "help", "guide", "tutorial", "where is",
        "السلام عليكم", "كيف", "مساعدة", "دليل", "سؤال",
        "چۆن", "یارمەتی", "ڕێنمایی", "پرسیار", "سڵاو",
    ],
    "low": [
        "suggestion", "feedback", "idea", "feature request", "would be nice",
        "اقتراح", "رأي", "ملاحظة", "فكرة",
        "پێشنیار", "بۆچوون", "تێبینی", "بیرۆکە",
    ],
}

# Points contributed per matched signal, by level.
SIGNAL_WEIGHTS: Dict[str, int] = {
    "critical": 100,
    "high": 60,
    "normal": 20,
    "low": 5,
}

# Simple slug hints from a matched signal (category suggestion).
CATEGORY_HINTS: Dict[str, str] = {
    "hacked": "account", "compromised": "account", "login": "account", "account": "account",
    "password": "account", "اختراق": "account", "هاک": "account",
    "payment": "billing", "refund": "billing", "invoice": "billing", "money": "billing",
    "دفع": "billing", "فاتورة": "billing", "پارە": "billing",
    "error": "technical", "broken": "technical", "not working": "technical", "bug": "technical",
    "خطأ": "technical", "هەڵە": "technical",
    "suggestion": "feedback", "feedback": "feedback", "idea": "feedback",
    "پێشنیار": "feedback", "اقتراح": "feedback",
}
