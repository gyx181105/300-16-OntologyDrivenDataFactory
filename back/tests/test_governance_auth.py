import pytest
from fastapi import HTTPException
from starlette.requests import Request
from app.core.governance_auth import principal

def request(token):
    return Request({"type":"http","headers":[(b"authorization", ("Bearer "+token).encode())]})

def test_governance_roles(monkeypatch):
    monkeypatch.setenv("ODGE_GOV_OPERATOR_TOKEN", "a"*40)
    monkeypatch.setenv("ODGE_GOV_REVIEWER_TOKEN", "b"*40)
    assert principal(request("a"*40), "operator") == "operator"
    with pytest.raises(HTTPException) as exc:
        principal(request("a"*40), "reviewer")
    assert exc.value.status_code == 403
    with pytest.raises(HTTPException) as exc:
        principal(request("invalid"), "operator")
    assert exc.value.status_code == 401
    monkeypatch.setenv("ODGE_GOV_REVIEWER_TOKEN", "a"*40)
    with pytest.raises(HTTPException) as exc:
        principal(request("a"*40), "operator")
    assert exc.value.status_code == 503
