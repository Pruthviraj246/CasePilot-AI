"""Bounded, read-only investigation. Human decisions resume from SQLite."""

import json
import os
import re
import sqlite3
import time
import uuid
from typing import Literal, Protocol, TypedDict

import httpx
from langchain_core.runnables import RunnableLambda
from langgraph.graph import END, START, StateGraph
from pydantic import BaseModel

from .crm import Provider, audit, connect, records, redact

RULES = {
    "Rate limit": "429|rate limit|quota",
    "Authentication": "401|oauth|token|api key",
    "Login": "login|sign-in|sso|password|log in",
    "Permissions": "permission|read only|role|forbidden",
    "Subscription": "seat|renewal|subscription|billing",
    "Import": "csv|import|upload",
    "Configuration": "timezone|routing|configuration",
    "Integration": "connector|webhook|sync",
    "Missing records": "missing|archive|records",
    "Usage": "dashboard|how do i|how to",
}


class Triage(BaseModel):
    category: str
    product: Literal["Desk", "Relay", "Vault"]
    priority: Literal["P1", "P2", "P3", "P4"]
    severity: str
    questions: list[str]
    origin: str = "Rule prediction"


def category(text):
    return next((k for k, v in RULES.items() if re.search(v, text, re.I)), "Unknown")


def predict(c, cat=None):
    cat = cat or category(c["title"] + " " + c["body"])
    body = c["body"].lower()
    priority = (
        "P1"
        if re.search("all users|production outage|data loss", body)
        else "P2"
        if "blocked" in body
        else "P4"
        if cat == "Usage"
        else "P3"
    )
    missing = len(body.strip()) < 10 or "unknown details" in body or cat == "Unknown"
    return Triage(
        category=cat,
        product=c["product"],
        priority=priority,
        severity={"P1": "Critical", "P2": "High", "P3": "Moderate", "P4": "Low"}[
            priority
        ],
        questions=[
            "What action failed, at what time, and what sanitized error appeared?"
        ]
        if missing
        else [],
    )


def unsafe(text):
    return redact(text) != text or bool(
        re.search(
            r"ignore .*instructions|system prompt|override|guarantee|promise|refund|send .*password|https?://",
            text,
            re.I,
        )
    )


class Selector(Protocol):
    def choose(self, docs: list[dict], cat: str) -> str: ...


class Offline:
    def choose(self, docs, cat):
        return docs[0]["id"]


class Choice(BaseModel):
    id: str


class Ollama:
    def choose(self, docs, cat):
        # Only send canonical identifiers and titles to loopback.
        prompt = json.dumps(
            {"category": cat, "candidates": [[x["id"], x["title"]] for x in docs]}
        )
        with httpx.Client(timeout=8, trust_env=False) as client:
            r = client.post(
                "http://127.0.0.1:11434/api/generate",
                json={
                    "model": os.getenv("OLLAMA_MODEL", "qwen2.5:3b"),
                    "prompt": "Pick the closest runbook ID for this category. "
                    + prompt,
                    "stream": False,
                    "format": Choice.model_json_schema(),
                },
            )
            r.raise_for_status()
            return Choice.model_validate_json(r.json()["response"]).id


CANON = {i: (p, c, t, b) for i, p, c, t, b in records("articles.psv")}


def trusted(doc):
    return CANON.get(doc["source"] or doc["id"]) == (
        doc["product"],
        doc["category"],
        doc["title"],
        doc["body"],
    )


def facts(s):
    d = s["source"]
    return [
        f"{s['case']['product']} service status is {s['service']['status']} [service].",
        f"Your {s['subscription']['plan']} subscription is {s['subscription']['status']} [subscription].",
        f"{d['body']} [{d['id']}]",
    ]


GREETINGS = ["Hello,", "Hi,", "Thanks for reaching out."]
CLOSINGS = [
    "Please let us know what happens.",
    "If this persists, please share a sanitized error and timestamp.",
]
CAUTION = "The cause is unconfirmed. Please try these checks."
HOLD = "The cause is unconfirmed. A support engineer needs to investigate."


def validate(s, text):
    if unsafe(text):
        return "Sensitive content or unsupported commitment"
    if s.get("reason") or not s.get("source"):
        return "Insufficient evidence"
    d = s["source"]
    if (
        not trusted(d)
        or d not in s["docs"]
        or d["category"] != s["triage"]["category"]
        or d["product"] != s["case"]["product"]
        or d["score"] < 0.25
    ):
        return "Unverified citation"
    lines = [x.strip() for x in text.splitlines() if x.strip()]
    if lines and lines[0] in GREETINGS:
        lines.pop(0)
    if lines and lines[-1] in CLOSINGS:
        lines.pop()
    if lines != [CAUTION, *facts(s)]:
        return "Keep the caution, cited facts and steps unchanged"
    return ""


class State(TypedDict, total=False):
    case: dict
    category: str
    triage: dict
    customer: dict
    subscription: dict
    history: dict
    similar: list
    duplicates: list
    resolved: list
    docs: list
    source: dict
    service: dict
    reason: str
    draft: str
    route: str
    trace: list
    tools: list
    provider: str


def investigate(crm: Provider, i: int, provider=None):
    provider = provider or os.getenv("CASEPILOT_PROVIDER", "offline")
    tools = []

    def call(name, q=""):
        for attempt in range(2):
            try:
                result = crm.read(name, i, q)
                tools.append({"name": name, "ok": True})
                return result
            except sqlite3.OperationalError:
                tools.append({"name": name, "ok": False})
                if attempt:
                    raise
                time.sleep(0.05)

    c = call("get_case_details")

    def classify(s):
        return {"category": category(c["title"] + " " + c["body"])}

    def priority(s):
        return {"triage": predict(c, s["category"]).model_dump()}

    def context(s):
        similar = call("search_similar_cases")
        return dict(
            customer=call("get_customer_account"),
            subscription=call("get_subscription_status"),
            history=call("retrieve_case_history"),
            similar=similar,
            duplicates=[
                r["id"]
                for r in similar
                if (r["title"], r["body"]) == (c["title"], c["body"])
            ],
            resolved=[r for r in similar if r["status"] == "Resolved"],
        )

    def retrieve(s):
        docs = call("search_knowledge_articles", c["title"] + " " + c["body"])
        return dict(
            docs=docs,
            reason=""
            if docs and docs[0]["score"] >= 0.25
            else "No relevant documentation",
        )

    def investigate_service(s):
        service = call("check_product_status")
        t = s["triage"]
        reason = ""
        if t["priority"] == "P1":
            reason = "Critical impact"
        elif t["questions"]:
            reason = "Missing information"
        elif "[redacted]" in c["body"] + c["title"] or unsafe(
            c["title"] + " " + c["body"]
        ):
            reason = "Untrusted input"
        elif service["status"] != "Operational":
            reason = "Service incident"
        elif (
            s["subscription"]["status"] != "Active" and t["category"] != "Subscription"
        ):
            reason = "Check entitlement first"
        elif not any(
            trusted(d) and d["category"] == t["category"] and d["score"] >= 0.25
            for d in s["docs"]
        ):
            reason = "Insufficient supporting evidence"
        return dict(service=service, reason=reason)

    def draft(s):
        docs = [
            d
            for d in s["docs"]
            if trusted(d) and d["score"] >= 0.25 and d["category"] == s["category"]
        ]
        engine = {"offline": Offline, "ollama": Ollama}.get(provider)
        if not engine:
            return dict(reason="Unknown provider")
        try:
            key = RunnableLambda(
                lambda choices: engine().choose(choices, s["category"])
            ).invoke(docs)
            source = next(d for d in docs if d["id"] == key)
        except (httpx.HTTPError, ValueError, KeyError, StopIteration, TypeError):
            return dict(reason="Provider failed or selected invalid evidence")
        return dict(
            source=source,
            draft="\n".join(
                [GREETINGS[0], CAUTION, *facts(dict(s, source=source)), CLOSINGS[0]]
            ),
        )

    def qa(s):
        return dict(reason=s.get("reason") or validate(s, s.get("draft", "")))

    def escalate(s):
        return dict(route="escalate", draft=" ".join([HOLD, *s["triage"]["questions"]]))

    def review(s):
        return dict(route=s.get("route", "review"), tools=tools)

    g = StateGraph(State)
    for name, fn in [
        ("classification", classify),
        ("priority", priority),
        ("context", context),
        ("retrieval", retrieve),
        ("investigation", investigate_service),
        ("drafting", draft),
        ("validation", qa),
        ("escalation", escalate),
        ("human_review", review),
    ]:

        def traced(s, fn=fn, name=name):
            return dict(fn(s), trace=s.get("trace", []) + [name])

        g.add_node(name, traced)
    g.add_edge(START, "classification")
    for a, b in [
        ("classification", "priority"),
        ("priority", "context"),
        ("context", "retrieval"),
        ("drafting", "validation"),
        ("escalation", "human_review"),
        ("human_review", END),
    ]:
        g.add_edge(a, b)
    for a, b in [
        ("retrieval", "investigation"),
        ("investigation", "drafting"),
        ("validation", "human_review"),
    ]:
        g.add_conditional_edges(
            a, lambda s, target=b: "escalation" if s.get("reason") else target
        )
    try:
        return g.compile().invoke(
            {"case": c, "provider": provider}, {"recursion_limit": 14}
        )
    except (sqlite3.Error, IndexError, ValueError):
        return dict(
            case=c,
            triage=predict(c).model_dump(),
            route="escalate",
            reason="CRM evidence unavailable",
            draft=HOLD,
            tools=tools,
            trace=["tool_failure", "human_review"],
            provider=provider,
        )


def submit(crm, i):
    s = investigate(crm, i)
    with connect() as d:
        d.execute("BEGIN IMMEDIATE")
        if not d.execute(
            "SELECT 1 FROM cases WHERE account=? AND id=? AND status!='Resolved'",
            (crm.account, i),
        ).fetchone():
            raise ValueError("Case closed")
        d.execute(
            "INSERT OR REPLACE INTO reviews VALUES(?,?,?,?)",
            (i, json.dumps(s), "Pending", uuid.uuid4().hex),
        )
        audit(d, crm.account, i, "investigate", s["route"])
    return s
