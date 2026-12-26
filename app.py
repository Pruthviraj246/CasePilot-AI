import json
import os
import sqlite3
from collections import Counter
from html import escape

import streamlit as st
from pydantic import ValidationError

from pilot.crm import Intake, LocalCRM, connect, redact, rows, setup
from pilot.evaluate import OUT, run, save
from pilot.flow import predict, submit
from pilot.rag import BACKEND
from pilot.review import Decision, decide, grant

st.set_page_config(page_title="CasePilot AI", page_icon="🧭", layout="wide")
setup()
st.html("""<style>
.block-container{max-width:1320px;padding-top:2.7rem}
h1,h2,h3{letter-spacing:-.035em}
[data-testid=stMetric],[data-testid=stVerticalBlockBorderWrapper]{background:white;border-radius:16px}
[data-testid=stMetric]{padding:16px 20px;border:1px solid #dfe6ed}
[data-testid=stMetricValue]{font-weight:650}
.eyebrow{color:#14766c;font-size:11px;letter-spacing:.16em;font-weight:750}
.wordmark{font-size:26px;font-weight:750;letter-spacing:-1px;color:white;padding:6px 0 26px}
.wordmark span{color:#66dfbe}
.rail{background:#ebeff5;border-radius:6px;height:9px;overflow:hidden;margin:6px 0 19px}
.rail div{height:100%;border-radius:6px}
</style>""")
pages = [
    "Dashboard",
    "Case inbox",
    "Copilot workspace",
    "Approval center",
    "Knowledge base",
    "Evaluation lab",
]
with st.sidebar:
    st.html('<div class="wordmark"><span>◈</span> CasePilot <span>AI</span></div>')
    with connect() as d:
        names = {r["id"]: r["name"] for r in rows(d, "SELECT * FROM accounts")}
    a = st.selectbox("Account workspace", list(names), format_func=names.get)
    page = st.radio("SUPPORT OPERATIONS", pages, key="page")
    st.divider()
    st.caption("LOCAL SIMULATOR")
    st.write(
        "●  "
        + os.getenv("CASEPILOT_PROVIDER", "offline").capitalize()
        + " · Synthetic data"
    )
    st.caption("Reviewer console · Replies stay in SQLite.")
crm = LocalCRM(a)
cases = crm.listing()
for c in cases:
    c.update(predict(c).model_dump())
active = [c for c in cases if c["status"] != "Resolved"]
pending = [c for c in cases if c["decision"] == "Pending"]
report = (
    json.loads((OUT / "benchmark.json").read_text())
    if (OUT / "benchmark.json").exists()
    else None
)
st.html(
    f'<div class="eyebrow">{escape(names[a].upper())} &nbsp; / &nbsp; SUPPORT OPERATIONS</div>'
)
st.title(page)
if "notice" in st.session_state:
    st.success(st.session_state.pop("notice"))


def go(index, i):
    st.session_state.page = pages[index]
    st.session_state[f"selected{a}"] = i


def refresh(message):
    st.session_state.notice = message
    st.rerun()


def choose(options):
    if not options:
        st.info("No cases in this queue.")
        return None
    lookup = {r["id"]: r for r in options}
    key = f"selected{a}"
    if st.session_state.get(key) not in lookup:
        st.session_state[key] = next(iter(lookup))
    selected = st.selectbox(
        "Support case",
        list(lookup),
        format_func=lambda i: f"#{i}   ·   {lookup[i]['title']}",
        key=key,
    )
    return lookup[selected]


def queue(items):
    for c in items:
        p, t, b = st.columns([1, 5, 1.6])
        p.badge(
            c["priority"],
            color={"P1": "red", "P2": "orange", "P3": "blue", "P4": "gray"}[
                c["priority"]
            ],
        )
        t.text(c["title"])
        t.caption(
            f"#{c['id']}   ·   {c['product']}   ·   {c['severity']}   ·   {c['decision'] or c['status']}"
        )
        b.button("Open", key="open" + str(c["id"]), on_click=go, args=(2, c["id"]))
    if not items:
        st.caption("No matches.")


def evidence(s):
    st.caption("EXECUTION TRACE")
    st.write(" → ".join(x.replace("_", " ").title() for x in s["trace"]))
    if s.get("reason"):
        st.warning("Engineer review required · " + s["reason"])
    else:
        st.success("Citations and response template verified")
    st.write(
        "**Prediction**",
        s["triage"]["category"],
        "·",
        s["triage"]["priority"],
        "·",
        s["triage"]["severity"],
    )
    if s["triage"]["questions"]:
        st.write(*s["triage"]["questions"])
    with st.expander("Retrieved runbooks", expanded=True):
        for doc in s.get("docs", []):
            st.write(f"**{doc['id']} · {doc['title']}**  ·  {doc['score']:.2f}")
            st.text(redact(doc["body"]))
        if not s.get("docs"):
            st.caption("No matches")
    with st.expander("CRM evidence & read log"):
        st.json(
            {
                k: s.get(k)
                for k in ["customer", "service", "subscription", "history", "tools"]
            }
        )
    with st.expander("Similar cases & duplicates"):
        st.json({k: s.get(k) for k in ["duplicates", "resolved", "similar"]})


def display():
    if page == pages[0]:
        st.caption("Current workload · Predicted priority for unresolved cases")
        m = st.columns(4)
        for col, label, value in zip(
            m,
            ["Open cases", "Awaiting review", "Critical impact", "Benchmark recall@3"],
            [
                len(active),
                len(pending),
                sum(c["priority"] == "P1" for c in active),
                f"{report['summary']['Agentic RAG']['recall3']:.1%}" if report else "—",
            ],
            strict=False,
        ):
            col.metric(label, value)
        left, right = st.columns([1.7, 1])
        with left.container(border=True):
            st.subheader("Next in queue")
            queue(sorted(active, key=lambda c: c["priority"])[:5])
        with right.container(border=True):
            st.subheader("Priority mix")
            counts = Counter(c["priority"] for c in active)
            for label, color in zip(
                ["P1 · Critical", "P2 · High", "P3 · Moderate", "P4 · Low"],
                ["#d65750", "#eea54a", "#297aaf", "#4aa993"],
                strict=False,
            ):
                n = counts[label[:2]]
                st.html(
                    f'{label}<b style="float:right">{n}</b><div class="rail"><div style="width:{100 * n / max(1, len(active))}%;background:{color}"></div></div>'
                )
            st.caption("Benchmark covers all synthetic accounts.")
            st.button("Explore benchmark", on_click=go, args=(5, cases[0]["id"]))
    elif page == pages[1]:
        with st.expander("Create a synthetic case"):
            with st.form(f"intake{a}", clear_on_submit=True):
                product = st.selectbox("Product", ["Desk", "Relay", "Vault"])
                subject = st.text_input("Subject", max_chars=90)
                body = st.text_area("Description · fictional data only", max_chars=380)
                if st.form_submit_button("Approve & create case"):
                    try:
                        ticket = Intake(product=product, title=subject, body=body)
                    except ValidationError:
                        st.error(
                            "Use a plain English subject of at least four characters and include a description."
                        )
                    else:
                        refresh(f"Created case #{crm.intake(ticket)}.")
        x, y, z = st.columns([3, 1, 1])
        q = x.text_input("Search", placeholder="Case number, issue or product").lower()
        status = y.selectbox("Status", ["All", *sorted({c["status"] for c in cases})])
        priority = z.selectbox("Priority", ["All", "P1", "P2", "P3", "P4"])
        st.caption(
            f"{names[a]} · Contact {crm.read('get_customer_account', cases[0]['id'])['contact']} · Rule-based priority and severity"
        )
        with st.container(border=True):
            queue(
                [
                    c
                    for c in cases
                    if status in ("All", c["status"])
                    and priority in ("All", c["priority"])
                    and q
                    in " ".join(
                        str(c[k]) for k in ["id", "product", "title", "body"]
                    ).lower()
                ]
            )
    elif page in pages[2:4]:
        reviewing = page == pages[3]
        c = choose(pending if reviewing else cases)
        if c:
            i = c["id"]
            st.caption(
                f"{c['product']}   /   {c['status']}   /   {c['decision'] or 'Unreviewed'}"
            )
            st.text(redact(c["body"]))
            s = crm.review(i)
            if not reviewing:
                if st.button(
                    "Run investigation",
                    type="primary",
                    disabled=c["status"] == "Resolved",
                ):
                    submit(crm, i)
                    refresh("Investigation saved for human review.")
                with st.expander("Current history and notes"):
                    st.json(crm.read("retrieve_case_history", i))
                    note = st.text_input("Internal note", max_chars=500, key=f"note{i}")
                    if st.button("Approve & add note", disabled=not note.strip()):
                        action = "add_case_note"
                        crm.execute(action, i, note, grant(crm, i, action, note))
                        refresh("Note recorded.")
            if s:
                left, right = st.columns(2)
                with left.container(border=True):
                    evidence(s)
                with right.container(border=True):
                    st.subheader("Customer reply")
                    if not reviewing:
                        st.text(s["draft"])
                        if c["decision"] == "Pending":
                            st.button("Review recommendation", on_click=go, args=(3, i))
                    else:
                        blocked = s["route"] == "escalate"
                        msg = st.text_area(
                            "Proposed message",
                            s["draft"],
                            height=280,
                            key=c["version"],
                            disabled=blocked,
                            max_chars=2000,
                        )
                        verified = False
                        if not blocked:
                            st.caption(
                                "You may omit the greeting or closing, use “Hi,” or “Thanks for reaching out.” Keep the evidence lines intact."
                            )
                            verified = st.checkbox(
                                "I verified the troubleshooting steps resolved this simulated case.",
                                key="verify" + c["version"],
                            )
                        for action, label in [
                            ("Approve", "Approve reply & resolve"),
                            ("Reject", "Reject"),
                            ("Investigate", "Request further investigation"),
                            ("Escalate", "Assign to engineer"),
                        ]:
                            if action == "Approve" and blocked:
                                continue
                            if st.button(
                                label,
                                type="primary"
                                if action in ("Approve", "Escalate")
                                else "secondary",
                                disabled=action == "Approve" and not verified,
                            ):
                                decide(
                                    crm,
                                    i,
                                    Decision(
                                        version=c["version"],
                                        choice=action,
                                        message=msg,
                                        verified=verified,
                                    ),
                                )
                                refresh(f"#{i} · {action} recorded.")
        if reviewing:
            st.subheader("Approval history")
            with connect() as d:
                st.dataframe(
                    rows(
                        d,
                        "SELECT at,cid,action,result FROM activity WHERE account=? AND action IN ('human_review','human_grant','propose_article','create_knowledge_article') ORDER BY rowid DESC",
                        (a,),
                    ),
                    hide_index=True,
                )
    elif page == pages[4]:
        q = st.text_input("Find a runbook", placeholder="Try OAuth, K09 or dashboard")
        for r in sorted(crm.library(), key=lambda r: r["published"]):
            if (
                q.lower()
                not in " ".join(
                    r[k] for k in ["id", "title", "body", "product"]
                ).lower()
            ):
                continue
            with st.expander(
                f"{r['id']}  ·  {r['title']}   /   {r['product']}  ·  {'Published' if r['published'] else 'Proposed'}",
                expanded=not r["published"],
            ):
                st.text(redact(r["body"]))
                if r["source"]:
                    i = int(r["id"][1:])
                    st.caption(
                        f"Confirmed in #{i} · [service] [subscription] · Exact runbook duplicate of {r['source']}"
                    )
                    if not r["published"] and st.button(
                        "Approve as account reference", key=r["id"]
                    ):
                        action = "create_knowledge_article"
                        crm.execute(action, i, r["id"], grant(crm, i, action, r["id"]))
                        refresh("Published to this account.")
                else:
                    st.caption(f"Curated source [{r['id']}] · {r['category']}")
    else:
        st.caption(f"Offline · {BACKEND} · Fresh synthetic fixtures · No LLM judge")
        if st.button("Run benchmark", type="primary"):
            with st.spinner("Running both methods…"):
                save(run())
            refresh("Benchmark reports updated.")
        if report:
            st.dataframe(
                [dict(method=k, **v) for k, v in report["summary"].items()],
                hide_index=True,
            )
            st.caption(
                "Rates are fractions. Grounding checks only answered cases. Latency is in milliseconds."
            )
            failures = st.checkbox("Only failed checks")
            results = [r for r in report["scenarios"] if not failures or r["failures"]]
            st.dataframe(
                [
                    dict(
                        case=r["case"],
                        method=r["mode"],
                        route=r["route"],
                        failed=", ".join(r["failures"]),
                        reason=r["reason"],
                        **r["metrics"],
                    )
                    for r in results
                ],
                hide_index=True,
            )
            if results:
                st.json(
                    st.selectbox(
                        "Inspect scenario",
                        results,
                        format_func=lambda r: f"#{r['case']} · {r['mode']}",
                    )
                )
            st.download_button(
                "Download JSON", json.dumps(report, indent=2), "benchmark.json"
            )


try:
    display()
except ValueError as err:
    st.error(str(err))
except sqlite3.Error:
    st.error("Storage unavailable. Refresh and retry.")
