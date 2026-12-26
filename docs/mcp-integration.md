# MCP over stdio

From the repository root use the project Python executable with arguments `-m pilot.server`. A client must launch this command as a subprocess with the repository as its working directory. A terminal waiting on stdin is expected. Set CASEPILOT_ACCOUNT to 1, 2 or 3 and use the same CASEPILOT_DB for the reviewer and server.

Tool | Inputs | Result
---|---|---
get_customer_account | case_id | Scoped account and contact
get_subscription_status | case_id | Product plan and status
get_case_details | case_id | Ticket fields
retrieve_case_history | case_id | Events, notes, simulated replies and feedback
search_knowledge_articles | case_id, query | Product-filtered matches
check_product_status | case_id | Simulated availability
search_similar_cases | case_id | Scoped neighbor list
add_case_note | case_id, value, approval | Internal note
update_case_status | case_id, value, approval | Investigating or Escalated
create_knowledge_article | case_id, value, approval | Publish an existing proposal such as R101

By default only the seven reads register. Set MCP_WRITES=1 for the other three. In a separate trusted terminal run `python -m pilot.review`. Enter account 1, case 101, add_case_note and a safe fictional note. Inspect the action and type YES. Supply the printed token as approval with the identical value. Tokens expire after five minutes. A mismatched value, wrong account or replay fails. Do not paste grants into tickets or public logs.

Resolution uses the review graph only. Publication requires a proposal produced from a confirmed resolution. An MCP client cannot mint a grant. Check the successful tool result before describing a change as complete. Run `python -m pytest -q -k "mcp or stdio"` for direct SDK and protocol checks.
