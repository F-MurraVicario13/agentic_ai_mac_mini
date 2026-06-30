"""
READ tools — idempotent, no side effects, no confirmation gate.
Each tool imports the module-level fake service singletons from services/.
"""
from __future__ import annotations

from typing import Type

from crewai.tools import BaseTool
from pydantic import BaseModel, ValidationError

import services
from core.formatting import format_kb_article, format_system_status, format_ticket
from guardrails.audit import audit_logger
from guardrails.confirmation import get_session_id
from tools.schemas import (
    CheckStatusInput,
    ListTicketsInput,
    LookupTicketInput,
    SearchKBInput,
    ToolResult,
)


class LookupTicketTool(BaseTool):
    name: str = "lookup_ticket"
    description: str = (
        "Look up a specific helpdesk ticket by its ID. "
        "Use when the user provides or references a ticket number."
    )
    args_schema: Type[BaseModel] = LookupTicketInput

    def _run(self, ticket_id: str) -> str:
        session = get_session_id()
        audit_logger.log(
            session_id=session,
            phase="TOOL_CALLED",
            tool_name=self.name,
            args={"ticket_id": ticket_id},
        )
        try:
            ticket = services.ticketing.get_ticket(ticket_id)
            if ticket is None:
                result = ToolResult(ok=False, error=f"Ticket '{ticket_id}' not found")
            else:
                result = ToolResult(
                    ok=True,
                    data={"formatted": format_ticket(ticket), "raw": ticket},
                )
        except Exception as exc:
            result = ToolResult(ok=False, error=f"Service error: {exc}")

        audit_logger.log(
            session_id=session,
            phase="TOOL_RESULT",
            tool_name=self.name,
            ok=result.ok,
            detail=result.error if not result.ok else None,
        )
        return result.to_agent_str()


class SearchKBTool(BaseTool):
    name: str = "search_knowledge_base"
    description: str = (
        "Search the IT knowledge base for articles matching a query. "
        "Use for how-to questions, troubleshooting guides, and policy lookups."
    )
    args_schema: Type[BaseModel] = SearchKBInput

    def _run(self, query: str, max_results: int = 3) -> str:
        session = get_session_id()
        audit_logger.log(
            session_id=session,
            phase="TOOL_CALLED",
            tool_name=self.name,
            args={"query": query, "max_results": max_results},
        )
        try:
            articles = services.knowledge_base.search(query, max_results=max_results)
            if not articles:
                result = ToolResult(ok=False, error="No articles found matching that query")
            else:
                formatted = "\n\n".join(format_kb_article(a) for a in articles)
                result = ToolResult(ok=True, data={"formatted": formatted, "count": len(articles)})
        except Exception as exc:
            result = ToolResult(ok=False, error=f"Service error: {exc}")

        audit_logger.log(
            session_id=session,
            phase="TOOL_RESULT",
            tool_name=self.name,
            ok=result.ok,
        )
        return result.to_agent_str()


class CheckStatusTool(BaseTool):
    name: str = "check_system_status"
    description: str = (
        "Check the operational status of an IT system component "
        "(e.g. email, vpn, active_directory, file_server, print_services). "
        "Use when the user reports an outage or asks if a system is up."
    )
    args_schema: Type[BaseModel] = CheckStatusInput

    def _run(self, component: str) -> str:
        session = get_session_id()
        audit_logger.log(
            session_id=session,
            phase="TOOL_CALLED",
            tool_name=self.name,
            args={"component": component},
        )
        try:
            status = services.system_status.get_component_status(component)
            if status is None:
                # Try returning all statuses so the model can find the right one
                all_statuses = services.system_status.get_all_statuses()
                known = ", ".join(all_statuses.keys())
                result = ToolResult(
                    ok=False,
                    error=f"Unknown component '{component}'. Known components: {known}",
                )
            else:
                formatted = format_system_status(component, status)
                result = ToolResult(ok=True, data={"formatted": formatted, "raw": status})
        except Exception as exc:
            result = ToolResult(ok=False, error=f"Service error: {exc}")

        audit_logger.log(
            session_id=session,
            phase="TOOL_RESULT",
            tool_name=self.name,
            ok=result.ok,
        )
        return result.to_agent_str()


class ListTicketsTool(BaseTool):
    name: str = "list_tickets"
    description: str = (
        "List helpdesk tickets, optionally filtered by requester username. "
        "Use when the user asks to see open tickets or all their tickets."
    )
    args_schema: Type[BaseModel] = ListTicketsInput

    def _run(self, requester: str | None = None) -> str:
        session = get_session_id()
        audit_logger.log(
            session_id=session,
            phase="TOOL_CALLED",
            tool_name=self.name,
            args={"requester": requester},
        )
        try:
            tickets = services.ticketing.list_tickets(requester=requester)
            if not tickets:
                result = ToolResult(ok=True, data={"formatted": "No tickets found.", "count": 0})
            else:
                lines = [format_ticket(t) for t in tickets]
                formatted = f"Found {len(tickets)} ticket(s):\n\n" + "\n\n".join(lines)
                result = ToolResult(ok=True, data={"formatted": formatted, "count": len(tickets)})
        except Exception as exc:
            result = ToolResult(ok=False, error=f"Service error: {exc}")

        audit_logger.log(
            session_id=session,
            phase="TOOL_RESULT",
            tool_name=self.name,
            ok=result.ok,
        )
        return result.to_agent_str()
