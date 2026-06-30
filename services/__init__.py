"""
Service singletons — swap fake implementations for real clients here.

To use a real API, replace the right-hand side:
    ticketing = RealJiraClient(api_key=settings.jira_api_key)
"""
from .ticketing import FakeTicketingService
from .identity import FakeIdentityService
from .knowledge_base import FakeKBService
from .system_status import FakeStatusService

ticketing: FakeTicketingService = FakeTicketingService()
identity: FakeIdentityService = FakeIdentityService()
knowledge_base: FakeKBService = FakeKBService()
system_status: FakeStatusService = FakeStatusService()
