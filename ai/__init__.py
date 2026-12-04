"""AI layer: interchangeable LLM provider, urgency classifier, KB retrieval
and the grounded assistant. All of it degrades gracefully when AI is disabled.
"""
from ai.assistant import answer_question
from ai.classifier import classify
from ai.schemas import AnswerResult, ClassificationResult, KBHit

__all__ = ["answer_question", "classify", "AnswerResult", "ClassificationResult", "KBHit"]
