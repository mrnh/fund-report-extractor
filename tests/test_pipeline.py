from fundreport import evaluate, store, validate
from fundreport.extractors.base import Extraction
from fundreport.extractors.rules import extract
from fundreport.fields import FIELD_NAMES


def _from_truth(t, extractor="perfect"):
    return Extraction(
        report_id=t["report_id"],
        extractor=extractor,
        fund_name=t["fund_name"],
        quarter_end=t["quarter_end"],
        currency=t["currency"],
        values=dict(t["figures"]),
        pages=dict(t["pages"]),
    )


def test_checks_catch_every_planted_mistake_with_perfect_extraction(truth_file):
    perfect = [_from_truth(t) for t in truth_file]
    issues = validate.check_all(perfect)
    caught, planted = evaluate.planted_mistakes_caught(issues, truth_file)
    assert planted == 4 and caught == 4
    # ...and raise no false alarms on the clean reports.
    flagged = {i.report_id for i in issues}
    assert flagged == {t["report_id"] for t in truth_file if t["planted_mistakes"]}


def test_quarter_on_quarter_check():
    a = Extraction("R1", "x", "F", "2026-03-31", "EUR", {"paid_in": 10.0, "distributions": 2.0})
    b = Extraction("R2", "x", "F", "2026-06-30", "EUR", {"paid_in": 9.0, "distributions": 2.0})
    rules_hit = {i.rule for i in validate.check_quarter_on_quarter(a, b)}
    assert rules_hit == {"paid_in_decreased"}


def test_perfect_extraction_scores_100_percent(truth_file):
    s = evaluate.score("perfect", [_from_truth(t) for t in truth_file], truth_file)
    assert s.right == s.total == 16 * len(FIELD_NAMES)


def test_compare_counts_and_significance(dataset, truth_file):
    out, _ = dataset
    perfect = [_from_truth(t) for t in truth_file]
    rule_based = [extract(out / t["file"], t["report_id"]) for t in truth_file]
    c = evaluate.compare("rules", rule_based, "perfect", perfect, truth_file)
    assert c.only_a == 0 and c.both_wrong == 0
    assert c.both_right == 48 and c.only_b == 80
    assert c.p_value < 0.001
    assert "reliably better" in c.explain()


def test_compare_identical_extractors_has_nothing_to_test(truth_file):
    perfect = [_from_truth(t) for t in truth_file]
    c = evaluate.compare("a", perfect, "b", perfect, truth_file)
    assert "never disagree" in c.explain()


def test_store_round_trip(tmp_path, truth_file):
    exs = [_from_truth(t, "rules") for t in truth_file]
    issues = validate.check_all(exs)
    con = store.connect(tmp_path / "p.db")
    store.save(con, "rules", exs, issues)
    store.save(con, "rules", exs, issues)  # saving twice replaces, not duplicates
    assert con.execute("SELECT COUNT(*) FROM figures").fetchone()[0] == 16 * len(FIELD_NAMES)
    rows = store.portfolio(con, "rules")
    assert len(rows) == 8  # one latest row per fund
    assert all(r["quarter_end"] == "2026-06-30" for r in rows)


def test_not_printed_figures_must_come_back_as_not_found():
    truth = [{"report_id": "P1", "layout": "x", "figures": {f: 1.0 for f in FIELD_NAMES} | {"dpi": None}}]
    guessed = Extraction("P1", "x", values={f: 1.0 for f in FIELD_NAMES})
    honest = Extraction("P1", "x", values={f: 1.0 for f in FIELD_NAMES} | {"dpi": None})
    assert evaluate.correctness([guessed], truth)[("P1", "dpi")] is False
    assert evaluate.correctness([honest], truth)[("P1", "dpi")] is True


def test_one_decimal_multiples_allow_for_rounding():
    # WSIB prints "1.5x"; the amounts give 1.53. That is rounding, not an error.
    ex = Extraction("W4", "x", values={"paid_in": 186.0, "distributions": 193.1, "nav": 91.7, "tvpi": 1.5})
    assert not [i for i in validate.check_report(ex) if i.rule == "tvpi_mismatch"]
    # Suffolk prints "1.57" with two decimals; the amounts give 1.53. That is a real mismatch.
    ex = Extraction("S2", "x", values={"paid_in": 7.697, "distributions": 11.839, "nav": -0.031, "tvpi": 1.57})
    assert [i for i in validate.check_report(ex) if i.rule == "tvpi_mismatch"]


def test_paid_in_above_commitment_is_a_note_not_a_warning():
    ex = Extraction("W5", "x", values={"commitment": 700.0, "paid_in": 700.46, "unfunded": 0.0})
    severities = {i.rule: i.severity for i in validate.check_report(ex)}
    assert severities["overcalled"] == "note"
    assert severities["unfunded_mismatch"] == "note"


def test_old_database_gets_severity_column(tmp_path):
    import sqlite3

    path = tmp_path / "old.db"
    con = sqlite3.connect(path)
    con.execute("CREATE TABLE issues (report_id TEXT, extractor TEXT, rule TEXT, message TEXT)")
    con.commit()
    con.close()
    con = store.connect(path)
    assert "severity" in [r[1] for r in con.execute("PRAGMA table_info(issues)")]


def test_breakdown_puts_every_figure_in_one_box():
    truth = [{"report_id": "P1", "layout": "x",
              "figures": {"commitment": 10.0, "paid_in": 5.0, "unfunded": 5.0, "distributions": 1.0,
                          "nav": 6.0, "tvpi": 1.4, "dpi": None, "net_irr": None}}]
    ex = Extraction("P1", "x", values={"commitment": 10.0, "paid_in": None, "unfunded": 9.9, "distributions": 1.0,
                                       "nav": 6.0, "tvpi": 1.4, "dpi": 0.2, "net_irr": None})
    b = evaluate.breakdown([ex], truth)
    assert (b.correct, b.missed, b.wrong_value, b.correctly_empty, b.invented) == (4, 1, 1, 1, 1)
    assert b.printed + b.not_printed == len(FIELD_NAMES)
