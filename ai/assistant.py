"""Grounded support assistant.

The assistant answers a customer question **only** from the approved knowledge
base. Two modes:

* **AI mode** — the configured LLM is asked to compose an answer strictly from
  the retrieved KB context and must return ``NOT_FOUND`` when the context does
  not cover the question.
* **No-AI mode** — when no provider is configured (or the provider fails) the
  top knowledge-base entry is returned directly, provided its lexical score maps
  to a confidence at or above ``settings.ai_confidence_threshold``.

In every mode the function *never raises* and *never invents* an answer. When
it is not confident it returns ``escalate=True`` so the caller can hand the
conversation to a human and open a ticket.

Note on transactions: this module performs the ``usage_count`` update through
:func:`knowledge_base.record_usage` but deliberately does **not** commit — the
caller owns the unit of work (``session_scope`` in the bot, ``get_session`` in
the API), exactly like every other service in this project.
"""
from __future__ import annotations

import logging
from typing import List, Optional, Sequence

from sqlalchemy.ext.asyncio import AsyncSession

from ai.knowledge_base import build_context, record_usage, score_to_confidence, search
from ai.prompts import ASSISTANT_SYSTEM, assistant_user_prompt
from ai.provider import LLMProvider, ProviderError, get_provider
from ai.schemas import AnswerResult, KBHit
from config.settings import settings

logger = logging.getLogger(__name__)

NOT_FOUND_SENTINEL = "NOT_FOUND"


def _coerce_confidence(value: object, default: float = 0.0) -> float:
    try:
        return max(0.0, min(1.0, float(value)))  # type: ignore[arg-type]
    except (TypeError, ValueError):
        return default


def _sanitize_sources(raw: object, allowed: Sequence[int]) -> List[int]:
    """Keep only source ids the model was actually given, deduplicated."""
    allowed_set = set(allowed)
    if not isinstance(raw, (list, tuple, set)):
        return list(allowed[:1])
    out: List[int] = []
    for item in raw:
        try:
            number = int(item)  # type: ignore[arg-type]
        except (TypeError, ValueError):
            continue
        if number in allowed_set and number not in out:
            out.append(number)
    return out


async def _answer_from_kb(session: AsyncSession, hits: List[KBHit]) -> AnswerResult:
    """Direct answer from the best KB hit, or an escalation request."""
    top = hits[0]
    confidence = score_to_confidence(top.score)

    if confidence >= settings.ai_confidence_threshold:
        await record_usage(session, [top.entry_id])
        return AnswerResult(
            answered=True,
            answer=top.answer,
            confidence=confidence,
            sources=[top.entry_id],
            escalate=False,
            reason="kb-direct",
        )

    return AnswerResult(
        answered=False,
        confidence=confidence,
        sources=[top.entry_id],
        escalate=True,
        reason="kb-confidence-below-threshold",
    )


async def _answer_from_ai(
    session: AsyncSession,
    provider: LLMProvider,
    question: str,
    language: str,
    hits: List[KBHit],
) -> AnswerResult:
    """Let the LLM compose an answer grounded in the retrieved KB context."""
    context_ids = [hit.entry_id for hit in hits]
    context_blocks = build_context(hits)

    data = await provider.complete_json(
        [
            {"role": "system", "content": ASSISTANT_SYSTEM},
            {
                "role": "user",
                "content": assistant_user_prompt(question, language, context_blocks, context_ids),
            },
        ]
    )

    answer = str(data.get("answer", "") or "").strip()
    confidence = _coerce_confidence(data.get("confidence"))

    if not answer or answer.upper().startswith(NOT_FOUND_SENTINEL):
        return AnswerResult(
            answered=False,
            confidence=confidence,
            sources=context_ids[:1],
            escalate=True,
            reason="ai-not-found",
        )

    used = _sanitize_sources(data.get("used_sources"), context_ids)

    if confidence < settings.ai_confidence_threshold:
        return AnswerResult(
            answered=False,
            answer=answer,
            confidence=confidence,
            sources=used,
            escalate=True,
            reason="ai-confidence-below-threshold",
        )

    await record_usage(session, used)
    return AnswerResult(
        answered=True,
        answer=answer,
        confidence=confidence,
        sources=used,
        escalate=False,
        reason="ai",
    )


async def answer_question(
    session: AsyncSession,
    question: str,
    language: str = "en",
    *,
    limit: int = 5,
) -> AnswerResult:
    """Try to answer ``question`` from the knowledge base.

    Returns an :class:`AnswerResult`. ``answered=True`` means the assistant is
    confident; ``escalate=True`` means a human should take over. Never raises.
    """
    question = (question or "").strip()
    if not question:
        return AnswerResult(answered=False, escalate=True, reason="empty-question")

    try:
        hits = await search(session, question, language, limit=limit)
    except Exception as exc:  # noqa: BLE001 - retrieval must never break the bot
        logger.warning("knowledge-base search failed: %s", exc)
        return AnswerResult(answered=False, escalate=True, reason="retrieval-error")

    if not hits:
        return AnswerResult(answered=False, escalate=True, reason="no-kb-match")

    provider = get_provider()
    if provider is None:
        return await _answer_from_kb(session, hits)

    try:
        return await _answer_from_ai(session, provider, question, language, hits)
    except ProviderError as exc:
        logger.warning("assistant LLM failed, using KB fallback: %s", exc)
        return await _answer_from_kb(session, hits)
    except Exception as exc:  # noqa: BLE001 - defensive: always degrade gracefully
        logger.warning("unexpected assistant error, using KB fallback: %s", exc)
        return await _answer_from_kb(session, hits)
