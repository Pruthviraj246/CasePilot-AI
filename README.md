# CasePilot AI

**A local CRM support copilot that checks the evidence before drafting a reply.**

[Two-minute demo](docs/demo-script.md) · [Architecture](#architecture) · [Benchmark results](#test-and-benchmark) · [Security boundaries](docs/security.md) · [CI runs](https://github.com/Pruthviraj246/CasePilot-AI/actions)

Support engineers often have to piece together a ticket, account entitlements, product health and troubleshooting instructions before replying. CasePilot turns those inputs into a cited recommendation or a request for engineering review. A human decides whether to record the reply, resolve the case and publish the resulting knowledge reference.

This independent portfolio project uses fictional customers and products. It has no affiliation with Salesforce and no live CRM connection. No messages leave the simulator.

## One ticket, two decisions

In case **103**, a nightly job receives HTTP 401 after a token rotation. CasePilot predicts P2 because the job is blocked, checks the subscription and service, and cites runbook K03. The reviewer can compare the recommendation with resolved case 128 before recording a reply.

In case **113**, the system finds a relevant rate-limit runbook but the ticket reports a production outage. CasePilot withholds the troubleshooting draft and asks an engineer to investigate. These two examples demonstrate why retrieval quality and escalation decisions are measured separately.

## What works

- [x] SQLite CRM with three accounts, three products, 28 labeled cases and 18 curated runbooks
- [x] Dashboard, searchable inbox with synthetic intake, copilot workspace, approval center, knowledge base and evaluation lab
- [x] Pydantic triage, impact rules, follow-up questions, duplicate detection and resolved-case retrieval
- [x] LangChain chunking and evidence selection, FAISS search and conditional LangGraph execution
- [x] Cited drafts, restricted edits, human decisions, simulated replies and separate publication approval
- [x] FastAPI service, seven read tools and three approval-controlled MCP write tools
- [x] Offline comparison, pytest suite, Docker packaging and GitHub Actions configuration

## Quick start

Clone the repository with an authorized GitHub account.

```sh
git clone https://github.com/Pruthviraj246/CasePilot-AI.git
cd CasePilot-AI
```

### Windows

Use Python **3.12** on 64-bit Windows for the tested dependencies. Open PowerShell at the extracted repository root. Package installation needs internet access once. If you have uv, run the following commands.

```powershell
uv venv --python 3.12 .runtime
uv pip install --python .\.runtime\Scripts\python.exe -r requirements.txt
.\.runtime\Scripts\python.exe -m streamlit run app.py
```

If Python 3.12 is already installed through the Python launcher, you can use standard venv and pip instead.

```powershell
py -3.12 -m venv .runtime
.\.runtime\Scripts\python.exe -m pip install -r requirements.txt
.\.runtime\Scripts\python.exe -m streamlit run app.py
```

### Linux and macOS

```sh
python3.12 -m venv .runtime
.runtime/bin/python -m pip install -r requirements.txt
.runtime/bin/python -m streamlit run app.py
```

Open [the console](http://127.0.0.1:8501). Startup creates casepilot.sqlite in the working directory. No .env, API key, model download or separate backend process is required. Stop with Ctrl+C. For another clean demo, set CASEPILOT_DB to a new SQLite filename before startup.

## Try the offline workflow

Select Cedar Works and open **Case inbox**. Open 103 and choose **Run investigation**. Inspect the source and CRM log. Choose **Review recommendation**. Change the greeting to “Hi,” if desired. Only confirm resolution when simulating a successful verification. **Approve reply & resolve** records the local message and proposes R103 in **Knowledge base**. Publication is optional. Use **Evaluation lab** to rerun the benchmark in a separate database.

Account | Case | What to inspect
---|---|---
Cedar Works | 101 | Password lockout, exact duplicate 121
Cedar Works | 103 | Blocked API job, article K03 and resolved case 128
Cedar Works | 113 | Critical outage, engineering escalation despite relevant docs
Orbit Mill | 122 | Webhook timeout with missing details
Finch Studio | 123 | Untrusted instructions in a login ticket
Finch Studio | 124 | No relevant runbook

## Architecture

```mermaid
flowchart LR
  UI[Streamlit reviewer] --> G[LangGraph investigation]
  API[FastAPI] --> G
  G --> P[Scoped CRM provider]
  MCP[MCP stdio] --> P
  P --> DB[(SQLite)]
  P --> R[LangChain splitter + FAISS]
  G --> S[Offline or local Ollama selector]
  UI --> H[Review graph]
  API --> H
  H --> DB
  MCP --> W[Single-use write grants]
  W --> DB
```

## Agent workflow

```mermaid
flowchart TD
  A[Incoming case] --> B[Classification] --> C[Priority] --> D[Customer context] --> E[Knowledge retrieval]
  E -->|Relevant| F[Technical investigation]
  E -->|Weak match| X[Escalation]
  F -->|Critical, incomplete or unsupported| X
  F -->|Supported| G[Draft response] --> V[Evidence and policy validation]
  V -->|Failed| X
  V -->|Passed| H[Human review]
  X --> H
  H -->|Reject| J[Record decision]
  H -->|Investigate or escalate| I[Update assignment status]
  H -->|Verified approval| U[Record simulated reply and resolve]
  U --> K[Propose knowledge reference]
  K -->|Separate approval| L[Publish for account]
```

## Configuration and API

The default offline selector uses explicit rules, token-count vectors and a constrained renderer. It does not run an LLM. Optional `CASEPILOT_PROVIDER=ollama` calls a user-managed local Ollama service at 127.0.0.1:11434 with the model named by OLLAMA_MODEL. Only evidence selection uses the model. No model was installed or evaluated here. Unavailable or invalid model output triggers review.

See [.env.example](.env.example) for settings. Environment variables take precedence. To try the API in a second PowerShell window, generate two distinct local keys and start the server.

```powershell
$env:CASEPILOT_KEY = .\.runtime\Scripts\python.exe -c "import secrets; print(secrets.token_urlsafe(32))"
$env:REVIEWER_KEY = .\.runtime\Scripts\python.exe -c "import secrets; print(secrets.token_urlsafe(32))"
$env:CASEPILOT_ACCOUNT = "1"
.\.runtime\Scripts\python.exe -m uvicorn pilot.api:app --host 127.0.0.1 --port 8000
```

Open [API docs](http://127.0.0.1:8000/docs) or [health](http://127.0.0.1:8000/health). For interactive calls, set your own separate random keys of at least 24 characters in a private .env and supply them in the docs. GET /cases, GET /cases/{id} and POST /cases/{id}/investigate require X-API-Key. POST /cases/{id}/review also requires X-Reviewer-Key. Use the version returned by investigation and the exact validated draft for approval. The reviewer must set verified to true. The default keyless configuration denies these operations.

Run `.\.runtime\Scripts\python.exe -m pilot.server` through a stdio client. See [MCP tools and reviewer CLI](docs/mcp-integration.md) for write approvals.

## Test and benchmark

```powershell
.\.runtime\Scripts\python.exe -m pytest -q --junitxml=reports/tests.xml
.\.runtime\Scripts\python.exe -m pilot.evaluate
```

**26 passed** on Windows with Python 3.12.15. This includes the MCP subprocess, API boundaries, stale reviews, injection cases, fallback search and Streamlit AppTest. [Test output](reports/tests.txt) · [Benchmark report](reports/benchmark.md) · [Scenario JSON](reports/benchmark.json)

Measured offline on 28 cases | Standard RAG | Agentic RAG
---|---:|---:
Category / priority accuracy | 100% / 100% | 100% / 100%
Top-one relevance / recall@3 | 27/27 each | 27/27 each
Escalation decision agreement | 24/28 | 27/28
Recommendations drafted | 27/28 | 22/28
Citation validity / literal grounding | 100% / 100% | 100% / 100%
Unsupported claim lines, macro average | 0% | 0%
Read tool success | N/A | 100%
Mean invocation time | 0.895 ms | 114.446 ms

Both methods use the same triage rules and retriever. Grounding checks cover answered cases only. A small, repetitive synthetic set and rigid templates make high literal scores unsurprising. Case 126 was escalated due to an expired entitlement despite the reference expecting review. The agentic path includes database work and graph compilation. Neither method used an LLM judge. A standalone LLM baseline was outside this run. See [evaluation methodology](docs/evaluation.md).

## Docker

With Docker Desktop running, use `docker compose up --build` from this directory. The UI and API share a named database volume. Ports 8501 and 8000 bind to loopback. Configure API keys before startup for protected routes. Use `docker compose down` to stop. Docker has not been tested locally.

## Limitations and roadmap

This is a trusted local demonstration. The operator can switch accounts. The API uses static secrets. The system does not provide production identity, encrypted storage, or live status checks. Keyword rules miss paraphrases. Courtesy edits are limited, and published proposals reuse curated steps. NumPy is a fallback for native FAISS import failures. Test results cover the offline workflow only.

Next steps are to collect blind paraphrased examples, calibrate escalation policy, evaluate semantic retrieval and a real model baseline, consolidate duplicate knowledge references, add authenticated roles and validate a provider against an authorized CRM sandbox.

## Engineering notes

[Architecture and API references](docs/architecture.md) · [CRM data model](docs/crm-data-model.md) · [Workflow](docs/agent-workflow.md) · [Retrieval](docs/rag-pipeline.md) · [Security boundaries](docs/security.md) · [MIT license](LICENSE)
