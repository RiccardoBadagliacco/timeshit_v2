from fastapi import APIRouter, Depends, HTTPException, Request, WebSocket, status

from app.auth.deps import CurrentUser, is_admin, rate_limit_write
from app.oscar.runtime import OscarRuntime
from app.oscar.show import person_name
from app.oscar.tickets import TICKET_TTL_S, TicketStoreFull
from app.schemas.oscar import TicketIn, TicketOut

router = APIRouter(prefix="/oscar", tags=["oscar"])


@router.post(
    "/ticket",
    response_model=TicketOut,
    dependencies=[Depends(rate_limit_write)],
    responses={
        404: {"description": "regia and tv are for admins: anyone else sees an unknown route"},
        429: {"description": "Too many writes, or too many tickets waiting: see Retry-After"},
    },
)
def create_ticket(body: TicketIn, request: Request, user: CurrentUser) -> TicketOut:
    if body.role != "cam" and not is_admin(request, user):
        raise HTTPException(status.HTTP_404_NOT_FOUND, detail="Not Found")
    runtime: OscarRuntime = request.app.state.oscar
    try:
        ticket = runtime.tickets.issue(
            user_id=user.id, name=person_name(user.first_name, user.username), role=body.role
        )
    except TicketStoreFull:
        raise HTTPException(
            status.HTTP_429_TOO_MANY_REQUESTS,
            detail="Too Many Requests",
            headers={"Retry-After": str(TICKET_TTL_S)},
        ) from None
    return TicketOut(ticket=ticket, expires_in_s=TICKET_TTL_S)


@router.websocket("/ws")
async def oscar_ws(websocket: WebSocket) -> None:
    runtime: OscarRuntime = websocket.app.state.oscar
    await runtime.serve(websocket)
