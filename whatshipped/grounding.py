"""Check evidence type after generation, including responses saved by older versions."""
from .source import digest


def comment_only(clip):
    line = clip["text"].lstrip()
    return line.startswith(("#", "//", "/*", "* ", '"""', "'''", "<!--", "-- "))


def refine_source(pr):
    """Exclude stand-alone comments from the next model input, leaving the Git mirror intact."""
    kept = [s for s in pr["clips"] if not comment_only(s)]
    if len(kept) != len(pr["clips"]):
        pr["gaps"].append("Standalone comments excluded from implementation evidence")
        pr["clips"] = kept
    return pr


def qualify(data):
    """Prevent a group headline from converting documented intent into behavior."""
    for card in data["cards"]:
        if card.get("qualification"):
            continue
        weak = sorted({f["pr"] for f in card["facts"] if all(comment_only(s) for s in f["refs"])})
        if not weak:
            continue
        note = "Only commentary supports part of this grouping. Check implementation in " + ", ".join(
            "PR #" + str(n) for n in weak) + "."
        card.update(title="Implementation evidence needed", outcome=note, proposal="", reason="",
                    qualification=note, key=digest(["intent",card["key"]]))
        data["alerts"].append(note)
        for f in card["facts"]:
            if all(comment_only(s) for s in f["refs"]):
                f["effect"] = "This source describes intent. Implementation remains unconfirmed."
        data["pending"] = sorted(set(data["pending"]).union(weak))
    return data
