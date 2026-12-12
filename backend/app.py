"""Run on loopback with python3 -m uvicorn backend.app:app."""
import subprocess
from contextlib import closing
from typing import Literal, Optional
from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse, JSONResponse
from pydantic import BaseModel
from starlette.middleware.trustedhost import TrustedHostMiddleware
from .history import ROOT, database, window
from .report import build, get, review

app=FastAPI(title="WhatShipped")
app.add_middleware(TrustedHostMiddleware,allowed_hosts=["localhost","127.0.0.1","testserver"])


class Generate(BaseModel):
    start:Optional[str]=None
    end:Optional[str]=None


class Feedback(BaseModel):
    key:str
    action:Literal["confirm","reject","undo"]


@app.exception_handler(KeyError)
def unknown(request,error):
    return JSONResponse({"detail":"The report or suggestion is unavailable."},status_code=404)


@app.exception_handler(subprocess.CalledProcessError)
def history_unavailable(request,error):
    return JSONResponse({"detail":"Git history is missing. Clone the project or open the offline report."},status_code=409)


@app.get("/")
def index():
    path=ROOT/"dist"/"index.html"
    if not path.exists():
        raise HTTPException(503,"Build the frontend with npm run build.")
    return FileResponse(path)


@app.get("/api/reports")
def reports():
    with closing(database()) as db:
        return [dict(id=u,created=t) for u,t in db.execute("SELECT id,created FROM reports ORDER BY rowid DESC LIMIT 30")]


@app.get("/api/latest")
def latest():
    with closing(database()) as db:
        try:
            return get(db)
        except KeyError:
            return build(db,*window())


@app.post("/api/reports")
def generate(data:Generate):
    try:
        with closing(database()) as db:
            return build(db,data.start,data.end,refresh=True)
    except ValueError as exc:
        raise HTTPException(422,str(exc)) from exc


@app.get("/api/reports/{report_id}")
def history(report_id:str):
    with closing(database()) as db:
        return get(db,report_id)


@app.post("/api/reports/{report_id}/review")
def decide(report_id:str,body:Feedback):
    with closing(database()) as db:
        return review(db,report_id,body.key,body.action)

