from typing import Any

from desktop_gui.api_client.http_client import get_json


def health_check() -> Any:
    """
    GET /api/health

    服务健康检查，同时返回 orchestrator 是否已经挂载。
    """
    return get_json("/api/health")
