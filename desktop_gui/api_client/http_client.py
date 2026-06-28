import json
from typing import Any, Optional

import requests

from desktop_gui.config import BACKEND_BASE_URL


class APIError(Exception):
    """后端接口调用异常。"""


def build_url(path: str) -> str:
    return BACKEND_BASE_URL.rstrip("/") + path


def request_json(
    method: str,
    path: str,
    json_data: Optional[dict] = None,
    token: Optional[str] = None,
    timeout: int = 30,
    params: Optional[dict] = None,
) -> Any:
    headers = {
        "Accept": "application/json",
    }

    if json_data is not None:
        headers["Content-Type"] = "application/json"

    if token:
        headers["Authorization"] = f"Bearer {token}"

    url = build_url(path)

    try:
        response = requests.request(
            method=method.upper(),
            url=url,
            params=params,
            json=json_data,
            headers=headers,
            timeout=timeout,
        )
    except requests.RequestException as exc:
        raise APIError(f"无法连接后端服务：{exc}") from exc

    text = response.text.strip()

    if not response.ok:
        try:
            error_json = response.json()
            error_text = json.dumps(error_json, ensure_ascii=False, indent=2)
        except Exception:
            error_text = text
        raise APIError(f"接口请求失败：HTTP {response.status_code}\n{error_text}")

    if not text:
        return {}

    try:
        return response.json()
    except Exception:
        return {"raw": text}


def get_json(
    path: str,
    token: Optional[str] = None,
    timeout: int = 30,
    params: Optional[dict] = None,
) -> Any:
    return request_json(
        "GET",
        path,
        token=token,
        timeout=timeout,
        params=params,
    )


def post_json(
    path: str,
    payload: Optional[dict] = None,
    token: Optional[str] = None,
    timeout: int = 30,
    params: Optional[dict] = None,
) -> Any:
    return request_json(
        "POST",
        path,
        json_data=payload or {},
        token=token,
        timeout=timeout,
        params=params,
    )
