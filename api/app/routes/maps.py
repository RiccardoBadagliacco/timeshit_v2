from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Path, Request, Response, status
from fastapi.responses import JSONResponse

from app.auth.deps import CurrentUser
from app.routes.seasons import DbSession
from app.security.rate_limit import TokenBucketLimiter, retry_after_header
from app.services import map_proxy as proxy
from app.services.map_style import build_style

TILE_MAX_AGE_S = 86400
STYLE_MAX_AGE_S = 300


def map_access(request: Request, user: CurrentUser, session: DbSession) -> None:
    """Members only, and not an unmetered gateway to the upstream."""
    limiter: TokenBucketLimiter = request.app.state.map_limiter
    wait_s = limiter.acquire(user.id)
    if wait_s > 0:
        raise HTTPException(
            status.HTTP_429_TOO_MANY_REQUESTS,
            detail="Too Many Requests",
            headers={"Retry-After": retry_after_header(wait_s)},
        )
    # Ends any transaction the sign-in left open: the upstream wait must not hold a DB connection.
    session.commit()


router = APIRouter(
    prefix="/maps", tags=["maps"], dependencies=[Depends(map_access)], include_in_schema=False
)


def _proxy(request: Request) -> proxy.MapProxy:
    return request.app.state.map_proxy


def _respond(request: Request, asset: proxy.Asset) -> Response:
    headers = {"Cache-Control": f"private, max-age={TILE_MAX_AGE_S}", "Vary": "Accept-Encoding"}
    body = asset.body
    if asset.gzipped:
        if proxy.accepts_gzip(request.headers.get("accept-encoding")):
            headers["Content-Encoding"] = "gzip"
        else:
            body = asset.plain()
    return Response(body, media_type=asset.media_type, headers=headers)


def _not_found() -> HTTPException:
    return HTTPException(status.HTTP_404_NOT_FOUND, detail="not_found")


def _bad_gateway() -> HTTPException:
    return HTTPException(status.HTTP_502_BAD_GATEWAY, detail="map_unavailable")


@router.get("/style.json")
def get_style(request: Request) -> JSONResponse:
    return JSONResponse(
        build_style(request.app.state.map_public_base),
        headers={"Cache-Control": f"private, max-age={STYLE_MAX_AGE_S}"},
    )


@router.get("/tiles/{z}/{x}/{y}.pbf")
async def get_tile(
    request: Request,
    z: Annotated[int, Path(ge=0, le=proxy.MAX_ZOOM)],
    x: Annotated[int, Path(ge=0)],
    y: Annotated[int, Path(ge=0)],
) -> Response:
    if not proxy.tile_in_pyramid(z, x, y):
        raise _not_found()
    try:
        asset = await _proxy(request).tile(z, x, y)
    except proxy.UpstreamNotFound:
        raise _not_found() from None
    except proxy.UpstreamError:
        raise _bad_gateway() from None
    return _respond(request, asset)


@router.get("/fonts/{fontstack}/{glyph_range}.pbf")
async def get_glyphs(
    request: Request,
    fontstack: Annotated[str, Path(pattern=proxy.FONTSTACK)],
    glyph_range: Annotated[str, Path(pattern=proxy.GLYPH_RANGE)],
) -> Response:
    if not proxy.glyph_range_ok(glyph_range):
        raise _not_found()
    try:
        asset = await _proxy(request).glyphs(fontstack, glyph_range)
    except proxy.UpstreamNotFound:
        raise _not_found() from None
    except proxy.UpstreamError:
        raise _bad_gateway() from None
    return _respond(request, asset)
