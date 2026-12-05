import re
from pathlib import Path
from typing import Literal

from pydantic import IPvAnyNetwork, PositiveInt, SecretStr, field_validator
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
    app_env: Literal["development", "production"] = "development"
    rate_limit_enabled: bool = True
    rate_limit_per_ip_per_minute: PositiveInt = 12
    rate_limit_global_per_day: PositiveInt = 100
    rate_limit_global_per_month: PositiveInt = 3000
    trusted_hosts: list[str] = ["localhost", "127.0.0.1"]
    trusted_proxy_ips: list[IPvAnyNetwork] = []

    @field_validator("trusted_hosts")
    @classmethod
    def validate_hosts(cls, hosts: list[str]) -> list[str]:
        if not hosts or any(
            len(host) > 253
            or not all(re.fullmatch(r"[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?", label)
                       for label in host.lower().split("."))
            for host in hosts
        ):
            raise ValueError("Provide exact hostnames without schemes, ports or wildcards.")
        return [host.lower() for host in hosts]

    @field_validator("trusted_proxy_ips")
    @classmethod
    def validate_proxy_networks(cls, networks: list[IPvAnyNetwork]) -> list[IPvAnyNetwork]:
        if any(network.prefixlen == 0 for network in networks):
            raise ValueError("Trust only verified proxy addresses or narrow networks.")
        return networks
