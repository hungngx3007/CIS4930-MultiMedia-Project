"""Module 6: Results Generator (class ReportGenerator).

Chooses the classification label and builds the plain-language explanation that the UI displays.

Placeholder added by Hung in step #8 so the pipeline runs; the real logic is filled in by the module owner.
"""

# PLACEHOLDER (Hung): replace with real logic. The label policy below is the simplest
# possible mapping so the pipeline runs; the team decides the real thresholds and wording.

from __future__ import annotations

from typing import Any

from misinfo.fact import Fact

LIKELY_MISLEADING = "Likely Misleading"
NEEDS_VERIFICATION = "Needs Verification"
SUPPORTED_BY_EVIDENCE = "Supported by Evidence"
INSUFFICIENT_INFORMATION = "Insufficient Information"
LABELS: tuple[str, ...] = (
    LIKELY_MISLEADING, NEEDS_VERIFICATION, SUPPORTED_BY_EVIDENCE, INSUFFICIENT_INFORMATION,
)


class ReportGenerator:
    """Builds the final report (label + explanation) from the inference results."""

    def __init__(self, triggered: list[dict[str, Any]], score: int, facts: list[Fact]) -> None:
        self.triggered = triggered
        self.score = score
        self.facts = facts

    def classify_post(self) -> str:
        """Pick one of the four labels (placeholder thresholds)."""
        if not self.triggered:
            return INSUFFICIENT_INFORMATION
        if self.score >= 50:
            return LIKELY_MISLEADING
        if self.score >= 20:
            return NEEDS_VERIFICATION
        if any(rule.get("effect") == "support" for rule in self.triggered):
            return SUPPORTED_BY_EVIDENCE
        return NEEDS_VERIFICATION

    def generate_report(self) -> dict[str, Any]:
        """Return the report as a JSON-serialisable dict for the UI."""
        label = self.classify_post()
        if self.triggered:
            explanation = " ".join(r["explanation"] or r["name"] for r in self.triggered)
        else:
            explanation = "No rule matched the available facts, so there is not enough information to decide."
        return {
            "label": label,
            "risk_score": self.score,
            "explanation": explanation,
            "triggered_rules": self.triggered,
            "facts": [fact.to_dict() for fact in self.facts],
        }
