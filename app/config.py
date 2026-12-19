"""Configuration loading for PictureView."""

from __future__ import annotations

import ipaddress
import json
import os
from dataclasses import dataclass, field
from pathlib import Path
from typing import Iterable

IPNetwork = ipaddress.IPv4Network | ipaddress.IPv6Network

BASE_DIR = Path(__file__).resolve().parent.parent

DEFAULT_ALLOWED_NETWORKS: tuple[str, ...] = (
    "127.0.0.1/32",
    "::1/128",
    "192.168.0.0/16",
    "10.0.0.0/8",
    "172.16.0.0/12",
)


def parse_networks(entries: Iterable[str]) -> tuple[IPNetwork, ...]:
    """Parse IP addresses or CIDR strings into IPv4Network / IPv6Network objects."""
    networks: list[IPNetwork] = []
    for raw in entries:
        item = raw.strip()
        if not item:
            continue
        networks.append(ipaddress.ip_network(item, strict=False))
    return tuple(networks)


@dataclass(frozen=True)
class Settings:
    """Application runtime settings."""

    works_dir: Path = field(default_factory=lambda: BASE_DIR / "works")
    static_dir: Path = field(default_factory=lambda: BASE_DIR / "static")
    allowed_networks: tuple[IPNetwork, ...] = field(
        default_factory=lambda: parse_networks(DEFAULT_ALLOWED_NETWORKS)
    )
    max_upload_size_bytes: int = 50 * 1024 * 1024  # 50 MB per image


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
    resolved_config_path = config_path
    if resolved_config_path is None:
        env_cfg = os.environ.get("PICTUREVIEW_CONFIG", "").strip()
        resolved_config_path = Path(env_cfg) if env_cfg else BASE_DIR / "config.json"

    file_config: dict = {}
    if resolved_config_path.is_file():
        with resolved_config_path.open("r", encoding="utf-8") as fp:
            loaded = json.load(fp)
            if isinstance(loaded, dict):
                file_config = loaded

    # Works directory
    env_works_dir = os.environ.get("PICTUREVIEW_WORKS_DIR", "").strip()
    if env_works_dir:
        works_dir = Path(env_works_dir)
    elif file_config.get("works_dir"):
        cfg_works = Path(str(file_config["works_dir"]))
        works_dir = cfg_works if cfg_works.is_absolute() else (BASE_DIR / cfg_works)
    else:
        works_dir = BASE_DIR / "works"

    # Allowed IPs / CIDR networks
    env_allowed = os.environ.get("ALLOWED_IPS", "").strip()
    env_extra = os.environ.get("EXTRA_ALLOWED_IPS", "").strip()

    raw_networks: list[str]
    if env_allowed:
        raw_networks = [entry for entry in env_allowed.split(",") if entry.strip()]
    elif isinstance(file_config.get("allowed_ips"), list) and file_config["allowed_ips"]:
        raw_networks = [str(entry) for entry in file_config["allowed_ips"]]
    else:
        raw_networks = list(DEFAULT_ALLOWED_NETWORKS)

    if isinstance(file_config.get("extra_allowed_ips"), list):
        raw_networks.extend(str(entry) for entry in file_config["extra_allowed_ips"])

    if env_extra:
        raw_networks.extend(entry for entry in env_extra.split(",") if entry.strip())

    allowed_networks = parse_networks(raw_networks)

    # Max upload size
    max_mb_raw = os.environ.get("MAX_UPLOAD_SIZE_MB", "").strip()
    if max_mb_raw:
        max_upload_mb = max(1, int(max_mb_raw))
    elif file_config.get("max_upload_size_mb") is not None:
        max_upload_mb = max(1, int(file_config["max_upload_size_mb"]))
    else:
        max_upload_mb = 50

    return Settings(
        works_dir=works_dir.resolve(),
        static_dir=(BASE_DIR / "static").resolve(),
        allowed_networks=allowed_networks,
        max_upload_size_bytes=max_upload_mb * 1024 * 1024,
    )
