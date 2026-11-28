"""Score extractors against the answer key and compare two of them.

Scoring: a figure counts as right when the extractor found it and its value
matches the printed value (allowing only for rounding). When the answer key
says a figure is not printed, the only right answer is "not found".

Comparing: when two extractors read the same figures, the interesting cases
are the figures where exactly one of them is right. McNemar's test (from the
``rigor`` package) asks whether that split could plausibly be luck.
"""

from __future__ import annotations

from dataclasses import dataclass

from rigor.inference import mcnemar_exact_test

from .extractors.base import Extraction
from .fields import FIELD_NAMES, is_close


def correctness(extractions: list[Extraction], truth: list[dict]) -> dict[tuple[str, str], bool]:
    """(report_id, field) -> was this figure extracted correctly?"""
    by_id = {e.report_id: e for e in extractions}
    out = {}
    for t in truth:
        ex = by_id.get(t["report_id"])
        for f in FIELD_NAMES:
            value = ex.values.get(f) if ex else None
            expected = t["figures"][f]
            if expected is None:
                # Not printed in the report: correct means "not found", not a guess.
                out[(t["report_id"], f)] = value is None
            else:
                out[(t["report_id"], f)] = value is not None and is_close(f, value, expected)
    return out


@dataclass
class Score:
    name: str
    right: int
    total: int

    @property
    def share(self) -> float:
        return self.right / self.total if self.total else 0.0


def score(name: str, extractions: list[Extraction], truth: list[dict]) -> Score:
    c = correctness(extractions, truth)
    return Score(name, sum(c.values()), len(c))


@dataclass
class Breakdown:
    """Every figure falls into exactly one of these five boxes."""

    correct: int = 0  # printed, and read with the right value
    missed: int = 0  # printed, but the extractor said "not found" (false negative)
    wrong_value: int = 0  # printed, but the extractor returned a different value
    correctly_empty: int = 0  # not printed, and the extractor said "not found"
    invented: int = 0  # not printed, but the extractor returned a value (false positive)

    @property
    def printed(self) -> int:
        return self.correct + self.missed + self.wrong_value

    @property
    def not_printed(self) -> int:
        return self.correctly_empty + self.invented


def breakdown(extractions: list[Extraction], truth: list[dict]) -> Breakdown:
    by_id = {e.report_id: e for e in extractions}
    b = Breakdown()
    for t in truth:
        ex = by_id.get(t["report_id"])
        for f in FIELD_NAMES:
            value = ex.values.get(f) if ex else None
            expected = t["figures"][f]
            if expected is None:
                if value is None:
                    b.correctly_empty += 1
                else:
                    b.invented += 1
            elif value is None:
                b.missed += 1
            elif is_close(f, value, expected):
                b.correct += 1
            else:
                b.wrong_value += 1
    return b


def score_by_layout(extractions: list[Extraction], truth: list[dict]) -> dict[str, tuple[int, int]]:
    c = correctness(extractions, truth)
    layout = {t["report_id"]: t["layout"] for t in truth}
    out: dict[str, list[int]] = {}
    for (rid, _), ok in c.items():
        bucket = out.setdefault(layout[rid], [0, 0])
        bucket[0] += ok
        bucket[1] += 1
    return {k: (v[0], v[1]) for k, v in out.items()}


@dataclass
class Comparison:
    a: Score
    b: Score
    both_right: int
    only_a: int
    only_b: int
    both_wrong: int
    p_value: float

    def explain(self) -> str:
        lines = [
            f"{self.a.name}: {self.a.right} of {self.a.total} figures right ({self.a.share:.0%})",
            f"{self.b.name}: {self.b.right} of {self.b.total} figures right ({self.b.share:.0%})",
            "",
            f"Both right: {self.both_right}   Both wrong: {self.both_wrong}",
            f"Only {self.a.name} right: {self.only_a}   Only {self.b.name} right: {self.only_b}",
            "",
        ]
        if self.only_a + self.only_b == 0:
            lines.append("The two never disagree, so there is no difference to test.")
            return "\n".join(lines)
        winner = self.a.name if self.only_a > self.only_b else self.b.name
        lines.append(
            f"Could this difference be luck? If both were equally good, a split at least this uneven "
            f"would happen with a probability of {_pct(self.p_value)} (McNemar's exact test, p = {self.p_value:.3g})."
        )
        if self.p_value < 0.05:
            lines.append(f"That is below the usual 5% threshold: {winner} is reliably better on this test set.")
        else:
            lines.append(
                "That is above the usual 5% threshold: this test set cannot show that either one is better. "
                "More reports would be needed."
            )
        return "\n".join(lines)


def _pct(p: float) -> str:
    if p < 0.001:
        return "less than 0.1%"
    return f"{p:.1%}"


def compare(name_a: str, a: list[Extraction], name_b: str, b: list[Extraction], truth: list[dict]) -> Comparison:
    ca, cb = correctness(a, truth), correctness(b, truth)
    keys = list(ca)
    both_right = sum(ca[k] and cb[k] for k in keys)
    only_a = sum(ca[k] and not cb[k] for k in keys)
    only_b = sum(cb[k] and not ca[k] for k in keys)
    both_wrong = sum(not ca[k] and not cb[k] for k in keys)
    result = mcnemar_exact_test([[both_right, only_a], [only_b, both_wrong]])
    return Comparison(score(name_a, a, truth), score(name_b, b, truth), both_right, only_a, only_b, both_wrong, result.p_value)


def planted_mistakes_caught(issues, truth: list[dict]) -> tuple[int, int]:
    """How many of the mistakes planted in the reports did the checks flag?"""
    flagged = {(i.report_id, i.rule) for i in issues}
    planted = [(t["report_id"], m) for t in truth for m in t["planted_mistakes"]]
    return sum(p in flagged for p in planted), len(planted)
