"""Application settings loaded from environment / .env file."""
from pydantic_settings import BaseSettings


class Settings(BaseSettings):
    # Database
    DATABASE_URL: str = "sqlite:///./argus.db"

    # Server
    APP_HOST: str = "127.0.0.1"
    APP_PORT: int = 8000
    APP_DEBUG: bool = False

    # Security & limits
    ARGUS_API_KEY: str = ""
    ALLOW_PRIVATE_TARGETS: bool = False
    MAX_CONCURRENT_SCANS: int = 3
    MAX_TARGETS: int = 50

    # Scanner timeouts (seconds)
    HTTP_TIMEOUT: int = 10
    SSL_TIMEOUT: int = 10
    DNS_TIMEOUT: int = 10
    PORT_SCAN_TIMEOUT: float = 0.5

    # Defaults
    DEFAULT_SCAN_INTERVAL_MINUTES: int = 60
    SCHEDULER_CHECK_INTERVAL_MINUTES: int = 1

    model_config = {"env_file": ".env", "env_file_encoding": "utf-8"}


settings = Settings()
