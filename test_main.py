import pytest
from unittest.mock import patch
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from database import Base, get_db
from main import app

TEST_SQLALCHEMY_DATABASE_URL = "sqlite:///:memory:"

test_engine = create_engine(
    TEST_SQLALCHEMY_DATABASE_URL,
    connect_args={"check_same_thread": False},
    poolclass=StaticPool,
)
TestingSessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=test_engine)


def override_get_db():
    db = TestingSessionLocal()
    try:
        yield db
    finally:
        db.close()


app.dependency_overrides[get_db] = override_get_db


@pytest.fixture(autouse=True)
def setup_database():
    Base.metadata.create_all(bind=test_engine)
    yield
    Base.metadata.drop_all(bind=test_engine)


@pytest.fixture
def client():
    return TestClient(app)


def test_root_redirects_to_docs(client):
    response = client.get("/", follow_redirects=False)
    assert response.status_code in (302, 307)
    assert response.headers["location"] == "/docs"


def test_create_endpoint_success(client):
    payload = {
        "url": "https://jsonplaceholder.typicode.com/posts/1",
        "method": "GET",
        "payload": None
    }
    response = client.post("/api/endpoints", json=payload)
    assert response.status_code == 201
    data = response.json()
    assert data["id"] is not None
    assert data["url"] == payload["url"]
    assert data["method"] == "GET"


def test_create_endpoint_invalid_url(client):
    payload = {
        "url": "not-a-valid-url",
        "method": "GET"
    }
    response = client.post("/api/endpoints", json=payload)
    assert response.status_code == 422


def test_list_endpoints(client):
    res = client.get("/api/endpoints")
    assert res.status_code == 200
    assert res.json() == []

    client.post("/api/endpoints", json={"url": "https://api.github.com", "method": "GET"})
    client.post("/api/endpoints", json={"url": "https://httpbin.org/post", "method": "POST", "payload": {"foo": "bar"}})

    res = client.get("/api/endpoints")
    assert res.status_code == 200
    data = res.json()
    assert len(data) == 2
    assert data[0]["url"] == "https://api.github.com"
    assert data[1]["url"] == "https://httpbin.org/post"


def test_delete_endpoint(client):
    created = client.post("/api/endpoints", json={"url": "https://api.github.com", "method": "GET"}).json()
    ep_id = created["id"]

    del_res = client.delete(f"/api/endpoints/{ep_id}")
    assert del_res.status_code == 200
    assert del_res.json()["id"] == ep_id

    res = client.get("/api/endpoints")
    assert len(res.json()) == 0


def test_delete_nonexistent_endpoint(client):
    response = client.delete("/api/endpoints/999")
    assert response.status_code == 404
    assert "not found" in response.json()["detail"].lower()


def test_trigger_checks_and_history(client):
    client.post("/api/endpoints", json={"url": "https://api.example.com/one", "method": "GET"})
    client.post("/api/endpoints", json={"url": "https://api.example.com/two", "method": "GET"})

    mock_responses = [
        {"url": "https://api.example.com/one", "method": "GET", "status_code": 200, "response_time_ms": 45.5, "result": "PASS", "error": None},
        {"url": "https://api.example.com/two", "method": "GET", "status_code": 500, "response_time_ms": 120.0, "result": "FAIL", "error": "Server Error"},
    ]

    with patch("endpoint_service.check_endpoint", side_effect=mock_responses):
        run_res = client.post("/api/checks/run")
        assert run_res.status_code == 200
        logs = run_res.json()
        assert len(logs) == 2
        assert logs[0]["result"] == "PASS"
        assert logs[0]["status_code"] == 200
        assert logs[1]["result"] == "FAIL"
        assert logs[1]["status_code"] == 500

    history_res = client.get("/api/checks/history")
    assert history_res.status_code == 200
    history = history_res.json()
    assert len(history) == 2

    summary_res = client.get("/api/checks/summary")
    assert summary_res.status_code == 200
    summary = summary_res.json()
    assert summary["total_checks"] == 2
    assert summary["passed"] == 1
    assert summary["failed"] == 1
    assert summary["pass_rate"] == "50.00%"
    assert summary["avg_latency_ms"] == round((45.5 + 120.0) / 2, 2)
