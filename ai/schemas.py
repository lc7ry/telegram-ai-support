"""Typed result objects shared across the AI layer."""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import List, Optional


@dataclass
class ClassificationResult:
    """Outcome of urgency/category classification."""

    priority: str                       # critical | high | normal | low
    is_urgent: bool
    reason: str = ""
    category: Optional[str] = None      # category slug suggestion
    confidence: float = 0.0
    source: str = "rules"               # "ai" | "rules"

    def __post_init__(self) -> None:
        self.priority = (self.priority or "normal").lower()
        if self.priority not in {"critical", "high", "normal", "low"}:
            self.priority = "normal"
        self.confidence = max(0.0, min(1.0, float(self.confidence or 0.0)))


@dataclass
class KBHit:
    """One knowledge-base match."""

    entry_id: int
    question: str
    answer: str
    score: float
    category: Optional[str] = None
    tags: Optional[str] = None
    language: str = "en"


@dataclass
class AnswerResult:
    """Outcome of the assistant trying to answer a question."""

    answered: bool
    answer: str = ""
    confidence: float = 0.0
    sources: List[int] = field(default_factory=list)
    escalate: bool = True
    reason: str = ""

    def __post_init__(self) -> None:
        self.confidence = max(0.0, min(1.0, float(self.confidence or 0.0)))
