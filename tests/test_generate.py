import random

from fundreport import generate
from fundreport.fields import FIELD_NAMES


def test_sixteen_reports_with_all_figures(dataset):
    out, truth = dataset
    assert len(truth) == 16
    for t in truth:
        assert (out / t["file"]).exists()
        assert set(t["figures"]) == set(FIELD_NAMES)
        assert set(t["pages"]) == set(FIELD_NAMES)


def test_all_layouts_used(dataset):
    _, truth = dataset
    assert {t["layout"] for t in truth} == set(generate.LAYOUTS)


def test_same_seed_same_answer_key(tmp_path, dataset):
    _, truth = dataset
    again = generate.generate(tmp_path, seed=7)
    assert [t["figures"] for t in again] == [t["figures"] for t in truth]


def test_figures_are_consistent_unless_a_mistake_was_planted(dataset):
    _, truth = dataset
    for t in truth:
        f = t["figures"]
        tvpi_ok = abs((f["distributions"] + f["nav"]) / f["paid_in"] - f["tvpi"]) <= 0.02
        unfunded_ok = abs(f["commitment"] - f["paid_in"] - f["unfunded"]) <= 0.15
        assert tvpi_ok == ("tvpi_mismatch" not in t["planted_mistakes"])
        assert unfunded_ok == ("unfunded_mismatch" not in t["planted_mistakes"])


def test_planted_mistakes_cover_every_layout(dataset):
    _, truth = dataset
    assert {t["layout"] for t in truth if t["planted_mistakes"]} == set(generate.LAYOUTS)


def test_irr_of_doubling_in_one_year():
    # Pay 100 now, get 200 back four quarters later: 100% per year.
    assert abs(generate.irr_from_cashflows([-100, 0, 0, 0, 200]) - 100.0) < 0.01


def test_german_number_format():
    assert generate.fmt_de(1234.5) == "1.234,5"
    assert generate.fmt_de(1.456, 2) == "1,46"


def test_cumulative_figures_never_fall():
    fund = generate.Fund("F", "GP", "Buyout", 2019, "EUR", 20.0)
    history = generate.simulate(fund, 28, random.Random(1))
    for prev, cur in zip(history, history[1:]):
        assert cur["paid_in"] >= prev["paid_in"]
        assert cur["distributions"] >= prev["distributions"]
        assert cur["paid_in"] <= fund.commitment
