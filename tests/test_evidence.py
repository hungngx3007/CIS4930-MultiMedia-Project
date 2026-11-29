"""Unit tests for Fact (misinfo/fact.py) and the fact base EvidenceManager (misinfo/evidence.py).

Run from the repo root:  python -m unittest discover -s tests -v
"""

import unittest

from misinfo.evidence import EvidenceManager
from misinfo.fact import Fact


def make_base(*facts: Fact) -> EvidenceManager:
    base = EvidenceManager()
    for fact in facts:
        base.add_fact(fact)
    return base


class FactTests(unittest.TestCase):
    def test_defaults_and_to_dict(self) -> None:
        fact = Fact("exif_date", "2024-08-30", "exif")
        self.assertEqual(fact.confidence, 1.0)
        self.assertEqual(fact.note, "")
        self.assertEqual(
            fact.to_dict(),
            {"name": "exif_date", "value": "2024-08-30", "source": "exif",
             "confidence": 1.0, "note": ""},
        )

    def test_all_known_sources_accepted(self) -> None:
        for source in ("caption", "exif", "manual", "derived"):
            self.assertEqual(Fact("x", 1, source).source, source)

    def test_unknown_source_rejected(self) -> None:
        with self.assertRaises(ValueError):
            Fact("caption_text", "hi", "twitter")


class PriorityTests(unittest.TestCase):
    def test_add_get_and_missing(self) -> None:
        base = make_base(Fact("caption_text", "hello", "caption"))
        self.assertEqual(base.get("caption_text").value, "hello")
        self.assertIsNone(base.get("exif_date"))
        self.assertEqual([f.name for f in base.get_facts()], ["caption_text"])

    def test_add_fact_rejects_non_fact(self) -> None:
        with self.assertRaises(TypeError):
            EvidenceManager().add_fact({"name": "x"})  # type: ignore[arg-type]

    def test_higher_priority_replaces_lower(self) -> None:
        base = make_base(Fact("claimed_date", "2024-01-01", "caption"),
                         Fact("claimed_date", "2024-01-02", "exif"),
                         Fact("claimed_date", "2024-01-03", "manual"))
        self.assertEqual(base.get("claimed_date").value, "2024-01-03")
        self.assertEqual(base.get("claimed_date").source, "manual")

    def test_lower_priority_does_not_replace_higher(self) -> None:
        base = make_base(Fact("original_image_date", "2024-08-30", "manual"))
        self.assertFalse(base.add_fact(Fact("original_image_date", "2020-01-01", "exif")))
        self.assertFalse(base.add_fact(Fact("original_image_date", "2020-01-01", "caption")))
        self.assertEqual(base.get("original_image_date").value, "2024-08-30")

        base = make_base(Fact("x", "exif value", "exif"))
        self.assertFalse(base.add_fact(Fact("x", "caption value", "caption")))
        self.assertEqual(base.get("x").value, "exif value")

    def test_equal_priority_newer_wins(self) -> None:
        base = make_base(Fact("claimed_location", "texas", "caption"),
                         Fact("claimed_location", "florida", "caption"))
        self.assertEqual(base.get("claimed_location").value, "florida")
        self.assertEqual(len(base.get_facts()), 1)

    def test_derived_always_replaces(self) -> None:
        base = make_base(Fact("manipulation_suspected", False, "manual"))
        self.assertTrue(base.add_fact(Fact("manipulation_suspected", True, "derived")))
        self.assertEqual(base.get("manipulation_suspected").source, "derived")


class OriginalImageDateTests(unittest.TestCase):
    def test_copied_from_exif_date_when_missing(self) -> None:
        base = make_base(Fact("exif_date", "2024-08-30", "exif"))
        added = base.check_consistency()
        fact = base.get("original_image_date")
        self.assertEqual(fact.value, "2024-08-30")
        self.assertEqual(fact.source, "exif")
        self.assertIn(fact, added)

    def test_manual_value_is_kept(self) -> None:
        base = make_base(Fact("exif_date", "2024-08-30", "exif"),
                         Fact("original_image_date", "2023-05-01", "manual"))
        base.check_consistency()
        self.assertEqual(base.get("original_image_date").value, "2023-05-01")
        self.assertEqual(base.get("original_image_date").source, "manual")

    def test_not_added_without_exif_date(self) -> None:
        base = EvidenceManager()
        base.check_consistency()
        self.assertIsNone(base.get("original_image_date"))


class DateMismatchTests(unittest.TestCase):
    def check(self, claimed: str, original: str) -> bool:
        base = make_base(Fact("claimed_date", claimed, "caption"),
                         Fact("original_image_date", original, "manual"))
        base.check_consistency()
        fact = base.get("date_mismatch")
        self.assertEqual(fact.source, "derived")
        return fact.value

    def test_more_than_two_days_apart(self) -> None:
        self.assertTrue(self.check("2024-09-02", "2024-08-30"))   # 3 days
        self.assertTrue(self.check("2024-08-27", "2024-08-30"))   # 3 days, other direction

    def test_within_two_days(self) -> None:
        self.assertFalse(self.check("2024-09-01", "2024-08-30"))  # exactly 2 days
        self.assertFalse(self.check("2024-08-30", "2024-08-30"))

    def test_uses_exif_date_as_original(self) -> None:
        base = make_base(Fact("claimed_date", "2026-11-22", "caption"),
                         Fact("exif_date", "2024-08-30", "exif"))
        base.check_consistency()
        self.assertTrue(base.get("date_mismatch").value)

    def test_missing_inputs(self) -> None:
        base = make_base(Fact("claimed_date", "2026-11-22", "caption"))
        base.check_consistency()
        self.assertIsNone(base.get("date_mismatch"))

        base = make_base(Fact("original_image_date", "2024-08-30", "manual"))
        base.check_consistency()
        self.assertIsNone(base.get("date_mismatch"))

    def test_invalid_date_is_ignored(self) -> None:
        base = make_base(Fact("claimed_date", "last week", "caption"),
                         Fact("original_image_date", "2024-08-30", "manual"))
        base.check_consistency()
        self.assertIsNone(base.get("date_mismatch"))


class LocationMismatchTests(unittest.TestCase):
    def check(self, claimed: str, original: str) -> bool:
        base = make_base(Fact("claimed_location", claimed, "caption"),
                         Fact("original_image_location", original, "manual"))
        base.check_consistency()
        fact = base.get("location_mismatch")
        self.assertEqual(fact.source, "derived")
        return fact.value

    def test_different_locations(self) -> None:
        self.assertTrue(self.check("florida", "houston, texas"))

    def test_containment_is_not_a_mismatch(self) -> None:
        self.assertFalse(self.check("Texas", "  Houston, TEXAS "))   # original contains claimed
        self.assertFalse(self.check("miami, florida", "miami"))      # claimed contains original
        self.assertFalse(self.check("Florida", "florida"))

    def test_missing_inputs(self) -> None:
        base = make_base(Fact("claimed_location", "florida", "caption"))
        base.check_consistency()
        self.assertIsNone(base.get("location_mismatch"))

        base = make_base(Fact("original_image_location", "houston", "manual"))
        base.check_consistency()
        self.assertIsNone(base.get("location_mismatch"))


class SupportingSourcesTests(unittest.TestCase):
    def value(self, *facts: Fact) -> bool:
        base = make_base(*facts)
        base.check_consistency()
        return base.get("has_supporting_sources").value

    def test_count_at_least_one(self) -> None:
        self.assertTrue(self.value(Fact("supporting_source_count", 1, "manual")))
        self.assertTrue(self.value(Fact("supporting_source_count", 3, "manual")))

    def test_zero(self) -> None:
        self.assertFalse(self.value(Fact("supporting_source_count", 0, "manual")))

    def test_missing_count_is_false(self) -> None:
        self.assertFalse(self.value())


class EvidenceCountTests(unittest.TestCase):
    def test_counts_exif_and_manual_only(self) -> None:
        base = make_base(Fact("caption_text", "hi", "caption"),
                         Fact("claimed_date", "2026-11-22", "caption"),
                         Fact("exif_software", "Camera 1.0", "exif"),
                         Fact("original_image_location", "houston", "manual"),
                         Fact("supporting_source_count", 2, "manual"))
        base.check_consistency()
        fact = base.get("evidence_count")
        self.assertEqual(fact.source, "derived")
        self.assertEqual(fact.value, 3)

    def test_exif_date_copy_is_not_counted_twice(self) -> None:
        base = make_base(Fact("exif_date", "2024-08-30", "exif"))
        base.check_consistency()
        self.assertEqual(base.get("original_image_date").value, "2024-08-30")
        self.assertEqual(base.get("evidence_count").value, 1)

    def test_always_added(self) -> None:
        base = EvidenceManager()
        added = base.check_consistency()
        self.assertEqual(base.get("evidence_count").value, 0)
        self.assertIn("evidence_count", [f.name for f in added])


class ManipulationSuspectedTests(unittest.TestCase):
    def test_editing_software_detected(self) -> None:
        for software in ("Adobe Photoshop 25.0", "GIMP 2.10", "Lightroom", "Snapseed", "FaceTune2"):
            base = make_base(Fact("exif_software", software, "exif"))
            base.check_consistency()
            fact = base.get("manipulation_suspected")
            self.assertTrue(fact.value, software)
            self.assertEqual(fact.source, "derived")

    def test_other_software_is_not_suspected(self) -> None:
        base = make_base(Fact("exif_software", "iPhone 15 Pro 17.1", "exif"))
        base.check_consistency()
        self.assertFalse(base.get("manipulation_suspected").value)

    def test_manual_value_is_not_overridden(self) -> None:
        base = make_base(Fact("exif_software", "Adobe Photoshop", "exif"),
                         Fact("manipulation_suspected", False, "manual"))
        base.check_consistency()
        fact = base.get("manipulation_suspected")
        self.assertEqual(fact.source, "manual")
        self.assertFalse(fact.value)

    def test_missing_software(self) -> None:
        base = EvidenceManager()
        base.check_consistency()
        self.assertIsNone(base.get("manipulation_suspected"))


class CheckConsistencyTests(unittest.TestCase):
    def test_returns_only_added_facts(self) -> None:
        base = make_base(Fact("caption_text", "hi", "caption"))
        added = base.check_consistency()
        self.assertEqual({f.name for f in added}, {"has_supporting_sources", "evidence_count"})
        for fact in added:
            self.assertIs(base.get(fact.name), fact)


if __name__ == "__main__":
    unittest.main()
