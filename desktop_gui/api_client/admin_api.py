from typing import Any, Optional

from desktop_gui.api_client.http_client import get_json, post_json, request_json


def get_admin_dashboard_stats(token: str) -> Any:
    return get_json("/api/admin/dashboard/stats", token=token)


def list_roles(token: str) -> Any:
    return get_json("/api/admin/roles", token=token)


def list_students(token: str, major: Optional[str] = None, grade: Optional[int] = None) -> Any:
    params = {}
    if major:
        params["major"] = major
    if grade is not None:
        params["grade"] = grade
    return get_json("/api/academic/students", token=token, params=params)


def list_teachers(token: str, department: Optional[str] = None, title: Optional[str] = None) -> Any:
    params = {}
    if department:
        params["department"] = department
    if title:
        params["title"] = title
    return get_json("/api/academic/teachers", token=token, params=params)


def list_admin_users(
    token: str,
    role: Optional[str] = None,
    status: Optional[str] = None,
    keyword: Optional[str] = None,
    include_deleted: bool = False,
) -> Any:
    """GET /api/admin/users，管理员账号列表，后端直接返回 username/email/role/status。"""
    params = {"include_deleted": include_deleted}
    if role and role != "全部":
        params["role"] = role
    if status and status != "全部":
        params["status"] = status
    if keyword:
        params["q"] = keyword
    return get_json("/api/admin/users", token=token, params=params)


def get_admin_user_detail(token: str, user_id: int) -> Any:
    """GET /api/admin/users/{user_id}。"""
    return get_json(f"/api/admin/users/{user_id}", token=token)


def update_admin_user(
    token: str,
    user_id: int,
    username: Optional[str] = None,
    email: Optional[str] = None,
    avatar: Optional[str] = None,
    role_name: Optional[str] = None,
    status: Optional[str] = None,
) -> Any:
    """PATCH /api/admin/users/{user_id}，管理员更新账号基础资料/角色/状态。"""
    payload = {}
    if username is not None:
        payload["username"] = username
    if email is not None:
        payload["email"] = email
    if avatar is not None:
        payload["avatar"] = avatar
    if role_name is not None:
        payload["role_name"] = role_name
    if status is not None:
        payload["status"] = status
    return request_json("PATCH", f"/api/admin/users/{user_id}", json_data=payload, token=token)


def update_admin_user_role(token: str, user_id: int, role_name: str) -> Any:
    """PATCH /api/admin/users/{user_id}/role。"""
    return request_json(
        "PATCH",
        f"/api/admin/users/{user_id}/role",
        json_data={"user_id": user_id, "role_name": role_name},
        token=token,
    )


def update_admin_user_status(token: str, user_id: int, status: str) -> Any:
    """PATCH /api/admin/users/{user_id}/status。"""
    return request_json(
        "PATCH",
        f"/api/admin/users/{user_id}/status",
        json_data={"status": status},
        token=token,
    )


def delete_admin_user(token: str, user_id: int) -> Any:
    """DELETE /api/admin/users/{user_id}，软删除账号。"""
    return request_json("DELETE", f"/api/admin/users/{user_id}", token=token)


def assign_role_to_user(token: str, user_id: int, role_name: str) -> Any:
    """POST /api/admin/user-roles，兼容旧接口入口。"""
    return post_json(
        "/api/admin/user-roles",
        payload={"user_id": user_id, "role_name": role_name},
        token=token,
    )


# 保留旧函数名，避免其他页面 import 失败；新账号管理页不再使用 /api/auth/info。
def get_auth_user_info(token: str, user_id: int) -> Any:
    return get_admin_user_detail(token, user_id)


def update_auth_user_profile(
    token: str,
    user_id: int,
    username: Optional[str] = None,
    email: Optional[str] = None,
    avatar: Optional[str] = None,
) -> Any:
    return update_admin_user(token, user_id, username=username, email=email, avatar=avatar)


def update_user_status(token: str, user_id: int, status: str) -> Any:
    return update_admin_user_status(token, user_id, status)
