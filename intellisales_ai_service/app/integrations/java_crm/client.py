from __future__ import annotations

import logging
from base64 import b64encode
from typing import Any

import httpx

from app.core.config import JavaCrmSettings
from app.integrations.java_crm.token_store import TokenStore

logger = logging.getLogger("intellisales.java_crm")


class JavaCrmError(RuntimeError):
    """Raised when the Java CRM call or login flow fails."""


class JavaCrmClient:
    """Client for the original Java CRM system.

    The client owns login, token caching, authenticated requests, and one retry
    after a 401. Business services should call this client instead of assembling
    Java CRM requests by themselves.
    """

    def __init__(
        self,
        settings: JavaCrmSettings,
        token_store: TokenStore,
        http_client: httpx.AsyncClient | None = None,
    ) -> None:
        self.settings = settings
        self.token_store = token_store
        self._http_client = http_client

    async def list_leads_pool_page(self, current: int = 1, size: int = 50) -> dict[str, Any]:
        """Query Java CRM lead pool home page data."""
        payload = self._build_leads_pool_page_payload()
        return await self._request(
            "POST",
            self.settings.leads_pool_page_path,
            params={"size": size, "current": current},
            json=payload,
        )

    async def list_param_items(self, param_id: str) -> dict[str, Any]:
        """Query enabled Java CRM parameter dictionary items."""
        return await self._request(
            "GET",
            "/admin/sys/param/item/list/enabled",
            params={"paramId": param_id},
        )

    async def list_lead_types(self) -> dict[str, Any]:
        """Query Java CRM lead business types."""
        return await self._request(
            "GET",
            "/admin/sysbusitype/list/authtype/bytablename",
            params={"busiUnitId": "2f955c61fbb8d2e8c92c4bd4e24e00e0"},
        )

    async def list_customer_types(self) -> dict[str, Any]:
        """Query Java CRM customer business types."""
        return await self._request(
            "GET",
            "/admin/sysbusitype/list/authtype/bytablename",
            params={"tableName": "sys_customer"},
        )

    async def list_contact_types(self) -> dict[str, Any]:
        """Query Java CRM contact business types."""
        return await self._request(
            "GET",
            "/admin/sysbusitype/list/authtype/bytablename",
            params={"busiUnitId": "373f33c04e83315738bfb64829efb3a6"},
        )

    async def list_busi_states(self, table_name: str) -> dict[str, Any]:
        """Query enabled Java CRM business states for a business table."""
        return await self._request(
            "GET",
            "/admin/busistate/list/enabled/bytablename",
            params={"tableName": table_name},
        )

    async def list_customer_categories(self) -> dict[str, Any]:
        """Query Java CRM customer categories."""
        return await self._request("POST", "/admin/syscustomercategory/list", json={})

    async def list_region_tree(self) -> dict[str, Any]:
        """Query Java CRM region tree."""
        return await self._request("GET", "/admin/region/tree")

    async def list_lead_pools(self, current: int = 1, size: int = 200) -> dict[str, Any]:
        """Query Java CRM lead pool groups."""
        return await self._request(
            "GET",
            "/admin/crmgroupleads/queryListUser",
            params={"current": current, "size": size},
        )

    async def list_customer_groups(self, current: int = 1, size: int = 200) -> dict[str, Any]:
        """Query Java CRM customer groups."""
        return await self._request(
            "GET",
            "/admin/crmgroupcustomer/queryListUser",
            params={"current": current, "size": size},
        )

    async def list_permission_customers(
        self,
        *,
        keyword: str | None = None,
        current: int = 1,
        size: int = 20,
        customer_type: str | None = None,
        category_id: str | None = None,
        org_id: str | None = None,
        data_permission: str | None = None,
    ) -> dict[str, Any]:
        """Query CRM customers visible to the current Java CRM account."""
        payload: dict[str, Any] = {"page": {"current": current, "size": size}}
        optional_fields = {
            "keyword": keyword,
            "customerType": customer_type,
            "categoryId": category_id,
            "orgId": org_id,
            "dataPermission": data_permission,
        }
        payload.update(
            {
                key: value
                for key, value in optional_fields.items()
                if value is not None and str(value).strip()
            }
        )
        return await self._request("POST", "/admin/crmcustomer/upListPermission", json=payload)

    async def list_contacts_page(
        self,
        *,
        customer_id: str | None = None,
        keyword: str | None = None,
        name: str | None = None,
        cellphone_no: str | None = None,
        telephone: str | None = None,
        email_addr: str | None = None,
        current: int = 1,
        size: int = 20,
    ) -> dict[str, Any]:
        """Query CRM contacts through the same business page API as the frontend."""
        payload: dict[str, Any] = {
            "page": {"current": current, "size": size},
            "current": current,
            "size": size,
        }
        optional_fields = {
            "customerId": customer_id,
            "keyword": keyword,
            "name": name,
            "cellphoneNo": cellphone_no,
            "telephone": telephone,
            "emailAddr": email_addr,
        }
        payload.update(
            {
                key: value
                for key, value in optional_fields.items()
                if value is not None and str(value).strip()
            }
        )
        return await self._request("POST", "/admin/crmcustomercontacts/page", json=payload)

    async def search_common_api(
        self,
        busi_unit_id: str,
        payload: dict[str, Any] | None = None,
        *,
        current: int = 1,
        size: int = 20,
    ) -> dict[str, Any]:
        """Query a DDP/common reference-search API used by low-code searchInput fields."""
        request_params = {
            "current": current,
            "size": size,
        }
        request_params.update(
            {
                key: value
                for key, value in (payload or {}).items()
                if value is not None and str(value).strip()
            }
        )
        return await self._request(
            "GET",
            f"/admin/sys/api/common/{busi_unit_id}",
            params=request_params,
        )

    async def list_org_page(self, current: int = 1, size: int = 200) -> dict[str, Any]:
        """Query Java CRM organization page."""
        return await self._request(
            "POST",
            "/admin/org/list/page",
            params={"current": current, "size": size},
            json={},
        )

    async def create_lead_pool(self, payload: dict[str, Any]) -> dict[str, Any]:
        """Create a lead pool record through Java CRM."""
        return await self._request("POST", "/admin/crmleadspool", json=payload)

    async def create_customer(self, payload: dict[str, Any]) -> dict[str, Any]:
        """Create a customer through Java CRM."""
        return await self._request("POST", "/admin/crmcustomer/add", json=payload)

    async def create_contact(self, payload: dict[str, Any]) -> dict[str, Any]:
        """Create a customer contact through Java CRM."""
        return await self._request("POST", "/admin/crmcustomercontacts", json=payload)

    async def create_followup_record(self, payload: dict[str, Any]) -> dict[str, Any]:
        """Create a follow-up record through the original low-code CRM button handler."""
        return await self._request(
            "POST",
            "/admin/ui/button/handler",
            params={
                "btnId": "e69e28b1d5194112a473ff59b3e00595",
                "uiId": "1051453379626385408",
                "confirmWhenFailed": "undefined",
            },
            json=payload,
        )

    async def get_lead_pool_detail(self, lead_id: str) -> dict[str, Any]:
        """读取 Java CRM 线索池详情。"""
        return await self._request("GET", f"/admin/crmleadspool/{lead_id}")

    async def check_lead_repetition(self, payload: dict[str, Any]) -> dict[str, Any]:
        """调用 Java CRM 线索重复检查接口。"""
        return await self._request("POST", "/admin/crmleadspool/repetition", json=payload)

    async def check_similar_customer(self, name: str) -> dict[str, Any]:
        """调用 Java CRM 相似客户检查接口。"""
        return await self._request("GET", f"/admin/crmcustomer/similar/{name}")

    async def check_similar_contact(self, payload: dict[str, Any]) -> dict[str, Any]:
        """调用 Java CRM 相似联系人检查接口。"""
        return await self._request("POST", "/admin/crmcustomercontacts/similar", json=payload)

    async def transition_lead_pool(self, payload: dict[str, Any]) -> dict[str, Any]:
        """通过 Java CRM 执行线索转化。"""
        return await self._request("POST", "/admin/crmleadspool/transition", json=payload)

    async def receive_lead_pool(self, lead_ids: list[str]) -> dict[str, Any]:
        """Claim leads from the public lead pool."""
        return await self._request("PUT", "/admin/crmleadspool/getLeads", json=lead_ids)

    async def allot_lead_pool(self, payload: dict[str, Any]) -> dict[str, Any]:
        """Assign public-pool leads to a selected owner."""
        return await self._request("POST", "/admin/crmleadspool/allotLeads", json=payload)

    async def get_personal_info(self) -> dict[str, Any]:
        """Get current Java CRM user profile for the cached token."""
        return await self._request("GET", "/admin/user/personal/info")

    async def get_user_detail(self, user_id: str) -> dict[str, Any]:
        """Get Java CRM user detail, including the department ID used by forms."""
        return await self._request("GET", f"/admin/user/{user_id}")

    async def get_access_token(self, force_refresh: bool = False) -> str:
        """Return a usable Java CRM token.

        Token lookup order is Redis cache, Java CRM login, then manual .env
        fallback. The manual token is deliberately last so stale local values do
        not hide whether automatic login works.
        """
        cache_key = self.settings.token_cache_key
        if not force_refresh:
            cached_token = self.token_store.get(cache_key)
            if cached_token:
                logger.info("复用 Java CRM token cache_key=%s", cache_key)
                return cached_token

        if self.settings.username and self.settings.password:
            return await self.login()

        if self.settings.access_token:
            logger.warning("使用 .env 手动 Java CRM token 作为兜底")
            return self.settings.access_token

        raise JavaCrmError("缺少 Java CRM token，且没有配置登录账号密码")

    async def login(self) -> str:
        """Login to Java CRM and cache the returned access token."""
        login_response = await self._login()
        token = self._extract_access_token(login_response)
        self.token_store.set(
            self.settings.token_cache_key,
            token,
            self.settings.token_ttl_seconds,
        )
        logger.info(
            "Java CRM 登录成功 username=%s cache_key=%s ttl_seconds=%s",
            self.settings.username,
            self.settings.token_cache_key,
            self.settings.token_ttl_seconds,
        )
        return token

    def clear_access_token(self) -> None:
        """Clear cached Java CRM token."""
        self.token_store.delete(self.settings.token_cache_key)
        logger.info("Java CRM token 缓存已清除 cache_key=%s", self.settings.token_cache_key)

    async def _request(
        self,
        method: str,
        path: str,
        params: dict[str, Any] | None = None,
        json: dict[str, Any] | None = None,
    ) -> dict[str, Any]:
        """Call Java CRM with a token and retry once after a 401."""
        token = await self.get_access_token()
        response = await self._send(method, path, token=token, params=params, json=json)
        if response.status_code == 401:
            logger.warning("Java CRM token 失效，准备重新登录 path=%s", path)
            self.token_store.delete(self.settings.token_cache_key)
            token = await self.get_access_token(force_refresh=True)
            response = await self._send(method, path, token=token, params=params, json=json)

        return self._parse_response(response)

    async def _login(self) -> dict[str, Any]:
        """Call Java CRM OAuth login endpoint."""
        if not self.settings.username or not self.settings.password:
            raise JavaCrmError("缺少 Java CRM 登录账号或密码，请检查 .env 配置")

        response = await self._send(
            "POST",
            self.settings.login_path,
            params={
                "username": self.settings.username,
                "password": self.settings.password,
                "code": self.settings.code,
                "randomStr": self.settings.random_str,
                "clientIp": self.settings.client_ip,
                "noVerifyCode": str(self.settings.no_verify_code).lower(),
                "grant_type": self.settings.grant_type,
                "scope": self.settings.scope,
                "adminPrefix": self.settings.admin_prefix,
            },
            token=None,
            json=None,
        )
        return self._parse_response(response)

    async def _send(
        self,
        method: str,
        path: str,
        token: str | None = None,
        params: dict[str, Any] | None = None,
        json: dict[str, Any] | None = None,
    ) -> httpx.Response:
        """Send one HTTP request."""
        headers = self._build_headers(token)
        logger.info("调用 Java CRM method=%s path=%s", method, path)
        if self._http_client is not None:
            return await self._http_client.request(
                method,
                path,
                params=params,
                json=json,
                headers=headers,
            )

        async with httpx.AsyncClient(
            base_url=self.settings.base_url,
            timeout=self.settings.timeout_seconds,
        ) as client:
            return await client.request(
                method,
                path,
                params=params,
                json=json,
                headers=headers,
            )

    def _parse_response(self, response: httpx.Response) -> dict[str, Any]:
        """Parse Java CRM response and normalize HTTP/business errors."""
        try:
            payload = response.json()
        except ValueError as exc:
            raise JavaCrmError(
                f"Java CRM 返回非 JSON 响应，状态码={response.status_code}"
            ) from exc

        if response.status_code >= 400:
            meta = payload.get("meta")
            message = payload.get("message") or payload.get("msg")
            if isinstance(meta, dict):
                message = message or meta.get("message")
                detail = meta.get("detail")
                if detail:
                    message = f"{message}；详情={detail}" if message else str(detail)
            message = message or response.text
            raise JavaCrmError(f"Java CRM 接口失败，状态码={response.status_code}，原因={message}")

        meta = payload.get("meta")
        if isinstance(meta, dict) and meta.get("success") is False:
            message = meta.get("message") or payload.get("message") or "Java CRM 返回业务失败"
            detail = meta.get("detail")
            if detail:
                message = f"{message}；详情={detail}"
            raise JavaCrmError(f"Java CRM 接口业务失败，原因={message}")

        return payload

    def _build_headers(self, token: str | None = None) -> dict[str, str]:
        """Build Java CRM headers for login or business requests."""
        if token:
            headers = {
                "Authorization": f"Bearer {token}",
                "Web-Origin": self.settings.web_origin or self.settings.base_url,
                "Login-Client": self.settings.login_client,
                "Locale-Language": self.settings.locale_language,
            }
            optional_headers = {
                "ORG-ID": self.settings.org_id,
                "User-SessionId": self.settings.user_session_id,
                "Source-Code": self.settings.source_code,
            }
            headers.update({key: value for key, value in optional_headers.items() if value})
            return headers

        if self.settings.authorization_header:
            return {
                "Authorization": self.settings.authorization_header,
                "Login-Client": self.settings.login_client,
            }

        if self.settings.client_id and self.settings.client_secret:
            raw = f"{self.settings.client_id}:{self.settings.client_secret}".encode()
            return {
                "Authorization": f"Basic {b64encode(raw).decode()}",
                "Login-Client": self.settings.login_client,
            }

        return {}

    def _extract_access_token(self, payload: dict[str, Any]) -> str:
        """Extract access_token from common Java CRM login response shapes."""
        candidates: list[Any] = [
            payload.get("access_token"),
            payload.get("token"),
            payload.get("accessToken"),
        ]
        data = payload.get("data")
        if isinstance(data, dict):
            candidates.extend(
                [
                    data.get("access_token"),
                    data.get("token"),
                    data.get("accessToken"),
                ]
            )

        for value in candidates:
            if isinstance(value, str) and value:
                return value

        raise JavaCrmError("Java CRM 登录响应中没有找到 access_token")

    def _build_leads_pool_page_payload(self) -> dict[str, Any]:
        """Build the known DDP payload for the lead pool page."""
        return {
            "bindFuncId": self.settings.leads_pool_bind_func_id,
            "delpirectorike": self.settings.leads_pool_director_key,
            "elementId": self.settings.leads_pool_element_id,
            "filterId": "",
            "listId": self.settings.leads_pool_list_id,
            "orderItemList": [],
            "sortQuery": [
                {
                    "sortFieldId": self.settings.leads_pool_sort_field_id,
                    "sort": 1,
                }
            ],
        }
