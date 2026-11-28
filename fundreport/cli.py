"""Command line: fundreport <command>. Run `fundreport --help` for the list."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from . import evaluate, generate, store, validate
from .extractors.base import Extraction

EXTRACTORS = ["rules", "claude-v1", "claude-v2"]


def _paths(data: Path):
    return data / "truth.json", data / "extractions", data / "portfolio.db"


def _load_truth(data: Path) -> list[dict]:
    truth_path, _, _ = _paths(data)
    if not truth_path.exists():
        sys.exit(f"No reports in {data}. Run `fundreport generate` first.")
    return json.loads(truth_path.read_text())


def _load_extractions(data: Path, name: str) -> list[Extraction]:
    path = _paths(data)[1] / f"{name}.json"
    if not path.exists():
        sys.exit(f"No results for {name}. Run `fundreport extract {name}` first.")
    return [Extraction.from_dict(d) for d in json.loads(path.read_text())]


def cmd_generate(args) -> None:
    truth = generate.generate(args.data, seed=args.seed)
    planted = sum(len(t["planted_mistakes"]) for t in truth)
    print(f"Wrote {len(truth)} synthetic reports to {args.data / 'reports'} ({planted} with a planted mistake).")
    print(f"Answer key: {args.data / 'truth.json'}")


def cmd_extract(args) -> None:
    truth = _load_truth(args.data)
    _, ex_dir, db_path = _paths(args.data)
    ex_dir.mkdir(parents=True, exist_ok=True)
    if args.extractor == "rules":
        from .extractors import rules

        def run(path, rid, fund=None):
            return rules.extract(path, rid)
    else:
        from .extractors import claude

        version = args.extractor.split("-", 1)[1]

        def run(path, rid, fund=None):
            return claude.extract(path, rid, prompt_version=version, fund=fund)

    results = []
    for t in truth:
        ex = run(args.data / t["file"], t["report_id"], t.get("fund"))
        found = sum(v is not None for v in ex.values.values())
        note = f"  ERROR: {ex.error}" if ex.error else ""
        print(f"{t['report_id']}  {found}/8 figures found{note}")
        results.append(ex)
    (ex_dir / f"{args.extractor}.json").write_text(json.dumps([e.to_dict() for e in results], indent=2) + "\n")
    issues = validate.check_all(results)
    con = store.connect(db_path)
    store.save(con, args.extractor, results, issues)
    n_warn = sum(i.severity == "warning" for i in issues)
    print(f"\nSaved to {db_path}. {n_warn} warning(s), {len(issues) - n_warn} note(s); see `fundreport checks {args.extractor}`.")


def cmd_checks(args) -> None:
    truth = _load_truth(args.data)
    extractions = _load_extractions(args.data, args.extractor)
    issues = validate.check_all(extractions)
    warnings = [i for i in issues if i.severity == "warning"]
    notes = [i for i in issues if i.severity == "note"]
    print(f"Warnings: the numbers contradict each other, a person should look ({len(warnings)})")
    for i in warnings:
        print(f"  {i.report_id}  {i.rule:20}  {i.message}")
    if not warnings:
        print("  none")
    print(f"\nNotes: common in real reports, usually harmless ({len(notes)})")
    for i in notes:
        print(f"  {i.report_id}  {i.rule:20}  {i.message}")
    caught, planted = evaluate.planted_mistakes_caught(warnings, truth)
    if planted:
        print(f"\nThe test reports contain {planted} planted mistakes; the warnings flagged {caught} of them.")


def cmd_portfolio(args) -> None:
    con = store.connect(_paths(args.data)[2])
    rows = store.portfolio(con, args.extractor)
    if not rows:
        sys.exit(f"No results for {args.extractor}. Run `fundreport extract {args.extractor}` first.")

    def f(x, spec):
        return "   n/a" if x is None else format(x, spec)

    print(f"{'Fund':34} {'Quarter':10} {'Cur':4} {'Commit':>7} {'Paid-in':>8} {'NAV':>7} {'TVPI':>6} {'IRR %':>6}  Checks")
    for r in rows:
        flag = "OK" if r["issues"] == 0 else f"{r['issues']} to review"
        print(
            f"{(r['fund'] or '?')[:34]:34} {r['quarter_end'] or '?':10} {r['currency'] or '?':4} "
            f"{f(r['commitment'], '7.1f')} {f(r['paid_in'], '8.1f')} {f(r['nav'], '7.1f')} "
            f"{f(r['tvpi'], '6.2f')} {f(r['net_irr'], '6.1f')}  {flag}"
        )


def cmd_score(args) -> None:
    truth = _load_truth(args.data)
    extractions = _load_extractions(args.data, args.extractor)
    s = evaluate.score(args.extractor, extractions, truth)
    print(f"{args.extractor}: {s.right} of {s.total} figures right ({s.share:.0%})")
    b = evaluate.breakdown(extractions, truth)
    print(f"  printed in the report ({b.printed}):")
    print(f"    read correctly                 {b.correct}")
    print(f"    missed (said 'not found')      {b.missed}")
    print(f"    wrong value                    {b.wrong_value}")
    if b.not_printed:
        print(f"  not printed in the report ({b.not_printed}):")
        print(f"    correctly left empty           {b.correctly_empty}")
        print(f"    invented a value               {b.invented}")
    print("  by source:")
    for layout, (right, total) in sorted(evaluate.score_by_layout(extractions, truth).items()):
        print(f"    {layout:10} {right} of {total}")


def cmd_compare(args) -> None:
    truth = _load_truth(args.data)
    a = _load_extractions(args.data, args.a)
    b = _load_extractions(args.data, args.b)
    print(evaluate.compare(args.a, a, args.b, b, truth).explain())


def cmd_demo(args) -> None:
    """Everything that works without an API key, in one go."""
    print("== 1. Create synthetic reports ==")
    cmd_generate(args)
    print("\n== 2. Read them with the rule-based extractor ==")
    args.extractor = "rules"
    cmd_extract(args)
    print("\n== 3. Score against the answer key ==")
    cmd_score(args)
    print("\n== 4. Plausibility checks ==")
    cmd_checks(args)
    print("\n== 5. Portfolio view ==")
    cmd_portfolio(args)
    print("\nNext: set ANTHROPIC_API_KEY and run `fundreport extract claude-v2`, then `fundreport compare rules claude-v2`.")


def main(argv=None) -> None:
    p = argparse.ArgumentParser(prog="fundreport", description="Read GP quarterly reports into a checked portfolio database.")
    p.add_argument("--data", type=Path, default=Path("data"), help="working folder (default: ./data)")
    sub = p.add_subparsers(dest="command", required=True)

    g = sub.add_parser("generate", help="create synthetic reports and their answer key")
    g.add_argument("--seed", type=int, default=7)
    g.set_defaults(func=cmd_generate)

    e = sub.add_parser("extract", help="read all reports with one extractor")
    e.add_argument("extractor", choices=EXTRACTORS)
    e.set_defaults(func=cmd_extract)

    for name, func, help_text in [
        ("checks", cmd_checks, "list failed plausibility checks"),
        ("portfolio", cmd_portfolio, "latest figures per fund"),
        ("score", cmd_score, "accuracy against the answer key"),
    ]:
        s = sub.add_parser(name, help=help_text)
        s.add_argument("extractor", choices=EXTRACTORS)
        s.set_defaults(func=func)

    c = sub.add_parser("compare", help="is one extractor reliably better than another?")
    c.add_argument("a", choices=EXTRACTORS)
    c.add_argument("b", choices=EXTRACTORS)
    c.set_defaults(func=cmd_compare)

    d = sub.add_parser("demo", help="run the whole pipeline without an API key")
    d.add_argument("--seed", type=int, default=7)
    d.set_defaults(func=cmd_demo)

    args = p.parse_args(argv)
    args.func(args)


if __name__ == "__main__":
    main()
