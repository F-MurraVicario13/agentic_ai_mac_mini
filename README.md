# IT Helpdesk AI Agent

A private, local-first AI helpdesk powered by **Ollama + Qwen3 8B** (brain) and **deterministic Python** (hands).

## Architecture

```
UI (Streamlit)
  → Orchestration (CrewAI triage agent)
    → Tool Interface (Pydantic-validated)
      → Deterministic Core (math / policy / formatting)
        → Service Clients (fake in-memory, swap for real APIs)
          → external systems
```

**The LLM only emits tool calls.** It never performs arithmetic, holds state, or calls an external system directly. Every tool returns a structured `ToolResult`; Python executes all side effects.

## Quick Start

### 1. Install dependencies

```bash
pip install -r requirements.txt
```

### 2. Pull the model

```bash
ollama pull qwen3:8b
```

Ollama must be running (`ollama serve`) before you launch the app.

### 3. Run the helpdesk

```bash
streamlit run app.py
```

Open http://localhost:8501 in your browser.

## How the read/write confirmation flow works

### READ requests (instant)

Requests like *"what's the status of ticket TKT-20260101-AABB01"* or *"search for VPN setup guide"* are **idempotent** — the tool executes immediately and returns the result. No confirmation needed.

### WRITE requests (two-phase gate)

Requests like *"reset Jane's password"* or *"close ticket TKT-20260101-AABB01"* go through a **two-phase confirmation gate**:

```
Phase 1 — Propose (inside tool._run, during crew.kickoff)
  ① LLM emits a tool call with arguments
  ② Pydantic validates the input schema
  ③ Policy rules checked (protected accounts, rate limits, etc.)
  ④ A PendingAction (tool name + validated args + executor closure) is
     registered in the in-memory PendingActionRegistry
  ⑤ Tool returns "[PENDING CONFIRMATION]" — the agent tells the user
     the action has been PROPOSED, not executed

Phase 2 — Execute (triggered by Streamlit "Approve" click)
  ⑥ Streamlit renders the proposed action in a bordered confirmation box
  ⑦ User clicks ✅ Approve or ❌ Deny
  ⑧ On Approve: execute_confirmed(idem_key) runs the stored closure
  ⑨ Result appended to chat; audit entry written
  ⑩ Registry entry removed (double-click is a no-op)
```

**Nothing executes without the user's explicit click.**

## Running tests (no Ollama required)

```bash
pytest tests/ -v
```

All tests in `tests/test_core_*.py` and `tests/test_tools_*.py` pass with Ollama completely offline. They test the deterministic core logic and tool validation/error-handling contracts.

## Configuration

Override any setting via environment variable or a `.env` file:

| Variable | Default | Description |
|---|---|---|
| `HELPDESK_OLLAMA_MODEL` | `ollama_chat/qwen3:8b` | CrewAI LLM model string |
| `HELPDESK_OLLAMA_BASE_URL` | `http://localhost:11434` | Ollama API base URL |
| `HELPDESK_MAX_AGENT_ITERATIONS` | `5` | Max agent tool-call iterations |
| `HELPDESK_TOOL_TIMEOUT_SECONDS` | `30` | Per-tool timeout |
| `HELPDESK_AUDIT_LOG_PATH` | `audit.jsonl` | Path to the append-only audit log |

## Swapping a fake service for a real client

All fake implementations live in `services/`. Each has a corresponding abstract base class in `services/base.py`. To connect a real API, implement the ABC and swap the singleton in `services/__init__.py`:

```python
# services/__init__.py
from .ticketing import RealServiceNowClient   # your implementation
ticketing = RealServiceNowClient(api_key=os.environ["SN_API_KEY"])
```

Nothing in `tools/`, `agents/`, or `app.py` needs to change.

## Audit log

Every action is written to `audit.jsonl` as a structured JSON line:

```jsonl
{"ts":"2026-06-30T12:00:00Z","session":"abc12345","phase":"REQUEST","request":"reset jane's password"}
{"ts":"2026-06-30T12:00:01Z","session":"abc12345","phase":"PROPOSED","tool":"reset_password","args":{"username":"jane.doe","notify_user":true},"idem_key":"a3f8c1d2"}
{"ts":"2026-06-30T12:00:05Z","session":"abc12345","phase":"CONFIRMED","tool":"reset_password","idem_key":"a3f8c1d2","executor":"human"}
{"ts":"2026-06-30T12:00:05Z","session":"abc12345","phase":"EXECUTED","tool":"reset_password","idem_key":"a3f8c1d2","ok":true}
```

The audit log is the authoritative record — not the chat transcript.

## Model note

The `ollama_chat/` prefix in `ollama_chat/qwen3:8b` routes requests through Ollama's `/api/chat` endpoint, which supports tool-calling. Plain `ollama/` falls back to `/api/generate` and silently breaks structured tool calls. **Do not change this prefix.**
