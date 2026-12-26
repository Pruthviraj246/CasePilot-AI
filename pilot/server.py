"""Single-account stdio MCP endpoint."""

import os
import sqlite3
from typing import Annotated

from mcp.server.fastmcp import FastMCP
from pydantic import Field

from .crm import LocalCRM, setup

Case = Annotated[int, Field(gt=0, le=999999)]
Payload = Annotated[str, Field(min_length=1, max_length=500)]
Token = Annotated[str, Field(min_length=32, max_length=100)]


def server(account, write=False):
    m = FastMCP("CasePilot")
    crm = LocalCRM(account)

    def register(name, mode):
        def read(case_id: Case):
            return safe(crm.read, name, case_id)

        def search(case_id: Case, query: Payload):
            return safe(crm.read, name, case_id, query)

        def execute(case_id: Case, value: Payload, approval: Token):
            return safe(crm.execute, name, case_id, value, approval)

        m.add_tool(
            {"read": read, "search": search, "write": execute}[mode],
            name=name,
            description=f"{mode} • {name.replace('_', ' ')} for this workspace only",
        )

    for name in (
        "get_customer_account",
        "get_subscription_status",
        "get_case_details",
        "retrieve_case_history",
        "check_product_status",
        "search_similar_cases",
    ):
        register(name, "read")
    register("search_knowledge_articles", "search")
    if write:
        for name in ("add_case_note", "update_case_status", "create_knowledge_article"):
            register(name, "write")
    return m


def safe(fn, *args):
    try:
        return fn(*args)
    except (ValueError, sqlite3.Error, IndexError):
        raise ValueError("Unavailable record or missing approval") from None


if __name__ == "__main__":
    setup()
    server(
        int(os.getenv("CASEPILOT_ACCOUNT", "1")), os.getenv("MCP_WRITES") == "1"
    ).run(transport="stdio")
