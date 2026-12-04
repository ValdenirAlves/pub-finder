from pathlib import Path

from pydantic import SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=Path(__file__).resolve().parents[2] / ".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    google_maps_api_key: SecretStr = SecretStr("")
    google_maps_map_id: str = ""
    google_places_api_key: SecretStr = SecretStr("")
