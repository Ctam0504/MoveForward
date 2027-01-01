from functools import lru_cache
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    # Service
    app_name: str = "Smart Timetable Assistant - Agent Service"
    app_version: str = "1.0.0"
    host: str = "0.0.0.0"
    port: int = 8000
    cors_origins: str = "*"

    # Unified LLM (OpenAI-compatible / OpenRouter preferred)
    llm_provider: str = ""  # e.g. "openai_compatible" or "ollama"
    llm_base_url: str = ""  # e.g. "https://openrouter.ai/api/v1"
    llm_api_key: str = ""
    llm_model: str = ""  # e.g. "openrouter/free"

    # LLM (Ollama fallback)
    ollama_base_url: str = "http://localhost:11434"
    ollama_api_key: str = ""
    ollama_model: str = "qwen2.5:7b"
    ollama_timeout_seconds: float = 120.0
    ollama_temperature: float = 0.2

    # Agent Loop Safety
    max_steps: int = 3
    agent_internal_secret: str = "dev-internal-agent-secret-change-me"
    app_timezone: str = "Asia/Ho_Chi_Minh"

    # Spring Boot BackEnd (Read-only from Agent!)
    backend_base_url: str = "http://localhost:8080"
    backend_timetable_path: str = "/api/events"
    backend_timeout_seconds: float = 10.0

    # Weather (Open-Meteo + TTL Cache)
    default_timezone: str = "auto"
    weather_cache_ttl_seconds: int = 900  # 15 minutes
    geocoding_cache_ttl_seconds: int = 86400  # 24 hours
    http_timeout_seconds: float = 10.0

    # Places (Google Places API New v1 + Fallback)
    google_places_api_key: str = ""
    places_language_code: str = "vi"
    places_region_code: str = "VN"
    places_max_results: int = 5


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    return Settings()
