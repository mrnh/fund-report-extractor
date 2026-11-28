"""The figures every GP quarterly report is expected to contain.

All money amounts are in millions of the fund's currency and cumulative since
the fund started (inception to date), which is how GP reports usually show them.
"""

# (field, plain-language label, kind)
FIELDS = [
    ("commitment", "Total commitment: the amount the investor promised to the fund", "money"),
    ("paid_in", "Paid-in capital: how much of the commitment the fund has called so far", "money"),
    ("unfunded", "Unfunded commitment: what the fund can still call (commitment minus paid-in)", "money"),
    ("distributions", "Distributions: cash the fund has paid back to the investor so far", "money"),
    ("nav", "Net asset value (NAV): what the investor's remaining stake is worth today", "money"),
    ("tvpi", "TVPI: total value (distributions + NAV) per unit of paid-in capital", "ratio"),
    ("dpi", "DPI: cash paid back per unit of paid-in capital", "ratio"),
    ("net_irr", "Net IRR: the yearly return after fees, in percent", "percent"),
]

FIELD_NAMES = [name for name, _, _ in FIELDS]
FIELD_KIND = {name: kind for name, _, kind in FIELDS}

# How far an extracted value may be from the true printed value and still
# count as correct. Values are printed rounded, so this only absorbs rounding.
TOLERANCE = {"money": 0.05, "ratio": 0.005, "percent": 0.05}


def is_close(field: str, value: float, truth: float) -> bool:
    return abs(value - truth) <= TOLERANCE[FIELD_KIND[field]] + 1e-9
