from test_startup import client, test_settings

def test_project_dataset(client):
    response = client.post("/api/v1/projects", json={"code":"DEMO","name":"Synthetic"})
    assert response.status_code == 201
    project = response.json()["id"]
    url = f"/api/v1/projects/{project}/datasets"
    response = client.post(url, data={"name":"Demo"}, files={"file":("demo.csv",b"XM,ID\nAlice,001\n","text/csv")})
    assert response.status_code == 201
    assert response.json()["row_count"] == 1
    assert len(client.get(url).json()) == 1

def test_unknown_project(client):
    assert client.get("/api/v1/projects/missing/datasets").status_code == 404

def test_unknown_job(client):
    assert client.get("/api/v1/jobs/missing").status_code == 404
