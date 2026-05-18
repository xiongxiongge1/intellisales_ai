import asyncio
import json

import httpx
import pytest

from app.core.config import JavaCrmSettings
from app.integrations.java_crm.client import JavaCrmClient, JavaCrmError
from app.integrations.java_crm.token_store import MemoryTokenStore


@pytest.mark.asyncio
async def test_java_crm_client_login_and_query_leads_pool_page() -> None:
    """The first business request should login and then call Java CRM with a Bearer token."""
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
                authorization_header="",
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
    """A cached token should be reused without calling the login endpoint."""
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
                authorization_header="",
            ),
            token_store=token_store,
            http_client=http_client,
        )

        result = await client.list_leads_pool_page()

    assert result["data"]["records"][0]["id"] == "1"
    assert request_paths == ["/admin/ui/list/data/page"]


@pytest.mark.asyncio
async def test_java_crm_client_prefers_cached_token_over_manual_env_token() -> None:
    """Cached tokens should win over a manual .env token."""
    token_store = MemoryTokenStore()
    token_store.set("intellisales:java_crm:access_token", "cached-token", 1800)
    request_paths: list[str] = []

    def handler(request: httpx.Request) -> httpx.Response:
        request_paths.append(request.url.path)
        assert request.headers["authorization"] == "Bearer cached-token"
        return httpx.Response(200, json={"code": 0, "data": {"records": [{"id": "cached"}]}})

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
            token_store=token_store,
            http_client=http_client,
        )

        result = await client.list_leads_pool_page()

    assert result["data"]["records"][0]["id"] == "cached"
    assert request_paths == ["/admin/ui/list/data/page"]


@pytest.mark.asyncio
async def test_java_crm_client_uses_manual_env_token_as_last_resort() -> None:
    """Manual .env tokens are only used when cache and login credentials are unavailable."""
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
                username="",
                password="",
                access_token="manual-token",
            ),
            token_store=MemoryTokenStore(),
            http_client=http_client,
        )

        result = await client.list_leads_pool_page()

    assert result["data"]["records"][0]["id"] == "manual"
    assert request_paths == ["/admin/ui/list/data/page"]


def test_java_crm_client_create_customer_posts_payload_to_original_crm() -> None:
    request_paths: list[str] = []
    captured_body: bytes = b""

    def handler(request: httpx.Request) -> httpx.Response:
        nonlocal captured_body
        request_paths.append(request.url.path)
        assert request.headers["authorization"] == "Bearer manual-token"
        assert request.method == "POST"
        captured_body = request.read()
        return httpx.Response(
            200,
            json={"code": 0, "data": "测试客户", "id": "customer-001", "meta": {"success": True}},
        )

    async def run_case() -> dict:
        async with httpx.AsyncClient(
            transport=httpx.MockTransport(handler),
            base_url="http://crm.test",
        ) as http_client:
            client = JavaCrmClient(
                settings=JavaCrmSettings(
                    username="",
                    password="",
                    access_token="manual-token",
                ),
                token_store=MemoryTokenStore(),
                http_client=http_client,
            )

            return await client.create_customer(
                {
                    "name": "测试客户",
                    "type": "type-1",
                    "categoryId": "category-1",
                }
            )

    result = asyncio.run(run_case())

    assert request_paths == ["/admin/crmcustomer/add"]
    body = json.loads(captured_body)
    assert body["name"] == "测试客户"
    assert body["type"] == "type-1"
    assert body["categoryId"] == "category-1"
    assert result["id"] == "customer-001"


def test_java_crm_client_create_methods_target_documented_business_paths(monkeypatch) -> None:
    calls: list[tuple[str, str, dict]] = []

    async def fake_request(self, method: str, path: str, **kwargs) -> dict:
        calls.append((method, path, kwargs.get("json") or {}))
        return {"meta": {"success": True}, "data": {"id": "created-001"}}

    monkeypatch.setattr(JavaCrmClient, "_request", fake_request)
    client = JavaCrmClient(
        settings=JavaCrmSettings(
            _env_file=None,
            username="",
            password="",
            access_token="manual-token",
            authorization_header="",
        ),
        token_store=MemoryTokenStore(),
    )

    async def run_case() -> None:
        await client.create_lead_pool({"name": "Lead A"})
        await client.create_customer({"name": "Customer A"})
        await client.create_contact({"name": "Contact A"})

    asyncio.run(run_case())

    assert calls == [
        ("POST", "/admin/crmleadspool", {"name": "Lead A"}),
        ("POST", "/admin/crmcustomer/add", {"name": "Customer A"}),
        ("POST", "/admin/crmcustomercontacts", {"name": "Contact A"}),
    ]


@pytest.mark.asyncio
async def test_java_crm_client_list_busi_states_uses_table_name_endpoint() -> None:
    """跟进状态应通过业务状态接口按 crm_followup_records 表查询。"""
    request_paths: list[str] = []

    def handler(request: httpx.Request) -> httpx.Response:
        request_paths.append(request.url.path)
        assert request.headers["authorization"] == "Bearer manual-token"
        assert request.method == "GET"
        assert request.url.params["tableName"] == "crm_followup_records"
        return httpx.Response(
            200,
            json={"code": 0, "data": [{"id": "state-1", "stateName": "进行中"}]},
        )

    async with httpx.AsyncClient(
        transport=httpx.MockTransport(handler),
        base_url="http://crm.test",
    ) as http_client:
        client = JavaCrmClient(
            settings=JavaCrmSettings(
                username="",
                password="",
                access_token="manual-token",
            ),
            token_store=MemoryTokenStore(),
            http_client=http_client,
        )

        result = await client.list_busi_states("crm_followup_records")

    assert request_paths == ["/admin/busistate/list/enabled/bytablename"]
    assert result["data"][0]["stateName"] == "进行中"


@pytest.mark.asyncio
async def test_java_crm_client_create_followup_record_posts_button_handler_payload() -> None:
    """新增跟进记录应通过原 CRM 低代码按钮接口提交 payload。"""
    request_paths: list[str] = []
    captured_body: bytes = b""
    captured_query: dict[str, str] = {}

    def handler(request: httpx.Request) -> httpx.Response:
        nonlocal captured_body, captured_query
        request_paths.append(request.url.path)
        assert request.headers["authorization"] == "Bearer manual-token"
        assert request.method == "POST"
        captured_query = dict(request.url.params)
        captured_body = request.read()
        return httpx.Response(
            200,
            json={"code": 0, "data": "followup-001", "meta": {"success": True}},
        )

    async with httpx.AsyncClient(
        transport=httpx.MockTransport(handler),
        base_url="http://crm.test",
    ) as http_client:
        client = JavaCrmClient(
            settings=JavaCrmSettings(
                username="",
                password="",
                access_token="manual-token",
            ),
            token_store=MemoryTokenStore(),
            http_client=http_client,
        )

        result = await client.create_followup_record(
            {
                "btnId": "e69e28b1d5194112a473ff59b3e00595",
                "uiId": "1051453379626385408",
                "data": {
                    "f7d3284694d341608c45dc7ff5d0ba81": {
                        "5ba59da9e6dfe5d17ef132677f81c8ed": "<p>拜访客户，确认 ERP 采购计划</p>",
                    }
                },
            }
        )

    assert request_paths == ["/admin/ui/button/handler"]
    assert captured_query == {
        "btnId": "e69e28b1d5194112a473ff59b3e00595",
        "uiId": "1051453379626385408",
        "confirmWhenFailed": "undefined",
    }
    assert b'"f7d3284694d341608c45dc7ff5d0ba81"' in captured_body
    assert b'"5ba59da9e6dfe5d17ef132677f81c8ed"' in captured_body
    assert result["data"] == "followup-001"


@pytest.mark.asyncio
async def test_java_crm_client_search_common_api_uses_get_query_params() -> None:
    """低代码 searchInput common 接口应按页面配置使用 GET 和 query 参数。"""
    request_paths: list[str] = []
    captured_query: dict[str, str] = {}

    def handler(request: httpx.Request) -> httpx.Response:
        nonlocal captured_query
        request_paths.append(request.url.path)
        assert request.headers["authorization"] == "Bearer manual-token"
        assert request.method == "GET"
        captured_query = dict(request.url.params)
        assert request.content == b""
        return httpx.Response(
            200,
            json={
                "code": 0,
                "data": {
                    "records": [
                        {
                            "id": "contact-001",
                            "name": "陈总",
                            "customerId": "customer-001",
                        }
                    ]
                },
            },
        )

    async with httpx.AsyncClient(
        transport=httpx.MockTransport(handler),
        base_url="http://crm.test",
    ) as http_client:
        client = JavaCrmClient(
            settings=JavaCrmSettings(
                username="",
                password="",
                access_token="manual-token",
            ),
            token_store=MemoryTokenStore(),
            http_client=http_client,
        )

        result = await client.search_common_api(
            "373f33c04e83315738bfb64829efb3a6",
            {"customerId": "customer-001", "contactName": "陈总"},
            current=1,
            size=10,
        )

    assert request_paths == ["/admin/sys/api/common/373f33c04e83315738bfb64829efb3a6"]
    assert captured_query == {
        "current": "1",
        "size": "10",
        "customerId": "customer-001",
        "contactName": "陈总",
    }
    assert result["data"]["records"][0]["id"] == "contact-001"


@pytest.mark.asyncio
async def test_java_crm_client_create_contact_posts_payload() -> None:
    """新增联系人应通过 Java CRM 联系人业务接口提交原始 payload。"""
    request_paths: list[str] = []
    captured_body: bytes = b""

    def handler(request: httpx.Request) -> httpx.Response:
        nonlocal captured_body
        request_paths.append(request.url.path)
        assert request.headers["authorization"] == "Bearer manual-token"
        assert request.method == "POST"
        captured_body = request.read()
        return httpx.Response(
            200,
            json={"code": 0, "data": {"id": "contact-001"}, "meta": {"success": True}},
        )

    async with httpx.AsyncClient(
        transport=httpx.MockTransport(handler),
        base_url="http://crm.test",
    ) as http_client:
        client = JavaCrmClient(
            settings=JavaCrmSettings(
                username="",
                password="",
                access_token="manual-token",
            ),
            token_store=MemoryTokenStore(),
            http_client=http_client,
        )

        result = await client.create_contact(
            {
                "customerId": "customer-001",
                "type": "type-main",
                "name": "陈总",
                "phone": "13800138000",
                "role": "role-member",
            }
        )

    assert request_paths == ["/admin/crmcustomercontacts"]
    assert b'"customerId":"customer-001"' in captured_body
    assert b'"name":"' in captured_body
    assert result["data"]["id"] == "contact-001"


@pytest.mark.asyncio
async def test_java_crm_client_list_permission_customers_posts_frontend_payload() -> None:
    """客户选择字段应复用原 CRM 权限客户接口和前端 page 请求体结构。"""
    request_paths: list[str] = []
    captured_body: dict = {}

    def handler(request: httpx.Request) -> httpx.Response:
        nonlocal captured_body
        request_paths.append(request.url.path)
        assert request.headers["authorization"] == "Bearer manual-token"
        assert request.method == "POST"
        captured_body = json.loads(request.read())
        return httpx.Response(
            200,
            json={
                "code": 0,
                "data": {
                    "records": [
                        {
                            "id": "customer-001",
                            "name": "成都四平软件有限公司",
                            "uniqueCode": "000029",
                        }
                    ],
                    "total": 1,
                },
            },
        )

    async with httpx.AsyncClient(
        transport=httpx.MockTransport(handler),
        base_url="http://crm.test",
    ) as http_client:
        client = JavaCrmClient(
            settings=JavaCrmSettings(
                username="",
                password="",
                access_token="manual-token",
            ),
            token_store=MemoryTokenStore(),
            http_client=http_client,
        )

        result = await client.list_permission_customers(keyword="四平", current=1, size=20)

    assert request_paths == ["/admin/crmcustomer/upListPermission"]
    assert captured_body == {"page": {"current": 1, "size": 20}, "keyword": "四平"}
    assert result["data"]["records"][0]["name"] == "成都四平软件有限公司"


@pytest.mark.asyncio
async def test_java_crm_client_list_contacts_page_posts_frontend_payload() -> None:
    """联系人查询应复用原 CRM 联系人分页接口和前端分页体结构。"""
    request_paths: list[str] = []
    captured_body: dict = {}

    def handler(request: httpx.Request) -> httpx.Response:
        nonlocal captured_body
        request_paths.append(request.url.path)
        assert request.headers["authorization"] == "Bearer manual-token"
        assert request.method == "POST"
        captured_body = json.loads(request.read())
        return httpx.Response(
            200,
            json={
                "code": 0,
                "data": {
                    "records": [
                        {
                            "id": "contact-001",
                            "name": "李四",
                            "customerId": "customer-001",
                            "customerName": "四平软件",
                            "cellphoneNo": "13800138000",
                        }
                    ],
                    "total": 1,
                },
            },
        )

    async with httpx.AsyncClient(
        transport=httpx.MockTransport(handler),
        base_url="http://crm.test",
    ) as http_client:
        client = JavaCrmClient(
            settings=JavaCrmSettings(
                username="",
                password="",
                access_token="manual-token",
            ),
            token_store=MemoryTokenStore(),
            http_client=http_client,
        )

        result = await client.list_contacts_page(
            customer_id="customer-001",
            name="李四",
            cellphone_no="138",
            current=1,
            size=10,
        )

    assert request_paths == ["/admin/crmcustomercontacts/page"]
    assert captured_body == {
        "page": {"current": 1, "size": 10},
        "current": 1,
        "size": 10,
        "customerId": "customer-001",
        "name": "李四",
        "cellphoneNo": "138",
    }
    assert result["data"]["records"][0]["id"] == "contact-001"


@pytest.mark.asyncio
async def test_java_crm_client_transition_lead_pool_posts_payload() -> None:
    """线索转化应通过 Java CRM 线索转化接口提交原始 payload。"""
    request_paths: list[str] = []
    captured_body: bytes = b""

    def handler(request: httpx.Request) -> httpx.Response:
        nonlocal captured_body
        request_paths.append(request.url.path)
        assert request.headers["authorization"] == "Bearer manual-token"
        assert request.method == "POST"
        captured_body = request.read()
        return httpx.Response(
            200,
            json={"code": 0, "data": "transition-001", "meta": {"success": True}},
        )

    async with httpx.AsyncClient(
        transport=httpx.MockTransport(handler),
        base_url="http://crm.test",
    ) as http_client:
        client = JavaCrmClient(
            settings=JavaCrmSettings(
                username="",
                password="",
                access_token="manual-token",
            ),
            token_store=MemoryTokenStore(),
            http_client=http_client,
        )

        result = await client.transition_lead_pool(
            {
                "leadId": "lead-001",
                "conversionTarget": "customer_contact",
                "company": "德邦物流",
            }
        )

    assert request_paths == ["/admin/crmleadspool/transition"]
    assert b'"leadId":"lead-001"' in captured_body
    assert b'"conversionTarget":"customer_contact"' in captured_body
    assert result["data"] == "transition-001"


@pytest.mark.asyncio
async def test_java_crm_client_lead_transition_helper_methods_call_expected_paths() -> None:
    """线索转化前置工具应调用原 CRM 对应详情、重复和相似检查接口。"""
    request_log: list[tuple[str, str]] = []

    def handler(request: httpx.Request) -> httpx.Response:
        request_log.append((request.method, request.url.path))
        assert request.headers["authorization"] == "Bearer manual-token"
        if request.url.path == "/admin/crmleadspool/lead-001":
            return httpx.Response(200, json={"code": 0, "data": {"id": "lead-001"}})
        if request.url.path == "/admin/crmleadspool/repetition":
            return httpx.Response(200, json={"code": 0, "data": []})
        if request.url.path == "/admin/crmcustomer/similar/德邦物流":
            return httpx.Response(200, json={"code": 0, "data": []})
        if request.url.path == "/admin/crmcustomercontacts/similar":
            return httpx.Response(200, json={"code": 0, "data": []})
        return httpx.Response(404, json={"message": "not found"})

    async with httpx.AsyncClient(
        transport=httpx.MockTransport(handler),
        base_url="http://crm.test",
    ) as http_client:
        client = JavaCrmClient(
            settings=JavaCrmSettings(
                username="",
                password="",
                access_token="manual-token",
            ),
            token_store=MemoryTokenStore(),
            http_client=http_client,
        )

        lead_detail = await client.get_lead_pool_detail("lead-001")
        repetition = await client.check_lead_repetition({"company": "德邦物流"})
        similar_customer = await client.check_similar_customer("德邦物流")
        similar_contact = await client.check_similar_contact({"name": "小李总"})

    assert lead_detail["data"]["id"] == "lead-001"
    assert repetition["data"] == []
    assert similar_customer["data"] == []
    assert similar_contact["data"] == []
    assert request_log == [
        ("GET", "/admin/crmleadspool/lead-001"),
        ("POST", "/admin/crmleadspool/repetition"),
        ("GET", "/admin/crmcustomer/similar/德邦物流"),
        ("POST", "/admin/crmcustomercontacts/similar"),
    ]


@pytest.mark.asyncio
async def test_java_crm_client_error_includes_meta_detail() -> None:
    """Java CRM 返回 meta.detail 时，错误信息要带出详细原因，方便排查接口字段。"""

    def handler(request: httpx.Request) -> httpx.Response:
        if request.url.path == "/auth/oauth2/token":
            return httpx.Response(200, json={"access_token": "token-001"})
        return httpx.Response(
            500,
            json={
                "meta": {
                    "success": False,
                    "message": "数据发生异常",
                    "detail": "businessChanceName must not be blank",
                }
            },
        )

    async with httpx.AsyncClient(
        transport=httpx.MockTransport(handler),
        base_url="http://crm.test",
    ) as http_client:
        client = JavaCrmClient(
            settings=JavaCrmSettings(
                username="dengyuan",
                password="secret-password",
            ),
            token_store=MemoryTokenStore(),
            http_client=http_client,
        )
        with pytest.raises(JavaCrmError, match="businessChanceName must not be blank"):
            await client.transition_lead_pool({"leadsId": "lead-001"})


@pytest.mark.asyncio
async def test_java_crm_client_public_login_refreshes_cached_token() -> None:
    """Explicit login should call Java CRM and replace the cached token."""
    token_store = MemoryTokenStore()
    token_store.set("intellisales:java_crm:access_token", "old-token", 1800)
    request_paths: list[str] = []

    def handler(request: httpx.Request) -> httpx.Response:
        request_paths.append(request.url.path)
        assert request.url.path == "/auth/oauth2/token"
        return httpx.Response(200, json={"data": {"access_token": "fresh-token"}})

    async with httpx.AsyncClient(
        transport=httpx.MockTransport(handler),
        base_url="http://crm.test",
    ) as http_client:
        client = JavaCrmClient(
            settings=JavaCrmSettings(
                username="dengyuan",
                password="secret-password",
                authorization_header="",
            ),
            token_store=token_store,
            http_client=http_client,
        )

        token = await client.login()

    assert token == "fresh-token"
    assert token_store.get("intellisales:java_crm:access_token") == "fresh-token"
    assert request_paths == ["/auth/oauth2/token"]


@pytest.mark.asyncio
async def test_java_crm_client_raises_when_login_has_no_token() -> None:
    """Login responses without a token should raise a clear error."""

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
                authorization_header="",
            ),
            token_store=MemoryTokenStore(),
            http_client=http_client,
        )

        with pytest.raises(JavaCrmError, match="access_token"):
            await client.list_leads_pool_page()
