"""Module 2: Input Processing (class SocialMediaPost).

Validates the input (file type, size, missing fields) and separates the image from the caption.

Placeholder added by Hung in step #8 so the pipeline runs; the real logic is filled in by the module owner.
"""

# PLACEHOLDER (Hung): replace with real logic

from __future__ import annotations

import io
from datetime import date
from typing import Any, BinaryIO, Mapping, Protocol

from PIL import Image

ALLOWED_EXTENSIONS: tuple[str, ...] = (".jpg", ".jpeg", ".png")
MAX_IMAGE_BYTES = 10 * 1024 * 1024  # 10 MB

#: Optional form fields that describe what the post claims (become "caption" facts).
CLAIM_FIELDS: tuple[str, ...] = ("claimed_date", "claimed_location")

#: Optional "Verification evidence" form fields; the names are the manual fact names (contracts §3.3).
EVIDENCE_FIELDS: tuple[str, ...] = (
    "original_image_date",
    "original_image_location",
    "supporting_source_count",
    "factcheck_verdict",
    "source_is_satire",
    "manipulation_suspected",
    "headline_contradicts_article",
    "image_prior_event",
)

#: Form fields that must hold an ISO date (YYYY-MM-DD) when filled.
DATE_FIELDS: tuple[str, ...] = ("post_date", "claimed_date", "original_image_date")


class UploadedFile(Protocol):
    """What we need from an uploaded file (Flask's FileStorage satisfies this)."""

    filename: str | None
    stream: BinaryIO


class SocialMediaPost:
    """A submitted post: the image, the caption and the optional form fields."""

    def __init__(self, form: Mapping[str, str], image: UploadedFile | None) -> None:
        self.caption: str = (form.get("caption") or "").strip()
        self.post_date: str = (form.get("post_date") or "").strip()
        self.claims: dict[str, str] = {k: (form.get(k) or "").strip() for k in CLAIM_FIELDS}
        self.evidence: dict[str, str] = {k: (form.get(k) or "").strip() for k in EVIDENCE_FIELDS}
        self.filename: str = (image.filename or "") if image is not None else ""
        self.image_bytes: bytes = image.stream.read() if image is not None else b""

    def validate(self) -> list[str]:
        """Return a list of problems with the input; an empty list means the post is valid."""
        errors: list[str] = []
        if not self.filename or not self.image_bytes:
            errors.append("An image file is required.")
        elif not self.filename.lower().endswith(ALLOWED_EXTENSIONS):
            errors.append("The image must be a .jpg, .jpeg or .png file.")
        elif len(self.image_bytes) > MAX_IMAGE_BYTES:
            errors.append("The image must be 10 MB or smaller.")
        else:
            try:
                with Image.open(io.BytesIO(self.image_bytes)) as img:
                    img.verify()
            except Exception:  # Pillow raises several exception types for bad files
                errors.append("The uploaded file is not a readable image.")
        if not self.caption:
            errors.append("A caption is required.")
        fields = {"post_date": self.post_date, **self.claims, **self.evidence}
        for name in DATE_FIELDS:
            if fields[name]:
                try:
                    date.fromisoformat(fields[name])
                except ValueError:
                    errors.append(f"{name} must be a date in YYYY-MM-DD format.")
        count = self.evidence["supporting_source_count"]
        if count and not count.isdecimal():  # isdecimal, not isdigit: "²" is a digit but int() rejects it
            errors.append("supporting_source_count must be a whole number (0 or more).")
        return errors

    def get_post_data(self) -> dict[str, Any]:
        """Return the post's fields as a dict (the image as raw bytes)."""
        return {
            "caption": self.caption,
            "post_date": self.post_date,
            "claims": dict(self.claims),
            "evidence": dict(self.evidence),
            "filename": self.filename,
            "image_bytes": self.image_bytes,
        }
