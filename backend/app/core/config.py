from pydantic_settings import BaseSettings
from typing import Optional


class Settings(BaseSettings):
    APP_NAME: str = "CopyPilot"
    DEBUG: bool = True

    # Pacifica API
    PACIFICA_API_URL: str = "https://testnet.pacifica.ai/api/v1"
    PACIFICA_WS_URL: str = "wss://testnet.pacifica.ai/ws"
    PACIFICA_API_KEY: Optional[str] = None
    PACIFICA_SECRET_KEY: Optional[str] = None

    # Database
    DATABASE_URL: str = "sqlite:///./copypilot.db"

    class Config:
        env_file = ".env"


settings = Settings()
