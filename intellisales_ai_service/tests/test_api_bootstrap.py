from fastapi.testclient import TestClient

from app.main import create_app


def test_health_endpoint_returns_service_status() -> None:
    client = TestClient(create_app())

    response = client.get("/api/v1/health")

    assert response.status_code == 200
    assert response.json()["code"] == 0
    assert response.json()["data"]["service"] == "intellisales_ai_service"


def test_create_ai_entry_session_does_not_touch_crm_tables() -> None:
    client = TestClient(create_app())

    response = client.post(
        "/api/v1/ai-entry/sessions",
        json={
            "inputType": "voice",
            "scene": "customer_entry",
            "source": "wechat_miniapp",
        },
    )

    body = response.json()
    assert response.status_code == 201
    assert body["code"] == 0
    assert body["data"]["sessionId"].startswith("aes_")
    assert body["data"]["status"] == "created"
    assert body["data"]["touchesCrmTables"] is False
