"""Module 5: Inference Engine (class InferenceEngine).

Matches the Facts in the fact base against the Knowledge Base rules, records which rules fire,
and calculates the risk score.

Placeholder added by Hung in step #8 so the pipeline runs; the real logic is filled in by the module owner.
"""

# PLACEHOLDER (Hung): replace with real logic

from __future__ import annotations

import re
from typing import Any

from misinfo.evidence import EvidenceManager
from misinfo.knowledge_base import KnowledgeBase

_PLACEHOLDER = re.compile(r"\{(\w+)\}")


def _compare(op: str, actual: Any, expected: Any) -> bool:
    """Apply one condition operator to a fact value. Type errors count as False."""
    try:
        if op == "==":
            return actual == expected
        if op == "!=":
            return actual != expected
        if op == ">":
            return actual > expected
        if op == ">=":
            return actual >= expected
        if op == "<":
            return actual < expected
        if op == "<=":
            return actual <= expected
        if op == "in":  # fact value is one of a list, or a substring of a string
            return actual in expected
    except TypeError:
        return False
    raise ValueError(f"Unknown condition op {op!r}")


class InferenceEngine:
    """Matches the facts in the fact base against the Knowledge Base rules."""

    def __init__(self, knowledge_base: KnowledgeBase, facts: EvidenceManager) -> None:
        self.knowledge_base = knowledge_base
        self.facts = facts
        self.triggered: list[dict[str, Any]] | None = None

    def _condition_holds(self, condition: dict[str, Any]) -> bool:
        op = condition.get("op", "==")
        fact = self.facts.get(condition["fact"])
        if op == "exists":
            return fact is not None
        if op == "not_exists":
            return fact is None
        if fact is None:
            return False  # a missing fact makes every other condition false
        return _compare(op, fact.value, condition.get("value"))

    def _fill_explanation(self, text: str) -> str:
        """Replace each {fact_name} with that fact's value (left as-is if the fact is missing)."""
        def value(match: re.Match[str]) -> str:
            fact = self.facts.get(match.group(1))
            return match.group(0) if fact is None else str(fact.value)
        return _PLACEHOLDER.sub(value, text)

    def evaluate_rules(self) -> list[dict[str, Any]]:
        """Return the rules whose conditions hold, with their explanation filled in."""
        triggered: list[dict[str, Any]] = []
        for rule in self.knowledge_base.get_rules():
            conditions = rule.get("conditions", [])
            results = [self._condition_holds(c) for c in conditions]
            logic = rule.get("logic", "all")
            fired = any(results) if logic == "any" else bool(results) and all(results)
            if fired:
                triggered.append({
                    "id": rule.get("id"),
                    "name": rule.get("name", ""),
                    "effect": rule.get("effect", ""),
                    "weight": rule.get("weight", 0),
                    "explanation": self._fill_explanation(rule.get("explanation", "")),
                })
        self.triggered = triggered
        return triggered

    def calculate_risk_score(self) -> int:
        """Sum the weights of the triggered rules, clamped to 0-100."""
        if self.triggered is None:
            self.evaluate_rules()
        total = sum(float(rule["weight"] or 0) for rule in self.triggered or [])
        return int(max(0, min(100, round(total))))
