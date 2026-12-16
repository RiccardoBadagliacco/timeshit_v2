"""The Next static export (`web/out`), served by this process for the single-origin deploy.

Replaces what Caddy does in front of the API elsewhere: try_files {path} {path}/index.html, the
404 page, and the Content-Security-Policy that `npm run build` generates per page type.
"""

import json
import os
from collections.abc import Mapping
from dataclasses import dataclass
from pathlib import Path

from starlette.applications import Starlette
from starlette.middleware import Middleware
from starlette.responses import Response
from starlette.routing import Mount
from starlette.staticfiles import StaticFiles
from starlette.types import Scope

from app.security.headers import SecurityHeadersMiddleware

_POLICY_KEYS = ("app", "login", "magic")
_IMMUTABLE_PREFIX = "/_next/static/"


class StaticSiteError(ValueError):
    """Messages never carry file contents."""


def _under(path: str, root: str) -> bool:
    return path == root or path.startswith(root + "/")


@dataclass(frozen=True)
class CspPolicies:
    app: str
    login: str
    magic: str

    @classmethod
    def from_json(cls, raw: str) -> "CspPolicies":
        try:
            data = json.loads(raw)
        except ValueError:
            raise StaticSiteError("not valid JSON") from None
        if not isinstance(data, Mapping) or not all(
            isinstance(data.get(key), str) and data[key] for key in _POLICY_KEYS
        ):
            raise StaticSiteError(f"expected non-empty policies: {', '.join(_POLICY_KEYS)}")
        return cls(**{key: data[key] for key in _POLICY_KEYS})

    @classmethod
    def load(cls, path: Path) -> "CspPolicies":
        try:
            return cls.from_json(path.read_text(encoding="utf-8"))
        except OSError:
            raise StaticSiteError("cannot be read") from None

    def for_path(self, path: str) -> str:
        # Same split as scripts/csp-hashes.mjs: the login page loads Telegram's popup script, the
        # magic-link page carries a token in its URL and loads no third-party script at all.
        if _under(path, "/login"):
            return self.login
        if _under(path, "/auth/magic"):
            return self.magic
        return self.app


class _Export(StaticFiles):
    def file_response(
        self,
        full_path: str | os.PathLike[str],
        stat_result: os.stat_result,
        scope: Scope,
        status_code: int = 200,
    ) -> Response:
        response = super().file_response(full_path, stat_result, scope, status_code)
        # Next fingerprints everything under /_next/static; the rest is revalidated by ETag.
        immutable = scope["path"].startswith(_IMMUTABLE_PREFIX)
        response.headers["Cache-Control"] = (
            "public, max-age=31536000, immutable" if immutable else "no-cache"
        )
        return response


def build_static_site(directory: Path, policies: CspPolicies, *, hsts: bool) -> Starlette:
    # html=True: a directory serves its index.html (redirecting to the trailing slash Next's
    # trailingSlash export expects) and a miss serves 404.html with status 404. StaticFiles keeps
    # every lookup inside `directory` (symlinks resolved) and never lists a directory.
    return Starlette(
        routes=[Mount("/", app=_Export(directory=directory, html=True))],
        middleware=[
            Middleware(SecurityHeadersMiddleware, hsts=hsts, csp_for_path=policies.for_path)
        ],
    )
