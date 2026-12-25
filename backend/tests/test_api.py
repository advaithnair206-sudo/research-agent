from unittest.mock import patch

from fastapi.testclient import TestClient

from backend.main import app


def test_health_and_topics():
    with patch("backend.main.get_service") as mock_get:
        mock_get.return_value.settings.research_topics = ["Physical AI"]
        client = TestClient(app)
        assert client.get("/api/health").json() == {"status": "ok"}
        topics = client.get("/api/topics").json()
        assert topics[0]["name"] == "Physical AI"


def test_run_endpoint_reports_conflict_when_busy():
    with patch("backend.main.get_service") as mock_get:
        mock_get.return_value.run.return_value = {
            "ok": False,
            "error": "Agent is already running",
        }
        client = TestClient(app)
        resp = client.post("/api/run")
        assert resp.status_code == 409


def test_save_paper_not_found():
    with patch("backend.main.get_service") as mock_get:
        mock_get.return_value.storage.mark_saved.return_value = False
        client = TestClient(app)
        assert client.post("/api/papers/missing/save").status_code == 404
