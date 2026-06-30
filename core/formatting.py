"""Pure formatting functions — no I/O, no LLM, fully unit-testable."""


def format_ticket(ticket: dict) -> str:
    status = ticket.get("status", "unknown").upper()
    assignee = ticket.get("assignee") or "Unassigned"
    return (
        f"Ticket {ticket['id']} [{status}]\n"
        f"  Priority : {ticket.get('priority', 'unknown')}\n"
        f"  Subject  : {ticket.get('subject', 'N/A')}\n"
        f"  Created  : {ticket.get('created_at', 'N/A')}\n"
        f"  Updated  : {ticket.get('updated_at', 'N/A')}\n"
        f"  Assignee : {assignee}"
    )


def format_user(user: dict) -> str:
    roles = ", ".join(user.get("roles", [])) or "none"
    return (
        f"User: {user['username']}\n"
        f"  Name   : {user.get('full_name', 'N/A')}\n"
        f"  Email  : {user.get('email', 'N/A')}\n"
        f"  Status : {user.get('status', 'N/A')}\n"
        f"  Roles  : {roles}"
    )


def format_kb_article(article: dict) -> str:
    return f"[KB-{article['id']}] {article['title']}\n{article.get('summary', '')}"


def format_system_status(component: str, status: dict) -> str:
    indicator = "✓" if status.get("healthy") else "✗"
    return f"{indicator} {component}: {status.get('message', 'unknown')}"


def format_confirmation_request(tool_name: str, description: str, args: dict) -> str:
    args_str = "\n".join(f"  {k}: {v}" for k, v in args.items())
    return (
        f"**Proposed action: {tool_name}**\n"
        f"{description}\n\n"
        f"Parameters:\n{args_str}"
    )


def format_tool_error(tool_name: str, error: str) -> str:
    return f"[{tool_name}] Error: {error}"
