"""SDK Configuration."""

import os
from dataclasses import dataclass


@dataclass
class Config:
    """SDK configuration."""

    api_key: str | None = None
    api_url: str = "http://localhost:8000"
    timeout: float = 30.0
    max_retries: int = 3
    batch_size: int = 100
    flush_interval: float = 5.0

    def __post_init__(self):
        # Load from environment if not provided
        if self.api_key is None:
            self.api_key = os.environ.get("EURWB_API_KEY")

        env_url = os.environ.get("EURWB_API_URL")
        if env_url:
            self.api_url = env_url

        # Validate
        if not self.api_url:
            raise ValueError("API URL is required")

    @property
    def headers(self) -> dict:
        """Get request headers."""
        headers = {
            "Content-Type": "application/json",
            "User-Agent": "eurwb-python/0.1.0",
        }
        if self.api_key:
            headers["Authorization"] = f"Bearer {self.api_key}"
        return headers
