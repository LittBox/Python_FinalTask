from typing import Any, Optional

from desktop_gui.api_client.http_client import get_json, post_json


def list_questions(
    user_id: Optional[int] = None,
    knowledge_id: Optional[int] = None,
    token: Optional[str] = None,
    question_type: Optional[str] = None,
    difficulty: Optional[int] = None,
    include_answer: bool = True,
) -> Any:
    """
    GET /api/education/questions

    查询题目列表。
    学生端可传 user_id/knowledge_id。
    教师端可传 include_answer=True。
    """
    params = {
        "include_answer": include_answer,
    }

    if user_id is not None:
        params["user_id"] = user_id

    if knowledge_id is not None:
        params["knowledge_id"] = knowledge_id

    if question_type:
        params["question_type"] = question_type

    if difficulty is not None:
        params["difficulty"] = difficulty

    return get_json(
        "/api/education/questions",
        token=token,
        params=params,
    )

def get_question(
    question_id: int,
    token: str,
    include_answer: bool = True,
) -> Any:
    """
    GET /api/education/questions/{question_id}
    查询单个题目。
    """
    return get_json(
        f"/api/education/questions/{question_id}",
        token=token,
        params={
            "include_answer": include_answer,
        },
    )


def get_next_question(
    user_id: int,
    token: str,
    knowledge_id: Optional[int] = None,
) -> Any:
    """
    GET /api/education/next-question/{user_id}
    按知识点、复习计划和薄弱点获取下一题。
    """
    params = {}
    if knowledge_id is not None:
        params["knowledge_id"] = knowledge_id

    return get_json(
        f"/api/education/next-question/{user_id}",
        token=token,
        params=params,
    )


def submit_answer(
    user_id: int,
    question_id: int,
    user_answer: str,
    quality_q: int,
    time_spent_seconds: Optional[float] = None,
    token: Optional[str] = None,
) -> Any:
    """
    POST /api/education/submit
    提交答案。
    """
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
        token=token,
    )


def get_progress(user_id: int, token: str) -> Any:
    """
    GET /api/education/progress/{user_id}
    获取学习进度。
    """
    return get_json(
        f"/api/education/progress/{user_id}",
        token=token,
    )


def get_reviews(
    user_id: int,
    token: str,
    due_only: bool = True,
) -> Any:
    """
    GET /api/education/reviews/{user_id}
    获取复习计划。
    """
    return get_json(
        f"/api/education/reviews/{user_id}",
        token=token,
        params={
            "due_only": due_only,
        },
    )


def get_answer_history(
    user_id: int,
    token: str,
    limit: int = 20,
    offset: int = 0,
) -> Any:
    """
    GET /api/education/answers/{user_id}
    获取答题历史。
    """
    return get_json(
        f"/api/education/answers/{user_id}",
        token=token,
        params={
            "limit": limit,
            "offset": offset,
        },
    )


def get_learning_report(user_id: int, token: str) -> Any:
    """
    GET /api/education/report/{user_id}
    获取学习报告。
    """
    return get_json(
        f"/api/education/report/{user_id}",
        token=token,
    )


def request_hint(
    user_id: int,
    knowledge_id: int,
    token: str,
    question_id: Optional[int] = None,
) -> Any:
    """
    POST /api/education/hint
    请求提示。
    """
    payload = {
        "user_id": user_id,
        "knowledge_id": knowledge_id,
        "question_id": question_id,
    }

    return post_json(
        "/api/education/hint",
        payload=payload,
        token=token,
    )


def generate_answer_analysis(
    learner_id: str,
    knowledge_id: str,
    question: str,
    user_answer: str,
    correct_answer: str,
    is_correct: Optional[bool] = None,
) -> Any:
    """
    POST /api/tutor/answer-analysis
    生成答题解析。
    """
    return post_json(
        "/api/tutor/answer-analysis",
        payload={
            "learner_id": learner_id,
            "knowledge_id": knowledge_id,
            "question": question,
            "user_answer": user_answer,
            "correct_answer": correct_answer,
            "is_correct": is_correct,
        },
    )


def create_question(
    token: str,
    payload: dict,
) -> Any:
    """
    POST /api/education/questions

    教师或管理员创建题目。
    OpenAPI: QuestionCreateIn
    """
    return post_json(
        "/api/education/questions",
        payload=payload,
        token=token,
    )


def update_question(
    question_id: int,
    token: str,
    payload: dict,
) -> Any:
    """
    PATCH /api/education/questions/{question_id}

    教师或管理员更新题目。
    OpenAPI: QuestionUpdateIn
    """
    from desktop_gui.api_client.http_client import request_json

    return request_json(
        "PATCH",
        f"/api/education/questions/{question_id}",
        json_data=payload,
        token=token,
    )


def delete_question(
    question_id: int,
    token: str,
) -> Any:
    """
    DELETE /api/education/questions/{question_id}

    教师或管理员删除题目。
    """
    from desktop_gui.api_client.http_client import request_json

    return request_json(
        "DELETE",
        f"/api/education/questions/{question_id}",
        token=token,
    )

