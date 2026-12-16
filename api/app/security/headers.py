from collections.abc import Callable

from starlette.datastructures import MutableHeaders
from starlette.types import ASGIApp, Message, Receive, Scope, Send

# The API only serves JSON to fetch(): nothing here is ever rendered or framed. The Mini App
# page Telegram embeds is served by the web frontend, which owns its own frame-ancestors.
API_CSP = "default-src 'none'; frame-ancestors 'none'; base-uri 'none'; form-action 'none'"
HSTS = "max-age=63072000; includeSubDomains"


class SecurityHeadersMiddleware:
    def __init__(
        self,
        app: ASGIApp,
        *,
        hsts: bool,
        csp_exempt_paths: frozenset[str] = frozenset(),
        csp_for_path: Callable[[str], str] | None = None,
    ) -> None:
        self.app = app
        self.hsts = hsts
        self.csp_exempt_paths = csp_exempt_paths
        # The static pages need a policy that allows their own scripts, and it differs per page.
        self.csp_for_path = csp_for_path

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return
        path = scope.get("path", "")
        apply_csp = path not in self.csp_exempt_paths
        csp = API_CSP if self.csp_for_path is None else self.csp_for_path(path)

        async def send_with_headers(message: Message) -> None:
            if message["type"] == "http.response.start":
                headers = MutableHeaders(scope=message)
                headers.setdefault("X-Content-Type-Options", "nosniff")
                headers.setdefault("Referrer-Policy", "no-referrer")
                headers.setdefault("Cache-Control", "no-store")
                headers.setdefault("Cross-Origin-Resource-Policy", "same-site")
                if apply_csp:
                    headers.setdefault("Content-Security-Policy", csp)
                if self.hsts:
                    headers.setdefault("Strict-Transport-Security", HSTS)
            await send(message)

        await self.app(scope, receive, send_with_headers)
