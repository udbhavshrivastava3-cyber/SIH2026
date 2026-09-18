from functools import lru_cache

from pydantic_settings import BaseSettings


class Settings(BaseSettings):
    app_name: str = "ArthYukti"
    env: str = "dev"
    secret_key: str = "change_me_dev_secret_key_for_local_only"
    access_token_expire_minutes: int = 1440

    database_url: str = "postgresql+psycopg2://postgres:postgres@localhost:5433/gum"
    redis_url: str = "redis://localhost:6380/0"

    cors_origins: str = "http://localhost:5173,http://127.0.0.1:5173"

    # AI provider config
    llm_provider: str = ""  # openai|anthropic|groq|openrouter|agentrouter|ollama|gemini
    chat_model: str = ""
    analysis_model: str = ""
    embedding_model: str = ""
    groq_api_key: str = ""
    openai_api_key: str = ""
    anthropic_api_key: str = ""
    openrouter_api_key: str = ""
    openrouter_model: str = ""  # OpenRouter slugs differ from provider-native names
    agentrouter_api_key: str = ""
    agentrouter_model: str = ""  # AgentRouter model list is dynamic (see agentrouter.org/pricing)
    ollama_host: str = "http://localhost:11434"
    gemini_api_key: str = ""

    # Live commodity price feed (data.gov.in / Agmarknet). Falls back to the
    # public sample key when unset; set your own key for production quotas.
    govdata_api_key: str = ""

    model_config = {"env_file": ".env", "extra": "ignore"}

    @property
    def cors_origin_list(self) -> list[str]:
        return [o.strip() for o in self.cors_origins.split(",") if o.strip()]


@lru_cache
def get_settings() -> Settings:
    return Settings()


settings = get_settings()
