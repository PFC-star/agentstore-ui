"""Normalize market research facts into a predictable record shape.

This script is an example resource for the demo skill. It is intentionally small
and deterministic so developers can see when a skill should use scripts instead
of long prompt instructions.
"""

from __future__ import annotations

from datetime import date


DEFAULT_STATUS = "manual_verification_needed"


def normalize_item(raw: dict) -> dict:
    """Return a normalized research fact record."""
    return {
        "competitor": str(raw.get("competitor", "")).strip(),
        "dimension": str(raw.get("dimension", "")).strip(),
        "claim": str(raw.get("claim", "")).strip(),
        "source_url": str(raw.get("source_url", "")).strip(),
        "source_title": str(raw.get("source_title", "")).strip(),
        "access_date": str(raw.get("access_date") or date.today().isoformat()),
        "confidence": raw.get("confidence", "low"),
        "verification_status": raw.get("verification_status", DEFAULT_STATUS),
        "notes": str(raw.get("notes", "")).strip(),
    }


def normalize_items(raw_items: list[dict]) -> list[dict]:
    """Normalize a list of research fact records."""
    return [normalize_item(item) for item in raw_items]
