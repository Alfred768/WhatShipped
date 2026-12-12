"""Repository selection and read-only, revision-pinned project context."""

import base64
import json
import re
from urllib.parse import quote

from .source import GitHub, clean


def repo_name(value):
    value = (
        value.strip()
        .removeprefix("https://github.com/")
        .rstrip("/")
        .removesuffix(".git")
    )
    if not re.fullmatch(
        r"[A-Za-z0-9][A-Za-z0-9-]{0,38}/[A-Za-z0-9_.-]{1,100}", value
    ) or value.split("/")[1] in {".", ".."}:
        raise ValueError("Enter a GitHub repository as owner/name.")
    return value


def identify(name, api=None):
    name = repo_name(name)
    api = api or GitHub({"project": name})
    info = api.get("")
    if info.get("visibility") != "public" or info.get("private"):
        raise ValueError("This demo only imports public GitHub repositories.")
    if info["full_name"].casefold() != name.casefold():
        raise ValueError("Repository renamed. Add its current GitHub name.")
    return info


def project_plan(api, info, head, milestones):
    base = "https://github.com/" + info["full_name"]
    goal = {
        "objective": clean(info.get("description") or info["full_name"], 360),
        "source": base,
        "file": "GitHub",
        "milestones": [],
    }
    for row in milestones:
        goal["milestones"].append(
            dict(
                id=f"GH-{row['number']}",
                name=clean(row["title"], 130),
                criterion=clean(row.get("description"), 300),
                source=row["html_url"],
                state=row["state"],
            )
        )
    if not head:
        return goal
    for path in ["objectives.json", "docs/GOALS.json"]:
        try:
            data = api.get("/contents/" + path, ref=head)
        except RuntimeError as exc:
            if str(exc).startswith("GitHub HTTP 404"):
                continue
            raise
        if not isinstance(data, dict) or data.get("size", 0) > 64000:
            continue
        try:
            doc = json.loads(base64.b64decode(data["content"]))
            if isinstance(doc, list):
                doc = {"milestones": doc}
            url = base + "/blob/" + quote(head) + "/" + path
            items = []
            seen = {m["id"] for m in goal["milestones"]}
            for m in doc["milestones"]:
                identifier = m["id"]
                if (
                    not re.fullmatch(r"[A-Za-z0-9_-]{1,32}", identifier)
                    or identifier in seen
                ):
                    continue
                items.append(
                    dict(
                        id=identifier,
                        name=clean(m["name"], 140),
                        criterion=clean(m.get("criterion"), 360),
                        source=url,
                        state="document",
                    )
                )
                seen.add(identifier)
            goal.update(
                file=path,
                source=url,
                objective=clean(doc.get("objective") or goal["objective"], 360),
            )
            goal["milestones"].extend(items)
            break
        except (KeyError, ValueError, TypeError, AttributeError):
            continue
    return goal
