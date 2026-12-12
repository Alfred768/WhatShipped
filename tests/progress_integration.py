"""Exercise actual Progress, a temporary user and the public repository. No model credentials."""
import json
import os
from pathlib import Path
import subprocess
import tempfile
from contextlib import closing

import asyncio
import httpx
from whatshipped import store, server
from whatshipped.pipeline import publish, collect_history, document_at_merge
from whatshipped.source import GitHub
from whatshipped.model import DeepSeek
from whatshipped.brief import periods, title
from whatshipped.periods import span


async def check():
    with tempfile.TemporaryDirectory() as home:
        os.environ["WS_HOME"] = home
        os.environ.pop("DEEPSEEK_API_KEY", None)
        cfg = store.settings()
        config = Path(home) / "config.toml"
        config.write_text("state_home = " + json.dumps(home))
        os.environ["PROGRESS_CONFIG"] = str(config)
        binary = store.ROOT / ".runtime/progress/.venv/bin/progress"
        output = subprocess.run([binary,"users","create","reader","-c",config],
                                check=True, text=True, capture_output=True).stdout
        password = output.split("Generated password for reader: ")[1].splitlines()[0].strip()

        async def import_reports():
            receipt = await collect_history(cfg)
            assert receipt["head"]
            with closing(store.database()) as db:
                # A single known public pull keeps this test runnable outside the bootstrap window.
                source = GitHub(cfg)
                pr = source.get("/pulls/2")
                from whatshipped.source import assemble
                data = assemble(cfg, pr, list(source.pages("/pulls/2/files")), [])
                assert data["clips"] and data["patch_index"]
                with db:
                    db.execute("INSERT INTO contributions VALUES(?,?,?,?,?)",
                               (cfg["project"],2,data["sha"],data["updated"],json.dumps(data)))
                document_at_merge(db, cfg)
                assert periods(db, cfg, DeepSeek()) == 2
                assert await publish(db) == 2
                assert await publish(db) == 0

        app = server.create(poll=False)
        async with app.router.lifespan_context(app), httpx.AsyncClient(
            transport=httpx.ASGITransport(app=app),base_url="http://127.0.0.1:8787"
        ) as client:
            assert (await client.get(server.API+"/status")).status_code == 401
            assert (await client.get(server.API+"/reports/1/trace/2")).status_code == 401
            login = await client.post("/api/v1/auth/login",json={"username":"reader","password":password})
            assert login.status_code == 200, login.status_code
            client.headers["Authorization"] = "Bearer " + login.json()["access_token"]
            await import_reports()
            reports = (await client.get("/api/v1/reports")).json()["items"]
            assert len(reports) == 2
            for report in reports:
                url = "/reports/" + str(report["id"])
                assert "ws-assets/widget.js" in (await client.get(url)).text
                native = (await client.get("/api/v1"+url)).json()
                report_body = (await client.get(server.API+url)).json()
                assert "PR #2" in native["content"]
                assert report_body["pending"] == [2]
                assert native["title"] == title(report_body)
                assert span(report_body["period"]) in native["content"]
                assert sum(d["count"] for d in report_body["calendar"]) == 1
                assert report_body["changes"][0]["patch_index"]
                assert len(report_body["calendar"]) == (7 if report_body["period"].startswith("weekly") else 1)
                trace = (await client.get(server.API+url+"/trace/2")).json()
                assert trace["indexed"] > 0 and trace["cited"] == 0
                assert trace["pending"] and trace["analysis"]["mode"] == "pending"
                assert (await client.get(server.API+url+"/trace/999")).status_code == 404
            print("Progress login, mirror, GitHub, publication, readback and idempotency passed.")


if __name__ == "__main__":
    asyncio.run(check())
