"""Read WhatShipped's first-parent history. Never execute code from collected changes."""
import hashlib
import json
import os
import re
import sqlite3
import subprocess
from datetime import datetime, timezone, timedelta
from pathlib import Path
from urllib.request import Request, urlopen

ROOT = Path(__file__).resolve().parents[1]
STATE = ROOT / ".whatshipped"
REPO = os.getenv("WHATSHIPPED_GITHUB", "")
if REPO and not re.fullmatch(r"[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+", REPO):
    raise ValueError("Use the GitHub owner/repository name")


def now():
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat()


def digest(obj):
    return hashlib.sha256(json.dumps(obj, sort_keys=True).encode()).hexdigest()


def database(path=None):
    STATE.mkdir(exist_ok=True)
    db = sqlite3.connect(path or STATE / "report.sqlite", timeout=15)
    db.executescript("""
        CREATE TABLE IF NOT EXISTS evidence(key TEXT PRIMARY KEY, value TEXT);
        CREATE TABLE IF NOT EXISTS drafts(key TEXT PRIMARY KEY, value TEXT);
        CREATE TABLE IF NOT EXISTS reports(id TEXT PRIMARY KEY, created TEXT, payload TEXT);
        CREATE TABLE IF NOT EXISTS decisions(key TEXT PRIMARY KEY, action TEXT, updated TEXT);
        CREATE TABLE IF NOT EXISTS reviews(key TEXT, action TEXT, updated TEXT);
        CREATE TABLE IF NOT EXISTS sync(id TEXT PRIMARY KEY, revision TEXT, updated TEXT);
    """)
    return db


def git(*args):
    cmd = ["git"]
    if (STATE / "history").is_dir():
        cmd += ["--git-dir=" + str(STATE / "history"), "--work-tree=" + str(ROOT)]
    return subprocess.check_output(cmd + list(args), cwd=ROOT, text=True, errors="replace",
                                   stderr=subprocess.PIPE, timeout=25)


def at(sha, path):
    try:
        return git("show", sha + ":" + path)
    except subprocess.CalledProcessError:
        return ""


def github(path):
    headers = {"Accept": "application/vnd.github+json", "User-Agent": "WhatShipped"}
    if os.getenv("WHATSHIPPED_GITHUB_TOKEN"):
        headers["Authorization"] = "Bearer " + os.environ["WHATSHIPPED_GITHUB_TOKEN"]
    req = Request("https://api.github.com/repos/" + REPO + path, headers=headers)
    with urlopen(req, timeout=5) as response:
        return json.load(response)


def enrich(sha, cutoff):
    """Only associate PRs merged into main before the report cutoff."""
    pulls = github("/commits/" + sha + "/pulls")
    links = []
    for pr in pulls:
        merged = pr.get("merged_at")
        if not merged or pr["base"]["ref"] != "main" or merged[:10] > cutoff:
            continue
        links.append(dict(kind="Pull request", title=pr["title"], url=pr["html_url"],
                          author=pr["user"]["login"], number=pr["number"], at=merged))
        for num in sorted(set(re.findall(r"(?i)\b(?:closes|fixes|resolves)\s+#(\d+)", pr.get("body") or "")))[:3]:
            ticket = github("/issues/" + num)
            if ticket["updated_at"][:10] <= cutoff:
                links.append(dict(kind="Issue", title=ticket["title"], url=ticket["html_url"],
                                  number=int(num), at=ticket["updated_at"]))
    return links


def excerpts(sha, body):
    """Bound model context. Choose an actual added range, optionally near a named anchor."""
    lines = git("diff-tree", "--root", "--no-commit-id", "--no-ext-diff", "--no-renames",
                "-r", "-U0", "--first-parent", "-m", sha, "--", "backend", "web", "scripts",
                "tests", "docs", "README.md", "requirements.txt", "package.json").splitlines()
    options, path, cursor = [], None, 0
    for line in lines:
        if line.startswith("diff --git "):
            path = None
        if line.startswith("+++ b/"):
            path = line[6:]
        elif path and line.startswith("@@ "):
            match = re.search(r"\+(\d+)(?:,(\d+))?", line)
            if not match:
                continue
            cursor, length = int(match[1]), int(match[2] or 1)
            if length and path.endswith((".ts", ".tsx", ".py", ".css", ".md", ".json", ".mjs", ".txt")):
                options.append((path, cursor, length))
    anchors = re.findall(r"^Evidence: (.+?) \| (.+)$", body, re.M)
    result, used, cache = [], set(), {}
    def choose(path, start, count, anchor):
        if path not in cache:
            cache[path] = at(sha, path).splitlines()
        data = cache[path]
        first = start-1
        if anchor:
            found = next((pos for pos in range(first, min(first+count, len(data))) if anchor in data[pos]), None)
            if found is None:
                return
            first = found
        if (path, first) in used:
            return
        sample = data[first:min(first+14, start-1+count)]
        if not sample or not any(s.strip() for s in sample):
            return
        used.add((path, first))
        result.append(dict(path=path, start=first+1, end=first+len(sample),
                           text="\n".join(sample)[:2600], sha=sha,
                           url=("https://github.com/"+REPO+"/blob/"+sha+"/"+path+
                                "#L"+str(first+1)+"-L"+str(first+len(sample))) if REPO else ""))
    for file, anchor in anchors:
        for name, pos, count in options:
            if file == name:
                choose(name, pos, count, anchor)
    if not result:
        for path, start, count in sorted(options, key=lambda o:-o[2])[:2]:
            choose(path, start, count, None)
    return result[:4], sum(x[2] for x in options)


PUBLIC = "Alfred768/WhatShipped"


def archived_links(data, origin, cutoff):
    """Map authoring commits to reviewed squash merges with matching file blobs."""
    if origin["merged"][:10] > cutoff:
        return
    root = "https://github.com/" + PUBLIC
    data["origin"] = origin["sha"]
    for clip in data["clips"]:
        clip["url"] = (root + "/blob/" + origin["sha"] + "/" + clip["path"] +
                       "#L%d-L%d" % (clip["start"], clip["end"]))
    saved = [dict(kind="Pull request", number=origin["pr"], title=origin["title"],
                  author=origin["author"], at=origin["merged"], url=root+"/pull/"+str(origin["pr"])),
             dict(kind="Issue", number=origin["issue"], title=origin["issue_title"],
                  at=origin["opened"], url=root+"/issues/"+str(origin["issue"]))]
    known = {x["url"] for x in data["links"]}
    data["links"].extend(x for x in saved if x["url"] not in known and x["at"][:10] <= cutoff)


def collect(db, start, end, refresh=False):
    if end < start:
        raise ValueError("The end date precedes the start date.")
    # Reconcile the small first-parent log so a missed sync cannot hide work.
    log = git("log", "--first-parent", "--reverse", "--format=%H%x09%ct", "main")
    cutoff, baseline, changes, missing = None, None, [], []
    archive = ROOT / "data" / "origins.json"
    saved = json.loads(archive.read_text()) if archive.exists() and REPO in ("", PUBLIC) else []
    origins = {key:o for o in saved for key in (o["sha"], o["local"])}
    for row in log.splitlines():
        sha, timestamp = row.split("\t")
        when = datetime.fromtimestamp(int(timestamp), timezone.utc)
        date = when.date().isoformat()
        if date > end:
            continue
        cutoff = sha
        if date < start:
            baseline = sha
            continue
        key = digest(["evidence-v2", REPO, sha])
        record = db.execute("SELECT value FROM evidence WHERE key=?", (key,)).fetchone()
        if record:
            data = json.loads(record[0])
        else:
            author, subject, message = git("show", "-s", "--format=%an%x00%s%x00%b", sha).split("\0",2)
            def tag(name):
                m = re.search("^"+name+": (.+)$", message, re.M)
                return m.group(1).strip() if m else ""
            clips, lines = excerpts(sha, message)
            doc = at(sha, "docs/WORK.md")
            item = tag("Work")
            match = re.search(r"^## "+re.escape(item)+r" .+?(?=\n## |\Z)", doc, re.S | re.M) if item else None
            data = dict(id=sha[:12], sha=sha, date=when.isoformat(), subject=subject, author=author,
                        item=item, note=match.group(0).strip() if match else "",
                        goal=tag("Goal"), group=tag("Capability"), clips=clips,
                        lines=lines, links=[], context_only=tag("Context")=="yes" or not item and not message.strip() and subject.startswith("Record the owner's reporting requirements"))
            db.execute("INSERT OR REPLACE INTO evidence VALUES(?,?)", (key,json.dumps(data)))
        origin = origins.get(sha)
        if REPO and (refresh or not record) and not data["context_only"]:
            try:
                data["links"] = enrich(origin["sha"] if origin else sha,end)
                data.pop("incomplete",None)
                db.execute("INSERT OR REPLACE INTO evidence VALUES(?,?)", (key,json.dumps(data)))
            except (OSError, ValueError, KeyError):
                data["incomplete"] = True
                db.execute("INSERT OR REPLACE INTO evidence VALUES(?,?)", (key,json.dumps(data)))
        data["links"] = [x for x in data["links"] if x["at"][:10]<=end]
        if origin:
            archived_links(data, origin, end)
        if data.get("incomplete"):
            missing.append(sha[:8])
        if not data["context_only"]:
            changes.append(data)
    if cutoff:
        db.execute("INSERT OR REPLACE INTO sync VALUES(?,?,?)",("main",cutoff,now()))
    db.commit()
    def goals(ref):
        return json.loads(at(ref,"docs/GOALS.json") or "[]") if ref else []
    return dict(start=start,end=end,head=cutoff,base=baseline,changes=changes,
                goals=goals(cutoff),previous=goals(baseline),missing=missing,repo=REPO or PUBLIC)


def window():
    today = datetime.now(timezone.utc).date()
    return (today-timedelta(days=today.weekday())).isoformat(), today.isoformat()

