from typing import Any, Optional

from desktop_gui.api_client.http_client import get_json, post_json


def get_knowledge_repository(
    user_id: int,
    token: str,
    subject: Optional[str] = None,
    q: Optional[str] = None,
) -> Any:
    """
    GET /api/knowledge/repository/{user_id}

    知识仓库页面数据：
    - 知识点列表
    - 学科筛选项
    - 当前用户个人掌握状态
    """
    params = {}

    if subject:
        params["subject"] = subject

    if q:
        params["q"] = q

    return get_json(
        f"/api/knowledge/repository/{user_id}",
        token=token,
        params=params,
    )


def get_all_points(
    token: str,
    subject: Optional[str] = None,
    q: Optional[str] = None,
) -> Any:
    """
    GET /api/knowledge/all-points

    获取全部知识点列表。
    """
    params = {}

    if subject:
        params["subject"] = subject

    if q:
        params["q"] = q

    return get_json(
        "/api/knowledge/all-points",
        token=token,
        params=params,
    )


def get_knowledge_detail(
    knowledge_id: int,
    user_id: int,
    token: str,
) -> Any:
    """
    GET /api/knowledge/detail/{knowledge_id}?user_id=xxx

    获取知识点详情，并附带当前用户学习状态。
    """
    return get_json(
        f"/api/knowledge/detail/{knowledge_id}",
        token=token,
        params={"user_id": user_id},
    )


def join_knowledge(
    knowledge_id: int,
    user_id: int,
    token: str,
) -> Any:
    """
    POST /api/knowledge/{knowledge_id}/join?user_id=xxx

    学生加入某知识点，创建 learner_state 与 review_schedule。
    """
    return post_json(
        f"/api/knowledge/{knowledge_id}/join",
        payload={},
        token=token,
        params={"user_id": user_id},
    )
