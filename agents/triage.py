"""
Single TriageAgent that classifies every helpdesk request and routes it to the right tool.

Design constraints:
- The agent may ONLY communicate through tool calls; all math, state, and I/O is in tools/.
- max_iter is capped at settings.max_agent_iterations to prevent runaway loops.
- If the model fails to emit a valid tool call (prose description instead), the crew
  finishes with whatever partial output it has — the fallback is handled in app.py.
"""
from crewai import Agent, Crew, Process, Task
from crewai.llm import LLM

from config import settings
from tools.read_tools import CheckStatusTool, ListTicketsTool, LookupTicketTool, SearchKBTool
from tools.write_tools import CloseTicketTool, CreateTicketTool, ResetPasswordTool

# ---------------------------------------------------------------------------
# Tool instances — shared across the crew
# ---------------------------------------------------------------------------

_all_tools = [
    LookupTicketTool(),
    SearchKBTool(),
    CheckStatusTool(),
    ListTicketsTool(),
    ResetPasswordTool(),
    CreateTicketTool(),
    CloseTicketTool(),
]


def _make_llm() -> LLM:
    """Build the LLM handle. Called at crew-creation time (not import time) so
    tests that never build a crew don't need Ollama to be running."""
    return LLM(
        model=settings.ollama_model,
        base_url=settings.ollama_base_url,
        # Keep temperature low for reliable tool-call routing
        temperature=0.1,
    )


def build_crew(request: str) -> Crew:
    """
    Construct a fresh Crew for each helpdesk request.
    A fresh Crew avoids state leakage between sessions.
    """
    llm = _make_llm()

    triage_agent = Agent(
        role="IT Helpdesk Triage Specialist",
        goal=(
            "Understand the user's IT issue and resolve it using the available tools. "
            "For READ operations (lookups, searches, status checks) execute immediately and return the result. "
            "For WRITE operations (password resets, ticket creation/closure) propose the action via the tool "
            "and stop — tell the user the action is awaiting their approval; do NOT claim it is done."
        ),
        backstory=(
            "You are an experienced IT helpdesk specialist at a mid-sized company. "
            "You handle password resets, ticket management, system status checks, and KB lookups. "
            "You are precise, concise, and always use tools instead of guessing. "
            "You never perform arithmetic yourself and never make up ticket IDs or usernames. "
            "When a tool returns [PENDING CONFIRMATION], you ALWAYS relay this to the user verbatim "
            "and do not proceed further — human approval is required."
        ),
        tools=_all_tools,
        llm=llm,
        max_iter=settings.max_agent_iterations,
        verbose=False,  # set True for debug output in terminal
        allow_delegation=False,
    )

    task = Task(
        description=(
            "Handle this IT helpdesk request from the user:\n\n"
            "{request}\n\n"
            "Instructions:\n"
            "1. Identify what the user needs.\n"
            "2. Choose the appropriate tool and call it.\n"
            "3. If the tool returns [PENDING CONFIRMATION], inform the user that the action "
            "has been proposed and is awaiting their approval — DO NOT say it has been completed.\n"
            "4. For READ operations, present the tool result clearly and concisely.\n"
            "5. If no suitable tool exists for the request, say so and suggest the user contact "
            "the helpdesk directly."
        ),
        expected_output=(
            "A clear, helpful response addressing the user's request. "
            "For WRITE operations: confirm that the action has been PROPOSED (not executed) "
            "and tell the user to approve or deny it. "
            "For READ operations: present the retrieved information."
        ),
        agent=triage_agent,
    )

    return Crew(
        agents=[triage_agent],
        tasks=[task],
        process=Process.sequential,
        verbose=False,
    )


def run_helpdesk(request: str) -> tuple[str, bool]:
    """
    Run a single helpdesk request through the crew.

    Returns (agent_response: str, has_pending_action: bool).
    Catches all exceptions so the UI never sees a raw traceback.
    """
    from guardrails.confirmation import registry

    try:
        crew = build_crew(request)
        result = crew.kickoff(inputs={"request": request})
        response = str(result.raw) if hasattr(result, "raw") else str(result)
    except Exception as exc:
        response = (
            f"I wasn't able to complete your request due to a system error: {exc}\n"
            "Please try again or contact your IT administrator directly."
        )

    has_pending = len(registry.all_pending()) > 0
    return response, has_pending
