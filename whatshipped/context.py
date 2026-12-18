"""Bounded repository feeds for the research agent. No per-report GitHub calls."""

from concurrent.futures import ThreadPoolExecutor
from datetime import datetime
from urllib.parse import urlsplit

from .source import clean


def discussion_record(row, kind, number, at, text):
    return {
        "kind": kind,
        "number": number,
        "at": at,
        "text": clean(text, 480),
        "author": (row.get("user") or row.get("actor") or {}).get("login"),
        "url": row.get("html_url") or (row.get("issue") or {}).get("html_url"),
    }


def collect_context(api, since):
    """Keep the latest page per feed. Missing access must never invalidate a sync."""
    routes = {
        "conversation": (
            "/issues/comments",
            dict(since=since, sort="updated", direction="desc"),
        ),
        "review": (
            "/pulls/comments",
            dict(since=since, sort="updated", direction="desc"),
        ),
        "history": ("/issues/events", {}),
        "workflow": ("/actions/runs", dict(created=">=" + since[:10])),
        "deployment": ("/deployments", dict(environment="production")),
    }

    def fetch(kind):
        path, query = routes[kind]
        try:
            page = api.get(path, per_page=100, **query)
            rows = page["workflow_runs"] if kind == "workflow" else page
            if not isinstance(rows, list):
                raise ValueError
            records = []
            limited = len(rows) >= 100
            for row in rows:
                if kind in ("conversation", "review"):
                    parent = row[
                        "issue_url" if kind == "conversation" else "pull_request_url"
                    ]
                    n = int(urlsplit(parent).path.rsplit("/", 1)[1])
                    records.append(
                        discussion_record(
                            row, kind, n, row["updated_at"], row.get("body")
                        )
                    )
                elif kind == "history":
                    if row["event"] in {
                        "closed",
                        "reopened",
                        "milestoned",
                        "demilestoned",
                        "assigned",
                        "unassigned",
                    } and row.get("issue"):
                        records.append(
                            discussion_record(
                                row,
                                kind,
                                row["issue"]["number"],
                                row["created_at"],
                                row["event"],
                            )
                        )
                elif kind == "workflow":
                    records.append(
                        dict(
                            kind=kind,
                            at=row["updated_at"],
                            sha=row["head_sha"],
                            text=clean(row.get("name"), 100),
                            state=row.get("conclusion") or row["status"],
                            url=row["html_url"],
                        )
                    )
                else:
                    if row["created_at"] < since:
                        continue
                    if row["environment"].lower() != "production" or row.get(
                        "transient_environment"
                    ):
                        continue
                    if len(records) == 3:
                        limited = True
                        break
                    status = api.get(
                        f"/deployments/{int(row['id'])}/statuses", per_page=1
                    )
                    if status:
                        s = status[0]
                        if (
                            s.get("environment") or "production"
                        ).lower() != "production":
                            continue
                        records.append(
                            dict(
                                kind=kind,
                                at=s["created_at"],
                                sha=row["sha"],
                                state=s["state"],
                                text="Production deployment",
                                url=s["url"],
                            )
                        )
                    else:
                        records.append(
                            dict(
                                kind=kind,
                                at=row["created_at"],
                                sha=row["sha"],
                                state="unknown",
                                text="Production deployment",
                                url=row["url"],
                            )
                        )
            for record in records:
                if datetime.fromisoformat(record["at"]).tzinfo is None:
                    raise ValueError("Missing time zone")
            return [
                x for x in records if x["at"] >= since
            ], "limited" if limited else "available"
        except (RuntimeError, ValueError, TypeError, KeyError, OSError, AttributeError):
            return [], "unavailable"

    records, coverage = [], {}
    with ThreadPoolExecutor(4) as executor:
        for kind, (rows, state) in zip(routes, executor.map(fetch, routes)):
            records.extend(rows)
            coverage[kind] = state
    return dict(
        records=sorted(records, key=lambda x: x["at"], reverse=True), coverage=coverage
    )
