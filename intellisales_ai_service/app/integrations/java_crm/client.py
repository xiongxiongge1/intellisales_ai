from __future__ import annotations

import logging
from base64 import b64encode
from typing import Any

import httpx

from app.core.config import JavaCrmSettings
from app.integrations.java_crm.token_store import TokenStore

logger = logging.getLogger("intellisales.java_crm")


class JavaCrmError(RuntimeError):
    """Java CRM 调用失败时抛出的业务异常。"""


class JavaCrmClient:
    """Java CRM 原系统客户端。

    这个类统一负责登录、缓存 token、带 token 请求和 401 后重试，业务服务不要直接拼 Java CRM 请求。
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
        """查询 Java CRM 线索池首页数据。"""
        payload = self._build_leads_pool_page_payload()
        return await self._request(
            "POST",
            self.settings.leads_pool_page_path,
            params={"size": size, "current": current},
            json=payload,
        )

    async def list_param_items(self, param_id: str) -> dict[str, Any]:
        """查询 Java CRM 参数字典启用项。"""
        return await self._request(
            "GET",
            "/admin/sys/param/item/list/enabled",
            params={"paramId": param_id},
        )

    async def list_lead_types(self) -> dict[str, Any]:
        """查询 Java CRM 线索类型。"""
        return await self._request(
            "GET",
            "/admin/sysbusitype/list/authtype/bytablename",
            params={"busiUnitId": "2f955c61fbb8d2e8c92c4bd4e24e00e0"},
        )

    async def list_region_tree(self) -> dict[str, Any]:
        """查询 Java CRM 地区树。"""
        return await self._request("GET", "/admin/region/tree")

    async def list_lead_pools(self, current: int = 1, size: int = 200) -> dict[str, Any]:
        """查询 Java CRM 线索公海池列表。"""
        return await self._request(
            "GET",
            "/admin/crmgroupleads/queryListUser",
            params={"current": current, "size": size},
        )

    async def list_org_page(self, current: int = 1, size: int = 200) -> dict[str, Any]:
        """查询 Java CRM 组织部门分页。"""
        return await self._request(
            "POST",
            "/admin/org/list/page",
            params={"current": current, "size": size},
            json={},
        )

    async def create_lead_pool(self, payload: dict[str, Any]) -> dict[str, Any]:
        """调用 Java CRM 新增线索池接口。"""
        return await self._request("POST", "/admin/crmleadspool", json=payload)

    async def get_personal_info(self) -> dict[str, Any]:
        """获取当前 token 对应的 Java CRM 用户基本信息。"""
        return await self._request("GET", "/admin/user/personal/info")

    async def get_access_token(self, force_refresh: bool = False) -> str:
        """获取 Java CRM access_token。

        如果 .env 手动配置了 token，就直接使用；否则优先读取 Redis；
        缓存不存在或强制刷新时，会重新调用登录接口。
        """
        if self.settings.access_token:
            logger.info("使用 .env 手动配置的 Java CRM token")
            return self.settings.access_token

        cache_key = self.settings.token_cache_key
        if not force_refresh:
            cached_token = self.token_store.get(cache_key)
            if cached_token:
                logger.info("复用 Java CRM token cache_key=%s", cache_key)
                return cached_token

        login_response = await self._login()
        token = self._extract_access_token(login_response)
        self.token_store.set(cache_key, token, self.settings.token_ttl_seconds)
        logger.info(
            "Java CRM 登录成功 username=%s cache_key=%s ttl_seconds=%s",
            self.settings.username,
            cache_key,
            self.settings.token_ttl_seconds,
        )
        return token

    async def _request(
        self,
        method: str,
        path: str,
        params: dict[str, Any] | None = None,
        json: dict[str, Any] | None = None,
    ) -> dict[str, Any]:
        """带 token 调用 Java CRM 接口，401 时自动重新登录一次。"""
        token = await self.get_access_token()
        response = await self._send(method, path, token=token, params=params, json=json)
        if response.status_code == 401:
            logger.warning("Java CRM token 失效，准备重新登录 path=%s", path)
            self.token_store.delete(self.settings.token_cache_key)
            token = await self.get_access_token(force_refresh=True)
            response = await self._send(method, path, token=token, params=params, json=json)

        return self._parse_response(response)

    async def _login(self) -> dict[str, Any]:
        """调用 Java CRM OAuth 登录接口。"""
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
        """发送 HTTP 请求，支持外部注入 httpx 客户端方便测试。"""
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
        """解析 Java CRM 响应，并把非 2xx 错误转换为明确异常。"""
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
            message = message or response.text
            raise JavaCrmError(f"Java CRM 接口失败，状态码={response.status_code}，原因={message}")

        meta = payload.get("meta")
        if isinstance(meta, dict) and meta.get("success") is False:
            message = meta.get("message") or payload.get("message") or "Java CRM 返回业务失败"
            raise JavaCrmError(f"Java CRM 接口业务失败，原因={message}")

        return payload

    def _build_headers(self, token: str | None = None) -> dict[str, str]:
        """构建 Java CRM 请求头。

        登录时使用 OAuth2 客户端认证；业务接口调用时使用 Bearer token。
        如果 .env 配置了 JAVA_CRM_AUTHORIZATION，则优先使用完整请求头，方便直接复制浏览器 Network。
        """
        if token:
            return {"Authorization": f"Bearer {token}"}

        if self.settings.authorization_header:
            return {"Authorization": self.settings.authorization_header}

        if self.settings.client_id and self.settings.client_secret:
            raw = f"{self.settings.client_id}:{self.settings.client_secret}".encode()
            return {"Authorization": f"Basic {b64encode(raw).decode()}"}

        return {}

    def _extract_access_token(self, payload: dict[str, Any]) -> str:
        """从不同风格的登录响应中提取 access_token。"""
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
        """构建线索池首页 DDP 列表查询请求体。

        这些字段来自原 Java CRM 前端页面的 Network 请求，不能只传分页参数。
        """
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
