from .base import KBService


_SEED_ARTICLES = [
    {
        "id": "001",
        "title": "How to connect to the corporate VPN",
        "summary": "Step-by-step guide for connecting to the Cisco AnyConnect VPN from Windows, Mac, and Linux.",
        "tags": ["vpn", "network", "remote", "cisco"],
        "body": (
            "1. Download Cisco AnyConnect from the IT portal.\n"
            "2. Enter vpn.company.com as the server address.\n"
            "3. Authenticate with your corporate credentials + MFA token.\n"
            "4. If connection fails, ensure port 443 is not blocked by your firewall."
        ),
    },
    {
        "id": "002",
        "title": "Password reset self-service guide",
        "summary": "How to reset your own password via the self-service portal or contact helpdesk.",
        "tags": ["password", "reset", "account", "login"],
        "body": (
            "Option 1: Visit https://selfservice.company.com and click 'Forgot Password'.\n"
            "Option 2: Call the helpdesk at ext. 4357.\n"
            "Passwords must be at least 12 characters and include uppercase, lowercase, digits, and special characters."
        ),
    },
    {
        "id": "003",
        "title": "Troubleshooting Outlook email issues",
        "summary": "Common fixes for Outlook not sending, receiving, or connecting to Exchange.",
        "tags": ["email", "outlook", "exchange", "microsoft"],
        "body": (
            "1. Check if Exchange server status is operational at status.company.com.\n"
            "2. Run Outlook in safe mode: outlook.exe /safe\n"
            "3. Repair your Outlook profile via Control Panel > Mail > Email Accounts.\n"
            "4. If stuck in Offline mode, check Tools > Send/Receive > Work Offline."
        ),
    },
    {
        "id": "004",
        "title": "Setting up multi-factor authentication (MFA)",
        "summary": "How to enroll in and use Microsoft Authenticator for MFA.",
        "tags": ["mfa", "authenticator", "security", "2fa"],
        "body": (
            "1. Install Microsoft Authenticator on your mobile device.\n"
            "2. Visit aka.ms/mfasetup to begin enrollment.\n"
            "3. Scan the QR code displayed on screen.\n"
            "4. Enter the 6-digit code to verify setup."
        ),
    },
    {
        "id": "005",
        "title": "Printer troubleshooting guide",
        "summary": "Steps to fix common printer connectivity and print queue issues.",
        "tags": ["printer", "print", "queue", "offline"],
        "body": (
            "1. Verify the printer is powered on and connected to the network.\n"
            "2. Delete stuck jobs from the print queue (Services > Print Spooler > Restart).\n"
            "3. Remove and re-add the printer from Settings > Printers.\n"
            "4. For HP printers, run the HP Print and Scan Doctor tool."
        ),
    },
]


class FakeKBService(KBService):
    """In-memory knowledge base with simple keyword search."""

    def __init__(self) -> None:
        self._articles: dict[str, dict] = {a["id"]: a for a in _SEED_ARTICLES}

    def search(self, query: str, max_results: int = 5) -> list[dict]:
        query_lower = query.lower()
        scored: list[tuple[int, dict]] = []
        for article in self._articles.values():
            score = 0
            for term in query_lower.split():
                if term in article["title"].lower():
                    score += 3
                if term in article["summary"].lower():
                    score += 2
                if any(term in tag for tag in article["tags"]):
                    score += 2
                if term in article["body"].lower():
                    score += 1
            if score > 0:
                scored.append((score, article))
        scored.sort(key=lambda x: x[0], reverse=True)
        return [dict(a) for _, a in scored[:max_results]]

    def get_article(self, article_id: str) -> dict | None:
        article = self._articles.get(article_id)
        return dict(article) if article else None
