from ipaddress import IPv4Address, IPv4Network, IPv6Address, IPv6Network, ip_address

from starlette.datastructures import MutableHeaders
from starlette.requests import Request
from starlette.types import ASGIApp, Message, Receive, Scope, Send

SECURITY_HEADERS = {
    "X-Content-Type-Options": "nosniff",
    "Referrer-Policy": "strict-origin-when-cross-origin",
    "X-Frame-Options": "DENY",
    "Content-Security-Policy": "frame-ancestors 'none'; base-uri 'self'; object-src 'none'",
    "Permissions-Policy": "geolocation=(self)",
}


def parse_address(value: str) -> IPv4Address | IPv6Address:
    address = ip_address(value)
    if isinstance(address, IPv6Address):
        if address.scope_id is not None:
            raise ValueError("Scoped IPv6 address")
        return address.ipv4_mapped or address
    return address


def client_ip(request: Request, trusted_proxies: list[IPv4Network | IPv6Network]) -> str:
    try:
        peer = parse_address(request.client.host) if request.client else None
    except ValueError:
        peer = None
    if peer is None:
        return "unknown"
    if any(peer in network for network in trusted_proxies):
        chain = ",".join(request.headers.getlist("x-forwarded-for"))
        if len(chain) <= 2048:
            for entry in reversed(chain.split(",")):
                try:
                    address = parse_address(entry.strip())
                except ValueError:
                    break
                if not any(address in network for network in trusted_proxies):
                    return str(address)
    return str(peer)


class SecurityHeadersMiddleware:
    def __init__(self, app: ASGIApp) -> None:
        self.app = app

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return

        async def send_with_headers(message: Message) -> None:
            if message["type"] == "http.response.start":
                headers = MutableHeaders(scope=message)
                headers.update(SECURITY_HEADERS)
                path = scope["path"]
                if path == "/api" or path.startswith("/api/"):
                    headers["Cache-Control"] = "no-store"
            await send(message)

        await self.app(scope, receive, send_with_headers)
