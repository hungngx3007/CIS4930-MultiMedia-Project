"""Fact: the object every module uses to pass information (docs/contracts.md §3.2).

Owner: Hung (System Architecture). Implemented in step #7.
"""

from __future__ import annotations

from dataclasses import asdict, dataclass
from typing import Any

#: Allowed values for Fact.source.
SOURCES: tuple[str, ...] = ("caption", "exif", "manual", "derived")


@dataclass
class Fact:
    """One piece of information about the current post, e.g. ``exif_date = "2024-08-30"``."""

    name: str                 # a fact name from docs/contracts.md §3.3
    value: Any                # str | int | float | bool
    source: str               # "caption" | "exif" | "manual" | "derived"
    confidence: float = 1.0   # 0.0 - 1.0
    note: str = ""            # optional, used in explanations

    def __post_init__(self) -> None:
        if self.source not in SOURCES:
            raise ValueError(f"Unknown fact source {self.source!r}; expected one of {SOURCES}")

    def to_dict(self) -> dict[str, Any]:
        """Return the fact as a plain dict (JSON-serialisable when ``value`` is)."""
        return asdict(self)
