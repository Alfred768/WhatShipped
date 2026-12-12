"""GitHub owns PR identity. A local checkout is never the discovery mechanism."""
import hashlib
import json
import os
import re
import subprocess
import time
from .upstream import pr_agent_patch as patches
from datetime import datetime, timedelta, timezone
from urllib.error import HTTPError
from urllib.parse import urlencode
from urllib.request import Request, urlopen

SENSITIVE = re.compile(r"(^|/)(\.env(?:\.|$)|credentials|secrets?\.|id_rsa)|\.(pem|key|p12)$", re.I)
GENERATED = re.compile(r"(^|/)(dist|build|node_modules|vendor)/|\.min\.(js|css)$|(?:-lock\.json|\.lock|pnpm-lock.yaml)$")
SECRET = re.compile(r"(?:sk-|gh[pousr]_|github_pat_)[A-Za-z0-9_-]{12,}|-----BEGIN .*PRIVATE KEY-----")
CLOSES = re.compile(r"\b(?:close[sd]?|fix(?:e[sd])?|resolve[sd]?)\s+#(\d+)\b", re.I)
MAX_CHARS = 14000


def digest(value):
    return hashlib.sha256(json.dumps(value, sort_keys=True, ensure_ascii=False).encode()).hexdigest()


def utc():
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat().replace("+00:00", "Z")


def clean(value, limit=800):
    return SECRET.sub("[redacted]", value or "")[:limit]


def lines(patch):
    """Yield side, actual GitHub line number and text. Preserve both sides of deletions."""
    old = new = None
    for line in patches.split_diff_lines(patches.to_hunk_only_patch(patch)):
        m = patches.RE_HUNK_HEADER.match(line)
        if m:
            _, _, _, old, new = patches.extract_hunk_headers(m)
        elif old is not None and line:
            if line[0] == "+":
                yield "R", new, line[1:]
                new += 1
            elif line[0] == "-":
                yield "L", old, line[1:]
                old += 1
            elif line[0] == " ":
                old += 1
                new += 1


def evidence(files, link, expected, budget=MAX_CHARS):
    """Bound the prompt, keep stable line IDs and account for omitted files."""
    snippets, gaps = [], []
    if len(files) < expected:
        gaps.append(f"{expected-len(files)} files unavailable from GitHub")
    # A big generated file must not displace source, tests or project notes.
    for item in sorted(files, key=lambda f: (f["filename"].endswith((".md",".css",".json")), f["filename"])):
        path, patch = item["filename"], item.get("patch")
        if SECRET.search(path) or SENSITIVE.search(path) or GENERATED.search(path) or not patch:
            reason = "excluded" if patch else "no patch"
            gaps.append(clean(path, 180) + " · " + reason)
            continue
        if budget < 80:
            gaps.append(clean(path, 180) + " · budget")
            continue
        # Sample multiple hunks and multiple files rather than filling the window from one.
        patch = patches.to_hunk_only_patch(patch)
        candidates = list(lines(patch))
        # Cross-check our dual-sided anchors against PR-Agent's new-side numbering.
        numbered = patches.decouple_and_convert_to_hunks_with_lines_numbers(patch, None)
        right = {row for row in patches.split_diff_lines(numbered) if re.match(r"^\d+ \+", row)}
        if (sum(patches.count_patch_lines(patch)) != len(candidates) or
                any(f"{n} +{text}" not in right for side,n,text in candidates if side == "R")):
            gaps.append(clean(path, 180) + " · patch numbering mismatch")
            continue
        usable = [(s,n,t) for s,n,t in candidates if t.strip() and not SECRET.search(t)]
        if len(usable) < sum(bool(t.strip()) for _,_,t in candidates):
            gaps.append(clean(path, 180) + " · redacted")
        total = item.get("changes")
        if total is not None and total > len(candidates):
            gaps.append(clean(path, 180) + " · incomplete patch")
        if not usable:
            gaps.append(clean(path, 180) + " · no usable lines")
            continue
        step = max(1, (len(usable)+5)//6)
        chosen = [v for a in range(0,len(usable),step) for v in usable[a:min(a+10,a+step)]]
        count, per_file = 0, 4100
        key = hashlib.sha256(path.encode()).hexdigest()
        for side, num, raw in chosen:
            text = raw[:260].rstrip()
            cost = len(text) + 24
            if cost > min(per_file,budget) or not text.strip():
                continue
            loc = side + str(num)
            snippets.append({"id":key[:12]+"-"+loc, "path":path, "line":num,
                             "side":side, "text":text, "url":link+"/files#diff-"+key+loc})
            budget -= cost
            per_file -= cost
            count += 1
        if count < len(usable) or any(len(t)>260 for _,_,t in usable):
            gaps.append(clean(path, 180) + " · sampled")
    return snippets, gaps


def assemble(config, pr, files, tickets, gaps=()):
    from .grounding import refine_source
    repo = config["project"]
    number = int(pr["number"])
    link = f"https://github.com/{repo}/pull/{number}"
    sha = pr["merge_commit_sha"]
    if not re.fullmatch("[0-9a-f]{40}",sha) or not pr["merged_at"] or pr["base"]["ref"] != config["branch"]:
        raise ValueError("Missing or invalid merge identity")
    clips, omitted = evidence(files, link, pr.get("changed_files", len(files)))
    return refine_source({"repo":repo, "number":number, "sha":sha, "merged":pr["merged_at"],
            "author":pr["user"]["login"] if pr.get("user") else "unknown",
            "title":clean(pr["title"],200), "body":clean(pr.get("body"),1200),
            "url":link, "tickets":tickets, "clips":clips, "gaps":list(gaps)+omitted,
            "patch_index": [{"path":clean(f["filename"],250),
                            "digest":hashlib.sha256(f["patch"].encode()).hexdigest(),
                            "counts":patches.count_patch_lines(patches.to_hunk_only_patch(f["patch"]))}
                            for f in files if f.get("patch") and not SENSITIVE.search(f["filename"])
                            and not GENERATED.search(f["filename"]) and not SECRET.search(f["filename"])],
            "files":len(files), "commits":int(pr.get("commits",1)), "updated":pr.get("updated_at",pr["merged_at"])})


class GitHub:
    def __init__(self, config):
        self.config = config
        name = config["project"]
        if not re.fullmatch(r"[a-zA-Z0-9_.-]+/[a-zA-Z0-9_.-]+",name):
            raise ValueError("Expected owner/repository")
        self.root = "https://api.github.com/repos/" + name
        self.token = os.environ.get("WHATSHIPPED_GITHUB_TOKEN","")
        self.use_cli = os.environ.get("WHATSHIPPED_USE_GH") == "1" and not self.token

    def get(self, route, **query):
        url = self.root + route + ("?"+urlencode(query) if query else "")
        if self.use_cli:
            # Use the existing CLI session without exporting a token or exposing it to logs.
            endpoint = url.removeprefix("https://api.github.com")
            env = {key:v for key,v in os.environ.items() if key != "DEEPSEEK_API_KEY"}
            try:
                result = subprocess.run(["gh","api","--hostname","github.com","--method","GET",endpoint],
                                        capture_output=True, timeout=25, env=env)
                if result.returncode:
                    code = re.search(rb"HTTP (\d{3})", result.stderr)
                    if code:
                        raise RuntimeError(f"GitHub HTTP {code[1].decode()} on {route}")
                    raise RuntimeError(f"GitHub CLI failed on {route}")
                return json.loads(result.stdout)
            except (OSError, subprocess.TimeoutExpired, ValueError):
                raise RuntimeError(f"GitHub CLI unavailable on {route}") from None
        headers = {"Accept":"application/vnd.github+json","User-Agent":"WhatShipped/2"}
        if self.token:
            headers["Authorization"]="Bearer "+self.token
        for attempt in range(3):
            try:
                with urlopen(Request(url,headers=headers),timeout=18) as reply:
                    return json.load(reply)
            except HTTPError as exc:
                if exc.code not in (429,500,502,503,504) or attempt==2:
                    raise RuntimeError(f"GitHub HTTP {exc.code} on {route}") from None
            except OSError:
                if attempt==2:
                    raise RuntimeError("GitHub network unavailable") from None
            time.sleep(2**attempt)

    def pages(self,route,**args):
        for page in range(1,101):
            batch=self.get(route,page=page,per_page=100,**args)
            if not isinstance(batch,list):
                raise ValueError("Unexpected GitHub page")
            yield from batch
            if len(batch)<100:
                return
        raise RuntimeError("Pagination limit reached. Checkpoint retained.")

    def changes(self, after, known, refresh=False):
        # Sort by update time to catch a PR created months before its merge.
        for pr in self.pages("/pulls",state="closed",base=self.config["branch"],sort="updated",direction="desc"):
            if pr["updated_at"] < after:
                break
            if not pr.get("merged_at") or pr["base"]["ref"] != self.config["branch"]:
                continue
            num=pr["number"]
            if not refresh and known.get(num)==(pr["merge_commit_sha"],pr["updated_at"]):
                continue
            details=self.get(f"/pulls/{num}")
            files=list(self.pages(f"/pulls/{num}/files"))
            tickets, gaps = [], []
            refs=sorted({int(n) for n in CLOSES.findall(details.get("body") or "")})
            if len(refs)>5:
                gaps.append("Only five linked issues included")
            for n in refs[:5]:
                try:
                    issue=self.get(f"/issues/{n}")
                    tickets.append(dict(number=n,title=clean(issue["title"],200),
                                        body=clean(issue.get("body"),700),updated=issue.get("updated_at")))
                except RuntimeError as exc:
                    # A transient error must not discard known issue context or advance the cursor.
                    if not str(exc).startswith(("GitHub HTTP 404 ", "GitHub HTTP 410 ")):
                        raise
                    gaps.append(f"Issue #{n} unavailable")
            yield assemble(self.config,details,files,tickets,gaps)


def cutoff(checkpoint, lookback=14, refresh=False):
    moment=datetime.now(timezone.utc)
    if checkpoint and not refresh:
        return (datetime.fromisoformat(checkpoint.replace("Z","+00:00"))-timedelta(minutes=10)).strftime("%Y-%m-%dT%H:%M:%SZ")
    return (moment-timedelta(days=lookback)).strftime("%Y-%m-%dT%H:%M:%SZ")
