"""Knowledge-base retrieval.

A lightweight, dependency-free lexical scorer. It works on English, Arabic and
Sorani Kurdish text (Unicode-aware tokenisation with Arabic normalisation) and
is intentionally transparent: no external vector store is required.

If an embeddings provider is configured later, :func:`search` is the single
place to add semantic re-ranking.
"""
from __future__ import annotations

import math
import re
import unicodedata
from typing import Iterable, List, Optional, Sequence, Set

from sqlalchemy import select, update
from sqlalchemy.ext.asyncio import AsyncSession

from ai.schemas import KBHit
from database.models import KnowledgeBaseEntry

MIN_HIT_SCORE = 0.18

# Arabic diacritics (harakat) + tatweel.
_ARABIC_DIACRITICS = re.compile(r"[\u0610-\u061A\u064B-\u065F\u0670\u06D6-\u06ED\u0640]")
_TOKEN_RE = re.compile(r"[^\W_]+", re.UNICODE)

_NORMALIZE_MAP = str.maketrans(
    {
        "أ": "ا", "إ": "ا", "آ": "ا", "ٱ": "ا",
        "ى": "ي", "ئ": "ي", "ؤ": "و", "ة": "ه",
        "ﻻ": "لا",
    }
)

STOPWORDS: Set[str] = {
    "a", "an", "the", "is", "are", "am", "do", "does", "did", "to", "of", "in",
    "on", "for", "and", "or", "my", "me", "i", "you", "we", "it", "this", "that",
    "can", "could", "please", "help", "how", "what", "why", "when", "where",
    "من", "في", "على", "هل", "ما", "كيف", "إلى", "عن", "هذا", "هذه", "أنا",
    "بۆ", "لە", "چۆن", "چی", "بە", "ئەم", "من",
}


def normalize(text: str) -> str:
    if not text:
        return ""
    text = unicodedata.normalize("NFKC", text)
    text = _ARABIC_DIACRITICS.sub("", text)
    text = text.translate(_NORMALIZE_MAP)
    return text.lower()


def tokenize(text: str, *, drop_stopwords: bool = True) -> List[str]:
    tokens = _TOKEN_RE.findall(normalize(text))
    if drop_stopwords:
        return [t for t in tokens if t not in STOPWORDS and len(t) > 1]
    return tokens


def _score(query_tokens: Set[str], entry_tokens: Set[str], *, language: str, entry_lang: str, weight: int) -> float:
    if not query_tokens or not entry_tokens:
        return 0.0
    overlap = query_tokens & entry_tokens
    if not overlap:
        return 0.0
    coverage = len(overlap) / len(query_tokens)          # how much of the question is covered
    precision = len(overlap) / len(entry_tokens)         # how focused the entry is
    score = 0.75 * coverage + 0.25 * precision
    if entry_lang and language and entry_lang == language:
        score += 0.08
    score += min(max(weight, 0), 50) * 0.002
    return min(score, 1.0)


def score_to_confidence(score: float) -> float:
    """Map a lexical score to a 0–1 confidence used for escalation decisions."""
    if score <= 0:
        return 0.0
    # Gentle, saturating curve: 0.2 -> ~0.31, 0.5 -> ~0.68, 0.8 -> ~0.92
    return min(0.95, round(1 - math.exp(-2.1 * score), 4))


async def search(
    session: AsyncSession,
    query: str,
    language: str = "en",
    *,
    limit: int = 5,
    min_score: float = MIN_HIT_SCORE,
) -> List[KBHit]:
    """Return the best matching knowledge-base entries for ``query``."""
    query_tokens = set(tokenize(query))
    if not query_tokens:
        return []

    rows: Sequence[KnowledgeBaseEntry] = (
        await session.scalars(
            select(KnowledgeBaseEntry)
            .where(KnowledgeBaseEntry.is_active.is_(True))
            .order_by(KnowledgeBaseEntry.weight.desc())
            .limit(300)
        )
    ).all()

    hits: List[KBHit] = []
    for entry in rows:
        haystack = f"{entry.question} {entry.tags or ''} {entry.answer}"
        entry_tokens = set(tokenize(haystack))
        score = _score(
            query_tokens,
            entry_tokens,
            language=language,
            entry_lang=entry.language,
            weight=entry.weight or 0,
        )
        if score >= min_score:
            hits.append(
                KBHit(
                    entry_id=entry.id,
                    question=entry.question,
                    answer=entry.answer,
                    score=round(score, 4),
                    tags=entry.tags,
                    language=entry.language,
                )
            )

    hits.sort(key=lambda h: h.score, reverse=True)
    return hits[:limit]


def build_context(entries: Iterable[KBHit]) -> str:
    """Render hits into a numbered context block for the LLM."""
    blocks: List[str] = []
    for hit in entries:
        blocks.append(f"[{hit.entry_id}] Q: {hit.question}\nA: {hit.answer}")
    return "\n\n".join(blocks)


async def record_usage(session: AsyncSession, entry_ids: Sequence[int]) -> None:
    """Increment usage counters for the entries that were actually used."""
    ids = [i for i in entry_ids if i]
    if not ids:
        return
    await session.execute(
        update(KnowledgeBaseEntry)
        .where(KnowledgeBaseEntry.id.in_(ids))
        .values(usage_count=KnowledgeBaseEntry.usage_count + 1)
    )
