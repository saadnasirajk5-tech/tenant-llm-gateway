from pydantic import SecretStr  
from pydantic_settings import BaseSettings, SettingsConfigDict

class Settings(BaseSettings): 
    PRIMARY_LLM_API_KEY :SecretStr 
    PRIMARY_LLM_BASE_URL : str = "https://api.groq.com/openai/v1"
    PRIMARY_LLM_MODEL: str = "" 
    
    # Fallback LLM settings
    FALLBACK_LLM_API_KEY: SecretStr
    FALLBACK_LLM_BASE_URL: str = "https://generativelanguage.googleapis.com/v1beta/openai"
    FALLBACK_LLM_MODEL: str = "" 
    
    # Database & Security 
    DATABASE_URL: str  
    WEBHOOK_SECRET: SecretStr 
    
    model_config = SettingsConfigDict(
        env_file=".env", 
        env_file_encoding="utf-8",
        extra="ignore", 
    )  
    
settings = Settings() #type: ignore
    

























































































































