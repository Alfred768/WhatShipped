"""Progress owns Git history, authentication and the published report database."""
import asyncio
import json
import os
import subprocess
from contextlib import closing, suppress

from . import store
from .brief import periods, view, title, markdown
from .source import GitHub, clean, digest, utc
from .model import DeepSeek


def history_path(cfg):
    return store.state() / "mirrors" / digest([cfg["project"], cfg["branch"]])[:20]


async def collect_history(cfg):
    from progress.cli.git import parse_repo_url, get_head_commit
    from progress.integrations.repo.commit import clone_or_fetch, compute_diff
    dest = history_path(cfg)
    dest.parent.mkdir(parents=True, exist_ok=True)
    if dest.is_symlink() or dest.parent.is_symlink():
        raise ValueError("Expected private mirror directory")
    ref = parse_repo_url("https://github.com/" + cfg["project"])
    await clone_or_fetch(ref=ref, dest=dest, branch=cfg["branch"], token="",
                         state_home=str(store.state()), lookback=30)
    with closing(store.database()) as db:
        key = "git:" + dest.name
        old = store.get(db, key)
        delta = await compute_diff(dest=dest, old_hash=old, lookback=30)
        head = await get_head_commit(dest)
        with db:
            store.put(db, key, head)
        return dict(head=head, previous=old, commits=delta.commit_count if delta else 0,
                    diff_bytes=len(delta.diff.encode()) if delta else 0)


def document_at_merge(db, cfg):
    """Read versioned context only from the dedicated Progress mirror."""
    dest = history_path(cfg)
    rows = db.execute("SELECT n,payload FROM contributions WHERE repo=?", (cfg["project"],)).fetchall()
    for n, raw in rows:
        pr = json.loads(raw)
        if "document" in pr:
            continue
        def git(*args):
            return subprocess.run(["git", "-C", str(dest), *args], capture_output=True, timeout=10)
        if git("merge-base", "--is-ancestor", pr["sha"], "HEAD").returncode:
            continue
        pr["document"] = None
        for path in ("docs/GOALS.md", "docs/ARCHITECTURE.md", "README.md"):
            ref = pr["sha"] + ":" + path
            size = git("cat-file", "-s", ref)
            if size.returncode or int(size.stdout) > 500_000:
                continue
            body = git("show", ref)
            if body.returncode:
                continue
            pr["document"] = {"url":f"https://github.com/{pr['repo']}/blob/{pr['sha']}/{path}",
                              "text":clean(body.stdout.decode("utf-8", errors="replace"), 900)}
            break
        with db:
            db.execute("UPDATE contributions SET payload=? WHERE repo=? AND n=?",
                       (json.dumps(pr),cfg["project"],n))


def rebuild(cfg, history_ok, refresh, model):
    with closing(store.database()) as db:
        count = store.ingest(db, GitHub(cfg), refresh)
        if history_ok:
            document_at_merge(db, cfg)
        total = periods(db, cfg, model)
        return {"updated":count, "periods":total, "calls":model.calls,
                "model":model.selected, "last_error":model.last_error,
                "validation_notes":model.validation_notes[:5],
                "cache_hits":model.hits, "tokens":model.tokens,
                "pending":sum(len(json.loads(r[0])["pending"]) for r in db.execute(
                    "SELECT raw FROM reports WHERE period LIKE 'daily-%'"))}


async def publish(db, report_cls=None):
    if report_cls is None:
        from progress.db.models.report import Report as report_cls
    changes = 0
    for (key,) in db.execute("SELECT period FROM reports ORDER BY substr(period,instr(period,'-')+1), period").fetchall():
        data = view(db, key)
        kind = "whatshipped-" + key
        values = dict(title=title(data), content=markdown(data),
                      commit_hash=data["changes"][-1]["sha"],
                      commit_count=sum(p["commits"] for p in data["changes"]))
        row = await report_cls.filter(repo_id__isnull=True, report_type=kind).first()
        if row is None:
            row = await report_cls.create(repo_id=None, report_type=kind, **values)
            changes += 1
        elif any(getattr(row,k) != v for k,v in values.items()):
            for k,v in values.items():
                setattr(row,k,v)
            await row.save(update_fields=list(values))
            changes += 1
        with db:
            db.execute("UPDATE reports SET progress_id=? WHERE period=?", (row.id,key))
    return changes


class Worker:
    """One coalescing poller. User decisions never wait for inference."""
    def __init__(self):
        self.wake = asyncio.Event()
        self.lock = asyncio.Lock()
        self.refresh = False
        self.phase = "waiting"
        self.api_key = os.environ.get("DEEPSEEK_API_KEY","").strip()

    def trigger(self, refresh=False):
        self.refresh |= refresh
        self.wake.set()

    async def once(self, refresh=False):
        from .check import save_example
        cfg = store.settings()
        model = DeepSeek()
        model.key = self.api_key
        model.capture_example = save_example
        receipt = {"started": utc(), "model":model.name, "mirror":None}
        try:
            self.phase = "Reading Git history"
            try:
                receipt["mirror"] = await asyncio.wait_for(collect_history(cfg), timeout=90)
            except Exception as exc:
                receipt["mirror_warning"] = type(exc).__name__
            self.phase = "Syncing GitHub and analyzing changes"
            receipt.update(await asyncio.to_thread(rebuild, cfg, bool(receipt["mirror"]), refresh, model))
            self.phase = "Publishing to Progress"
            async with self.lock:
                with closing(store.database()) as db:
                    receipt["published"] = await publish(db)
        except Exception as exc:
            receipt["error"] = self.phase + " · " + (str(exc) if type(exc) is RuntimeError
                                                      and str(exc).startswith("GitHub ") else type(exc).__name__)
        finally:
            receipt["finished"] = utc()
            with closing(store.database()) as db, db:
                db.execute("INSERT INTO runs(started,finished,result) VALUES(?,?,?)",
                           (receipt["started"],receipt["finished"],json.dumps(receipt)))
            self.phase = "waiting"

    async def run(self):
        while True:
            refresh, self.refresh = self.refresh, False
            self.wake.clear()
            await self.once(refresh)
            with suppress(asyncio.TimeoutError):
                await asyncio.wait_for(self.wake.wait(), timeout=900)
