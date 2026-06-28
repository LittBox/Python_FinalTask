from typing import Any, Optional

from desktop_gui.api_client.http_client import get_json, post_json


def unwrap_data(response: Any) -> Any:
    """
    兼容后端常见返回格式：
    1. {"code": 0, "message": "OK", "data": ...}
    2. {"data": ...}
    3. [...]
    4. {...}
    """
    if isinstance(response, dict) and "data" in response:
        return response.get("data")
    return response


def extract_user_id(obj: Any) -> Optional[int]:
    """
    从登录状态或 /api/auth/me 返回中尽量提取 user_id。
    """
    if isinstance(obj, dict):
        for key in ("user_id", "id", "uid"):
            value = obj.get(key)
            if isinstance(value, int):
                return value
            if isinstance(value, str) and value.isdigit():
                return int(value)

        for key in ("user", "profile", "account", "data"):
            value = obj.get(key)
            found = extract_user_id(value)
            if found is not None:
                return found

    return None


def extract_list(obj: Any, preferred_keys=None) -> list:
    """
    从未知响应结构里提取列表。
    """
    if preferred_keys is None:
        preferred_keys = [
            "items",
            "list",
            "records",
            "questions",
            "knowledge_points",
            "points",
            "subjects",
            "data",
        ]

    obj = unwrap_data(obj)

    if isinstance(obj, list):
        return obj

    if isinstance(obj, dict):
        for key in preferred_keys:
            value = obj.get(key)
            if isinstance(value, list):
                return value

        for value in obj.values():
            found = extract_list(value, preferred_keys)
            if found:
                return found

    return []


def extract_subjects(repository_response: Any) -> list:
    data = unwrap_data(repository_response)

    if isinstance(data, dict):
        for key in ("subjects", "subject_options", "subject_list"):
            value = data.get(key)
            if isinstance(value, list):
                return [str(x) for x in value if str(x).strip()]

    points = extract_knowledge_items(repository_response)
    subjects = []
    for item in points:
        if isinstance(item, dict):
            subject = item.get("subject")
            if subject and str(subject) not in subjects:
                subjects.append(str(subject))

    return subjects


def extract_knowledge_items(response: Any) -> list:
    return extract_list(
        response,
        preferred_keys=[
            "knowledge_points",
            "points",
            "items",
            "records",
            "list",
            "data",
        ],
    )


def extract_questions(response: Any) -> list:
    return extract_list(
        response,
        preferred_keys=[
            "questions",
            "items",
            "records",
            "list",
            "data",
        ],
    )


def get_obj_id(obj: dict, default=None):
    if not isinstance(obj, dict):
        return default

    for key in ("id", "question_id", "knowledge_id"):
        value = obj.get(key)
        if isinstance(value, int):
            return value
        if isinstance(value, str) and value.isdigit():
            return int(value)

    return default


def get_obj_name(obj: dict, default: str = "未命名"):
    if not isinstance(obj, dict):
        return default

    for key in ("name", "title", "knowledge_name", "subject", "stem"):
        value = obj.get(key)
        if value:
            return str(value)

    return default


def normalize_mastery(value: Any) -> float:
    try:
        num = float(value)
    except Exception:
        return 0.0

    if num > 1:
        num = num / 100.0

    return max(0.0, min(1.0, num))


def extract_mastery(obj: Any) -> float:
    """
    从知识点详情、学习进度、learner_state 等结构中提取 mastery。
    """
    keys = (
        "mastery",
        "mastery_prob",
        "mastery_probability",
        "p_mastery",
        "knowledge_mastery",
        "score",
    )

    obj = unwrap_data(obj)

    if isinstance(obj, dict):
        for key in keys:
            if key in obj:
                return normalize_mastery(obj.get(key))

        for value in obj.values():
            found = extract_mastery(value)
            if found > 0:
                return found

    if isinstance(obj, list):
        for item in obj:
            found = extract_mastery(item)
            if found > 0:
                return found

    return 0.0


def get_knowledge_repository(user_id: int, token: str, subject: Optional[str] = None, q: Optional[str] = None):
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


def get_all_points(token: str, subject: Optional[str] = None, q: Optional[str] = None):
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


def get_knowledge_detail(knowledge_id: int, user_id: int, token: str):
    return get_json(
        f"/api/knowledge/detail/{knowledge_id}",
        token=token,
        params={"user_id": user_id},
    )


def join_knowledge(knowledge_id: int, user_id: int, token: str):
    return post_json(
        f"/api/knowledge/{knowledge_id}/join",
        payload={},
        token=token,
        params={"user_id": user_id},
    )


def list_questions(user_id: int, knowledge_id: int, token: str, include_answer: bool = True):
    return get_json(
        "/api/education/questions",
        token=token,
        params={
            "user_id": user_id,
            "knowledge_id": knowledge_id,
            "include_answer": include_answer,
        },
    )


def get_next_question(user_id: int, knowledge_id: int, token: str):
    return get_json(
        f"/api/education/next-question/{user_id}",
        token=token,
        params={"knowledge_id": knowledge_id},
    )


def submit_answer(
    user_id: int,
    question_id: int,
    user_answer: str,
    quality_q: int = 5,
    time_spent_seconds: Optional[float] = None,
):
    payload = {
        "user_id": user_id,
        "question_id": question_id,
        "user_answer": user_answer,
        "quality_q": quality_q,
    }

    if time_spent_seconds is not None:
        payload["time_spent_seconds"] = time_spent_seconds

    return post_json(
        "/api/education/submit",
        payload=payload,
    )


def get_progress(user_id: int, token: str):
    return get_json(
        f"/api/education/progress/{user_id}",
        token=token,
    )
