"""Build a read-only tool catalog from a *projected* report, never a GitHub token."""

from collections import defaultdict
import re
from datetime import datetime
from pathlib import Path
from typing import Literal
from zoneinfo import ZoneInfo

from .periods import calendar
from .source import digest

Audience = Literal["engineer", "engineering-manager", "product-manager"]
ROLES = {
    "engineer": "Engineer",
    "engineering-manager": "Engineering manager",
    "product-manager": "Product manager",
}
SKILLS = Path(__file__).resolve().parents[1] / "skills"


def role(scope, audience=None):
    selected = audience or ("engineering-manager" if scope == "all" else "engineer")
    if selected not in ROLES:
        raise ValueError("Unknown report audience")
    return selected


def partition(scope, audience=None):
    """Default presentations retain their original archive and rating identities."""
    chosen = role(scope, audience)
    return scope if chosen == role(scope) else f"{scope}:{chosen}"


def selection(view):
    return digest(
        [view[k] for k in ("repo", "period", "scope", "contributor", "audience")]
    )


def instructions(audience):
    names = [
        role("all", audience) + "-report",
        "milestone-analysis",
        "evidence-verification",
    ]
    blocks = []
    for name in names:
        content = (SKILLS / name / "SKILL.md").read_text(encoding="utf-8")
        _, header, body = content.split("---", 2)
        if f"name: {name}" not in header.splitlines() or not body.strip():
            raise ValueError("Invalid application skill")
        blocks.append(body.strip())
    return names, "\n\n".join(blocks)


def catalog(view, items, extra):
    """Return dated, per-item facts. Keep unaccepted suggestions and private plans out."""
    scope = view["scope"]
    personal = scope != "all"
    subject = view["viewer"] if scope == "mine" else view["contributor"]
    _, start, end = calendar(view["period"])
    zone = ZoneInfo(view["zone"])
    as_of = datetime.fromisoformat(view["asOf"])

    def in_window(stamp):
        at = datetime.fromisoformat(stamp)
        return at <= as_of and start <= at.astimezone(zone).date() <= end

    def known(stamp):
        at = datetime.fromisoformat(stamp)
        return at <= as_of and at.astimezone(zone).date() <= end

    def title(event):
        return re.sub(r"^#\d+ · ", "", event["title"])[:170]

    events = defaultdict(list)
    for event in view["events"]:
        if in_window(event["at"]) and (not personal or event["author"] == subject):
            events[event["id"]].append(event)
    pulls = {p["id"]: p for p in view["prs"]}
    tickets = view["issues"]
    plans = {m["id"]: m for m in view["milestones"] if m["state"] != "local"}
    by_number, by_sha = defaultdict(list), defaultdict(list)
    for r in extra.get("records", []):
        if not in_window(r["at"]):
            continue
        if r.get("sha"):
            by_sha[r["sha"]].append(r)
        elif not personal or r.get("author") == subject:
            by_number[r["number"]].append(r)

    result = {}
    for row in items:
        ids = row["ids"]
        num = row["number"]
        activity = [e for k in ids for e in events[k]]
        if not activity:
            raise ValueError("Missing scoped activity")
        # The correction follows the same dated facts through future syncs.
        row["fingerprint"] = digest(
            [
                sorted(ids),
                row["stage"],
                sorted(
                    (e["kind"], e["author"], e["at"], e["url"], e["title"])
                    for e in activity
                ),
            ]
        )
        pr_rows = [pulls[k] for k in ids if k in pulls]
        facts = defaultdict(list)

        def add(section, prefix, label, url, **fields):
            suffix = "" if prefix == "A" else "." + str(len(facts[section]) + 1)
            facts[section].append(
                dict(ref=f"{prefix}{num}{suffix}", label=label, url=url, **fields)
            )

        # Keep each item's own action separate from the surrounding ticket.
        primary = (
            [e for e in activity if e["kind"] in ("merged", "direct")]
            if row["stage"] == "landed"
            else [
                e
                for e in activity
                if e["kind"] in ("opened", "prCommit", "branchCommit", "otherBase")
            ]
        )
        if not primary:
            primary = activity
        sample = primary[0]

        def label(e):
            key = e["id"]
            anchor = "PR #" + key[1:] if key.startswith("p") else key[1:9]
            action = {
                "prCommit": "commit",
                "branchCommit": "branch",
                "otherBase": "other base",
            }.get(e["kind"], e["kind"])
            if e.get("sha") and key.startswith("p"):
                anchor += " · " + e["sha"][:7]
            return f"{anchor} · {action} · {e['day']}"

        links = {e["url"]: label(e) for e in primary[:12]}
        links.pop(sample["url"], None)
        add(
            "activity",
            "A",
            label(sample),
            sample["url"],
            related=[dict(url=url, label=name) for url, name in links.items()],
            stage=row["stage"],
            actions=[
                dict(kind=e["kind"], day=e["day"], title=title(e), author=e["author"])
                for e in primary[:12]
            ],
            total=len(primary),
        )
        if not personal:
            for p in pr_rows[:4]:
                if p.get("body") and known(p["updated"]):
                    add(
                        "activity",
                        "P",
                        "PR #" + str(p["number"]),
                        p["url"],
                        excerpt=p["body"][:340],
                    )
        for e in [e for e in activity if e["kind"] in ("prCommit", "review")][:6]:
            add(
                "activity",
                "C",
                e.get("sha", "")[:8] or "Review",
                e["url"],
                kind=e["kind"],
                day=e["day"],
                title=title(e),
                author=e["author"],
            )
        related = [t for t in tickets if set(ids).intersection(t["prs"])]
        for t in related[:6]:
            # A title or a mention describes intent, never a release.
            add(
                "tickets",
                "T",
                "Issue #" + str(t["number"]),
                t["url"],
                title=t["title"],
                intent=t.get("body", "")[:280]
                if not personal and known(t.get("updated", t["created"]))
                else "",
                state=t["state"],
            )
        for m in [plans[k] for k in row["milestones"] if k in plans][:4]:
            add(
                "plan",
                "M",
                m["id"],
                m["source"],
                name=m["name"],
                criterion=m["criterion"],
            )
        discussions = []
        for p in pr_rows:
            discussions.extend(by_number[p["number"]])
            for v in p["reviews"]:
                if (
                    v.get("text")
                    and in_window(v["at"])
                    and (not personal or v["author"] == subject)
                ):
                    discussions.append(dict(v, kind="review", number=p["number"]))
        for t in related[:6]:
            discussions.extend(by_number[t["number"]])
        for r in sorted(discussions, key=lambda a: a["at"], reverse=True)[:6]:
            if r.get("url"):
                add(
                    "discussion",
                    "D",
                    f"{r['kind']} · #{r['number']}",
                    r["url"],
                    kind=r["kind"],
                    author=r["author"],
                    at=r["at"],
                    text=r["text"][:320],
                )
        # Associate CI and production observations only with the exact integrated SHA.
        shas = {p["result"] for p in pr_rows if p["result"]} | {
            k[1:] for k in ids if k.startswith("c")
        }
        if row["stage"] == "landed":
            for sha in sorted(shas):
                seen = set()
                for r in by_sha[sha]:
                    key = (r["kind"], r["text"])
                    if key in seen or len(facts["delivery"]) >= 6:
                        continue
                    seen.add(key)
                    add(
                        "delivery",
                        "R",
                        f"{r['text']} · {r['state']} · {sha[:8]}",
                        r["url"],
                        kind=r["kind"],
                        state=r["state"],
                        at=r["at"],
                    )
        result[num] = {k: v for k, v in facts.items() if v}
    return result
