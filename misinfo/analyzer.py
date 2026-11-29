"""Module 3: Multimedia Analyzer (class MultimediaAnalyzer).

Turns the caption, the image's EXIF metadata (Pillow), and the user-entered evidence into Facts.
Fact names must come from docs/contracts.md §3.3.

Placeholder added by Hung in step #8 so the pipeline runs; the real logic is filled in by the module owner.
"""

# PLACEHOLDER (Hung): replace with real logic

from __future__ import annotations

import io
from typing import Any

from PIL import Image

from misinfo.fact import Fact
from misinfo.post import SocialMediaPost

# EXIF tag numbers (see the EXIF 2.3 specification).
EXIF_IFD = 0x8769            # pointer to the Exif sub-IFD
GPS_IFD = 0x8825             # pointer to the GPS sub-IFD
TAG_SOFTWARE = 305           # in IFD0
TAG_DATETIME_ORIGINAL = 36867  # in the Exif sub-IFD

#: Evidence fields whose "yes"/"no" form value becomes a bool fact.
BOOL_FIELDS: tuple[str, ...] = (
    "source_is_satire",
    "manipulation_suspected",
    "headline_contradicts_article",
    "image_prior_event",
)
#: Evidence fields stored as lowercase text (contracts §3.2: locations are lowercase).
LOWERCASE_FIELDS: tuple[str, ...] = ("original_image_location", "factcheck_verdict")


def _gps_to_decimal(dms: Any, ref: Any) -> float:
    """Convert EXIF (degrees, minutes, seconds) rationals to signed decimal degrees."""
    degrees, minutes, seconds = (float(x) for x in dms)
    value = degrees + minutes / 60 + seconds / 3600
    return -value if str(ref).upper() in ("S", "W") else value


class MultimediaAnalyzer:
    """Turns a validated SocialMediaPost into Facts (contracts §3.3 names)."""

    def __init__(self, post: SocialMediaPost) -> None:
        self.post = post

    def extract_metadata(self) -> dict[str, str]:
        """Read DateTimeOriginal, Software and GPS from the image's EXIF; missing ones are left out."""
        metadata: dict[str, str] = {}
        try:
            with Image.open(io.BytesIO(self.post.image_bytes)) as img:
                exif = img.getexif()
        except Exception:
            return metadata

        taken = exif.get_ifd(EXIF_IFD).get(TAG_DATETIME_ORIGINAL)
        if taken:
            # EXIF format is "YYYY:MM:DD HH:MM:SS"; keep the date as YYYY-MM-DD.
            metadata["exif_date"] = str(taken).strip()[:10].replace(":", "-")

        software = exif.get(TAG_SOFTWARE)
        if software:
            metadata["exif_software"] = str(software).strip()

        gps = exif.get_ifd(GPS_IFD)
        try:
            lat = _gps_to_decimal(gps[2], gps[1])  # GPSLatitude, GPSLatitudeRef
            lon = _gps_to_decimal(gps[4], gps[3])  # GPSLongitude, GPSLongitudeRef
            metadata["exif_gps"] = f"{lat:.6f},{lon:.6f}"
        except (KeyError, TypeError, ValueError, ZeroDivisionError):
            pass
        return metadata

    def generate_facts(self) -> list[Fact]:
        """Return Facts from the caption, the claim fields, the EXIF metadata and the evidence fields."""
        facts: list[Fact] = [Fact("caption_text", self.post.caption, "caption")]

        for name, value in self.post.claims.items():
            if value:
                facts.append(Fact(name, value.lower() if name == "claimed_location" else value,
                                  "caption", note="entered by the user"))

        for name, value in self.extract_metadata().items():
            facts.append(Fact(name, value, "exif"))

        for name, raw in self.post.evidence.items():
            if not raw:
                continue  # unknown information is left out (contracts §3.2)
            value: str | int | bool
            if name == "supporting_source_count":
                if not raw.isdecimal():
                    continue
                value = int(raw)
            elif name in BOOL_FIELDS:
                if raw.lower() not in ("yes", "no"):
                    continue
                value = raw.lower() == "yes"
            elif name in LOWERCASE_FIELDS:
                value = raw.lower()
            else:
                value = raw
            facts.append(Fact(name, value, "manual", note="verification evidence entered by the user"))
        return facts
