import os
from dataclasses import dataclass
from pathlib import Path
from dotenv import load_dotenv

PROJECT_ROOT = Path(__file__).resolve().parents[1]
load_dotenv(PROJECT_ROOT / ".env")


@dataclass(frozen=True)
class Settings:
    openai_api_key: str = os.getenv("OPENAI_API_KEY", "")
    openai_enabled: bool = (
        os.getenv("SHRAMII_OPENAI_ENABLED", "false").lower() == "true"
        and bool(os.getenv("OPENAI_API_KEY", ""))
    )
    database_url: str = os.getenv("DATABASE_URL", "")
    mongodb_uri: str = os.getenv("MONGODB_URI", "")
    mongodb_database: str = os.getenv("MONGODB_DATABASE", "shramii_voice_ai")
    mock_mode: bool = os.getenv("SHRAMII_MOCK_MODE", "true").lower() == "true"
    langsmith_authorized: bool = (
        os.getenv("SHRAMII_LANGSMITH_AUTHORIZED", "false").lower() == "true"
        and bool(os.getenv("LANGSMITH_API_KEY", ""))
    )
    langsmith_tracing: bool = (
        os.getenv("LANGSMITH_TRACING", "false").lower() == "true"
        and os.getenv("SHRAMII_LANGSMITH_AUTHORIZED", "false").lower() == "true"
        and bool(os.getenv("LANGSMITH_API_KEY", ""))
    )
    langsmith_project: str = os.getenv("LANGSMITH_PROJECT", "shramii-repair-agent")


settings = Settings()

if not settings.langsmith_tracing:
    os.environ["LANGSMITH_TRACING"] = "false"
    os.environ["LANGCHAIN_TRACING_V2"] = "false"
