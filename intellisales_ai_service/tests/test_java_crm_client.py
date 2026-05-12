import httpx
import pytest

from app.core.config import JavaCrmSettings
from app.integrations.java_crm.client import JavaCrmClient, JavaCrmError
from app.integrations.java_crm.token_store import MemoryTokenStore


@pytest.mark.asyncio
async def test_java_crm_client_login_and_query_leads_pool_page() -> None:
    """首次查询线索池时，应先登录 Java CRM，再携带 Bearer token 查询列表。"""
    request_paths: list[str] = []
    auth_headers: list[str | None] = []

    def handler(request: httpx.Request) -> httpx.Response:
        request_paths.append(request.url.path)
        auth_headers.append(request.headers.get("authorization"))
        if request.url.path == "/auth/oauth2/token":
            assert request.url.params["username"] == "dengyuan"
            assert request.url.params["password"] == "secret-password"
            assert request.headers["authorization"] == "Basic c29uZTpzZWNyZXQ="
            return httpx.Response(200, json={"access_token": "java-token-001"})

        if request.url.path == "/admin/ui/list/data/page":
            assert request.method == "POST"
            assert request.url.params["current"] == "1"
            assert request.url.params["size"] == "50"
            assert request.headers["authorization"] == "Bearer java-token-001"
            body = request.read()
            assert b'"bindFuncId":"52c3d101ce6af07ce990118851dda059"' in body
            assert b'"listId":"1042846943550304256"' in body
            assert b'"elementId":"3a42d6d0f5304a519c748e62943ac577"' in body
            assert b'"delpirectorike":"xHcN+U+E5FXo049j0dHucQ=="' in body
            return httpx.Response(200, json={"code": 0, "data": {"records": []}})

        return httpx.Response(404, json={"message": "not found"})

    async with httpx.AsyncClient(
        transport=httpx.MockTransport(handler),
        base_url="http://crm.test",
    ) as http_client:
        client = JavaCrmClient(
            settings=JavaCrmSettings(
                username="dengyuan",
                password="secret-password",
                access_token="",
                client_id="sone",
                client_secret="secret",
                random_str="random",
            ),
            token_store=MemoryTokenStore(),
            http_client=http_client,
        )

        result = await client.list_leads_pool_page(current=1, size=50)

    assert result == {"code": 0, "data": {"records": []}}
    assert request_paths == ["/auth/oauth2/token", "/admin/ui/list/data/page"]
    assert auth_headers == ["Basic c29uZTpzZWNyZXQ=", "Bearer java-token-001"]


@pytest.mark.asyncio
async def test_java_crm_client_reuses_cached_token() -> None:
    """缓存里已有 token 时，应直接查询线索池，不再调用登录接口。"""
    token_store = MemoryTokenStore()
    token_store.set("intellisales:java_crm:access_token", "cached-token", 1800)
    request_paths: list[str] = []

    def handler(request: httpx.Request) -> httpx.Response:
        request_paths.append(request.url.path)
        assert request.headers["authorization"] == "Bearer cached-token"
        return httpx.Response(200, json={"code": 0, "data": {"records": [{"id": "1"}]}})

    async with httpx.AsyncClient(
        transport=httpx.MockTransport(handler),
        base_url="http://crm.test",
    ) as http_client:
        client = JavaCrmClient(
            settings=JavaCrmSettings(
                username="dengyuan",
                password="secret-password",
                access_token="",
            ),
            token_store=token_store,
            http_client=http_client,
        )

        result = await client.list_leads_pool_page()

    assert result["data"]["records"][0]["id"] == "1"
    assert request_paths == ["/admin/ui/list/data/page"]


@pytest.mark.asyncio
async def test_java_crm_client_uses_manual_env_token_first() -> None:
    """配置了手动 token 时，应直接使用该 token，不读取 Redis，也不调用登录接口。"""
    request_paths: list[str] = []

    def handler(request: httpx.Request) -> httpx.Response:
        request_paths.append(request.url.path)
        assert request.headers["authorization"] == "Bearer manual-token"
        return httpx.Response(200, json={"code": 0, "data": {"records": [{"id": "manual"}]}})

    async with httpx.AsyncClient(
        transport=httpx.MockTransport(handler),
        base_url="http://crm.test",
    ) as http_client:
        client = JavaCrmClient(
            settings=JavaCrmSettings(
                username="dengyuan",
                password="secret-password",
                access_token="manual-token",
            ),
            token_store=MemoryTokenStore(),
            http_client=http_client,
        )

        result = await client.list_leads_pool_page()

    assert result["data"]["records"][0]["id"] == "manual"
    assert request_paths == ["/admin/ui/list/data/page"]


@pytest.mark.asyncio
async def test_java_crm_client_raises_when_login_has_no_token() -> None:
    """登录响应里没有 token 时，应返回明确错误，方便排查 Java 登录响应结构。"""

    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(200, json={"code": 0, "data": {}})

    async with httpx.AsyncClient(
        transport=httpx.MockTransport(handler),
        base_url="http://crm.test",
    ) as http_client:
        client = JavaCrmClient(
            settings=JavaCrmSettings(
                username="dengyuan",
                password="secret-password",
                access_token="",
            ),
            token_store=MemoryTokenStore(),
            http_client=http_client,
        )

        with pytest.raises(JavaCrmError, match="access_token"):
            await client.list_leads_pool_page()
