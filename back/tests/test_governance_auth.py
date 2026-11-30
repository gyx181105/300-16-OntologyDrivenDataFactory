import pytest
from fastapi import HTTPException
from app.core import governance_auth
from app.api.v1.auth import hasher, verify, digest

@pytest.mark.asyncio
async def test_governance_roles(monkeypatch):
    async def user(request):
        return {"id":"operator-1","role":"operator"}
    monkeypatch.setattr(governance_auth,"current_user",user)
    assert await governance_auth.principal(None,"operator") == "operator-1"
    with pytest.raises(HTTPException) as exc:
        await governance_auth.principal(None,"reviewer")
    assert exc.value.status_code == 403

@pytest.mark.asyncio
async def test_admin_has_all_roles(monkeypatch):
    async def user(request):
        return {"id":"admin-1","role":"admin"}
    monkeypatch.setattr(governance_auth,"current_user",user)
    assert await governance_auth.principal(None,"operator") == "admin-1"
    assert await governance_auth.principal(None,"reviewer") == "admin-1"

def test_password_hash():
    encoded=hasher.hash("synthetic-password")
    assert encoded.startswith("$argon2id$")
    assert verify(encoded,"synthetic-password")
    assert not verify(encoded,"wrong")
    assert digest("session") != "session"
