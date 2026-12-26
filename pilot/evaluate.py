"""Offline comparative benchmark. Only this module reads the reference labels."""

import json
import re
from pathlib import Path
from statistics import mean
from tempfile import TemporaryDirectory
from time import perf_counter

from .crm import ROOT, LocalCRM, database, records, setup
from .flow import CAUTION, CLOSINGS, GREETINGS, investigate, predict
from .rag import search

OUT = ROOT.parent / "reports"


def score(state, expected, agent):
    cat, priority, ref, route = expected
    docs = state.get("docs", [])
    ids = [r["id"] for r in docs]
    answer = state["draft"]
    tools = state.get("tools", [])
    row = dict(
        classification=state["triage"]["category"] == cat,
        priority=state["triage"]["priority"] == priority,
        top1=(ids[:1] == [ref]) if ref != "-" else None,
        recall3=ref in ids if ref != "-" else None,
        escalation_match=state["route"] == route,
        tool_success=mean(int(t["ok"]) for t in tools) if tools else None,
        answered=state["route"] == "review",
    )
    if row["answered"]:
        evidence = {r["id"]: r["body"] for r in docs}
        if agent:
            svc = state["service"]
            sub = state["subscription"]
            evidence.update(
                service=f"{svc['name']} service status is {svc['status']}",
                subscription=f"Your {sub['plan']} subscription is {sub['status']}",
            )
        claims = [
            x
            for x in answer.splitlines()
            if x and x not in [*GREETINGS, *CLOSINGS, CAUTION]
        ]
        citations = [re.fullmatch(r"(.+) \[([\w]+)\]\.?", x) for x in claims]
        valid = [bool(m and m[2] in evidence) for m in citations]
        matches = [bool(m and evidence.get(m[2]) == m[1]) for m in citations]
        row.update(
            citation_valid=bool(valid) and all(valid),
            grounded=bool(matches) and all(matches),
            unsupported=1 - mean(matches) if matches else 1,
        )
    return row


def run():
    results = []
    with TemporaryDirectory() as folder:
        token = database.set(str(Path(folder) / "eval.sqlite"))
        try:
            setup()
            cases = {
                c["id"]: (crm, c)
                for crm in map(LocalCRM, [1, 2, 3])
                for c in crm.listing()
            }
            library = LocalCRM(1).library()
            for key, *expected in records("../benchmark/gold.psv"):
                crm, c = cases[int(key)]
                for mode in ["Standard RAG", "Agentic RAG"]:
                    start = perf_counter()
                    agent = mode == "Agentic RAG"
                    if agent:
                        s = investigate(crm, c["id"], "offline")
                    else:
                        docs = search(
                            [x for x in library if x["product"] == c["product"]],
                            c["title"] + " " + c["body"],
                        )
                        hit = docs and docs[0]["score"] >= 0.25
                        s = dict(
                            docs=docs,
                            triage=predict(c).model_dump(),
                            draft=f"{docs[0]['body']} [{docs[0]['id']}]"
                            if hit
                            else "Needs investigation",
                            route="review" if hit else "escalate",
                        )
                    elapsed = round((perf_counter() - start) * 1000, 3)
                    metrics = score(s, expected, agent)
                    failures = [
                        k for k, v in metrics.items() if v is False and k != "answered"
                    ]
                    results.append(
                        dict(
                            case=int(key),
                            mode=mode,
                            expected=expected,
                            prediction=s["triage"],
                            route=s["route"],
                            sources=[x["id"] for x in s.get("docs", [])],
                            response=s["draft"],
                            reason=s.get("reason", ""),
                            failures=failures,
                            metrics=dict(metrics, latency_ms=elapsed),
                        )
                    )
        finally:
            database.reset(token)
    summary = {}
    for mode in ["Standard RAG", "Agentic RAG"]:
        group = [r["metrics"] for r in results if r["mode"] == mode]
        summary[mode] = {}
        for k in sorted(set().union(*group)):
            values = [float(m[k]) for m in group if m.get(k) is not None]
            summary[mode][k] = round(mean(values), 4) if values else None
    from .rag import BACKEND

    return dict(backend=BACKEND, summary=summary, scenarios=results)


def save(report):
    OUT.mkdir(exist_ok=True)
    (OUT / "benchmark.json").write_text(json.dumps(report, indent=2), encoding="utf8")
    a, b = report["summary"].values()
    lines = [
        "# Offline benchmark",
        "",
        "Rates are fractions. Latency is the mean in milliseconds. See [methodology](../docs/evaluation.md).",
        "",
        "Metric | Standard RAG | Agentic RAG",
        "---|---:|---:",
    ]
    lines.extend(f"{k} | {a[k] if a[k] is not None else '—'} | {b[k]}" for k in a)
    lines += [
        "",
        "## Scenario results",
        "",
        "Case | Method | Route | Sources | Failed checks | Reason",
        "---|---|---|---|---|---",
    ]
    for r in report["scenarios"]:
        lines.append(
            f"{r['case']} | {r['mode']} | {r['route']} | {', '.join(r['sources'])} | {', '.join(r['failures'])} | {r['reason']}"
        )
    (OUT / "benchmark.md").write_text("\n".join(line.rstrip() for line in lines) + "\n", encoding="utf8")


if __name__ == "__main__":
    result = run()
    save(result)
    print(result["summary"])
