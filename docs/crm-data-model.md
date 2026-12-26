# SQLite model

Table | Identity and relationships | Role
---|---|---
accounts | id | Operator scope
contacts | account → accounts.id | Fictional requester and reserved .invalid address
products | name | Simulated service status
subscriptions | account + product | Plan and entitlement state
cases | id, account, product | Issue title, body, lifecycle status
comments | cid → cases.id | Notes and simulated replies
history | cid, at | Case status events in UTC
activity | account, cid, at | Action name and outcome
feedback | cid | Seeded rating and explanation
articles | id, owner, source | Owner zero is shared. Other rows belong to one account
reviews | cid, version | Latest snapshot and decision
grants | token | Five-minute capability for one exact action

Relationships are enforced by application queries. SQLite foreign keys and row-level security are absent. IDs are global. Case reads verify ownership before child queries. The synthetic operator may switch accounts explicitly. The benchmark uses a temporary database with a context-local override, so reviewer actions cannot influence its fixtures.

Initial setup inserts 28 cases, with 127 and 128 already resolved. The API-authentication example 103 can retrieve 128. Case 101 has an exact duplicate in 121. Account 2 has an expired Desk subscription. The product on intake is supplied by the operator, and severity and priority are derived on demand. Use a new CASEPILOT_DB filename for a clean demo. Existing databases are seeded only when empty.
