"""Urgency + category classification.

Two engines, used together:

* **AI** — contextual judgement via the configured LLM (when enabled).
* **Rules** — multilingual keyword/weight scoring that always runs.

The final verdict is the *more urgent* of the two, so a missed keyword can
never silently downgrade a genuine emergency. Customers can always override
everything by explicitly choosing "Urgent support" in the bot.
"""
from __future__ import annotations

import logging
from typing import List, Optional

from ai.prompts import (
    CATEGORY_HINTS,
    CLASSIFIER_SYSTEM,
    SIGNAL_WEIGHTS,
    URGENCY_SIGNALS,
    classifier_user_prompt,
)
from ai.provider import ProviderError, get_provider
from ai.schemas import ClassificationResult

logger = logging.getLogger(__name__)

_RANK = {"low": 0, "normal": 1, "high": 2, "critical": 3}
_BY_RANK = {v: k for k, v in _RANK.items()}

RULE_CONFIDENCE = {"critical": 0.80, "high": 0.70, "normal": 0.45, "low": 0.40}
DEFAULT_PRIORITY = "normal"


def _rank(priority: str) -> int:
    return _RANK.get((priority or DEFAULT_PRIORITY).lower(), 1)


# ─────────────────────────────────────────────────────────── rules
def rule_classify(text: str, language: str = "en") -> ClassificationResult:
    """Deterministic keyword/weight classification (AI-free fallback)."""
    haystack = (text or "").lower()

    scores = {level: 0 for level in URGENCY_SIGNALS}
    matched: dict[str, List[str]] = {level: [] for level in URGENCY_SIGNALS}

    for level, signals in URGENCY_SIGNALS.items():
        for signal in signals:
            if signal in haystack:
                scores[level] += SIGNAL_WEIGHTS[level]
                matched[level].append(signal)

    best_level = DEFAULT_PRIORITY
    best_score = 0
    for level, score in scores.items():
        if score > best_score:
            best_score, best_level = score, level

    if best_score == 0:
        return ClassificationResult(
            priority=DEFAULT_PRIORITY,
            is_urgent=False,
            reason="No urgent signals detected.",
            category=None,
            confidence=0.30,
            source="rules",
        )

    # More distinct signals → more confidence.
    hit_count = sum(len(v) for v in matched.values())
    confidence = min(0.95, RULE_CONFIDENCE.get(best_level, 0.4) + 0.03 * (hit_count - 1))

    category = None
    for token in matched[best_level] or []:
        category = CATEGORY_HINTS.get(token)
        if category:
            break
    if not category:
        for level_tokens in matched.values():
            for token in level_tokens:
                category = CATEGORY_HINTS.get(token)
                if category:
                    break
            if category:
                break

    example = ", ".join(matched[best_level][:3])
    return ClassificationResult(
        priority=best_level,
        is_urgent=best_level in {"critical", "high"},
        reason=f"Matched {best_level} signals: {example}.",
        category=category,
        confidence=confidence,
        source="rules",
    )


# ─────────────────────────────────────────────────────────── AI
async def _ai_classify(text: str, language: str, context: Optional[str]) -> Optional[ClassificationResult]:
    provider = get_provider()
    if provider is None:
        return None
    try:
        data = await provider.complete_json(
            [
                {"role": "system", "content": CLASSIFIER_SYSTEM},
                {"role": "user", "content": classifier_user_prompt(text, language, context or "")},
            ]
        )
    except ProviderError as exc:
        logger.warning("AI classification failed, falling back to rules: %s", exc)
        return None

    try:
        confidence = float(data.get("confidence", 0.5))
    except (TypeError, ValueError):
        confidence = 0.5

    priority = str(data.get("priority", DEFAULT_PRIORITY)).lower()
    if priority not in _RANK:
        priority = DEFAULT_PRIORITY

    is_urgent = bool(data.get("is_urgent", priority in {"critical", "high"}))
    category = data.get("category") or None
    if isinstance(category, str):
        category = category.strip().lower().replace(" ", "-") or None

    return ClassificationResult(
        priority=priority,
        is_urgent=is_urgent,
        reason=str(data.get("reason", ""))[:400],
        category=category,
        confidence=confidence,
        source="ai",
    )


def _merge(rules: ClassificationResult, ai: Optional[ClassificationResult]) -> ClassificationResult:
    if ai is None:
        return rules

    # Take the more severe verdict.
    if _rank(ai.priority) >= _rank(rules.priority):
        priority = ai.priority
        reason = ai.reason or rules.reason
        confidence = max(ai.confidence, rules.confidence if ai.confidence >= 0.5 else 0.0)
    else:
        priority = rules.priority
        reason = rules.reason or ai.reason
        confidence = max(rules.confidence, ai.confidence)

    return ClassificationResult(
        priority=priority,
        is_urgent=_rank(priority) >= 2,
        reason=reason,
        category=ai.category or rules.category,
        confidence=confidence,
        source="ai",
    )


# ─────────────────────────────────────────────────────────── public API
async def classify(
    text: str,
    language: str = "en",
    context: Optional[str] = None,
) -> ClassificationResult:
    """Classify a customer message. Never raises; always returns a verdict."""
    rules = rule_classify(text, language)
    try:
        ai = await _ai_classify(text, language, context)
    except Exception as exc:  # noqa: BLE001 - never let AI break the flow
        logger.warning("unexpected classifier error: %s", exc)
        ai = None
    return _merge(rules, ai)
