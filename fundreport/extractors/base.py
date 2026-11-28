from __future__ import annotations

from dataclasses import asdict, dataclass, field


@dataclass
class Extraction:
    """What one extractor read from one report.

    ``values[field]`` is None when the extractor could not find the figure.
    ``pages[field]`` is the page (counted from 1) the figure was read from.
    """

    report_id: str
    extractor: str
    fund_name: str | None = None
    quarter_end: str | None = None
    currency: str | None = None
    values: dict[str, float | None] = field(default_factory=dict)
    pages: dict[str, int | None] = field(default_factory=dict)
    error: str | None = None

    def to_dict(self) -> dict:
        return asdict(self)

    @classmethod
    def from_dict(cls, d: dict) -> "Extraction":
        return cls(**d)
