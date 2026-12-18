"""One projection for the dashboard and its Markdown export."""

from collections import Counter, defaultdict
from datetime import datetime, timedelta
from statistics import median
from zoneinfo import ZoneInfo

from . import edition, store, evidence as sources
from .contributions import technical_brief
from .delivery import local, monday, raw_groups, summarize, work
from .periods import calendar, span


def outcomes(groups, milestones):
    """Consolidate complementary changes only where all share an accepted milestone."""
    membership = {}
    for m in milestones:
        for k in m["merged"] + m.get("direct", []):
            # A local plan must not replace an explicit upstream association.
            membership.setdefault(k, m)
    result = {}
    for i, g in enumerate(groups):
        parent = membership.get(g["ids"][0])
        rollup = parent and all(membership.get(k) == parent for k in g["ids"])
        row = result.setdefault(
            parent["id"] if rollup else i,
            dict(
                title=parent["name"] if rollup else g["title"],
                milestone=parent["id"] if rollup else "",
                ids=[],
                parts=[],
            ),
        )
        row["ids"].extend(g["ids"])
        row["parts"].append(g)
    return sorted(result.values(), key=lambda row: not bool(row["milestone"]))


def participation(r):
    """Map shared PR commits once per SHA. Reviews never transfer PR ownership."""
    seen = {c["sha"] for c in r["mainline"] if c["direct"]}
    for p in r["prs"]:
        for c in p["commits"]:
            if c["sha"] in seen or c["at"] > r["asOf"]:
                continue
            seen.add(c["sha"])
            yield dict(
                day=str(local(c["at"], r["zone"])),
                id=p["id"],
                kind="prCommit",
                sha=c["sha"],
                title=f"#{p['number']} · {c['title']}",
                author=c["author"],
                url=c["url"],
                at=c["at"],
            )

    for c in r.get("branchCommits", []):
        if c["sha"] in seen or c["at"] > r["asOf"]:
            continue
        seen.add(c["sha"])
        yield dict(
            day=str(local(c["at"], r["zone"])),
            id="b" + c["sha"],
            kind="branchCommit",
            branches=c["branches"],
            sha=c["sha"],
            title=c["title"],
            author=c["author"],
            url=c["url"],
            at=c["at"],
        )


def roster(r, commits, included):
    """Keep the same choices on quiet days. Counts follow the selected period."""
    names = {p["author"] for p in r["prs"]}
    names.update(c["author"] for c in r["mainline"])
    counts = defaultdict(Counter)
    for e in r["events"] + commits:
        login = e["author"]
        names.add(login)
        if included(e["at"]):
            counts[login][e["kind"]] += 1
    rows = []
    for name in names:
        if not name or name == "[unlinked]":
            continue
        c = counts[name]
        rows.append(
            dict(
                login=name,
                changes=c["merged"] + c["direct"],
                reviews=c["review"],
                commits=c["prCommit"],
                branchCommits=c["branchCommit"],
                opened=c["opened"],
            )
        )
    return sorted(
        rows,
        key=lambda x: (
            -x["changes"],
            -x["reviews"],
            -(x["commits"] + x["branchCommits"]),
            -x["opened"],
            x["login"].casefold(),
        ),
    )


def count(n, noun):
    return f"{n} {noun}" + ("" if n == 1 else "s")


def activity_label(counts):
    return " and ".join(
        count(counts[k], noun)
        for k, noun in (("prCommit", "commit"), ("review", "review"))
        if counts[k]
    )


def contribution_summary(subject, events):
    """Use the same scoped, SHA-deduplicated events as the picker."""
    counts = Counter(e["kind"] for e in events)
    ids = {e["id"] for e in events if e["kind"] in ("prCommit", "review")}
    text = (
        f"@{subject} contributed {activity_label(counts)} across {count(len(ids), 'PR')}."
        if ids
        else ""
    )
    if counts["branchCommit"]:
        line = count(counts["branchCommit"], "commit") + " on branches without a PR."
        text = (text + " " if text else f"@{subject} contributed ") + line
    return dict(prCommits=counts["prCommit"], participatingPrs=len(ids)), text


def selected_brief(r, period, scope, contributor, changes, total, db, model):
    # Reuse a snapshot brief only for exactly the same evidence set. Filtering
    # group IDs on a mixed-author summary would preserve another person's prose.
    if scope == "contributor":
        if contributor == r["viewer"]:
            scope = "mine"
        elif len(changes) == total:
            scope = "all"
    if scope != "contributor" or not changes:
        brief = r["briefs"].get(
            scope + period, dict(summary="", groups=[], receipts=[])
        )
        return {
            **brief,
            "receipts": [r["receipts"][i] for i in brief["receipts"]],
        }, False

    # Snapshot IDs are unique inside this account's database. GET and export
    # never call a provider. Only an explicit selection may populate the cache.
    key = f"contributor/{r['version']}/{period}/{contributor}"
    cached = store.get(db, key) if db is not None else None
    if cached:
        return cached, False
    if model is None:
        return dict(
            summary="", groups=raw_groups(changes), receipts=[], alerts=[]
        ), True
    result = summarize(db, model, r, period, changes, scope)
    if not result["alerts"]:
        with db:
            store.put(db, key, result)
    return result, False


def project(
    r,
    period=None,
    scope="all",
    contributor=None,
    *,
    db=None,
    model=None,
    editor=None,
    audience=None,
):
    zone = r["zone"]
    today = local(r["asOf"], zone)
    period = period or "weekly-" + monday(today)
    kind, start, end = calendar(period)
    if (
        (kind == "weekly" and start.weekday())
        or str(start) < r["start"]
        or start > today
    ):
        raise ValueError("Select an imported date and start weeks on Monday.")
    if scope == "mine" and not r["viewer"]:
        raise ValueError("Sign in with GitHub to use My work.")
    if scope not in ("all", "mine", "contributor") or (scope == "contributor") != (
        contributor is not None
    ):
        raise ValueError("Invalid contributor scope")
    cutoff = min(today, end)

    def day(at):
        return local(at, zone)

    def included(at):
        return at and start <= day(at) <= cutoff

    participation_events = list(participation(r))
    contributors = roster(r, participation_events, included)
    if scope == "contributor" and contributor not in {
        row["login"] for row in contributors
    }:
        raise ValueError("Unknown contributor")
    subject = r["viewer"] if scope == "mine" else contributor

    def visible(author):
        return subject is None or author == subject

    # One PR commit remains visible after merge in both team and personal views.
    # Replace legacy open-branch events instead of counting the same SHA twice.
    activity = [
        e
        for e in r["events"] + participation_events
        if visible(e["author"]) and e["kind"] != "branch"
    ]
    activity.sort(key=lambda e: e["at"], reverse=True)
    events = [e for e in activity if included(e["at"])]
    # A commit may predate its first PR. Keep the contribution on that
    # earlier day without moving the later PR opening back in time.
    future_pulls = {p["id"]: p for p in r["prs"] if day(p["created"]) > cutoff}
    events = [
        dict(
            e,
            branches=[future_pulls[e["id"]]["branch"]],
            title=e["title"].removeprefix("#" + e["id"][1:] + " · "),
        )
        if e["kind"] == "prCommit" and e["id"] in future_pulls
        else e
        for e in events
    ]
    changes = work(events)
    # PR openings and commit objects are separate import records. Never add
    # the corresponding merge event again when counting mainline outcomes.
    openings = [e for e in events if e["kind"] == "opened"]
    commits = [
        {k: c[k] for k in ("sha", "title", "at", "author", "url", "direct")}
        for c in r["mainline"]
        if included(c["at"]) and visible(c["author"])
    ]
    total = sum(included(e["at"]) for e in work(r["events"]))
    brief, needs_brief = selected_brief(
        r, period, scope, contributor, changes, total, db, model
    )
    technical, receipts, warnings, needs_technical = technical_brief(
        db, model, r, period, subject, events
    )
    prs = []
    author_prs = set()
    for p in r["prs"]:
        if day(p["created"]) > cutoff:
            continue
        after = p["closed"] and day(p["closed"]) > cutoff
        state = "open" if after else p["state"]
        if not visible(p["author"]) and not any(e["id"] == p["id"] for e in events):
            continue
        if state in ("closed", "merged") and not after and not included(p["closed"]):
            continue
        if visible(p["author"]):
            author_prs.add(p["id"])
        prs.append(
            dict(
                p,
                state=state,
                merged=None if after else p["merged"],
                result=None if after else p["result"],
                closed=None if after else p["closed"],
                commits=[c for c in p["commits"] if day(c["at"]) <= cutoff],
                reviews=[v for v in p["reviews"] if day(v["at"]) <= cutoff],
            )
        )
    merged = [
        p
        for p in prs
        if p["base"] == r["branch"] and p["merged"] and p["id"] in author_prs
    ]
    opened = [
        p for p in prs if p["state"] in ("draft", "open") and p["id"] in author_prs
    ]
    times = [
        (
            datetime.fromisoformat(p["merged"]) - datetime.fromisoformat(p["created"])
        ).total_seconds()
        for p in merged
    ]
    stats = dict(
        imported=len(openings) + len(commits),
        created=len(openings),
        commits=len(commits),
        changes=len(changes),
        merged=len(merged),
        direct=sum(e["kind"] == "direct" for e in changes),
        open=len(opened),
        seconds=median(times) if times else None,
        reviews=sum(e["kind"] == "review" for e in events),
    )
    activity_summary = ""
    if subject:
        participation_counts, activity_summary = contribution_summary(subject, events)
        stats.update(participation_counts)

    # An issue's milestone follows its accepted issue link. A separate PR
    # assignment or explicit goal tag stays independent of the issue.
    issue_goals = {
        f"#{i['number']}": i["goal"]
        for i in r["issues"]
        if i["goal"] and day(i["created"]) <= cutoff
    }
    linked = {}
    for p in prs:
        if p["id"] not in author_prs:
            continue
        accepted = {
            link["target"] for link in p["links"] if link["decision"] == "confirm"
        }
        explicit = {p["assigned"], p["tags"].get("goal")}
        accepted.update(
            link["target"]
            for link in p["links"]
            if link["decision"] == "linked"
            and (link["target"].startswith("#") or link["target"] in explicit)
        )
        veto = {link["target"] for link in p["links"] if link["decision"] == "reject"}
        inherited = {issue_goals[k] for k in accepted if k in issue_goals}
        linked[p["id"]] = accepted | (inherited - veto)
    tasks = []
    for i in r["issues"]:
        if day(i["created"]) > cutoff:
            continue
        matching = [p for p in prs if "#" + str(i["number"]) in linked.get(p["id"], [])]
        closed = i["closed"] and day(i["closed"]) <= cutoff
        if not matching and (
            closed
            and not included(i["closed"])
            or subject is not None
            and subject not in i["assignees"]
        ):
            continue
        landed = any(p in merged for p in matching)
        status = (
            ("Merged" if closed else "Merged · issue open")
            if landed
            else (
                "Closed · no merge in period"
                if closed
                else "In progress"
                if any(p in opened for p in matching)
                else "Planned"
            )
        )
        tasks.append(
            dict(
                i,
                state="closed" if closed else "open",
                status=status,
                prs=[p["id"] for p in matching],
            )
        )
    milestones = []
    for m in r["goal"]["milestones"] + r.get("localMilestones", []):
        ids = [p["id"] for p in merged if m["id"] in linked[p["id"]]]
        pending = [p["id"] for p in opened if m["id"] in linked[p["id"]]]
        direct = [e["id"] for e in changes if e["id"] in m.get("direct", [])]
        milestones.append(dict(m, merged=ids, pending=pending, direct=direct))
    # Use one classification for a change across both cadences. A daily
    # summary may describe the same change using different words.
    weekly = r["briefs"].get("allweekly-" + monday(start), {})
    categories = {
        k: g["category"]
        for g in weekly.get("groups", [])
        if not g.get("raw")
        for k in g["ids"]
    }
    by_category = defaultdict(list)
    groups = []
    for g in brief["groups"]:
        for k in g["ids"]:
            by_category[categories.get(k, g["category"])].append(k)
        types = {categories.get(k, g["category"]) for k in g["ids"]}
        groups.append(
            dict(g, category=next(iter(types)) if len(types) == 1 else "Mixed")
        )
    labels = {k: len(v) for k, v in by_category.items()}
    series = []
    first = start - timedelta(days=start.weekday())
    for offset in range(7):
        d = first + timedelta(days=offset)
        counts = Counter(e["kind"] for e in activity if e["day"] == str(d))
        series.append(
            dict(
                day=str(d),
                future=d > today,
                merged=counts["merged"],
                direct=counts["direct"],
                prCommits=counts["prCommit"],
                reviews=counts["review"],
                other=sum(counts.values()) - counts["merged"] - counts["direct"],
            )
        )
    pending_heads = {p["id"]: p for p in prs if p["state"] in ("draft", "open")}
    in_flight = {}
    for e in events:
        p = pending_heads.get(e["id"])
        if e.get("branches"):
            branches = e["branches"]
        elif p and e["kind"] in ("opened", "prCommit"):
            branches = [p["branch"]]
        else:
            continue
        key = (tuple(branches), p["id"] if p else None)
        row = in_flight.setdefault(
            key,
            dict(
                branches=branches,
                pr=p["id"] if p else None,
                state=p["state"] if p else "No PR",
                shas=[],
            ),
        )
        if e.get("sha"):
            row["shas"].append(e["sha"])
    view = dict(
        branchWork=list(in_flight.values()),
        repo=r["repo"],
        audience=sources.role(scope, audience),
        branch=r["branch"],
        viewer=r["viewer"],
        head=r["head"],
        version=r["version"],
        zone=zone,
        today=str(today),
        first=r["start"],
        period=period,
        span=span(period),
        scope=scope,
        contributor=contributor,
        contributors=contributors,
        needsBrief=needs_brief or needs_technical,
        asOf=r["asOf"],
        goal=r["goal"],
        milestones=milestones,
        issues=tasks,
        prs=prs,
        events=events,
        series=series,
        summary=brief["summary"] or " ".join(g["detail"] for g in technical[:3]),
        technicalContributions=technical,
        activitySummary=activity_summary,
        groups=groups,
        distribution=labels,
        stats=stats,
        teamChanges=total,
        importedCommits=commits,
        categoryIds=by_category,
        outcomes=outcomes(groups, milestones),
        openIds=[p["id"] for p in opened],
        planIds=[p["id"] for p in prs if p["id"] in author_prs],
        # Earlier snapshots kept only a global warning. A raw group marks
        # the selection that actually fell back, even in those snapshots.
        alerts=warnings
        + brief.get("alerts", r["alerts"] if any(g.get("raw") for g in groups) else []),
        receipts=brief["receipts"] + receipts,
        sync=dict(
            calls=r["calls"],
            tokens=r["tokens"],
            hits=r["hits"],
            finished=r["finished"],
            model=r["model"],
            updated=r["updated"],
            branches=r["branches"],
            branchCoverage="branchCommits" in r,
            branchGaps=r.get("branchGaps", []),
            totalPrs=len(r["prs"]),
            commits=len(r["mainline"]),
        ),
    )

    corrections = r.get("corrections", {}).get(sources.selection(view), {})
    view["edition"] = edition.build(
        view, db, editor, r.get("research", {}), corrections
    )
    doc = view["edition"]
    # An editorial request has one writer. Legacy standalone brief requests remain supported.
    if doc["ai"] or doc["agent"]["excluded"]:
        view["needsBrief"] = False
        view["summary"] = doc["overview"]
    if corrections:
        held = {
            i
            for item in view["edition"]["items"]
            if item.get("dispute")
            for i in item["ids"]
        }
        view["technicalContributions"] = [t for t in technical if t["id"] not in held]
    return view


def plain(value):
    """Treat untrusted repository and AI text as inline text in a shareable report."""
    import html

    value = html.escape(" ".join(value.split()), quote=False)
    for char in ("\\", "[", "]", "*", "`", "|"):
        value = value.replace(char, "\\" + char)
    return value


def markdown(view):
    stats = view["stats"]
    scope = view["viewer"] if view["scope"] == "mine" else "All contributors"
    if view["scope"] == "contributor":
        scope = "Contributor · @" + plain(view["contributor"])

    participation_by_pr = defaultdict(list)
    if view["activitySummary"]:
        for e in view["events"]:
            if e["kind"] in ("prCommit", "review"):
                participation_by_pr[e["id"]].append(e)
    doc = view["edition"]

    def references(rows):
        return " ".join(f"[{plain(v['label'])}]({v['url']})" for v in rows)

    if view.get("audience"):
        scope += " · " + sources.ROLES[view["audience"]] + " perspective"
    daily = view["period"].startswith("daily")
    cadence = "Daily" if daily else "Weekly"
    peak = doc["labels"][doc["peak"]] if doc["peak"] is not None else "—"
    lines = [
        f"# {view['repo']} {cadence} Update",
        f"{view['span']} · {scope} · {view['zone']} · As of {view['asOf']}",
        "",
        "**DeepSeek summary**" if doc["ai"] else "**Activity summary**",
        "",
        plain(doc["overview"]) + " " + references(doc.get("overviewCitations", [])),
        "",
        " · ".join(
            [
                count(doc["commits"], "commit"),
                count(doc["prs"], "PR") + " with activity",
                count(stats["merged"], "merged PR"),
                count(stats["created"], "PR opening"),
                count(stats["direct"], "direct commit"),
                count(stats["open"], "open PR") + " at cutoff",
            ]
        ),
        "",
        f"| Peak {'hour' if daily else 'day'} | Focus | Events | Contributors |",
        "| --- | --- | ---: | ---: |",
        f"| {peak} | {doc['focus'] or '—'} | {doc['events']} | {len(doc['people'])} |",
        "",
        "## Activity · " + ("24 hours" if daily else "7 days"),
        "",
    ]
    for i in range(0, len(doc["bins"]), 6 if daily else 7):
        width = 6 if daily else 7
        labels = doc["labels"][i : i + width]
        values = [
            f"**{n}**" if i + j == doc["peak"] else str(n)
            for j, n in enumerate(doc["bins"][i : i + width])
        ]
        lines.extend(
            [
                "| " + " | ".join(labels) + " |",
                "| ---: " * len(labels) + "|",
                "| " + " | ".join(values) + " |",
                "",
            ]
        )
    lines.extend(["## Work distribution", ""])
    if doc["items"]:
        lines.extend(
            [
                count(len(doc["items"]), "work item")
                + " including active PRs. Related mainline changes count once per group.",
                "",
                "| Category | Items | Share |",
                "| --- | ---: | ---: |",
            ]
        )
        lines.extend(
            f"| {d['name']} | {d['count']} | {d['percent']}% |"
            for d in doc["distribution"]
        )
    else:
        lines.append("No work items to classify.")
    goals = {m["id"]: plain(m["name"]) for m in view["milestones"]}
    for section, heading in doc["headings"].items():
        rows = [item for item in doc["items"] if item["section"] == section]
        if not rows:
            continue
        lines.extend(["", "## " + heading, ""])
        for row in rows:
            detail = plain(row["detail"] or row["title"])
            lines.append(
                f"- **{plain(row['title'])}**"
                + (f" — {detail}" if row["detail"] else "")
            )
            facts = [
                references(row.get("citations", [])),
                references(row.get("checks", [])),
            ]
            facts = [f for f in facts if f]
            if row["commits"]:
                people = ", ".join("@" + plain(who) for who in row["commitAuthors"])
                facts.append(
                    count(row["commits"], "commit")
                    + (f" by {people}" if people else "")
                )
            for ref in row["sources"]:
                label = f"[{ref['label']}]({ref['url']}) · {ref['state']}"
                if ref["openedBy"]:
                    label += " · opened by @" + plain(ref["openedBy"])
                if ref["elapsed"]:
                    label += f" (open to merge {ref['elapsed']})"
                facts.append(label)
            facts.extend(goals[m] for m in row["milestones"])
            lines.append("  - " + " · ".join(facts))
    if view.get("branchWork"):
        lines.extend(["", "## Active branches", ""])
        for b in view["branchWork"]:
            names = ", ".join(plain(name) for name in b["branches"])
            pr = " · #" + b["pr"][1:] if b["pr"] else ""
            lines.append(
                f"- {names}{pr} · {b['state']} · {count(len(b['shas']), 'commit')} in this period"
            )
    if view["sync"].get("branchGaps"):
        lines.extend(
            [
                "",
                "Incomplete branch coverage · "
                + ", ".join(plain(n) for n in view["sync"]["branchGaps"]),
            ]
        )
    if participation_by_pr:
        lines.extend(["", "## Contributions by PR", "", plain(view["activitySummary"])])
        pulls = {p["id"]: p for p in view["prs"]}
        for identifier, entries in participation_by_pr.items():
            p = pulls.get(identifier)
            label = "#" + identifier[1:]
            heading = (
                f"{label} {plain(p['title'])} · {p['state']} · opened by @{plain(p['author'])}"
                if p
                else label
            )
            breakdown = activity_label(Counter(e["kind"] for e in entries))
            lines.extend(["", f"### {heading} · {breakdown}"])
            for group in view["technicalContributions"]:
                if group["id"] == identifier:
                    refs = ", ".join(sha[:8] for sha in group["shas"])
                    lines.append(f"- **AI** · {plain(group['detail'])} ({refs})")
            for e in entries:
                kind = "Commit" if e["kind"] == "prCommit" else "Review"
                title = e["title"].removeprefix(label + " · ")
                if e["kind"] == "prCommit":
                    title = e["sha"][:8] + " · " + title
                lines.append(f"- {e['day']} · {kind} · [{plain(title)}]({e['url']})")
    evidence = {e["id"]: e for e in work(view["events"])}
    lines.extend(["", "## Planned vs shipped", plain(view["goal"]["objective"])])
    for m in view["milestones"]:
        name = plain(m["name"])
        label = (
            f"{name} (local)" if m["state"] == "local" else f"[{name}]({m['source']})"
        )
        lines.append(
            f"- {label} · {count(len(m['merged']), 'merged PR')} · {len(m['pending'])} open"
        )
        for identifier in m["direct"]:
            lines.append(f"  - [{identifier[1:9]}]({evidence[identifier]['url']})")
    for t in view["issues"]:
        lines.append(
            f"- [{plain(t['title'])}]({t['url']}) · {t['status']} "
            + ", ".join("#" + k[1:] for k in t["prs"])
        )
    if view["openIds"]:
        lines.extend(["", "## Open pull requests"])
    for p in view["prs"]:
        if p["id"] in view["openIds"]:
            lines.append(
                f"- [#{p['number']} {plain(p['title'])}]({p['url']}) · {p['state']}"
            )
    other = [
        e
        for e in view["events"]
        if e["kind"] not in ("merged", "direct", "branchCommit")
        and not (participation_by_pr and e["kind"] in ("prCommit", "review"))
    ]
    if other:
        lines.extend(["", "## Other activity"])
    for e in other:
        label = "PR commit" if e["kind"] == "prCommit" else e["kind"]
        moment = datetime.fromisoformat(e["at"]).astimezone(ZoneInfo(view["zone"]))
        lines.append(
            f"- {moment:%b %d %H:%M} · {label} · {plain(e['author'])} · [{plain(e['title'])}]({e['url']})"
        )
    lines.extend(
        [
            "",
            "## Summary",
            "",
            plain(doc["closing"]) + " " + references(doc.get("closingCitations", [])),
            "",
            "**Contributors** · "
            + (
                ", ".join(
                    f"[@{plain(who)}](https://github.com/{who})"
                    for who in doc["people"]
                )
                or "No linked contributors"
            ),
            "",
            "Merge status does not establish production availability.",
            "",
            "Was this report useful? Give feedback in WhatShipped.",
        ]
    )
    return "\n".join(lines)
