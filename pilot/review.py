"""Trusted reviewer entry points and single-use write capabilities."""

import json
import secrets
import time
from typing import Literal, TypedDict

from langgraph.graph import END, START, StateGraph
from pydantic import BaseModel, ConfigDict, Field

from .crm import audit, connect, redact, rows
from .flow import trusted, unsafe, validate


class Decision(BaseModel):
    model_config = ConfigDict(extra="forbid")
    version: str = Field(min_length=32, max_length=32)
    choice: Literal["Approve", "Reject", "Investigate", "Escalate"]
    message: str = Field(default="", max_length=2000)
    verified: bool = False


def change(d, a, i, status):
    if status not in ("Investigating", "Escalated", "Resolved"):
        raise ValueError("Invalid status")
    if (
        d.execute(
            "UPDATE cases SET status=? WHERE id=? AND account=? AND status!='Resolved'",
            (status, i, a),
        ).rowcount
        != 1
    ):
        raise ValueError("Case unavailable")
    d.execute("INSERT INTO history(cid,event) VALUES(?,?)", (i, status))
    audit(d, a, i, "update_case_status", status)


def capture(d, a, i, s):
    doc = s["source"]
    ref = doc["source"] or doc["id"]
    d.execute(
        "INSERT INTO articles VALUES(?,?,?,?,?,?,0,?)",
        (f"R{i}", doc["product"], doc["category"], doc["title"], doc["body"], ref, a),
    )
    audit(d, a, i, "propose_article", ref)


class Resume(TypedDict):
    decision: str
    steps: list


def decide(crm, i, decision: Decision):
    a = crm.account
    with connect() as d:
        d.execute("BEGIN IMMEDIATE")
        row = d.execute(
            "SELECT r.state FROM reviews r JOIN cases c ON c.id=r.cid WHERE cid=? AND c.account=? AND decision='Pending' AND version=? AND c.status!='Resolved'",
            (i, a, decision.version),
        ).fetchone()
        if not row:
            raise ValueError("Stale or unavailable review")
        s = json.loads(row[0])
        choice = decision.choice

        def review(state):
            if choice == "Approve":
                if not decision.verified:
                    raise ValueError("Confirm the steps worked before resolving")
                issue = validate(s, decision.message)
                if issue:
                    raise ValueError(issue)
                doc = s["source"]
                live = d.execute(
                    "SELECT * FROM articles WHERE id=? AND published=1 AND owner IN (0,?)",
                    (doc["id"], a),
                ).fetchone()
                p = s["case"]["product"]
                if (
                    not live
                    or not trusted(live)
                    or any(live[k] != doc[k] for k in live.keys())
                    or rows(
                        d,
                        "SELECT product,plan,status FROM subscriptions WHERE product=? AND account=?",
                        (p, a),
                    )
                    != [s["subscription"]]
                    or rows(d, "SELECT * FROM products WHERE name=?", (p,))
                    != [s["service"]]
                    or rows(d, "SELECT * FROM cases WHERE id=?", (i,)) != [s["case"]]
                ):
                    raise ValueError("Evidence changed. Investigate again")
            d.execute("UPDATE reviews SET decision=? WHERE cid=?", (choice, i))
            audit(d, a, i, "human_review", choice)
            return {"steps": ["human_review"]}

        def update(state):
            if choice == "Approve":
                d.execute(
                    "INSERT INTO comments VALUES(?,?,?)",
                    (i, "Simulated reply", decision.message),
                )
                audit(d, a, i, "simulated_reply", "ok")
            change(
                d,
                a,
                i,
                {
                    "Approve": "Resolved",
                    "Investigate": "Investigating",
                    "Escalate": "Escalated",
                }[choice],
            )
            return {"steps": state["steps"] + ["case_update"]}

        def knowledge(state):
            capture(d, a, i, s)
            return {"steps": state["steps"] + ["knowledge_capture"]}

        g = StateGraph(Resume)
        for name, fn in [
            ("review", review),
            ("update", update),
            ("knowledge", knowledge),
        ]:
            g.add_node(name, fn)
        g.add_edge(START, "review")
        g.add_conditional_edges(
            "review", lambda x: END if x["decision"] == "Reject" else "update"
        )
        g.add_conditional_edges(
            "update", lambda x: "knowledge" if x["decision"] == "Approve" else END
        )
        g.add_edge("knowledge", END)
        return g.compile().invoke({"decision": choice, "steps": []})


def grant(crm, i, action, value):
    """Only called by a trusted human surface. Never registered with MCP."""
    if (
        action
        not in ("add_case_note", "update_case_status", "create_knowledge_article")
        or not 0 < len(value.strip()) <= 500
        or unsafe(value)
    ):
        raise ValueError("Invalid operation or sensitive text")
    c = crm.read("get_case_details", i)
    if action == "create_knowledge_article" and (
        value != f"R{i}" or c["status"] != "Resolved"
    ):
        raise ValueError("Missing proposal")
    if action == "update_case_status" and value not in ("Investigating", "Escalated"):
        raise ValueError("Status requires review")
    token = secrets.token_urlsafe(32)
    with connect() as d:
        d.execute(
            "INSERT INTO grants VALUES(?,?,?,?,?,?)",
            (token, crm.account, i, action, value, time.time() + 300),
        )
        audit(d, crm.account, i, "human_grant", action)
    return token


def consume(crm, action, i, value, token):
    a = crm.account
    with connect() as d:
        d.execute("BEGIN IMMEDIATE")
        if not d.execute(
            "DELETE FROM grants WHERE token=? AND account=? AND cid=? AND action=? AND value=? AND expires>?",
            (token, a, i, action, value, time.time()),
        ).rowcount:
            audit(d, a, i, action, "denied")
            d.commit()
            raise ValueError("Approval required")
        if action == "add_case_note":
            d.execute("INSERT INTO comments VALUES(?,?,?)", (i, "Note", redact(value)))
        elif action == "update_case_status":
            change(d, a, i, value)
            d.execute(
                "UPDATE reviews SET decision='Superseded' WHERE cid=? AND decision='Pending'",
                (i,),
            )
        elif action == "create_knowledge_article":
            doc = d.execute(
                "SELECT * FROM articles WHERE owner=? AND id=? AND published=0",
                (a, value),
            ).fetchone()
            if not doc or not trusted(doc):
                raise ValueError("Proposal unavailable")
            d.execute("UPDATE articles SET published=1 WHERE id=?", (value,))
        else:
            raise ValueError("Unsupported action")
        audit(d, a, i, action, "ok")
        return {"ok": True, "action": action, "case": i}


if __name__ == "__main__":
    from .crm import LocalCRM, setup

    setup()
    crm = LocalCRM(int(input("Account number > ")))
    i = int(input("Case number > "))
    action = input("Tool name > ")
    value = input("Exact value > ")
    if action == "create_knowledge_article":
        print([r for r in crm.library() if r["id"] == value])
    if input(f"Approve {action} on {i} with {value!r}? Type YES > ") == "YES":
        print(grant(crm, i, action, value))
