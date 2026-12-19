"""IP allowlist ASGI middleware for local network access control."""

from __future__ import annotations

import ipaddress
from typing import Sequence

from starlette.responses import JSONResponse
from starlette.types import ASGIApp, Receive, Scope, Send

from app.config import IPNetwork


def is_ip_allowed(host: str | None, allowed_networks: Sequence[IPNetwork]) -> bool:
    """Return True if host is a valid IP address within any allowed network."""
    if not host:
        return False

    try:
        addr = ipaddress.ip_address(host)
    except ValueError:
        return False

    # Normalize IPv4-mapped IPv6 addresses (e.g. ::ffff:192.168.1.5)
    if isinstance(addr, ipaddress.IPv6Address) and addr.ipv4_mapped is not None:
        addr = addr.ipv4_mapped

    return any(addr in network for network in allowed_networks)


class IPAllowlistMiddleware:
    """Pure ASGI middleware that blocks requests from non-allowed IP addresses."""

    def __init__(self, app: ASGIApp, allowed_networks: Sequence[IPNetwork]) -> None:
        self.app = app
        self.allowed_networks = tuple(allowed_networks)

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        scope_type = scope.get("type")
        if scope_type not in ("http", "websocket"):
            await self.app(scope, receive, send)
            return

        client = scope.get("client")
        client_host = client[0] if client else None

        if not is_ip_allowed(client_host, self.allowed_networks):
            if scope_type == "http":
                response = JSONResponse(
                    status_code=403,
                    content={
                        "detail": "Forbidden: access from this IP address is not allowed."
                    },
                )
                await response(scope, receive, send)
            else:
                await send({"type": "websocket.close", "code": 1008})
            return

        await self.app(scope, receive, send)
