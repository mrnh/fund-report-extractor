"""Plausibility checks on extracted figures.

These are the checks an analyst does in their head when reading a report:
do the numbers add up, and do they make sense compared with last quarter?
A failed check does not prove the extraction is wrong. The report itself
may contain the mistake. Either way, a person should look at it.
"""

from __future__ import annotations

from dataclasses import dataclass

from .extractors.base import Extraction
from .fields import FIELD_NAMES


@dataclass
class Issue:
    report_id: str
    rule: str
    message: str


def _close(a: float, b: float, tol: float) -> bool:
    return abs(a - b) <= tol + 1e-9


def check_report(ex: Extraction) -> list[Issue]:
    v = ex.values
    issues: list[Issue] = []

    def add(rule: str, message: str) -> None:
        issues.append(Issue(ex.report_id, rule, message))

    missing = [f for f in FIELD_NAMES if v.get(f) is None]
    if missing:
        add("missing_figures", f"Not found: {', '.join(missing)}")

    if None not in (v.get("commitment"), v.get("paid_in"), v.get("unfunded")):
        expected = v["commitment"] - v["paid_in"]
        if not _close(v["unfunded"], expected, 0.15):
            add(
                "unfunded_mismatch",
                f"Unfunded should be commitment minus paid-in ({expected:.1f}), report says {v['unfunded']:.1f}",
            )
    if None not in (v.get("commitment"), v.get("paid_in")) and v["paid_in"] > v["commitment"] + 0.05:
        add("overcalled", f"Paid-in ({v['paid_in']:.1f}) is higher than the commitment ({v['commitment']:.1f})")

    if None not in (v.get("paid_in"), v.get("distributions"), v.get("nav"), v.get("tvpi")) and v["paid_in"] > 0:
        expected = (v["distributions"] + v["nav"]) / v["paid_in"]
        if not _close(v["tvpi"], expected, 0.02):
            add("tvpi_mismatch", f"TVPI should be (distributions + NAV) / paid-in = {expected:.2f}, report says {v['tvpi']:.2f}")
    if None not in (v.get("paid_in"), v.get("distributions"), v.get("dpi")) and v["paid_in"] > 0:
        expected = v["distributions"] / v["paid_in"]
        if not _close(v["dpi"], expected, 0.02):
            add("dpi_mismatch", f"DPI should be distributions / paid-in = {expected:.2f}, report says {v['dpi']:.2f}")

    if v.get("nav") is not None and v["nav"] < 0:
        add("negative_nav", "NAV is negative")
    if v.get("net_irr") is not None and not -100 < v["net_irr"] < 100:
        add("irr_out_of_range", f"Net IRR of {v['net_irr']:.1f}% is implausible")
    return issues


def check_quarter_on_quarter(previous: Extraction, current: Extraction) -> list[Issue]:
    """Cumulative figures can only go up from one quarter to the next."""
    issues = []
    for f in ("paid_in", "distributions"):
        a, b = previous.values.get(f), current.values.get(f)
        if a is not None and b is not None and b < a - 0.05:
            issues.append(
                Issue(current.report_id, f"{f}_decreased", f"{f} fell from {a:.1f} to {b:.1f} since the previous quarter")
            )
    return issues


def check_all(extractions: list[Extraction]) -> list[Issue]:
    issues: list[Issue] = []
    for ex in extractions:
        issues += check_report(ex)
    by_fund: dict[str, list[Extraction]] = {}
    for ex in extractions:
        if ex.fund_name and ex.quarter_end:
            by_fund.setdefault(ex.fund_name, []).append(ex)
    for reports in by_fund.values():
        reports.sort(key=lambda e: e.quarter_end)
        for prev, cur in zip(reports, reports[1:]):
            issues += check_quarter_on_quarter(prev, cur)
    return issues
