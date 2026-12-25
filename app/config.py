"""Configuration loading for PictureView."""

from __future__ import annotations

import ipaddress
import json
import os
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Iterable, Union

IPNetwork = Union[ipaddress.IPv4Network, ipaddress.IPv6Network]

BASE_DIR = Path(__file__).resolve().parent.parent

DEFAULT_ALLOWED_NETWORKS: tuple[str, ...] = (
    "127.0.0.1/32",
    "::1/128",
    "192.168.0.0/16",
    "10.0.0.0/8",
    "172.16.0.0/12",
)
DEFAULT_MAX_UPLOAD_MB = 50
BYTES_PER_MB = 1024 * 1024


def parse_networks(entries: Iterable[str]) -> tuple[IPNetwork, ...]:
    """Parse IP addresses or CIDR strings into IPv4Network / IPv6Network objects."""
    networks: list[IPNetwork] = []
    for raw in entries:
        item = raw.strip()
        if not item:
            continue
        try:
            networks.append(ipaddress.ip_network(item, strict=False))
        except ValueError as exc:
            raise ValueError(f"Invalid IP or CIDR entry '{item}'") from exc
    return tuple(networks)


@dataclass(frozen=True)
class Settings:
    """Application runtime settings."""

    works_dir: Path = field(default_factory=lambda: BASE_DIR / "works")
    static_dir: Path = field(default_factory=lambda: BASE_DIR / "static")
    allowed_networks: tuple[IPNetwork, ...] = field(
        default_factory=lambda: parse_networks(DEFAULT_ALLOWED_NETWORKS)
    )
    max_upload_size_bytes: int = DEFAULT_MAX_UPLOAD_MB * BYTES_PER_MB  # per image


def _env(name: str) -> str:
    return os.environ.get(name, "").strip()


def _read_config_file(config_path: Path | None) -> dict[str, Any]:
    """Read the JSON config file, returning {} when it is absent or not an object."""
    if config_path is None:
        env_path = _env("PICTUREVIEW_CONFIG")
        config_path = Path(env_path) if env_path else BASE_DIR / "config.json"
    if not config_path.is_file():
        return {}

    try:
        with config_path.open("r", encoding="utf-8") as fp:
            loaded = json.load(fp)
    except json.JSONDecodeError as exc:
        raise ValueError(f"Invalid JSON in config file '{config_path}'") from exc
    return loaded if isinstance(loaded, dict) else {}


def _load_works_dir(file_config: dict[str, Any]) -> Path:
    env_works_dir = _env("PICTUREVIEW_WORKS_DIR")
    if env_works_dir:
        return Path(env_works_dir)
    # Relative paths in config.json are based on the project root
    return BASE_DIR / str(file_config.get("works_dir") or "works")


def _load_allowed_networks(file_config: dict[str, Any]) -> tuple[IPNetwork, ...]:
    env_allowed = _env("ALLOWED_IPS")
    file_allowed = file_config.get("allowed_ips")
    file_extra = file_config.get("extra_allowed_ips")

    entries: list[str]
    if env_allowed:
        entries = env_allowed.split(",")
    elif isinstance(file_allowed, list) and file_allowed:
        entries = [str(entry) for entry in file_allowed]
    else:
        entries = list(DEFAULT_ALLOWED_NETWORKS)

    if isinstance(file_extra, list):
        entries.extend(str(entry) for entry in file_extra)
    entries.extend(_env("EXTRA_ALLOWED_IPS").split(","))

    return parse_networks(entries)  # Skips blank entries


def _load_max_upload_bytes(file_config: dict[str, Any]) -> int:
    raw_mb = _env("MAX_UPLOAD_SIZE_MB") or file_config.get("max_upload_size_mb")
    if raw_mb is None:
        raw_mb = DEFAULT_MAX_UPLOAD_MB
    if isinstance(raw_mb, bool):
        raise ValueError(f"Invalid max_upload_size_mb value '{raw_mb}'")
    try:
        parsed_mb = int(raw_mb)
    except (TypeError, ValueError) as exc:
        raise ValueError(f"Invalid max_upload_size_mb value '{raw_mb}'") from exc
    return max(1, parsed_mb) * BYTES_PER_MB


def load_settings(config_path: Path | None = None) -> Settings:
    """Load settings from defaults, optional config.json, and environment variables.

    Precedence (highest to lowest):
      1. Environment variables:
         - PICTUREVIEW_WORKS_DIR
         - ALLOWED_IPS (comma-separated IPs/CIDRs; replaces defaults when set)
         - EXTRA_ALLOWED_IPS (comma-separated IPs/CIDRs; appended to allowed list)
         - MAX_UPLOAD_SIZE_MB
      2. config.json (or path specified by PICTUREVIEW_CONFIG)
      3. Built-in defaults
    """
    file_config = _read_config_file(config_path)
    return Settings(
        works_dir=_load_works_dir(file_config).resolve(),
        static_dir=(BASE_DIR / "static").resolve(),
        allowed_networks=_load_allowed_networks(file_config),
        max_upload_size_bytes=_load_max_upload_bytes(file_config),
    )
