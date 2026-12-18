"""Collect metadata for a small public project. Never fetch or run repository code."""

import re
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, time, timedelta
from zoneinfo import ZoneInfo

from . import store
from .context import collect_context
from .repository import identify, project_plan
from .source import GitHub, clean, utc


def commit_record(row):
    message = clean(row["commit"]["message"], 1400)
    return dict(
        sha=row["sha"],
        title=message.split("\n")[0][:180],
        message=message,
        at=row["commit"]["committer"]["date"],
        # Free-form Git display names can coincide with someone else's login.
        author=(row.get("author") or {}).get("login") or "[unlinked]",
        githubLinked=bool((row.get("author") or {}).get("login")),
        parents=[p["sha"] for p in row.get("parents", [])],
        url=row["html_url"],
    )


def milestone(row):
    return f"GH-{row['milestone']['number']}" if row.get("milestone") else ""


def details(api, row):
    n = row["number"]
    commits = [commit_record(c) for c in api.pages(f"/pulls/{n}/commits")]
    reviews = [
        dict(
            id=r["id"],
            author=(r["user"] or {}).get("login"),
            at=r.get("submitted_at"),
            state=r["state"],
            text=clean(r.get("body"), 480),
            url=r["html_url"],
        )
        for r in api.pages(f"/pulls/{n}/reviews")
        if r.get("submitted_at")
    ]
    return dict(
        number=n,
        id=f"p{n}",
        title=clean(row["title"], 200),
        body=clean(row.get("body"), 1400),
        url=row["html_url"],
        author=(row.get("user") or {}).get("login", "[unlinked]"),
        base=row["base"]["ref"],
        branch=row["head"]["ref"],
        head=row["head"]["sha"],
        created=row["created_at"],
        updated=row["updated_at"],
        closed=row["closed_at"],
        merged=row["merged_at"],
        result=row["merge_commit_sha"] if row["merged_at"] else None,
        assigned=milestone(row),
        state="merged"
        if row["merged_at"]
        else "closed"
        if row["state"] == "closed"
        else "draft"
        if row["draft"]
        else "open",
        commits=commits,
        reviews=reviews,
    )


def references(text, name):
    # Bind only local references. A bare branch number is ambiguous.
    hashes = re.findall(r"(?<![\w./-])#([1-9]\d{0,8})\b", text)
    scoped = re.findall(
        r"(?<![\w.-])" + re.escape(name) + r"(?:#|/issues/)([1-9]\d{0,8})\b", text, re.I
    )
    branch = re.findall(
        r"(?:^|/)(?:issue|fixes|closes)[/-](\d{1,9})(?:[-/]|$)", text, re.M | re.I
    )
    return {int(n) for n in hashes + scoped + branch}


def connect(p, name, tickets, goals):
    text = "\n".join(
        [p["title"], p["branch"], p["body"]] + [c["message"] for c in p["commits"]]
    )
    tags = {
        k.lower(): clean(v.strip(), 80)
        for k, v in re.findall(r"^(Work|Capability|Goal):[ \t]*(.+)$", text, re.M)
    }
    links = references(text, name)
    if tags.get("work"):
        pattern = r"(?<![\w-])" + re.escape(tags["work"]) + r"(?![\w-])"
        links.update(
            n for n, i in tickets.items() if re.search(pattern, i["title"], re.I)
        )
    p["issues"] = sorted(links.intersection(tickets))
    p["tags"] = tags
    targets = {tickets[n]["goal"] for n in p["issues"]} | {
        p["assigned"],
        tags.get("goal", ""),
    }
    p["goals"] = sorted(targets.intersection(goals))


def direct_commits(api, commits, prs, last, branch, full):
    """Walk first parents. Resolve rebased PR commits before counting a direct change."""
    linked = {p["result"] for p in prs if p["merged"] and p["base"] == branch}
    linked.update(
        c["sha"]
        for p in prs
        if p["merged"] and p["base"] == branch
        for c in p["commits"]
    )
    prior = {
        c["sha"]: c
        for c in (last or {}).get("mainline", [])
        if not full and last["branch"] == branch
    }

    def classify(c):
        sha = c["sha"]
        if sha in linked:
            return False
        if sha in prior:
            return prior[sha]["direct"]
        return not any(
            p["merged_at"] and p["base"]["ref"] == branch
            for p in api.pages("/commits/" + sha + "/pulls")
        )

    with ThreadPoolExecutor(5) as pool:
        for c, unlinked in zip(commits, pool.map(classify, commits)):
            c.update(id="c" + c["sha"], direct=unlinked)


def branch_work(db, api, repo, refs, default, main_shas, pulls, since, full):
    """Keep branch-only SHAs once, even on stacked or identically named work."""
    # All default-branch ancestors, not just the first-parent delivery list.
    known = set(main_shas)
    known.update(c["sha"] for p in pulls for c in p["commits"])
    known.update(p["result"] for p in pulls if p["result"])
    tips = {}
    for name, head in sorted(refs.items()):
        if name != default and head not in main_shas:
            tips.setdefault(head, []).append(name)

    # A pinned tip has immutable ancestry. Recheck membership against the
    # latest mainline and PR inventory even when the branch didn't move.
    def read_tip(head):
        rows = []
        try:
            for row in api.pages("/commits", sha=head, since=since):
                rows.append(commit_record(row))
                if len(rows) > 1000:
                    return None
        except (RuntimeError, ValueError, KeyError, TypeError):
            return None
        return rows

    found, gaps = {}, []
    with ThreadPoolExecutor(4) as pool:
        jobs = {}
        for head in tips:
            key = f"branch/{repo}/{since}/{head}"
            cached = None if full else store.get(db, key)
            jobs[head] = (
                key,
                cached,
                pool.submit(read_tip, head) if cached is None else None,
            )
        for head, (key, cached, job) in jobs.items():
            rows = job.result() if job else cached
            if rows is None:
                gaps.extend(tips[head])
                continue
            if job:
                with db:
                    store.put(db, key, rows)
            for c in rows:
                if c["sha"] in known or c["at"] < since:
                    continue
                item = found.setdefault(c["sha"], dict(c, branches=[]))
                item["branches"].extend(tips[head])
    return sorted(found.values(), key=lambda c: (c["at"], c["sha"]), reverse=True), gaps


def collect(db, config, phase=lambda _: None, *, api=None, full=False, account=None):
    api = api or (GitHub(config, token=account.token) if account else GitHub(config))
    name = config["project"]
    info = identify(name, api)
    branch = info["default_branch"]
    zone = ZoneInfo(config["timezone"])
    now = utc()
    today = datetime.fromisoformat(now).astimezone(zone).date()
    start = today - timedelta(days=28 + today.weekday())
    since = (
        datetime.combine(start, time.min, zone)
        .astimezone(ZoneInfo("UTC"))
        .strftime("%Y-%m-%dT%H:%M:%SZ")
    )
    last = store.snapshot(db, name)
    old = {p["number"]: p for p in last["prs"]} if last else {}
    phase("Reading GitHub activity")

    def recent(route):
        found = {}
        for row in api.pages(route, state="all", sort="updated", direction="desc"):
            if row["updated_at"] < since:
                break
            found[row["number"]] = row
            if len(found) > 500:
                raise RuntimeError(
                    "GitHub project exceeds the demo's five-week activity limit."
                )
        for row in api.pages(route, state="open"):
            found[row["number"]] = row
            if len(found) > 500:
                raise RuntimeError("GitHub project exceeds the demo's open-work limit.")
        return found

    with ThreadPoolExecutor(6) as pool:

        def pages(route, **args):
            return list(api.pages(route, **args))

        pulls = pool.submit(recent, "/pulls")
        tasks = pool.submit(recent, "/issues")
        goals = pool.submit(pages, "/milestones", state="all")
        branches = pool.submit(pages, "/branches")
        identity = pool.submit(api.get, "/user")
        research = pool.submit(collect_context, api, since)
        refs = {b["name"]: b["commit"]["sha"] for b in branches.result()}
        head = refs.get(branch, "")
        if refs and not head:
            raise RuntimeError("GitHub default branch unavailable. Retry sync.")
        history = (
            pool.submit(pages, "/commits", sha=head, since=since) if head else None
        )
        plan = project_plan(api, info, head, goals.result())
        prs, jobs = [], []
        for n, row in pulls.result().items():
            previous = old.get(n)
            if (
                not full
                and previous
                and previous["updated"] == row["updated_at"]
                and previous["head"] == row["head"]["sha"]
                and previous["merged"] == row["merged_at"]
                and previous["state"] == "merged"
                and all("githubLinked" in c for c in previous["commits"])
            ):
                prs.append(previous)
            else:
                jobs.append(pool.submit(details, api, row))
        phase("Matching issues and milestones")
        prs.extend(f.result() for f in jobs)
        prs.sort(key=lambda p: -p["number"])
        tickets = {
            n: dict(
                number=n,
                title=clean(i["title"], 220),
                body=clean(i.get("body"), 500),
                url=i["html_url"],
                state=i["state"],
                created=i["created_at"],
                updated=i["updated_at"],
                closed=i["closed_at"],
                goal=milestone(i),
                assignees=[a["login"] for a in i.get("assignees", [])],
            )
            for n, i in tasks.result().items()
            if "pull_request" not in i
        }
        if history:
            lookup = {r["sha"]: commit_record(r) for r in history.result()}
        else:
            lookup = {}
        try:
            profile = identity.result()
            if account and (
                profile["id"] != account.id or profile["login"] != account.login
            ):
                raise RuntimeError("GitHub identity changed. Sign in again.")
            viewer = profile["login"]
        except RuntimeError:
            if account:
                raise
            viewer = ""
    valid = {m["id"] for m in plan["milestones"]}
    for p in prs:
        connect(p, name, tickets, valid)
    phase("Reading work on branches")
    unassigned, gaps = branch_work(
        db, api, name, refs, branch, lookup, prs, since, full
    )
    first = []
    sha = head
    while sha in lookup:
        c = lookup.pop(sha)
        first.append(c)
        sha = next(iter(c["parents"]), None)
    if len(first) > 500:
        raise RuntimeError("GitHub project exceeds the demo's five-week commit limit.")
    direct_commits(api, first, prs, last, branch, full)
    return dict(
        format=3,
        repo=name,
        viewer=viewer,
        branch=branch,
        head=head,
        branches=refs,
        branchCommits=unassigned,
        branchGaps=gaps,
        zone=config["timezone"],
        start=str(start),
        asOf=utc(),
        prs=prs,
        issues=list(tickets.values()),
        mainline=first,
        goal=plan,
        research=research.result(),
        updated=[
            p["number"]
            for p in prs
            if old.get(p["number"], {}).get("updated") != p["updated"]
        ],
    )
