# System boundaries

The trusted local operator runs Streamlit. The sidebar switches between three synthetic accounts. Each page constructs a scoped LocalCRM. FastAPI and the stdio server are alternative entry points with a fixed account selected at startup. Neither service must be running for the UI.

The Provider protocol in pilot/crm.py describes the read and controlled execution surface. The investigation consumes that interface directly. FastMCP delegates to the same implementation. The workflow avoids a subprocess per ticket. The operations console, review transactions and seed loader still rely on SQLite. A live adapter would also need a replacement review store and authorization model.

A case has two lifecycles. Investigation produces a JSON snapshot and a random version. The reviewer can leave, restart the process and return. A second graph executes inside a short SQLite transaction after a decision. A simulated reply, status event and knowledge proposal commit together. A changed case or changed evidence blocks resolution.

The offline path uses a LangChain recursive splitter, an in-memory FAISS index, a RunnableLambda around the evidence selector and LangGraph for routing. No model weights or credentialed services are needed. The optional Ollama selector sees only a category and approved candidate IDs and titles. Customer text never becomes a prompt.

## Compatibility references

The implementation follows the [LangGraph Graph API](https://docs.langchain.com/oss/python/langgraph/graph-api), [LangChain recursive splitter](https://docs.langchain.com/oss/python/integrations/splitters/recursive_text_splitter), [FAISS index overview](https://github.com/facebookresearch/faiss/wiki/Getting-started), [MCP Python SDK v1](https://github.com/modelcontextprotocol/python-sdk/tree/v1.x), [Ollama structured generation](https://docs.ollama.com/api/generate), [FastAPI testing](https://fastapi.tiangolo.com/tutorial/testing/) and [Streamlit AppTest](https://docs.streamlit.io/develop/api-reference/app-testing/st.testing.v1.apptest). Direct package versions are pinned to the Windows test environment. Transitive dependencies may change.
