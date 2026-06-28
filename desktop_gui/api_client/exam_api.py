from typing import Any, Optional

from desktop_gui.api_client.http_client import get_json, post_json, request_json


def list_exam_classes(token: str) -> Any:
    """
    GET /api/exams/classes
    返回当前用户可发布/可参加考试的教学班。
    teacher: 自己负责的教学班；student: 自己已选教学班；admin: 全部教学班。
    """
    return get_json("/api/exams/classes", token=token)


def list_exams(token: str, status: Optional[str] = None) -> Any:
    """GET /api/exams，后端按当前角色过滤。"""
    params = {}
    if status:
        params["status"] = status
    return get_json("/api/exams", token=token, params=params)


def create_exam(
    token: str,
    title: str,
    class_id: int,
    duration_minutes: int = 60,
    exam_type: str = "quiz",
    start_time: Optional[str] = None,
    end_time: Optional[str] = None,
    status: str = "published",
    course_id: Optional[int] = None,
) -> Any:
    """POST /api/exams，创建考试并发布到教学班。"""
    payload = {
        "title": title,
        "class_id": class_id,
        "duration_minutes": duration_minutes,
        "exam_type": exam_type,
        "status": status,
    }
    if course_id is not None:
        payload["course_id"] = course_id
    if start_time:
        payload["start_time"] = start_time
    if end_time:
        payload["end_time"] = end_time
    return post_json("/api/exams", payload=payload, token=token)


def get_exam(
    exam_id: int,
    token: str,
    include_questions: bool = True,
    include_answer: bool = False,
) -> Any:
    return get_json(
        f"/api/exams/{exam_id}",
        token=token,
        params={"include_questions": include_questions, "include_answer": include_answer},
    )


def update_exam(exam_id: int, token: str, payload: dict) -> Any:
    return request_json("PATCH", f"/api/exams/{exam_id}", json_data=payload, token=token)


def delete_exam(exam_id: int, token: str) -> Any:
    return request_json("DELETE", f"/api/exams/{exam_id}", token=token)


def add_exam_question(
    exam_id: int,
    question_id: int,
    token: str,
    score: float = 10,
    sort_order: int = 0,
) -> Any:
    return post_json(
        f"/api/exams/{exam_id}/questions",
        payload={"question_id": question_id, "score": score, "sort_order": sort_order},
        token=token,
    )


def list_exam_questions(exam_id: int, token: str, include_answer: bool = False) -> Any:
    return get_json(
        f"/api/exams/{exam_id}/questions",
        token=token,
        params={"include_answer": include_answer},
    )


def remove_exam_question(exam_id: int, question_id: int, token: str) -> Any:
    return request_json("DELETE", f"/api/exams/{exam_id}/questions/{question_id}", token=token)


def list_exam_submissions(exam_id: int, token: str) -> Any:
    """GET /api/exams/{exam_id}/submissions，教师查看该考试所有学生提交。"""
    return get_json(f"/api/exams/{exam_id}/submissions", token=token)


def get_exam_submission_detail(exam_submit_id: int, token: str) -> Any:
    """GET /api/exams/submissions/{exam_submit_id}/detail，查看每道题作答详情。"""
    return get_json(f"/api/exams/submissions/{exam_submit_id}/detail", token=token)


def start_exam(exam_id: int, token: str) -> Any:
    return get_json(f"/api/exams/{exam_id}/start", token=token)


def submit_exam(exam_id: int, answers: Any, token: str) -> Any:
    return post_json(f"/api/exams/{exam_id}/submit", payload={"answers": answers}, token=token)


def get_my_exam_submissions(token: str) -> Any:
    return get_json("/api/exams/submissions/me", token=token)


def review_exam_submission(
    exam_submit_id: int,
    total_score: float,
    token: str,
    teacher_comment: Optional[str] = None,
) -> Any:
    payload = {"total_score": total_score}
    if teacher_comment is not None:
        payload["teacher_comment"] = teacher_comment
    return request_json(
        "PUT",
        f"/api/exams/submissions/{exam_submit_id}/review",
        json_data=payload,
        token=token,
    )
