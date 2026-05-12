from typing import Any

from app.integrations.java_crm.client import JavaCrmClient


class JavaCrmLeadsService:
    """线索相关 Java CRM 编排服务。

    当前只验证“登录原系统并查询线索池首页”链路，后续新增线索会在这里继续扩展。
    """

    def __init__(self, java_crm_client: JavaCrmClient) -> None:
        self.java_crm_client = java_crm_client

    async def list_leads_pool_page(self, current: int = 1, size: int = 50) -> dict[str, Any]:
        """查询线索池首页数据，并保留 Java 原始响应方便调试字段结构。"""
        return await self.java_crm_client.list_leads_pool_page(current=current, size=size)
