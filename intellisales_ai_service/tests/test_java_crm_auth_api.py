from fastapi.testclient import TestClient

from app.api.v1.java_crm_auth import get_java_crm_auth_service
from app.main import create_app


class FakeJavaCrmAuthService:
    """Fake auth service used to verify route behavior without calling Java CRM."""

    async def login(self) -> dict:
        """Return a fixed authenticated profile."""
        return {
            "authenticated": True,
            "user": {"userId": "user-1", "userName": "邓媛", "orgId": "org-1"},
        }

    async def status(self) -> dict:
        """Return a fixed auth status."""
        return {
            "authenticated": True,
            "user": {"userId": "user-1", "userName": "邓媛", "orgId": "org-1"},
        }

    async def logout(self) -> dict:
        """Return a fixed logout result."""
        return {"authenticated": False}


def test_java_crm_auth_login_endpoint() -> None:
    app = create_app()
    app.dependency_overrides[get_java_crm_auth_service] = lambda: FakeJavaCrmAuthService()
    client = TestClient(app)

    response = client.post("/api/v1/java-crm/auth/login")

    body = response.json()
    assert response.status_code == 200
    assert body["data"]["authenticated"] is True
    assert body["data"]["user"]["userName"] == "邓媛"


def test_java_crm_auth_status_endpoint() -> None:
    app = create_app()
    app.dependency_overrides[get_java_crm_auth_service] = lambda: FakeJavaCrmAuthService()
    client = TestClient(app)

    response = client.get("/api/v1/java-crm/auth/status")

    body = response.json()
    assert response.status_code == 200
    assert body["data"]["authenticated"] is True
    assert body["data"]["user"]["userId"] == "user-1"


def test_java_crm_auth_logout_endpoint() -> None:
    app = create_app()
    app.dependency_overrides[get_java_crm_auth_service] = lambda: FakeJavaCrmAuthService()
    client = TestClient(app)

    response = client.post("/api/v1/java-crm/auth/logout")

    body = response.json()
    assert response.status_code == 200
    assert body["data"]["authenticated"] is False
