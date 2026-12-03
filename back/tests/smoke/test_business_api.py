import asyncio

from app.api.v1.auth import hasher
from app.models.auth import User
from test_startup import client, test_settings  # noqa: F401 — pytest fixtures

PASSWORD = "smoke-password-12"


def _seed_and_login(client):
    async def seed():
        async with client.app.state.database.transaction() as session:
            session.add(
                User(
                    username="smoke",
                    role="admin",
                    password_hash=hasher.hash(PASSWORD),
                )
            )

    if getattr(client, "portal", None) is not None:
        client.portal.call(seed)
    else:
        asyncio.run(seed())

    response = client.post(
        "/api/v1/auth/login",
        json={"username": "smoke", "password": PASSWORD},
    )
    assert response.status_code == 200


def test_project_dataset(client):
    _seed_and_login(client)
    response = client.post("/api/v1/projects", json={"code": "DEMO", "name": "Synthetic"})
    assert response.status_code == 201
    project = response.json()["id"]
    url = f"/api/v1/projects/{project}/datasets"
    response = client.post(
        url,
        data={"name": "Demo"},
        files={"file": ("demo.csv", b"XM,ID\nAlice,001\n", "text/csv")},
    )
    assert response.status_code == 201
    assert response.json()["row_count"] == 1
    dataset_id = response.json()["id"]
    assert len(client.get(url).json()) == 1
    assert client.delete(f"{url}/{dataset_id}").status_code == 204
    assert client.get(url).json() == []
    assert client.delete(f"{url}/{dataset_id}").status_code == 404


def test_unknown_project(client):
    _seed_and_login(client)
    assert client.get("/api/v1/projects/missing/datasets").status_code == 404


def test_unknown_job(client):
    _seed_and_login(client)
    assert client.get("/api/v1/jobs/missing").status_code == 404
