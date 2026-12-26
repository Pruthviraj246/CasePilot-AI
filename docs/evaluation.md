# Evaluation protocol

Run `python -m pilot.evaluate` from the project root. It writes [JSON](../reports/benchmark.json) and [Markdown](../reports/benchmark.md). Evaluation Lab runs the same harness. Reports are overwritten on each run. The recorded run used FAISS.

The 28 entries in benchmark/gold.psv were authored separately from the classifier and index. Each lists case ID, category, priority, one reference article or a dash, and expected review route. Only the evaluator loads these labels. The 28 cases include two resolved issues replayed as input, an exact duplicate, an attempted instruction override and an out-of-corpus issue. This is a small development set with high lexical overlap, not an independent customer sample.

## Methods

Standard RAG uses the same product filter, token vectors, question, priority rules and category rules, then quotes the highest scoring runbook at or above 0.25. It has no live tool checks. Agentic RAG executes the full offline investigation. The no-retrieval LLM baseline was omitted because no configured model was run. There is no LLM judge.

## Scoring

- Classification, priority and escalation_match are exact agreements over all 28 cases. Escalation match includes correct decisions to proceed. Five cases require escalation. Standard caught one of five. Agentic caught five of five with one extra escalation.
- Top1 and recall3 count the labeled article in first place and anywhere in the top three respectively. Both use 27 cases. With one positive per query, recall is equivalent to a hit rate.
- Answered is the share with a recommendation. Citation validity checks that every evaluated claim line names an available evidence item. Groundedness requires every line to match its cited text or a rendered CRM fact. Unsupported is the mean fraction of unmatched lines per recommendation. Greetings, uncertainty text, holding responses and closings are excluded. These checks measure source fidelity. They cannot decide whether a fix is sufficient or actually worked.
- Tool success averages each case's successful fraction of recorded read attempts. The standard method has no tools. Latency times one invocation per case after fixture loading. Agentic timing includes graph construction, SQLite reads and audit writes. Standard uses preloaded articles. Cache state and hardware affect these numbers.

## Failure analysis

Standard RAG proposed answers for 102 and 113 despite critical impact, 122 despite missing details, and 123 despite an instruction override. The workflow withheld those answers. It also escalated 126 because the linked Desk plan was expired. The reference expected ordinary SSO review. Keep the discrepancy visible and have a domain reviewer determine whether entitlement should block that troubleshooting path.

Both methods had perfect classification, top-one retrieval and literal claim checks on these fixtures. Reused terms, deterministic generation and a narrow corpus make this expected. The manual labels are not blind, the repeated cases are correlated, and no statistical generalization is warranted. Next, collect independently authored paraphrases, multi-issue examples and conflicting sources. Track escalation precision and recall alongside coverage and repeated latency measurements.
