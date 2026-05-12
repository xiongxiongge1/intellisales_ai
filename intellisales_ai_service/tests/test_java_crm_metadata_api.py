from fastapi.testclient import TestClient

from app.api.v1.java_crm_metadata import get_java_crm_metadata_cache_service
from app.main import create_app


class FakeJavaCrmMetadataCacheService:
    """替换真实元数据缓存服务，验证 API 路由。"""

    async def refresh_all(self) -> dict:
        """返回固定刷新结果。"""
        return {"totalGroups": 13, "keys": ["source", "level"]}

    def get_all(self) -> dict:
        """返回固定聚合缓存。"""
        return {"groups": {"source": {"items": [{"label": "市场活动"}]}}}

    def get_group(self, key: str) -> dict | None:
        """返回固定单组缓存。"""
        if key == "source":
            return {"items": [{"label": "市场活动"}]}
        return None


def test_refresh_lead_metadata_endpoint() -> None:
    """刷新接口应返回刷新结果。"""
    app = create_app()
    app.dependency_overrides[get_java_crm_metadata_cache_service] = (
        lambda: FakeJavaCrmMetadataCacheService()
    )
    client = TestClient(app)

    response = client.post("/api/v1/java-crm/lead-metadata/refresh")

    body = response.json()
    assert response.status_code == 200
    assert body["data"]["totalGroups"] == 13


def test_get_lead_metadata_group_endpoint() -> None:
    """单组缓存接口应返回指定 key 的缓存。"""
    app = create_app()
    app.dependency_overrides[get_java_crm_metadata_cache_service] = (
        lambda: FakeJavaCrmMetadataCacheService()
    )
    client = TestClient(app)

    response = client.get("/api/v1/java-crm/lead-metadata/source")

    body = response.json()
    assert response.status_code == 200
    assert body["data"]["items"][0]["label"] == "市场活动"


def test_get_lead_metadata_group_returns_404_when_missing() -> None:
    """缓存不存在时应返回 404，提示先刷新。"""
    app = create_app()
    app.dependency_overrides[get_java_crm_metadata_cache_service] = (
        lambda: FakeJavaCrmMetadataCacheService()
    )
    client = TestClient(app)

    response = client.get("/api/v1/java-crm/lead-metadata/missing")

    assert response.status_code == 404
