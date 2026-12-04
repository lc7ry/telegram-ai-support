"""Urgency classification: rules always run, AI is optional."""
from __future__ import annotations

from ai.classifier import classify, rule_classify


def test_rule_critical_account_hack():
    result = rule_classify("My account was hacked and money was stolen")
    assert result.priority == "critical"
    assert result.is_urgent is True
    assert result.source == "rules"
    assert result.category == "account"


def test_rule_high_broken_service():
    result = rule_classify("The app is not working, I really need help urgently")
    assert result.priority == "high"
    assert result.is_urgent is True


def test_rule_low_feedback():
    result = rule_classify("Just a suggestion: a feature request would be nice")
    assert result.priority == "low"
    assert result.is_urgent is False


def test_rule_no_signals_defaults_to_normal():
    result = rule_classify("hello there, greetings")
    assert result.priority == "normal"
    assert result.is_urgent is False
    assert result.confidence < 0.5


def test_rule_arabic_critical():
    result = rule_classify("تم اختراق حسابي")
    assert result.priority == "critical"
    assert result.is_urgent is True


def test_rule_sorani_kurdish_high():
    result = rule_classify("سیستەمەکە کار ناکات")
    assert result.priority == "high"


def test_classify_without_ai_uses_rules(arun):
    result = arun(classify("someone hacked my account"))
    assert result.priority == "critical"
    assert result.source == "rules"


def test_classify_never_raises_on_empty(arun):
    result = arun(classify(""))
    assert result.priority == "normal"
