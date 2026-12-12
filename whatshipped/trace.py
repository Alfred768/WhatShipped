"""Derive an authenticated PR trail from saved inputs. Never call the model here."""
import json

from .brief import view
from .store import get


def trace_pr(db, period, number):
    data = view(db, period)
    pr = next((p for p in data["changes"] if p["number"] == number), None)
    if not pr:
        raise LookupError("PR outside report period")
    row = db.execute("SELECT payload FROM contributions WHERE repo=? AND n=? AND sha=?",
                     (pr["repo"], number, pr["sha"])).fetchone()
    source = json.loads(row[0]) if row else {}
    clips = {s["id"]: s for s in source.get("clips", [])}
    refs, cards = {}, []
    for c in data["cards"]:
        facts = [f for f in c["facts"] if f["pr"] == number]
        if not facts:
            continue
        cards.append(c["key"])
        for fact in facts:
            for ref in fact["refs"]:
                clip = clips.get(ref["id"])
                match = bool(clip and all(ref.get(k) == v for k, v in clip.items())
                             and ref.get("quote") and ref["quote"] in clip["text"])
                refs[ref["id"]] = refs.get(ref["id"], True) and match
    saved = get(db, "trace:" + period) or {}
    fingerprint, progress_id = db.execute(
        "SELECT hash,progress_id FROM reports WHERE period=?", (period,)).fetchone()
    if saved.get("hash") != fingerprint:
        saved = {}
    analysis = saved.get("extraction", {}).get(str(number), {})
    if analysis.get("sha") != pr["sha"]:
        analysis = {"mode":"unknown"}
    return {
        "number":number, "sha":pr["sha"], "at":saved.get("at"),
        "indexed":len(source.get("patch_index", [])), "files":pr["files"],
        "matched":sum(refs.values()), "cited":len(refs),
        "pending":number in data["pending"], "capabilities":cards,
        "analysis":analysis, "grouping":saved.get("grouping", {"mode":"unknown"}),
        "period":period, "progress_id":progress_id,
    }
