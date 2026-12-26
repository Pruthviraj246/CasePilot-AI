import os
import secrets
import sqlite3
from contextlib import asynccontextmanager

from fastapi import Depends, FastAPI, Header, HTTPException
from fastapi.responses import JSONResponse

from .crm import LocalCRM, setup
from .flow import submit
from .review import Decision, decide


@asynccontextmanager
async def lifespan(app):
    setup()
    yield


app = FastAPI(title="CasePilot • local CRM", lifespan=lifespan)


def scope(x_api_key: str = Header(default="")):
    key = os.getenv("CASEPILOT_KEY", "")
    if len(key) < 24 or not secrets.compare_digest(x_api_key.encode(), key.encode()):
        raise HTTPException(403, "Key required")
    return LocalCRM(int(os.getenv("CASEPILOT_ACCOUNT", "1")))


@app.exception_handler(ValueError)
async def invalid(request, error):
    return JSONResponse(
        {"detail": "Unavailable case or invalid decision"}, status_code=409
    )


@app.exception_handler(sqlite3.Error)
async def unavailable(request, error):
    return JSONResponse({"detail": "Storage unavailable"}, status_code=503)


@app.get("/health")
def health():
    return {"ok": True}


@app.get("/cases")
def cases(crm=Depends(scope)):
    return crm.listing()


@app.get("/cases/{i}")
def case(i: int, crm=Depends(scope)):
    return crm.read("get_case_details", i)


@app.post("/cases/{i}/investigate")
def run(i: int, crm=Depends(scope)):
    state = submit(crm, i)
    return {
        "state": state,
        "version": next(r["version"] for r in crm.listing() if r["id"] == i),
    }


@app.post("/cases/{i}/review")
def review(
    i: int,
    decision: Decision,
    crm=Depends(scope),
    x_reviewer_key: str = Header(default=""),
):
    key = os.getenv("REVIEWER_KEY", "")
    if (
        len(key) < 24
        or key == os.getenv("CASEPILOT_KEY")
        or not secrets.compare_digest(x_reviewer_key.encode(), key.encode())
    ):
        raise HTTPException(403, "Reviewer required")
    return decide(crm, i, decision)
