from typing import Any, Optional

from desktop_gui.api_client.http_client import get_json, post_json, request_json


def list_task_releases(
    token: str,
    task_id: Optional[int] = None,
) -> Any:
    """
    GET /api/tasks/releases

    查询已发布作业，学生端和教师端共用。
    """
    params = {}

    if task_id is not None:
        params["task_id"] = task_id

    return get_json(
        "/api/tasks/releases",
        token=token,
        params=params,
    )


def submit_task(
    task_publish_id: int,
    answer_content: str,
    token: str,
) -> Any:
    """
    POST /api/tasks/releases/{task_publish_id}/submit

    OpenAPI: TaskSubmitIn
    字段：
    - answer_content
    """
    return post_json(
        f"/api/tasks/releases/{task_publish_id}/submit",
        payload={
            "answer_content": answer_content,
        },
        token=token,
    )


def get_my_task_submissions(token: str) -> Any:
    """
    GET /api/tasks/submissions/me

    学生查看自己的作业提交记录。
    """
    return get_json(
        "/api/tasks/submissions/me",
        token=token,
    )


def list_task_bank(
    token: str,
    course_id: Optional[int] = None,
    teacher_id: Optional[int] = None,
) -> Any:
    """
    GET /api/tasks/bank

    教师/管理员查看作业题库。
    支持：
    - course_id
    - teacher_id
    """
    params = {}

    if course_id is not None:
        params["course_id"] = course_id

    if teacher_id is not None:
        params["teacher_id"] = teacher_id

    return get_json(
        "/api/tasks/bank",
        token=token,
        params=params,
    )


def create_task_bank_item(
    token: str,
    course_id: int,
    task_content: str,
    task_type: str = "homework",
) -> Any:
    """
    POST /api/tasks/bank

    OpenAPI: TaskBankCreateIn
    字段：
    - course_id
    - task_type
    - task_content
    """
    return post_json(
        "/api/tasks/bank",
        payload={
            "course_id": course_id,
            "task_type": task_type,
            "task_content": task_content,
        },
        token=token,
    )


def update_task_bank_item(
    token: str,
    task_id: int,
    payload: dict,
) -> Any:
    """
    PATCH /api/tasks/bank/{task_id}

    OpenAPI: TaskBankUpdateIn
    可更新：
    - course_id
    - teacher_id
    - task_type
    - task_content
    """
    return request_json(
        "PATCH",
        f"/api/tasks/bank/{task_id}",
        json_data=payload,
        token=token,
    )


def delete_task_bank_item(
    token: str,
    task_id: int,
) -> Any:
    """
    DELETE /api/tasks/bank/{task_id}
    删除作业题库条目。
    """
    return request_json(
        "DELETE",
        f"/api/tasks/bank/{task_id}",
        token=token,
    )


def release_task(
    token: str,
    task_id: int,
    deadline: Optional[str] = None,
) -> Any:
    """
    POST /api/tasks/releases

    OpenAPI: TaskReleaseIn
    字段：
    - task_id
    - deadline
    """
    payload = {
        "task_id": task_id,
    }

    if deadline:
        payload["deadline"] = deadline

    return post_json(
        "/api/tasks/releases",
        payload=payload,
        token=token,
    )


def update_task_release(
    token: str,
    task_publish_id: int,
    deadline: Optional[str] = None,
    is_deleted: Optional[int] = None,
) -> Any:
    """
    PATCH /api/tasks/releases/{task_publish_id}

    OpenAPI: TaskReleaseUpdateIn
    字段：
    - deadline
    - is_deleted
    """
    payload = {}

    if deadline is not None:
        payload["deadline"] = deadline or None

    if is_deleted is not None:
        payload["is_deleted"] = is_deleted

    return request_json(
        "PATCH",
        f"/api/tasks/releases/{task_publish_id}",
        json_data=payload,
        token=token,
    )


def delete_task_release(
    token: str,
    task_publish_id: int,
) -> Any:
    """
    DELETE /api/tasks/releases/{task_publish_id}
    软删除作业发布记录。
    """
    return request_json(
        "DELETE",
        f"/api/tasks/releases/{task_publish_id}",
        token=token,
    )


def grade_task_submission(
    token: str,
    submit_id: int,
    score: float,
    comment: Optional[str] = None,
) -> Any:
    """
    PUT /api/tasks/submissions/{submit_id}/grade

    OpenAPI: TaskGradeIn
    字段：
    - score
    - comment
    """
    payload = {
        "score": score,
    }

    if comment is not None:
        payload["comment"] = comment

    return request_json(
        "PUT",
        f"/api/tasks/submissions/{submit_id}/grade",
        json_data=payload,
        token=token,
    )

def list_task_submissions(
    token: str,
    task_publish_id: Optional[int] = None,
) -> Any:
    """
    GET /api/tasks/submissions

    教师/管理员查看学生作业提交记录。
    task_publish_id 可选，用于查看某个发布作业下的提交。
    """
    params = {}
    if task_publish_id is not None:
        params["task_publish_id"] = task_publish_id

    return get_json(
        "/api/tasks/submissions",
        token=token,
        params=params,
    )

