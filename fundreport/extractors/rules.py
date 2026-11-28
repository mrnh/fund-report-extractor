"""A rule-based extractor: the 'before AI' baseline.

It reads the PDF text and looks for fixed English labels with regular
expressions, which is roughly what a classic automation script would do. It
works on reports that look exactly like the template it was written for and
fails quietly on everything else. That gap is the point of the comparison.
"""

from __future__ import annotations

import re
from datetime import datetime
from pathlib import Path

from pypdf import PdfReader

from ..fields import FIELD_NAMES
from .base import Extraction

NUM = r"(-?[\d,]+\.\d+)"

PATTERNS = {
    "commitment": rf"Total commitment\s+{NUM}",
    "paid_in": rf"Paid-in capital\s+{NUM}",
    "unfunded": rf"Unfunded commitment\s+{NUM}",
    "distributions": rf"Cumulative distributions\s+{NUM}",
    "nav": rf"Net asset value\s+{NUM}",
    "tvpi": rf"TVPI\s+{NUM}x",
    "dpi": rf"DPI\s+{NUM}x",
    "net_irr": rf"Net IRR\s+{NUM}%",
}


def extract(pdf_path: Path, report_id: str) -> Extraction:
    reader = PdfReader(str(pdf_path))
    texts = [page.extract_text() or "" for page in reader.pages]
    result = Extraction(report_id=report_id, extractor="rules")
    for name in FIELD_NAMES:
        result.values[name] = None
        result.pages[name] = None
        for page_no, text in enumerate(texts, start=1):
            m = re.search(PATTERNS[name], text)
            if m:
                result.values[name] = float(m.group(1).replace(",", ""))
                result.pages[name] = page_no
                break
    m = re.search(r"period ended (\d{1,2} \w+ \d{4})", texts[0]) if texts else None
    if m:
        result.quarter_end = datetime.strptime(m.group(1), "%d %B %Y").date().isoformat()
    m = re.search(r"Investor capital account \((\w{3}) millions\)", "\n".join(texts))
    if m:
        result.currency = m.group(1)
    first_line = texts[0].strip().splitlines()[0] if texts and texts[0].strip() else None
    result.fund_name = first_line
    return result
