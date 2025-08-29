from pydantic_settings import BaseSettings
from typing import Optional

class Settings(BaseSettings):
    # MongoDB settings
    mongodb_url: str = "mongodb://localhost:27017"
    database_name: str = "guru_student_db"
    
    # API settings
    api_title: str = "Guru Student API"
    api_version: str = "1.0.0"
    debug: bool = False
    
    # JWT settings (for future authentication)
    jwt_secret: Optional[str] = None
    jwt_algorithm: str = "HS256"
    jwt_expire_minutes: int = 30
    
    # LLM Provider settings
    openai_api_key: Optional[str] = None
    openai_model: str = "gpt-4"
    openai_base_url: Optional[str] = None
    
    anthropic_api_key: Optional[str] = None
    anthropic_model: str = "claude-3-sonnet-20240229"
    
    # Fallback to OpenAI if no specific provider is set
    default_llm_provider: str = "openai"
    
    # LLM Configuration
    max_tokens: int = 2000
    temperature: float = 0.7
    timeout_seconds: int = 30
    
    class Config:
        env_file = ".env"
        case_sensitive = False

# Global settings instance
settings = Settings()

def get_settings() -> Settings:
    return settings
