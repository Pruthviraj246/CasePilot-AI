"""CasePilot local support toolkit."""

import os

from dotenv import load_dotenv

load_dotenv()
os.environ["LANGSMITH_TRACING"] = "false"
os.environ["LANGCHAIN_TRACING_V2"] = "false"
