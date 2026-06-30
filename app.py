"""
Streamlit UI — THIN LAYER ONLY. No business logic lives here.

Architecture note:
  This file owns UI state (st.session_state) and calls into agents/ and guardrails/.
  The orchestration call (run_helpdesk) could be moved behind a FastAPI endpoint
  without touching core/, services/, tools/, or guardrails/ — they have no Streamlit deps.

Single-user assumption:
  One Streamlit process + one Ollama instance serializes all requests.
  For multi-user, wrap run_helpdesk in a FastAPI POST /chat endpoint and move the
  PendingActionRegistry to a per-session store (Redis, DB).
"""
import uuid
from datetime import datetime, timezone

import streamlit as st

from guardrails.audit import audit_logger
from guardrails.confirmation import (
    deny_action,
    execute_confirmed,
    registry,
    set_session_id,
)

# ---------------------------------------------------------------------------
# Page config (must be first Streamlit call)
# ---------------------------------------------------------------------------

st.set_page_config(
    page_title="IT Helpdesk AI",
    page_icon="🖥️",
    layout="wide",
    initial_sidebar_state="expanded",
)

# ---------------------------------------------------------------------------
# Session state bootstrap
# ---------------------------------------------------------------------------


def _init_session() -> None:
    if "session_id" not in st.session_state:
        st.session_state.session_id = str(uuid.uuid4())[:8]
    if "messages" not in st.session_state:
        st.session_state.messages = []
    if "pending_action" not in st.session_state:
        st.session_state.pending_action = None
    if "processing" not in st.session_state:
        st.session_state.processing = False


_init_session()

# Keep the confirmation registry's session ID in sync with Streamlit's
set_session_id(st.session_state.session_id)

# ---------------------------------------------------------------------------
# Sidebar
# ---------------------------------------------------------------------------

with st.sidebar:
    st.title("🖥️ IT Helpdesk AI")
    st.caption(f"Session: `{st.session_state.session_id}`")
    st.divider()

    st.subheader("System Status")
    try:
        import services

        statuses = services.system_status.get_all_statuses()
        for component, status in statuses.items():
            icon = "🟢" if status.get("healthy") else "🔴"
            st.write(f"{icon} **{component.replace('_', ' ').title()}**")
            if not status.get("healthy"):
                st.caption(f"  ↳ {status.get('message', '')}")
    except Exception:
        st.warning("Could not load system status")

    st.divider()
    st.caption(
        "**READ** requests execute immediately.\n\n"
        "**WRITE** requests (password reset, ticket changes) require your approval."
    )

    if st.button("🗑️ Clear conversation", use_container_width=True):
        st.session_state.messages = []
        st.session_state.pending_action = None
        registry.clear()
        st.rerun()

# ---------------------------------------------------------------------------
# Main panel
# ---------------------------------------------------------------------------

st.header("IT Helpdesk")

# ── Chat history ──────────────────────────────────────────────────────────

for msg in st.session_state.messages:
    with st.chat_message(msg["role"]):
        st.markdown(msg["content"])

# ── Pending confirmation gate ─────────────────────────────────────────────

pending = st.session_state.pending_action

if pending is not None:
    payload = pending.payload
    st.divider()
    with st.container(border=True):
        st.warning("⚠️ **Action requires your approval before it executes**")
        st.markdown(f"**Proposed action:** {payload.action_description}")
        st.markdown("**Parameters:**")
        for k, v in payload.validated_args.items():
            st.markdown(f"- `{k}`: `{v}`")
        st.caption(f"Idempotency key: `{payload.idempotency_key}`")

        col_approve, col_deny, col_spacer = st.columns([1, 1, 4])
        approve_clicked = col_approve.button(
            "✅ Approve", key="approve_btn", type="primary", use_container_width=True
        )
        deny_clicked = col_deny.button(
            "❌ Deny", key="deny_btn", use_container_width=True
        )

        if approve_clicked:
            with st.spinner("Executing…"):
                result = execute_confirmed(payload.idempotency_key)
            audit_logger.log(
                session_id=st.session_state.session_id,
                phase="CONFIRMED",
                tool_name=payload.tool_name,
                idem_key=payload.idempotency_key,
                executor="human",
            )
            audit_logger.log(
                session_id=st.session_state.session_id,
                phase="EXECUTED",
                tool_name=payload.tool_name,
                idem_key=payload.idempotency_key,
                ok=result.ok,
                detail=result.error if not result.ok else None,
            )
            if result.ok and result.data:
                msg_content = result.data.get("formatted", str(result.data))
            elif not result.ok:
                msg_content = f"❌ Action failed: {result.error}"
            else:
                msg_content = "✅ Action completed successfully."

            st.session_state.messages.append(
                {"role": "assistant", "content": f"✅ **Action approved and executed:**\n\n{msg_content}"}
            )
            st.session_state.pending_action = None
            st.rerun()

        if deny_clicked:
            deny_action(payload.idempotency_key)
            audit_logger.log(
                session_id=st.session_state.session_id,
                phase="DENIED",
                tool_name=payload.tool_name,
                idem_key=payload.idempotency_key,
                executor="human",
            )
            st.session_state.messages.append(
                {"role": "assistant", "content": "❌ **Action cancelled by user.** No changes were made."}
            )
            st.session_state.pending_action = None
            st.rerun()

    st.divider()

# ── Audit trail ───────────────────────────────────────────────────────────

with st.expander("📋 Audit trail for this session", expanded=False):
    entries = audit_logger.read_session(st.session_state.session_id)
    if not entries:
        st.caption("No activity yet.")
    else:
        for entry in reversed(entries):
            ts = entry.get("ts", "")[:19].replace("T", " ")
            phase = entry.get("phase", "")
            tool = entry.get("tool", "")
            ok = entry.get("ok")
            detail = entry.get("detail", "")

            if phase in ("PROPOSED", "CONFIRMED", "EXECUTED", "DENIED"):
                icon = {"PROPOSED": "📋", "CONFIRMED": "✅", "DENIED": "❌", "EXECUTED": "⚡"}.get(
                    phase, "•"
                )
                color = "green" if phase in ("CONFIRMED", "EXECUTED") else (
                    "red" if phase == "DENIED" else "orange"
                )
                st.markdown(
                    f"`{ts}` {icon} **{phase}** — `{tool}` "
                    + (f"<span style='color:{color}'>ok={ok}</span>" if ok is not None else ""),
                    unsafe_allow_html=True,
                )
                if detail:
                    st.caption(f"  ↳ {detail}")

# ── Chat input ────────────────────────────────────────────────────────────

input_disabled = pending is not None or st.session_state.processing
placeholder = (
    "Approve or deny the pending action above before sending a new request…"
    if pending is not None
    else "Ask anything — e.g. 'reset Jane's password' or 'status of ticket TKT-20260101-AABB01'"
)

user_input = st.chat_input(placeholder, disabled=input_disabled)

if user_input and not input_disabled:
    # Display user message immediately
    st.session_state.messages.append({"role": "user", "content": user_input})
    with st.chat_message("user"):
        st.markdown(user_input)

    # Log the incoming request
    audit_logger.log(
        session_id=st.session_state.session_id,
        phase="REQUEST",
        request=user_input,
    )

    # Run the crew
    st.session_state.processing = True
    with st.chat_message("assistant"):
        with st.status("Thinking…", expanded=False) as status_box:
            try:
                # Import here so tests that don't need the agent don't pay startup cost
                from agents.triage import run_helpdesk

                response, has_pending = run_helpdesk(user_input)
                status_box.update(label="Done", state="complete", expanded=False)
            except Exception as exc:
                response = (
                    f"Sorry, I encountered an unexpected error: {exc}\n"
                    "Please check that Ollama is running (`ollama serve`) and try again."
                )
                has_pending = False
                status_box.update(label="Error", state="error")

        st.markdown(response)

    st.session_state.messages.append({"role": "assistant", "content": response})
    st.session_state.processing = False

    if has_pending:
        pending_actions = registry.all_pending()
        if pending_actions:
            # Store the first pending action (tools are designed to propose one at a time)
            st.session_state.pending_action = pending_actions[0]

    st.rerun()
