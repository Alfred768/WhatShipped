"""Group by business date, then synthesize only inside that period."""
import re
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo
from .model import analyze
from .store import save_report, report, put
from .source import digest, utc
from .grounding import qualify
from .periods import days, highlights, span
import json


def stamp(s,zone):
    return datetime.fromisoformat(s.replace("Z","+00:00")).astimezone(ZoneInfo(zone))


def periods(db,cfg,model):
    repo=cfg["project"]
    model.trace.clear()
    grouped={}
    for (data,) in db.execute("SELECT payload FROM contributions WHERE repo=?",(repo,)):
        pr=json.loads(data)
        day=stamp(pr["merged"],cfg["timezone"]).date()
        for label,d in (("daily",day),("weekly",day-timedelta(days=day.weekday()))):
            grouped.setdefault(label+"-"+d.isoformat(),[]).append(pr)
    for key in sorted(grouped,key=lambda k:(k[7:] if k.startswith('weekly') else k[6:],k)):
        prs=sorted(grouped[key],key=lambda p:(p["merged"],p["number"]))
        changes={p["number"]:p for p in prs}
        body=analyze(model,db,changes,cfg,key)
        items=[{k:v for k,v in p.items() if k!="clips"} for p in prs]
        data=qualify(dict(**body,config=cfg,period=key,changes=items))
        save_report(db,key,data)
        # Keep operational metadata out of content hashes and review identities.
        with db:
            put(db, "trace:"+key, {
                "at":utc(), "hash":digest(data),
                "grouping":model.trace.get(key,{"mode":"pending"}),
                "extraction":{str(n):model.trace["pr:"+str(n)] for n in changes},
            })
    return len(grouped)


def view(db,key):
    data=qualify(report(db,key))
    decisions=dict(db.execute("SELECT k,result FROM decisions"))
    for card in data["cards"]:
        choice=decisions.get(card["key"],"undo")
        card["decision"]=choice
        if not card["proposal"] or choice=="reject":
            card["section"]="other"
        elif choice=="confirm":
            card["section"]=card["proposal"]
        else:
            card["section"]="review"
    data["calendar"] = days(key, data["changes"], data["config"]["timezone"])
    return data


def md(value):
    return re.sub(r'([\\\[\]*_~|<>#!\x60])',r'\\\1'," ".join(str(value).split()))


def title(data):
    label,period=data["period"].split("-",1)
    n=len(data["changes"])
    supported=sum(not c.get("qualification") for c in data["cards"])
    return f"{label.title()} report · {span(data['period'])} · {n} merged PR{'s' if n!=1 else ''} · {supported} capabilities"


def markdown(data):
    cfg=data["config"]
    changes={p["number"]:p for p in data["changes"]}
    by_id={m["id"]:m for m in cfg["milestones"]}
    cards=data["cards"]
    pending=sum(c["section"]=="review" for c in cards)
    unresolved=len(data["pending"])
    gaps=sum(len(p["gaps"]) for p in changes.values())
    active = [f"{d['date']} · {d['count']} merged" for d in days(data["period"],changes.values(),cfg["timezone"]) if d["count"]]
    lines=[f"## {span(data['period'])}", "Activity by local date ("+md(cfg["timezone"])+")", "",
           *["- "+s for s in active], "", "## Objective",md(cfg["objective"]),"","## What changed"]
    if highlights(data):
        for c in highlights(data):
            lines.append("- **"+md(c["title"])+"** "+md(c["outcome"]))
    else:
        lines.append("No supported model explanation is available yet. Review the source changes below.")
    lines.extend(["","## Decisions and risks",
                  f"- {pending} proposed milestone links await review. {unresolved} PRs need source review.",
                  f"- {gaps} coverage notes. A merge does not establish deployment or acceptance."])
    for goal in by_id.values():
        count=sum(c["section"]==goal["id"] for c in cards)
        lines.extend(["",f"### {md(goal['name'])}",md(goal["criterion"]),
                      f"{count} confirmed link(s). Next check: "+md(goal["next"])])
    for section in [*by_id,"review","other"]:
        subset=[c for c in cards if c["section"]==section]
        if not subset:
            continue
        name=by_id[section]["name"] if section in by_id else (
            "Suggested links" if section=="review" else "Other contributions")
        lines.extend(["","## "+md(name)])
        for c in subset:
            lines.extend(["","### "+md(c["title"]),md(c["outcome"])])
            if section=="review":
                lines.append("Suggested for **"+md(by_id[c["proposal"]]["name"])+"**. "+md(c["reason"]))
            for f in c["facts"]:
                p=changes[f["pr"]]
                links=[]
                for s in f["refs"]:
                    side="removed" if s["side"]=="L" else "added"
                    links.append(f"[{md(s['path'])} · {side} L{s['line']}]({s['url']})")
                lines.append(f"- [PR #{p['number']}]({p['url']}) · {md(p['author'])} · {md(f['effect'])} " + " · ".join(links))
    if unresolved:
        lines.extend(["","## Needs source review"])
        for num in data["pending"]:
            p=changes[num]
            lines.append(f"- [PR #{num}]({p['url']}) · {md(p['title'])} (PR title only)")
    lines.extend(["","## Merge timeline","Times in "+md(cfg["timezone"])+". Each PR appears once.",""])
    for p in changes.values():
        t=stamp(p["merged"],cfg["timezone"]).strftime("%b %d %H:%M:%S")
        issues=" ".join(f"[Issue #{i['number']}](https://github.com/{p['repo']}/issues/{i['number']})" for i in p["tickets"])
        doc = f" [Project notes]({p['document']['url']})" if p.get("document") else ""
        lines.append(f"- **{t}** · [PR #{p['number']}]({p['url']}) · {md(p['title'])} · {issues}{doc} "
                     f"[{p['sha'][:8]}](https://github.com/{p['repo']}/commit/{p['sha']})")
    lines.extend(["","## Coverage",f"Model configured: {md(data['model'])}. References link to the PR diff."])
    for note in data["alerts"]:
        lines.append("- "+md(note))
    for p in changes.values():
        if p["gaps"]:
            lines.append(f"- #{p['number']} · "+md(", ".join(p["gaps"][:5]))+f" ({len(p['gaps'])} notes)")
    return "\n".join(lines)
