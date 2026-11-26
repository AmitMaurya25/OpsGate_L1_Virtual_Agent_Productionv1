# OpsGate L1 Virtual Agent — Production Package

## Run

Copy `.env.example` to `.env`, set `GROQ_API_KEY` or `OPENAI_API_KEY`, then run
`bash run.sh` on Linux/macOS or `run.bat` on Windows. If both keys are set, OpsGate
uses Groq. The user portal runs on port 8501 and the admin portal on 8502.

## Query flow

After local input validation and credential/injection checks, the configured chat model
chooses one of four routes. It answers general questions in the routing call itself.
For IT support questions it supplies search terms. The retriever ranks overlapping
KB passages, the model selects relevant candidates, then a separate call sees only the
selected passages and the question. OpsGate verifies every returned quote and displays
the corresponding KB section. If evidence is insufficient, it offers a ticket for the
original issue. The user can reply “raise it”, use the approval button, or decline the draft.

The other two routes handle operational lookups and explicit ticket requests. Approving
a draft saves it in the local SQLite ticket queue. Device diagnostics and Outlook dispatch
are simulated in this package. A missing key, provider failure, or malformed routing
response produces a model error. The test suite uses scripted model responses.

## Architecture & Files
- `src/opsgate/config.py` — Typed environment & provider settings
- `src/opsgate/schemas.py` — Pydantic v2 request, guardrail, RAG, and HITL ticket models
- `src/opsgate/guardrails.py` — Input validation, credential leak prevention, prompt injection checks
- `src/opsgate/db_center.py` — SQLite data center (`kb_documents`, `support_teams`, `service_tickets`, `memory_entries`, `telemetry_events`)
- `src/opsgate/rag_engine.py` — Chunk retrieval and lexical ranking
- `src/opsgate/llm.py` — Groq/OpenAI client, routing, relevance selection and grounded answer instructions
- `src/opsgate/mcp_tools.py` — Sandboxed MCP diagnostic, ITSM ticket/roster lookup & Outlook dispatch tools
- `src/opsgate/agent.py` — 4-path OpsGate L1 Virtual Agent orchestrator
- `src/user_app.py` — Light-theme User Portal (port 8501)
- `src/dev_app.py` — Light-theme Developer & Admin Portal (port 8502)
- `data/kb_seed.json` — Seed knowledge base runbooks
- `tests/test_agent.py` — Automated pytest suite covering all 4 paths and guardrails
- `run.sh` / `run.bat` — One-command bootstrap, test, and dual-portal launch scripts
