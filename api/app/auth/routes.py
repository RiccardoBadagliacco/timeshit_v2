from fastapi import APIRouter

from app.auth.deps import CurrentUser

router = APIRouter()


@router.get("/me/whoami")
def whoami(user: CurrentUser) -> dict[str, object]:
    return {"id": user.id, "username": user.username, "is_member": user.is_member}
