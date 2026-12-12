"""Read-only comparison of a saved reporting week with public GitHub evidence."""
from contextlib import closing
from sys import argv

from whatshipped import brief, store
from whatshipped.source import GitHub, assemble


def check(db, key):
    week = brief.view(db, key)
    cfg = week["config"]
    source = GitHub(cfg)
    reports = [week]
    for d in week["calendar"]:
        if d["count"]:
            day = brief.view(db, "daily-" + d["date"])
            by_date = {p["number"] for p in week["changes"]
                       if brief.stamp(p["merged"], cfg["timezone"]).date().isoformat() == d["date"]}
            if by_date != {p["number"] for p in day["changes"]}:
                raise ValueError("Weekly and daily PR membership differ")
            reports.append(day)
    fresh, patches, citations = {}, 0, set()
    for saved in week["changes"]:
        n = saved["number"]
        route = f"/pulls/{n}"
        data = assemble(cfg, source.get(route), list(source.pages(route + "/files")), [])
        if any(data[k] != saved[k] for k in ("sha", "merged", "repo", "number")):
            raise ValueError(f"Merge identity mismatch for #{n}")
        patches += len(data["patch_index"])
        fresh[n] = {s["id"]: s for s in data["clips"]}
    for report in reports:
        for card in report["cards"]:
            for fact in card["facts"]:
                for ref in fact["refs"]:
                    n = fact["pr"]
                    live = fresh[n].get(ref["id"])
                    if not live or any(ref.get(k) != v for k, v in live.items()):
                        raise ValueError(f"Unmatched citation on PR #{n}")
                    citations.add((n, ref["id"]))
    print(brief.title(week))
    print(f"Checked {len(reports)} reports, {patches} patches and {len(citations)} unique source lines.")
    for d in week["calendar"]:
        print(d["date"], d["count"])


if __name__ == "__main__":
    with closing(store.database()) as db:
        latest, = db.execute("SELECT MAX(period) FROM reports WHERE period LIKE 'weekly-%'").fetchone()
        if not latest:
            raise SystemExit("Sync a reporting week before verifying.")
        check(db, argv[1] if len(argv) > 1 else latest)
