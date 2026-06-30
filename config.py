"""
Central configuration. All values are overridable via environment variables
prefixed with HELPDESK_ (e.g. HELPDESK_OLLAMA_MODEL).
"""
from pydantic_settings import BaseSettings
from pydantic import Field


class Settings(BaseSettings):
    # LLM
    ollama_model: str = Field(
        default="ollama_chat/qwen3:8b",
        description="CrewAI LLM model string; ollama_chat/ prefix routes through chat/tools endpoint",
    )
    ollama_base_url: str = Field(default="http://localhost:11434")

    # Agent safety limits
    max_agent_iterations: int = Field(default=5)
    tool_timeout_seconds: int = Field(default=30)

    # Audit
    audit_log_path: str = Field(default="audit.jsonl")

    model_config = {"env_prefix": "HELPDESK_", "env_file": ".env", "env_file_encoding": "utf-8"}


settings = Settings()
