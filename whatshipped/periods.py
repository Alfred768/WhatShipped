"""Calendar boundaries and editorial policies. Never infer work from a period key."""
from collections import Counter
from datetime import date, datetime, timedelta
from pathlib import Path
import re
from zoneinfo import ZoneInfo

UPSTREAM = Path(__file__).parent / "upstream"
WEEKLY = (UPSTREAM / "gitreflect-weekly.md").read_text(encoding="utf8")
DAILY = (UPSTREAM / "gitday-daily.md").read_text(encoding="utf8")
CLUSTER_HOURS = int(re.search(r"≤(\d+) hours", WEEKLY).group(1))
WEEKLY_LIMIT = int(re.search(r"1–(\d+) high-level", WEEKLY).group(1))


def calendar(key):
    kind, stamp = key.split("-", 1)
    start = date.fromisoformat(stamp)
    if kind not in ("weekly", "daily"):
        raise ValueError("Invalid report cadence")
    end = start + timedelta(days=6 if kind == "weekly" else 0)
    return kind, start, end


def span(key):
    kind, a, b = calendar(key)
    if kind == "daily":
        return f"{a:%b} {a.day}, {a.year}"
    left = f"{a:%b} {a.day}" + (f", {a.year}" if a.year != b.year else "")
    right = (f"{b:%b} " if a.month != b.month else "") + f"{b.day}, {b.year}"
    return f"{left}–{right}"


def days(key, changes, zone):
    _, start, end = calendar(key)
    local = ZoneInfo(zone)
    bins = Counter(datetime.fromisoformat(p["merged"].replace("Z", "+00:00")).astimezone(local).date()
                   for p in changes)
    if any(day < start or day > end for day in bins):
        raise ValueError("Merge outside reporting period")
    return [{"date": d.isoformat(), "count": bins[d]}
            for d in (start + timedelta(days=i) for i in range((end-start).days+1))]


def policy(kind):
    if kind == "weekly":
        return "Editorial reference for grouped weekly outcomes (gitreflect).\n" + WEEKLY
    return "Editorial reference for concise daily work (gitday).\n" + DAILY


def highlights(data):
    cards = [c for c in data["cards"] if not c.get("qualification")]
    # Rank multi-PR capabilities ahead of isolated changes. Every fact is still in the evidence section.
    if data["period"].startswith("weekly"):
        return sorted(cards, key=lambda c: -len(c["prs"]))[:WEEKLY_LIMIT]
    return sorted(cards, key=lambda c: min(c["prs"]))
