"""Module 4: Knowledge Base (class KnowledgeBase).

Loads the expert IF-THEN rules from rules/rules.json and provides them to the Inference Engine.

Placeholder added by Hung in step #8 so the pipeline runs; the real logic is filled in by the module owner.
"""

# PLACEHOLDER (Hung): replace with real logic

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

#: Default rules file: <repo root>/rules/rules.json
DEFAULT_RULES_PATH = Path(__file__).resolve().parent.parent / "rules" / "rules.json"


class KnowledgeBase:
    """Holds the expert rules loaded from a JSON file (a list of rule objects)."""

    def __init__(self, rules_path: str | Path | None = None) -> None:
        self.rules_path = Path(rules_path) if rules_path is not None else DEFAULT_RULES_PATH
        self.rules: list[dict[str, Any]] = []
        self.load_rules()

    def load_rules(self) -> list[dict[str, Any]]:
        """(Re)load the rules from ``rules_path``. Raises ValueError if the file is not a JSON list."""
        with open(self.rules_path, encoding="utf-8") as f:
            data = json.load(f)
        if not isinstance(data, list):
            raise ValueError(f"{self.rules_path} must contain a JSON list of rules")
        self.rules = data
        return self.rules

    def get_rules(self) -> list[dict[str, Any]]:
        """Return the loaded rules."""
        return self.rules
