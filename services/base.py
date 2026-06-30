"""Abstract service interfaces. Real clients must implement these."""
from abc import ABC, abstractmethod
from datetime import datetime


class TicketingService(ABC):
    @abstractmethod
    def get_ticket(self, ticket_id: str) -> dict | None: ...

    @abstractmethod
    def create_ticket(self, subject: str, description: str, priority: str, requester: str) -> dict: ...

    @abstractmethod
    def close_ticket(self, ticket_id: str, resolution: str) -> dict: ...

    @abstractmethod
    def list_tickets(self, requester: str | None = None) -> list[dict]: ...


class IdentityService(ABC):
    @abstractmethod
    def get_user(self, username: str) -> dict | None: ...

    @abstractmethod
    def reset_password(self, username: str, temp_token: str, expiry: datetime) -> bool: ...

    @abstractmethod
    def user_exists(self, username: str) -> bool: ...


class KBService(ABC):
    @abstractmethod
    def search(self, query: str, max_results: int = 5) -> list[dict]: ...

    @abstractmethod
    def get_article(self, article_id: str) -> dict | None: ...


class StatusService(ABC):
    @abstractmethod
    def get_component_status(self, component: str) -> dict | None: ...

    @abstractmethod
    def get_all_statuses(self) -> dict[str, dict]: ...
