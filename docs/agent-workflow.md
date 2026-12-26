# Investigation and review

1. Classification selects the first matching category pattern. An unknown topic remains Unknown. Product is supplied on the case.
2. Priority uses explicit impact cues. All-user outages or data loss map to P1, blocked work to P2, usage to P4 and other issues to P3. Missing details produce a sanitized follow-up question.
3. Context reads the account, subscription, history and nearest same-account cases. Matching titles and descriptions flag potential duplicates. Resolved neighbors are shown separately.
4. Retrieval searches published articles for the product. A weak top score takes the escalation edge.
5. Investigation checks service state, urgency, missing details, injection indicators, entitlement and category support. The first blocking reason is retained.
6. Drafting chooses a trusted passage and renders fixed, cited sentences. Validation checks the source, product, category, score, citation lines and restricted wording. Invalid model output reaches escalation through validation.
7. Human review persists the snapshot. Escalated drafts cannot be approved as answers. A reviewer may reject, request investigation or assign an engineer. These actions do not send a reply. A new investigation supersedes the previous version.
8. Approval requires confirmation that the checks worked. The resumption graph revalidates current evidence, writes a simulated reply, resolves the case and proposes an article. Knowledge approval is a separate operation.

The knowledge proposal captures the original runbook problem, confirmed steps, source ID and case reference. The case snapshot retains service and subscription evidence. The UI identifies the exact source duplicate. Publishing adds an account reference. It does not invent a new troubleshooting technique. Repeated references may crowd the top three. A future version could aggregate confirmations on one article.

The first read requires a valid case. A missing or unauthorized case fails closed. Later read failures can produce a holding response. Execution has no autonomous write loop. SQLite waits up to four seconds per connection and operational read failures receive one retry. The optional model uses an eight-second HTTP timeout.
