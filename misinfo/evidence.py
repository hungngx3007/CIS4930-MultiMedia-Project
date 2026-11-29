"""Fact base: EvidenceManager (docs/contracts.md §3).

Stores every Fact for the current post. Module 3 writes facts here, and Modules 5 and 6 read them.
check_consistency() adds the "derived" comparison facts (e.g. date_mismatch).

Owner: Hung (System Architecture). Implemented in step #7.
"""

from __future__ import annotations

from datetime import date

from misinfo.fact import Fact

#: When two facts share a name, the higher number wins (manual > exif > caption).
#: "derived" facts always replace whatever is stored.
SOURCE_PRIORITY: dict[str, int] = {"caption": 1, "exif": 2, "manual": 3, "derived": 4}

#: Claimed and original dates further apart than this count as a date mismatch.
DATE_TOLERANCE_DAYS = 2

#: Note on the original_image_date fact copied from exif_date (excluded from evidence_count,
#: because it repeats the exif_date fact rather than adding new evidence).
EXIF_COPY_NOTE = "copied from exif_date"

#: EXIF "Software" values (lowercase substrings) that point to an editing tool.
EDITING_SOFTWARE: tuple[str, ...] = ("photoshop", "gimp", "lightroom", "snapseed", "facetune")


def _parse_date(value: object) -> date | None:
    """Parse an ISO ``YYYY-MM-DD`` date (a time part after it is ignored); None if missing/invalid."""
    if value is None:
        return None
    try:
        return date.fromisoformat(str(value).strip()[:10])
    except ValueError:
        return None


def _normalise_location(value: object) -> str:
    return str(value).strip().lower()


class EvidenceManager:
    """The fact base: holds every Fact for the current post, at most one per name."""

    def __init__(self) -> None:
        self._facts: dict[str, Fact] = {}

    def add_fact(self, fact: Fact) -> bool:
        """Store ``fact`` unless a more reliable fact with the same name is already stored.

        Priority is manual > exif > caption; a derived fact always replaces the stored one.
        On equal priority the newer fact wins. Returns True if ``fact`` was stored.
        """
        if not isinstance(fact, Fact):
            raise TypeError(f"add_fact() expects a Fact, got {type(fact).__name__}")
        current = self._facts.get(fact.name)
        if (
            current is None
            or fact.source == "derived"
            or SOURCE_PRIORITY[fact.source] >= SOURCE_PRIORITY[current.source]
        ):
            self._facts[fact.name] = fact
            return True
        return False

    def get_facts(self) -> list[Fact]:
        """Return all stored facts in the order their names were first added."""
        return list(self._facts.values())

    def get(self, name: str) -> Fact | None:
        """Return the stored fact called ``name``, or None."""
        return self._facts.get(name)

    def _value(self, name: str) -> object | None:
        fact = self._facts.get(name)
        return None if fact is None else fact.value

    def check_consistency(self) -> list[Fact]:
        """Compute the comparison facts from the stored facts, store them and return them.

        Each fact is only added when its inputs exist (``evidence_count`` and
        ``has_supporting_sources`` are always added).
        """
        added: list[Fact] = []

        def add(fact: Fact) -> None:
            if self.add_fact(fact):
                added.append(fact)

        # original_image_date falls back to the EXIF date (must run before date_mismatch).
        exif_date = self.get("exif_date")
        if self.get("original_image_date") is None and exif_date is not None:
            add(Fact("original_image_date", exif_date.value, "exif",
                     confidence=exif_date.confidence, note=EXIF_COPY_NOTE))

        # date_mismatch: claimed vs. original date more than DATE_TOLERANCE_DAYS apart.
        claimed = _parse_date(self._value("claimed_date"))
        original = _parse_date(self._value("original_image_date"))
        if claimed is not None and original is not None:
            days = abs((claimed - original).days)
            add(Fact("date_mismatch", days > DATE_TOLERANCE_DAYS, "derived",
                     note=f"claimed {claimed.isoformat()} vs. original {original.isoformat()} "
                          f"({days} days apart)"))

        # location_mismatch: neither location contains the other.
        claimed_loc = self._value("claimed_location")
        original_loc = self._value("original_image_location")
        if claimed_loc is not None and original_loc is not None:
            claimed_loc = _normalise_location(claimed_loc)
            original_loc = _normalise_location(original_loc)
            mismatch = claimed_loc not in original_loc and original_loc not in claimed_loc
            add(Fact("location_mismatch", mismatch, "derived",
                     note=f"claimed '{claimed_loc}' vs. original '{original_loc}'"))

        # has_supporting_sources: at least one supporting source (False if unknown).
        try:
            count = int(self._value("supporting_source_count"))  # type: ignore[arg-type]
        except (TypeError, ValueError):
            count = 0
        add(Fact("has_supporting_sources", count >= 1, "derived",
                 note=f"{count} supporting source(s)"))

        # manipulation_suspected from the EXIF editing software, unless the user set it.
        manual = self.get("manipulation_suspected")
        software = self.get("exif_software")
        if software is not None and not (manual is not None and manual.source == "manual"):
            name = str(software.value).lower()
            tool = next((t for t in EDITING_SOFTWARE if t in name), None)
            add(Fact("manipulation_suspected", tool is not None, "derived",
                     note=f"EXIF software '{software.value}'"
                          + (f" is an editing tool ({tool})" if tool else "")))

        # evidence_count: facts that come from the image or the user's evidence (always added).
        # The original_image_date copied from exif_date is not counted twice.
        evidence = sum(1 for f in self._facts.values()
                       if f.source in ("exif", "manual") and f.note != EXIF_COPY_NOTE)
        add(Fact("evidence_count", evidence, "derived", note="facts with source exif or manual"))

        return added
