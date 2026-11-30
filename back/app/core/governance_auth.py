from fastapi import HTTPException, Request
from app.api.v1.auth import current_user

async def principal(request: Request, *roles: str) -> str:
    user = await current_user(request)
    if user["role"] != "admin" and user["role"] not in roles:
        raise HTTPException(403, "Role not authorized")
    return user["id"]
