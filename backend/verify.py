"""Record named acceptance results on a clean main checkout."""
import json
import os
import subprocess
import sys
import tempfile
from pathlib import Path
from xml.etree import ElementTree
from .history import ROOT, STATE, git, now


def revision():
    sha = git("rev-parse", "main").strip()
    if sha != git("rev-parse", "HEAD").strip() or git("status", "--porcelain").strip():
        raise SystemExit("Verification requires a clean checkout of main.")
    return sha


def main():
    sha = revision()
    STATE.mkdir(exist_ok=True)
    target = STATE / "checks.json"
    target.unlink(missing_ok=True)
    env = {**os.environ, "PYTEST_DISABLE_PLUGIN_AUTOLOAD": "1"}
    with tempfile.TemporaryDirectory(dir=STATE) as tmp:
        xml = Path(tmp) / "results.xml"
        tests = subprocess.run([sys.executable, "-m", "pytest", "-q", "--junitxml", str(xml)],
                               cwd=ROOT, env=env)
        ui = subprocess.run(["node", "--experimental-strip-types", "--test", "tests/model.mjs"], cwd=ROOT)
        if not xml.exists() or tests.returncode not in (0, 1):
            raise SystemExit("Incomplete run. Verification withheld.")
        results = {}
        for case in ElementTree.parse(xml).iter("testcase"):
            if case.find("skipped") is None:
                results[case.attrib["name"]] = "failed" if len(case) else "passed"
        if sha != revision():
            raise SystemExit("Revision changed during the run. Verification withheld.")
        if ui.returncode:
            raise SystemExit("Frontend checks failed. Verification withheld.")
        record = {"sha":sha, "at":now(), "results":results, "suite_passed":tests.returncode == 0}
        finished = Path(tmp) / "checks.json"
        finished.write_text(json.dumps(record, indent=2))
        finished.replace(target)
        print("Recorded local results on", sha)
        raise SystemExit(tests.returncode)


if __name__ == "__main__":
    main()
