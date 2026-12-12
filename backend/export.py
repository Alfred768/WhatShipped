"""Produce a standalone report. Never include a reviewer's private decisions."""
import argparse
import json
from contextlib import closing
from datetime import date, timedelta
from .history import ROOT, database, window
from .report import build


def embed(html, reports):
    public = [{**report, "decisions": {}} for report in reports]
    data = json.dumps(public, ensure_ascii=True, separators=(",", ":"))
    data = data.replace("<", "\\u003c").replace(">", "\\u003e").replace("&", "\\u0026")
    marker = '<script id="snapshots" type="application/json">[]</script>'
    if html.count(marker) != 1:
        raise ValueError("Rebuild the application shell with npm run build.")
    return html.replace(marker, marker.replace("[]", data))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--start", default=window()[0])
    parser.add_argument("--end", default=window()[1])
    parser.add_argument("--include-prior-week", action="store_true")
    args = parser.parse_args()
    shell = ROOT / "dist" / "index.html"
    if not shell.exists():
        parser.error("Build the app first with npm run build.")
    # A portable export should never change the dashboard's latest report or decisions.
    with closing(database(":memory:")) as db, closing(database()) as source:
        source.backup(db)
        reports = [build(db, args.start, args.end)]
        if args.include_prior_week:
            start = date.fromisoformat(args.start)
            reports.append(build(db, (start - timedelta(days=7)).isoformat(),
                                 (start - timedelta(days=1)).isoformat()))
    target = ROOT / "WhatShipped.html"
    target.write_text(embed(shell.read_text(), reports))
    print(target.name, reports[0]["mode"], len(reports[0]["cards"]), "updates")


if __name__ == "__main__":
    main()
