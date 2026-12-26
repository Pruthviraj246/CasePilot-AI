# Trust model

Use only invented data on a trusted local computer. The Streamlit operator has access to every demo workspace and can authorize writes. Bind to loopback. There is no login, identity provider, network tenant boundary or protection against someone editing the database, code or local environment. Local filesystem access is privileged.

- The API denies case access unless a key of at least 24 characters is configured. Decisions also require a distinct reviewer key. Keep .env out of source control. The MCP server uses process scope and separate, exact-value approvals.
- Account IDs come from the operator or service configuration. Scoped case lookups precede related reads. Published references are visible to the owning account. Benchmark output contains the fixed synthetic fixtures across all accounts.
- Input lengths and product choices are bounded. Common email, bearer token, key and phone patterns are redacted. Pattern matching is incomplete. Never enter real secrets. Audit rows record actions and outcomes without approvals or message payloads. SQLite stores local grants and snapshots in plaintext.
- Untrusted descriptions influence search and triage only. Retrieved text is compared to local curated records before use. The optional local selector cannot call tools. The renderer permits only known facts, a disclaimer and approved courtesy lines. Human approval is mandatory for a simulated message. No outbound delivery exists.
- Versions prevent stale approvals. Write tokens bind account, case, action, payload and expiry. SQLite serializes updates. The demo lacks distributed locking, tamper-resistant logs, actor identities and rate limiting.

Before using real data, add authenticated roles, tenant-level storage controls, encryption, retention limits, privacy review, independent security testing and an authorized CRM sandbox. Never expose this demo to the public internet.
