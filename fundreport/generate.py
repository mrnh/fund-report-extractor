"""Create synthetic GP quarterly reports as PDFs, plus an answer key.

Nothing here is real fund data. Each fund's cash flows are simulated, the key
figures are computed from them, and the report is rendered in one of three
layouts so an extractor has to cope with different formats:

- ``table``: an English report with a clean figures table on page 2
- ``narrative``: an English letter with the figures written into sentences
- ``german``: a German report with German number format (1.234,5) and labels

A few reports get a deliberate mistake printed in them (a wrong TVPI or a wrong
unfunded amount), the way real reports sometimes contain errors. The answer key
records what is *printed* (that is what an extractor should read) and which
mistakes were planted (that is what the validation checks should catch).
"""

from __future__ import annotations

import json
import random
from dataclasses import dataclass
from datetime import date
from pathlib import Path

from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import getSampleStyleSheet
from reportlab.lib.units import mm
from reportlab.platypus import PageBreak, Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

from .fields import FIELD_NAMES

LAYOUTS = ["table", "narrative", "german"]

FUND_NAMES = [
    ("Northbridge Growth Partners III", "Northbridge Capital", "Growth equity"),
    ("Alder Ventures Fund II", "Alder Ventures", "Venture capital"),
    ("Kestrel Buyout Fund IV", "Kestrel Partners", "Buyout"),
    ("Hanseatic Mid-Cap Fund I", "Hanseatic Equity", "Mid-market buyout"),
    ("Polaris Tech Opportunities II", "Polaris Investment", "Technology"),
    ("Silverline Infrastructure Fund", "Silverline Capital", "Infrastructure"),
    ("Meridian Healthcare Partners", "Meridian Advisors", "Healthcare"),
    ("Fjord Secondary Fund III", "Fjord Capital", "Secondaries"),
]

# Report number -> mistake printed in it. Spread across all three layouts.
PLANTED = {2: "tvpi_mismatch", 9: "unfunded_mismatch", 12: "tvpi_mismatch", 14: "unfunded_mismatch"}

QUARTER_ENDS = [(3, 31), (6, 30), (9, 30), (12, 31)]


@dataclass
class Fund:
    name: str
    gp: str
    strategy: str
    vintage: int
    currency: str
    commitment: float


def quarter_end(year: int, q: int) -> date:
    month, day = QUARTER_ENDS[q]
    return date(year, month, day)


def irr_from_cashflows(flows: list[float]) -> float:
    """Annual IRR in percent from quarterly cash flows (negative = paid in)."""

    def npv(rate: float) -> float:
        return sum(cf / (1 + rate) ** t for t, cf in enumerate(flows))

    lo, hi = -0.99, 1.0
    if npv(lo) * npv(hi) > 0:
        return 0.0
    for _ in range(200):
        mid = (lo + hi) / 2
        if npv(lo) * npv(mid) <= 0:
            hi = mid
        else:
            lo = mid
    quarterly = (lo + hi) / 2
    return ((1 + quarterly) ** 4 - 1) * 100


def simulate(fund: Fund, quarters: int, rng: random.Random) -> list[dict]:
    """Quarter-by-quarter cumulative figures for one fund."""
    paid_in = distributions = nav = 0.0
    flows: list[float] = []
    history = []
    for t in range(quarters):
        # Capital is called mostly in the first three years.
        call_share = max(0.0, 0.11 - 0.008 * t) * rng.uniform(0.6, 1.4)
        call = min(fund.commitment - paid_in, fund.commitment * call_share)
        # Portfolio grows or shrinks a little each quarter.
        growth = rng.gauss(0.03, 0.05)
        nav = max(0.0, nav * (1 + growth) + call)
        # Distributions start after about three years.
        dist = nav * rng.uniform(0.02, 0.09) if t >= 12 else 0.0
        nav -= dist
        paid_in += call
        distributions += dist
        flows.append(dist - call)
        year = fund.vintage + t // 4
        terminal = flows[:-1] + [flows[-1] + nav]
        history.append(
            {
                "quarter_end": quarter_end(year, t % 4).isoformat(),
                "commitment": round(fund.commitment, 1),
                "paid_in": round(paid_in, 1),
                "unfunded": round(fund.commitment - paid_in, 1),
                "distributions": round(distributions, 1),
                "nav": round(nav, 1),
                "tvpi": round((distributions + nav) / paid_in, 2) if paid_in else 0.0,
                "dpi": round(distributions / paid_in, 2) if paid_in else 0.0,
                "net_irr": round(irr_from_cashflows(terminal), 1),
            }
        )
    return history


# --- number formatting -------------------------------------------------------

def fmt_en(value: float, decimals: int = 1) -> str:
    return f"{value:,.{decimals}f}"


def fmt_de(value: float, decimals: int = 1) -> str:
    return fmt_en(value, decimals).replace(",", "X").replace(".", ",").replace("X", ".")


# --- PDF layouts -------------------------------------------------------------

def _styles():
    s = getSampleStyleSheet()
    return s["Title"], s["Heading2"], s["BodyText"]


def _commentary(fund: Fund, rng: random.Random, german: bool) -> str:
    if german:
        options = [
            "Das Portfolio entwickelte sich im Quartal insgesamt stabil.",
            "Zwei Portfoliounternehmen haben ihre Umsatzziele übertroffen.",
            "Der Exit-Markt bleibt anspruchsvoll, die Bewertungen sind konservativ angesetzt.",
        ]
    else:
        options = [
            "The portfolio performed steadily during the quarter.",
            "Two portfolio companies exceeded their revenue plans.",
            "The exit environment remains challenging; valuations are held conservatively.",
            "The team completed one new investment and one partial realisation.",
        ]
    return " ".join(rng.sample(options, 2))


def _table(rows):
    t = Table(rows, colWidths=[95 * mm, 50 * mm])
    t.setStyle(
        TableStyle(
            [
                ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
                ("LINEBELOW", (0, 0), (-1, 0), 0.8, "black"),
                ("ALIGN", (1, 0), (1, -1), "RIGHT"),
                ("ROWBACKGROUNDS", (0, 1), (-1, -1), ["white", "#f2f2f2"]),
            ]
        )
    )
    return t


def render_pdf(path: Path, fund: Fund, figs: dict, layout: str, rng: random.Random) -> dict:
    """Write one report and return the page each figure is printed on."""
    title, h2, body = _styles()
    q_date = date.fromisoformat(figs["quarter_end"])
    cur = fund.currency
    story = []
    pages: dict[str, int] = {}

    if layout == "table":
        story += [
            Paragraph(f"{fund.name}", title),
            Paragraph(f"Quarterly report for the period ended {q_date:%d %B %Y}", h2),
            Paragraph(f"General partner: {fund.gp}. Strategy: {fund.strategy}. Vintage: {fund.vintage}.", body),
            Spacer(1, 6 * mm),
            Paragraph(_commentary(fund, rng, german=False), body),
            PageBreak(),
            Paragraph(f"Investor capital account ({cur} millions)", h2),
            _table(
                [
                    ["Item", f"{cur} m"],
                    ["Total commitment", fmt_en(figs["commitment"])],
                    ["Paid-in capital", fmt_en(figs["paid_in"])],
                    ["Unfunded commitment", fmt_en(figs["unfunded"])],
                    ["Cumulative distributions", fmt_en(figs["distributions"])],
                    ["Net asset value", fmt_en(figs["nav"])],
                ]
            ),
            Spacer(1, 6 * mm),
            Paragraph("Performance", h2),
            _table(
                [
                    ["Metric", "Value"],
                    ["TVPI", f"{figs['tvpi']:.2f}x"],
                    ["DPI", f"{figs['dpi']:.2f}x"],
                    ["Net IRR", f"{figs['net_irr']:.1f}%"],
                ]
            ),
        ]
        pages = {f: 2 for f in FIELD_NAMES}

    elif layout == "narrative":
        story += [
            Paragraph(f"{fund.gp}", title),
            Paragraph(f"Letter to investors in {fund.name}", h2),
            Paragraph(f"{q_date:%B %d, %Y}", body),
            Spacer(1, 6 * mm),
            Paragraph(
                f"Dear investor, as of quarter end your commitment of {cur} {fmt_en(figs['commitment'])} million "
                f"was {cur} {fmt_en(figs['paid_in'])} million drawn, leaving {cur} {fmt_en(figs['unfunded'])} million "
                f"available for future capital calls. {_commentary(fund, rng, german=False)}",
                body,
            ),
            Spacer(1, 4 * mm),
            Paragraph(
                f"Since inception the fund has returned {cur} {fmt_en(figs['distributions'])} million to you, "
                f"and your remaining interest is valued at {cur} {fmt_en(figs['nav'])} million.",
                body,
            ),
            PageBreak(),
            Paragraph("Performance summary", h2),
            Paragraph(
                f"This corresponds to a total value multiple of {figs['tvpi']:.2f} times paid-in capital, of which "
                f"{figs['dpi']:.2f} times has been realised in cash. The net internal rate of return since "
                f"inception stands at {figs['net_irr']:.1f} percent.",
                body,
            ),
        ]
        pages = {f: 1 for f in ["commitment", "paid_in", "unfunded", "distributions", "nav"]}
        pages.update({f: 2 for f in ["tvpi", "dpi", "net_irr"]})

    elif layout == "german":
        story += [
            Paragraph(f"{fund.name}", title),
            Paragraph(f"Quartalsbericht zum {q_date:%d.%m.%Y}", h2),
            Paragraph(f"Komplementär: {fund.gp}. Auflagejahr: {fund.vintage}.", body),
            Spacer(1, 6 * mm),
            Paragraph(_commentary(fund, rng, german=True), body),
            Spacer(1, 6 * mm),
            Paragraph(f"Kennzahlen (Mio. {cur})", h2),
            _table(
                [
                    ["Position", f"Mio. {cur}"],
                    ["Zeichnungsbetrag", fmt_de(figs["commitment"])],
                    ["Eingezahltes Kapital", fmt_de(figs["paid_in"])],
                    ["Offene Einzahlungsverpflichtung", fmt_de(figs["unfunded"])],
                    ["Kumulierte Ausschüttungen", fmt_de(figs["distributions"])],
                    ["Nettoinventarwert (NAV)", fmt_de(figs["nav"])],
                ]
            ),
            PageBreak(),
            Paragraph("Wertentwicklung", h2),
            _table(
                [
                    ["Kennzahl", "Wert"],
                    ["TVPI", fmt_de(figs["tvpi"], 2) + "x"],
                    ["DPI", fmt_de(figs["dpi"], 2) + "x"],
                    ["Netto-IRR", fmt_de(figs["net_irr"], 1) + " %"],
                ]
            ),
        ]
        pages = {f: 1 for f in ["commitment", "paid_in", "unfunded", "distributions", "nav"]}
        pages.update({f: 2 for f in ["tvpi", "dpi", "net_irr"]})
    else:
        raise ValueError(f"unknown layout {layout!r}")

    doc = SimpleDocTemplate(str(path), pagesize=A4, title=f"{fund.name} {figs['quarter_end']}")
    doc.build(story)
    return pages


def make_funds(rng: random.Random) -> list[Fund]:
    funds = []
    for name, gp, strategy in FUND_NAMES:
        funds.append(
            Fund(
                name=name,
                gp=gp,
                strategy=strategy,
                vintage=rng.randint(2017, 2021),
                currency=rng.choice(["EUR", "EUR", "USD"]),
                commitment=float(rng.choice([10, 15, 20, 25, 30, 40, 50])),
            )
        )
    return funds


def generate(out_dir: Path, seed: int = 7, report_year: int = 2026) -> list[dict]:
    """Generate two consecutive quarterly reports per fund and the answer key."""
    rng = random.Random(seed)
    reports_dir = out_dir / "reports"
    reports_dir.mkdir(parents=True, exist_ok=True)
    funds = make_funds(rng)
    truth = []
    report_no = 0
    for i, fund in enumerate(funds):
        # Simulate up to Q2 of the report year; report Q1 and Q2.
        quarters = (report_year - fund.vintage) * 4 + 2
        history = simulate(fund, quarters, rng)
        layout = LAYOUTS[i % len(LAYOUTS)]
        for figs in history[-2:]:
            report_no += 1
            printed = dict(figs)
            planted: list[str] = []
            mistake = PLANTED.get(report_no)
            if mistake == "tvpi_mismatch":
                printed["tvpi"] = round(printed["tvpi"] + rng.choice([0.15, 0.2, 0.3]), 2)
                planted.append(mistake)
            elif mistake == "unfunded_mismatch":
                printed["unfunded"] = round(printed["unfunded"] + rng.choice([1.5, 2.0, 3.0]), 1)
                planted.append(mistake)
            report_id = f"R{report_no:02d}"
            file = f"{report_id}_{fund.name.lower().replace(' ', '-')}_{figs['quarter_end']}.pdf"
            pages = render_pdf(reports_dir / file, fund, printed, layout, rng)
            truth.append(
                {
                    "report_id": report_id,
                    "file": f"reports/{file}",
                    "layout": layout,
                    "fund_name": fund.name,
                    "quarter_end": figs["quarter_end"],
                    "currency": fund.currency,
                    "figures": {f: printed[f] for f in FIELD_NAMES},
                    "pages": pages,
                    "planted_mistakes": planted,
                }
            )
    (out_dir / "truth.json").write_text(json.dumps(truth, indent=2) + "\n")
    return truth
