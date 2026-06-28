import json
from typing import Any, Optional

from desktop_gui.api_client.http_client import get_json, post_json
from desktop_gui.config import (
    AUTH_LOGIN_API,
    AUTH_LOGOUT_API,
    AUTH_ME_API,
    AUTH_REGISTER_API,
)


def login(username: str, pwd: str, role: Optional[str] = None) -> Any:
    """
    调用 POST /api/auth/login。

    openapi 中 LoginIn 字段为:
    username, pwd, role
    """
    payload = {
        "username": username,
        "pwd": pwd,
    }

    if role and role != "不指定":
        payload["role"] = role

    return post_json(AUTH_LOGIN_API, payload)


def register(
    username: str,
    pwd: str,
    role: str = "student",
    email: Optional[str] = None,
    avatar: Optional[str] = None,
) -> Any:
    """
    调用 POST /api/auth/register。

    openapi 中 RegisterIn 字段为:
    username, pwd, role, email, avatar
    """
    payload = {
        "username": username,
        "pwd": pwd,
        "role": role or "student",
    }

    if email:
        payload["email"] = email

    if avatar:
        payload["avatar"] = avatar

    return post_json(AUTH_REGISTER_API, payload)


def get_me(token: str) -> Any:
    """调用 GET /api/auth/me，需要 Bearer Token。"""
    return get_json(AUTH_ME_API, token=token)


def logout(token: Optional[str] = None) -> Any:
    """
    调用 POST /api/auth/logout。
    你的接口说明是 JWT 无状态注销，前端清理 token 即可。
    """
    return post_json(AUTH_LOGOUT_API, {}, token=token)


def pretty_json(data: Any) -> str:
    return json.dumps(data, ensure_ascii=False, indent=2)


def extract_token(data: Any) -> Optional[str]:
    """
    从后端登录响应中尽量提取 token。

    由于 openapi.json 中 200 响应 schema 为空，这里做兼容处理：
    支持 access_token / token / jwt / bearer_token 等常见字段；
    支持 data 内嵌套。
    """
    token_keys = {
        "access_token",
        "token",
        "jwt",
        "bearer_token",
        "accessToken",
        "id_token",
    }

    def walk(obj: Any) -> Optional[str]:
        if isinstance(obj, dict):
            for key, value in obj.items():
                if key in token_keys and isinstance(value, str) and value.strip():
                    return value.strip()
            for value in obj.values():
                found = walk(value)
                if found:
                    return found

        if isinstance(obj, list):
            for item in obj:
                found = walk(item)
                if found:
                    return found

        return None

    return walk(data)


def extract_user_info(data: Any) -> dict:
    """
    尝试从响应中提取用户信息。
    如果有 data.user 或 data，则优先返回内层。
    """
    if isinstance(data, dict):
        if isinstance(data.get("data"), dict):
            inner = data["data"]
            if isinstance(inner.get("user"), dict):
                return inner["user"]
            return inner

        if isinstance(data.get("user"), dict):
            return data["user"]

        return data

    return {"raw": data}
