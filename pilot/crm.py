import csv
import json
import os
import re
import sqlite3
from contextlib import contextmanager
from contextvars import ContextVar
from pathlib import Path
from typing import Literal, Protocol

from pydantic import BaseModel, ConfigDict, Field

from .rag import search

database = ContextVar("database", default=None)

ROOT = Path(__file__).parent


def records(name):
    with (ROOT / name).open(encoding="utf8") as stream:
        yield from csv.reader(stream, delimiter="|")


def redact(s):
    return re.sub(
        r"(?i)(?:[\w.+-]+@[\w.-]+|(?:bearer|password|secret|api[_ -]?key|token)\s*[:=]\s*\S+|bearer\s+\S+|sk-\S+|\+?\d[\d -]{8,}\d)",
        "[redacted]",
        s,
    )


@contextmanager
def connect():
    db = sqlite3.connect(
        database.get() or os.getenv("CASEPILOT_DB", "casepilot.sqlite"), timeout=4
    )
    db.row_factory = sqlite3.Row
    try:
        with db:
            yield db
    finally:
        db.close()


def setup():
    with connect() as d:
        d.executescript("""
        CREATE TABLE IF NOT EXISTS accounts(id INTEGER PRIMARY KEY,name TEXT);
        CREATE TABLE IF NOT EXISTS contacts(account INTEGER,name TEXT,email TEXT);
        CREATE TABLE IF NOT EXISTS products(name TEXT PRIMARY KEY,status TEXT);
        CREATE TABLE IF NOT EXISTS subscriptions(account INTEGER,product TEXT,plan TEXT,status TEXT,PRIMARY KEY(account,product));
        CREATE TABLE IF NOT EXISTS cases(id INTEGER PRIMARY KEY,account INTEGER,product TEXT,title TEXT,body TEXT,status TEXT);
        CREATE TABLE IF NOT EXISTS comments(cid INTEGER,kind TEXT,body TEXT);
        CREATE TABLE IF NOT EXISTS history(cid INTEGER,event TEXT,at TEXT DEFAULT CURRENT_TIMESTAMP);
        CREATE TABLE IF NOT EXISTS activity(account INTEGER,cid INTEGER,action TEXT,result TEXT,at TEXT DEFAULT CURRENT_TIMESTAMP);
        CREATE TABLE IF NOT EXISTS feedback(cid INTEGER,rating INTEGER,detail TEXT);
        CREATE TABLE IF NOT EXISTS articles(id TEXT PRIMARY KEY,product TEXT,category TEXT,title TEXT,body TEXT,source TEXT DEFAULT '',published INTEGER DEFAULT 1,owner INTEGER DEFAULT 0);
        CREATE TABLE IF NOT EXISTS reviews(cid INTEGER PRIMARY KEY,state TEXT,decision TEXT,version TEXT);
        CREATE TABLE IF NOT EXISTS grants(token TEXT PRIMARY KEY,account INTEGER,cid INTEGER,action TEXT,value TEXT,expires REAL);
        """)
        d.execute("BEGIN IMMEDIATE")
        if d.execute("SELECT 1 FROM accounts").fetchone():
            return
        for p in ("Desk", "Relay", "Vault"):
            d.execute("INSERT INTO products VALUES(?,?)", (p, "Operational"))
        for a, name, person in [
            (1, "Cedar Works", "Mira"),
            (2, "Orbit Mill", "Jon"),
            (3, "Finch Studio", "Sam"),
        ]:
            d.execute("INSERT INTO accounts VALUES(?,?)", (a, name))
            d.execute(
                "INSERT INTO contacts VALUES(?,?,?)",
                (a, person, person.lower() + "@example.invalid"),
            )
            for p in ("Desk", "Relay", "Vault"):
                d.execute(
                    "INSERT INTO subscriptions VALUES(?,?,?,?)",
                    (
                        a,
                        p,
                        "Team" if a != 1 else "Scale",
                        "Expired" if (a, p) == (2, "Desk") else "Active",
                    ),
                )
        for i, a, p, t, b in records("cases.psv"):
            status = "Resolved" if int(i) >= 127 else "Open"
            d.execute("INSERT INTO cases VALUES(?,?,?,?,?,?)", (i, a, p, t, b, status))
            d.execute("INSERT INTO history(cid,event) VALUES(?,?)", (i, status))
        d.execute("INSERT INTO feedback VALUES(128,5,'Test job recovered')")
        d.execute(
            "INSERT INTO comments VALUES(128,'Note','Verified a fresh token on one test job.')"
        )
        d.executemany(
            "INSERT INTO articles(id,product,category,title,body) VALUES(?,?,?,?,?)",
            records("articles.psv"),
        )


def rows(d, sql, args=()):
    return [dict(r) for r in d.execute(sql, args)]


def audit(d, a, i, action, result):
    d.execute(
        "INSERT INTO activity(account,cid,action,result) VALUES(?,?,?,?)",
        (a, i, action, result),
    )


class Provider(Protocol):
    account: int

    def read(self, action: str, cid: int, query: str = ""): ...
    def execute(self, action: str, cid: int, value: str, token: str): ...


class Intake(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)
    product: Literal["Desk", "Relay", "Vault"]
    title: str = Field(min_length=4, max_length=90, pattern=r"^[a-zA-Z0-9 ,.?/'_-]+$")
    body: str = Field(min_length=1, max_length=380)


class LocalCRM:
    def intake(self, data: Intake):
        with connect() as d:
            i = d.execute(
                "INSERT INTO cases(account,product,title,body,status) VALUES(?,?,?,?,'Open')",
                (self.account, data.product, redact(data.title), redact(data.body)),
            ).lastrowid
            d.execute("INSERT INTO history(cid,event) VALUES(?,'Open')", (i,))
            audit(d, self.account, i, "human_intake", "ok")
            return i

    def __init__(self, account):
        if type(account) is not int or account not in (1, 2, 3):
            raise ValueError("Invalid workspace")
        self.account = account

    def listing(self):
        with connect() as d:
            return rows(
                d,
                "SELECT c.*,r.decision,r.version FROM cases c LEFT JOIN reviews r ON r.cid=c.id WHERE account=? ORDER BY c.id",
                (self.account,),
            )

    def library(self):
        with connect() as d:
            return rows(
                d, "SELECT * FROM articles WHERE owner IN (0,?)", (self.account,)
            )

    def review(self, i):
        with connect() as d:
            r = d.execute(
                "SELECT r.* FROM reviews r JOIN cases c ON c.id=r.cid WHERE c.account=? AND cid=?",
                (self.account, i),
            ).fetchone()
            return json.loads(r["state"]) if r else None

    def read(self, action, cid, query=""):
        a = self.account
        with connect() as d:
            case = d.execute(
                "SELECT * FROM cases WHERE id=? AND account=?", (cid, a)
            ).fetchone()
            if not case or len(query) > 500:
                audit(d, a, cid, action, "denied")
                d.commit()
                raise ValueError("Record unavailable")
            p = case["product"]
            if action == "get_case_details":
                result = dict(case)
            elif action == "get_customer_account":
                result = rows(
                    d,
                    "SELECT a.id,a.name,c.name contact FROM accounts a JOIN contacts c ON a.id=c.account WHERE a.id=?",
                    (a,),
                )[0]
            elif action == "get_subscription_status":
                result = rows(
                    d,
                    "SELECT product,plan,status FROM subscriptions WHERE account=? AND product=?",
                    (a, p),
                )[0]
            elif action == "check_product_status":
                result = rows(d, "SELECT * FROM products WHERE name=?", (p,))[0]
            elif action == "retrieve_case_history":
                result = {
                    "events": rows(d, "SELECT * FROM history WHERE cid=?", (cid,)),
                    "comments": rows(d, "SELECT * FROM comments WHERE cid=?", (cid,)),
                    "feedback": rows(d, "SELECT * FROM feedback WHERE cid=?", (cid,)),
                }
            elif action == "search_knowledge_articles":
                result = search(
                    rows(
                        d,
                        "SELECT * FROM articles WHERE published=1 AND product=? AND owner IN (0,?)",
                        (p, a),
                    ),
                    query or case["title"],
                )
            elif action == "search_similar_cases":
                result = search(
                    rows(
                        d,
                        "SELECT * FROM cases WHERE account=? AND product=? AND id!=?",
                        (a, p, cid),
                    ),
                    case["title"] + " " + case["body"],
                    10,
                )
            else:
                raise ValueError("Unsupported read")
            audit(d, a, cid, action, "ok")
            return result

    def execute(self, action, cid, value, token):
        from .review import consume

        return consume(self, action, cid, value, token)
