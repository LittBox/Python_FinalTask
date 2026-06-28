from typing import Any, Optional

from desktop_gui.api_client.http_client import get_json, post_json, request_json


def get_profile(user_id: int, token: str) -> Any:
    """
    GET /api/user/profile/{user_id}
    获取个人档案和学习统计。
    """
    return get_json(
        f"/api/user/profile/{user_id}",
        token=token,
    )


def update_profile(
    user_id: int,
    token: str,
    username: Optional[str] = None,
    email: Optional[str] = None,
    avatar: Optional[str] = None,
) -> Any:
    """
    PATCH /api/user/profile/{user_id}

    OpenAPI: ProfileUpdateIn
    字段：
    - username
    - email
    - avatar
    """
    payload = {}

    if username is not None:
        payload["username"] = username

    if email is not None:
        payload["email"] = email

    if avatar is not None:
        payload["avatar"] = avatar

    return request_json(
        "PATCH",
        f"/api/user/profile/{user_id}",
        json_data=payload,
        token=token,
    )


def change_password(old_password: str, new_password: str, token: str) -> Any:
    """
    POST /api/user/change-password

    OpenAPI: ChangePasswordIn
    字段：
    - old_password
    - new_password
    """
    return post_json(
        "/api/user/change-password",
        payload={
            "old_password": old_password,
            "new_password": new_password,
        },
        token=token,
    )


def get_my_student_info(token: str) -> Any:
    """
    GET /api/roles/students/me
    获取当前登录学生资料。
    """
    return get_json(
        "/api/roles/students/me",
        token=token,
    )


def update_my_student_info(token: str, payload: dict) -> Any:
    """
    PATCH /api/roles/students/me

    OpenAPI: StudentRoleUpdatePayload
    可用字段：
    - username
    - email
    - password
    - student_no
    - student_name
    - major
    - grade
    - class_name
    """
    return request_json(
        "PATCH",
        "/api/roles/students/me",
        json_data=payload,
        token=token,
    )
