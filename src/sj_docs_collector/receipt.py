"""Reading receipt contents and naming receipt files."""

from __future__ import annotations

import html
import re
from datetime import datetime
from pathlib import Path

SWEDISH_MONTHS = {
    "jan": 1, "feb": 2, "mar": 3, "apr": 4, "maj": 5, "jun": 6,
    "jul": 7, "aug": 8, "sep": 9, "okt": 10, "nov": 11, "dec": 12,
}  # fmt: skip
SWEDISH_DATETIME_RE = re.compile(
    r"(\d{1,2})\s+(jan|feb|mar|apr|maj|jun|jul|aug|sep|okt|nov|dec)\w*\.?\s+(\d{4})\s+kl\.?\s+(\d{1,2})[:.](\d{2})",
    re.IGNORECASE,
)


def parse_departure(receipt_html: str) -> datetime | None:
    """Return the first departure time listed under "Din resa" in an SJ receipt.

    "Datum" at the top of a receipt is the purchase time, not the departure.
    """
    without_styles = re.sub(r"(?is)<(style|script)\b.*?</\1>", " ", receipt_html)
    text = html.unescape(re.sub(r"<[^>]+>", " ", without_styles))
    marker = text.find("Din resa")
    if marker < 0:
        return None
    match = SWEDISH_DATETIME_RE.search(text, marker)
    if not match:
        return None
    day, month, year, hour, minute = match.groups()
    return datetime(int(year), SWEDISH_MONTHS[month[:3].lower()], int(day), int(hour), int(minute))


def receipt_filename(departure: datetime) -> str:
    return departure.strftime("SJ-%Y-%m-%d-%H-%M.pdf")


def unique_path(directory: Path, name: str, taken: set[str]) -> Path:
    """Return directory/name, adding -2, -3, ... if the name is used on disk or in taken."""
    stem, _, suffix = name.rpartition(".")
    candidate, index = name, 2
    while candidate in taken or (directory / candidate).exists():
        candidate = f"{stem}-{index}.{suffix}"
        index += 1
    return directory / candidate
