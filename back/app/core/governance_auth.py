"""Development-only governance credentials, provisioned outside HTTP."""
import os
import secrets
from fastapi import HTTPException, Request

def principal(request: Request, *roles: str) -> str:
    credentials = {role: os.environ.get("ODGE_GOV_" + role.upper() + "_TOKEN", "") for role in ("operator", "reviewer")}
    if any(len(v) < 32 for v in credentials.values()) or len(set(credentials.values())) != 2:
        raise HTTPException(503, "Governance credentials not configured")
    scheme, _, token = request.headers.get("Authorization", "").partition(" ")
    if scheme.lower() != "bearer" or not token or not token.isascii():
        raise HTTPException(401, "Bearer credential required")
    for role, secret in credentials.items():
        if secrets.compare_digest(token.encode(), secret.encode()):
            if role not in roles:
                raise HTTPException(403, "Role not authorized")
            return role
    raise HTTPException(401, "Invalid credential")
