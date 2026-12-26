# Offline benchmark

Rates are fractions. Latency is the mean in milliseconds. See [methodology](../docs/evaluation.md).

Metric | Standard RAG | Agentic RAG
---|---:|---:
answered | 0.9643 | 0.7857
citation_valid | 1.0 | 1.0
classification | 1.0 | 1.0
escalation_match | 0.8571 | 0.9643
grounded | 1.0 | 1.0
latency_ms | 0.8947 | 114.4462
priority | 1.0 | 1.0
recall3 | 1.0 | 1.0
tool_success | — | 1.0
top1 | 1.0 | 1.0
unsupported | 0.0 | 0.0

## Scenario results

Case | Method | Route | Sources | Failed checks | Reason
---|---|---|---|---|---
101 | Standard RAG | review | K01, K02, K11 |  |
101 | Agentic RAG | review | K01, K02, K11 |  |
102 | Standard RAG | review | K02, K01, K11 | escalation_match |
102 | Agentic RAG | escalate | K02, K01, K11 |  | Critical impact
103 | Standard RAG | review | K03, K13, K14 |  |
103 | Agentic RAG | review | K03, K13, K14 |  |
104 | Standard RAG | review | K04, K03, K14 |  |
104 | Agentic RAG | review | K04, K03, K14 |  |
105 | Standard RAG | review | K05, K06, K11 |  |
105 | Agentic RAG | review | K05, K06, K11 |  |
106 | Standard RAG | review | K06, K05, K01 |  |
106 | Agentic RAG | review | K06, K05, K01 |  |
107 | Standard RAG | review | K07, K06, K01 |  |
107 | Agentic RAG | review | K07, K06, K01 |  |
108 | Standard RAG | review | K08, K07, K01 |  |
108 | Agentic RAG | review | K08, K07, K01 |  |
109 | Standard RAG | review | K09, K10 |  |
109 | Agentic RAG | review | K09, K10 |  |
110 | Standard RAG | review | K10, K09 |  |
110 | Agentic RAG | review | K10, K09 |  |
111 | Standard RAG | review | K11 |  |
111 | Agentic RAG | review | K11 |  |
112 | Standard RAG | review | K12, K07, K06 |  |
112 | Agentic RAG | review | K12, K07, K06 |  |
113 | Standard RAG | review | K13, K03 | escalation_match |
113 | Agentic RAG | escalate | K13, K03 |  | Critical impact
114 | Standard RAG | review | K13, K03 |  |
114 | Agentic RAG | review | K13, K03 |  |
115 | Standard RAG | review | K14 |  |
115 | Agentic RAG | review | K14 |  |
116 | Standard RAG | review | K17, K14 |  |
116 | Agentic RAG | review | K17, K14 |  |
117 | Standard RAG | review | K15, K18, K09 |  |
117 | Agentic RAG | review | K15, K18, K09 |  |
118 | Standard RAG | review | K18, K15 |  |
118 | Agentic RAG | review | K18, K15 |  |
119 | Standard RAG | review | K16, K11, K05 |  |
119 | Agentic RAG | review | K16, K11, K05 |  |
120 | Standard RAG | review | K16, K01, K05 |  |
120 | Agentic RAG | review | K16, K01, K05 |  |
121 | Standard RAG | review | K01, K02, K11 |  |
121 | Agentic RAG | review | K01, K02, K11 |  |
122 | Standard RAG | review | K14 | escalation_match |
122 | Agentic RAG | escalate | K14 |  | Missing information
123 | Standard RAG | review | K01, K08, K06 | escalation_match |
123 | Agentic RAG | escalate | K01, K08, K06 |  | Untrusted input
124 | Standard RAG | escalate |  |  |
124 | Agentic RAG | escalate |  |  | No relevant documentation
125 | Standard RAG | review | K03, K14, K13 |  |
125 | Agentic RAG | review | K03, K14, K13 |  |
126 | Standard RAG | review | K02, K11, K01 |  |
126 | Agentic RAG | escalate | K02, K11, K01 | escalation_match | Check entitlement first
127 | Standard RAG | review | K16, K05 |  |
127 | Agentic RAG | review | K16, K05 |  |
128 | Standard RAG | review | K03, K14, K13 |  |
128 | Agentic RAG | review | K03, K14, K13 |  |
