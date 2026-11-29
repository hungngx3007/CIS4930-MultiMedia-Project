"""End-to-end test of the whole pipeline (docs/contracts.md §3.4) through the Flask app.

Uses the sample rules in tests/fixtures/sample_rules.json, not rules/rules.json.
Run from the repo root (inside the venv):  python -m unittest discover -s tests -v
"""

import io
import json
import os
import tempfile
import unittest
from datetime import date
from pathlib import Path

from PIL import Image

from app import create_app
from misinfo.analyzer import EXIF_IFD, TAG_DATETIME_ORIGINAL, MultimediaAnalyzer
from misinfo.post import SocialMediaPost
from misinfo.report import LABELS

SAMPLE_RULES = Path(__file__).resolve().parent / "fixtures" / "sample_rules.json"


def make_jpeg(taken: str | None = "2024:08:30 14:05:00", software: str | None = None) -> bytes:
    """Build a small JPEG; ``taken`` goes into EXIF DateTimeOriginal (tag 36867, Exif IFD 0x8769)."""
    exif = Image.Exif()
    if taken is not None:
        exif.get_ifd(EXIF_IFD)[TAG_DATETIME_ORIGINAL] = taken
    if software is not None:
        exif[305] = software
    buffer = io.BytesIO()
    Image.new("RGB", (64, 48), (30, 90, 160)).save(buffer, "JPEG", exif=exif)
    return buffer.getvalue()


class FakeUpload:
    """Minimal stand-in for Flask's FileStorage."""

    def __init__(self, data: bytes, filename: str) -> None:
        self.filename = filename
        self.stream = io.BytesIO(data)


class ExifRoundTripTests(unittest.TestCase):
    def test_generated_jpeg_keeps_datetime_original(self) -> None:
        data = make_jpeg()
        with Image.open(io.BytesIO(data)) as img:
            self.assertEqual(img.getexif().get_ifd(EXIF_IFD)[TAG_DATETIME_ORIGINAL],
                             "2024:08:30 14:05:00")

    def test_analyzer_reads_exif_date_and_software(self) -> None:
        post = SocialMediaPost({"caption": "x"},
                               FakeUpload(make_jpeg(software="Adobe Photoshop 25.0"), "p.jpg"))
        self.assertEqual(MultimediaAnalyzer(post).extract_metadata(),
                         {"exif_date": "2024-08-30", "exif_software": "Adobe Photoshop 25.0"})

    def test_image_without_exif_gives_no_exif_facts(self) -> None:
        post = SocialMediaPost({"caption": "x"}, FakeUpload(make_jpeg(taken=None), "p.jpg"))
        self.assertEqual(MultimediaAnalyzer(post).extract_metadata(), {})


class PipelineTests(unittest.TestCase):
    def setUp(self) -> None:
        self.client = create_app(rules_path=SAMPLE_RULES).test_client()

    def post(self, image: bytes | None = None, filename: str = "post.jpg", **fields: str):
        data: dict = dict(fields)
        if image is not None:
            data["image"] = (io.BytesIO(image), filename)
        return self.client.post("/analyze", data=data, content_type="multipart/form-data")

    def test_index_page(self) -> None:
        response = self.client.get("/")
        self.assertEqual(response.status_code, 200)
        self.assertIn(b'id="post-form"', response.data)
        for name in ("image", "caption", "post_date", "claimed_date", "claimed_location",
                     "original_image_date", "original_image_location", "supporting_source_count",
                     "factcheck_verdict", "source_is_satire", "manipulation_suspected",
                     "headline_contradicts_article", "image_prior_event"):
            self.assertIn(f'name="{name}"'.encode(), response.data, name)

    def test_florida_flood_example(self) -> None:
        """The #9 scenario: an old Houston photo posted as 'Flooding in Florida today'."""
        response = self.post(
            make_jpeg("2024:08:30 14:05:00"),
            caption="Flooding in Florida today",
            claimed_date=date.today().isoformat(),
            claimed_location="florida",
            original_image_location="houston, texas",
        )
        self.assertEqual(response.status_code, 200, response.get_data(as_text=True))
        report = response.get_json()
        facts = {f["name"]: f for f in report["facts"]}

        self.assertEqual(facts["exif_date"]["value"], "2024-08-30")
        self.assertEqual(facts["original_image_date"]["value"], "2024-08-30")
        self.assertIs(facts["date_mismatch"]["value"], True)
        self.assertIs(facts["location_mismatch"]["value"], True)
        self.assertEqual(facts["date_mismatch"]["source"], "derived")

        self.assertEqual([r["id"] for r in report["triggered_rules"]], ["S1", "S2"])
        self.assertIn(report["label"], LABELS)
        self.assertTrue(report["explanation"].strip())
        self.assertIn("2024-08-30", report["explanation"])
        self.assertIn("houston, texas", report["explanation"])
        self.assertEqual(report["risk_score"], 70)

    def test_supported_post(self) -> None:
        today = date.today().isoformat()
        response = self.post(
            make_jpeg(today.replace("-", ":") + " 09:00:00"),
            caption="Flooding in Florida today",
            claimed_date=today,
            claimed_location="florida",
            original_image_location="miami, florida",
            supporting_source_count="2",
        )
        report = response.get_json()
        facts = {f["name"]: f["value"] for f in report["facts"]}
        self.assertIs(facts["date_mismatch"], False)
        self.assertIs(facts["location_mismatch"], False)
        self.assertEqual([r["id"] for r in report["triggered_rules"]], ["S3"])
        self.assertEqual(report["risk_score"], 0)
        self.assertEqual(report["label"], "Supported by Evidence")

    def test_no_rules_fired(self) -> None:
        fd, path = tempfile.mkstemp(suffix=".json")
        with os.fdopen(fd, "w", encoding="utf-8") as f:
            json.dump([], f)
        try:
            client = create_app(rules_path=path).test_client()
            response = client.post("/analyze", content_type="multipart/form-data",
                                   data={"image": (io.BytesIO(make_jpeg()), "p.jpg"),
                                         "caption": "Some caption"})
        finally:
            os.remove(path)
        report = response.get_json()
        self.assertEqual(report["triggered_rules"], [])
        self.assertEqual(report["label"], "Insufficient Information")

    def test_missing_image_and_caption(self) -> None:
        response = self.post()
        self.assertEqual(response.status_code, 400)
        self.assertEqual(len(response.get_json()["errors"]), 2)

    def test_wrong_file_type(self) -> None:
        response = self.post(make_jpeg(), filename="post.gif", caption="x")
        self.assertEqual(response.status_code, 400)
        self.assertIn("errors", response.get_json())

    def test_not_a_real_image(self) -> None:
        response = self.post(b"this is not an image", filename="fake.jpg", caption="x")
        self.assertEqual(response.status_code, 400)
        self.assertIn("not a readable image", response.get_json()["errors"][0])

    def test_invalid_date_field(self) -> None:
        response = self.post(make_jpeg(), caption="x", claimed_date="yesterday")
        self.assertEqual(response.status_code, 400)

    def test_image_over_10_mb_rejected(self) -> None:
        response = self.post(b"\0" * (10 * 1024 * 1024 + 1), caption="x")
        self.assertEqual(response.status_code, 400)
        self.assertIn("10 MB or smaller", response.get_json()["errors"][0])

    def test_request_over_limit_rejected(self) -> None:
        response = self.post(b"\0" * (11 * 1024 * 1024 + 1), caption="x")
        self.assertEqual(response.status_code, 413)
        self.assertIn("errors", response.get_json())

    def test_non_ascii_digit_source_count_is_a_400_not_a_crash(self) -> None:
        # "²" passes str.isdigit() but int() rejects it; it used to cause a 500.
        response = self.post(make_jpeg(), caption="x", supporting_source_count="²")
        self.assertEqual(response.status_code, 400)


if __name__ == "__main__":
    unittest.main()
