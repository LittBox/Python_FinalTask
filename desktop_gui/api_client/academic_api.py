from typing import Any, Optional

from desktop_gui.api_client.http_client import get_json, post_json, request_json


def get_available_enrollments(token: str) -> Any:
    return get_json("/api/academic/enrollments/available", token=token)


def get_my_enrollments(token: str, status: Optional[str] = "enrolled") -> Any:
    params = {}
    if status:
        params["status"] = status
    return get_json("/api/academic/enrollments/me", token=token, params=params)


def enroll_class(class_id: int, token: str) -> Any:
    return post_json("/api/academic/enrollments", payload={"class_id": class_id}, token=token)


def drop_enrollment(enrollment_id: int, token: str, drop_reason: Optional[str] = None) -> Any:
    payload = {}
    if drop_reason:
        payload["drop_reason"] = drop_reason
    return request_json("DELETE", f"/api/academic/enrollments/{enrollment_id}", json_data=payload, token=token)


def get_teacher_by_user(user_id: int, token: str) -> Any:
    return get_json(f"/api/academic/teachers/by-user/{user_id}", token=token)


def get_teacher_courses(teacher_id: int, token: str, status: Optional[str] = None) -> Any:
    params = {}
    if status:
        params["status"] = status
    return get_json(f"/api/academic/teachers/{teacher_id}/courses", token=token, params=params)


def list_courses(token: str, status: Optional[str] = None, q: Optional[str] = None) -> Any:
    params = {}
    if status:
        params["status"] = status
    if q:
        params["q"] = q
    return get_json("/api/academic/courses", token=token, params=params)


def create_course(
    token: str,
    course_code: str,
    course_name: str,
    credit: float,
    description: Optional[str] = None,
    teacher_id: Optional[int] = None,
    status: str = "active",
) -> Any:
    """
    POST /api/academic/courses
    CourseCreateIn: course_code, course_name, credit, description, teacher_id, status.
    """
    payload = {
        "course_code": course_code,
        "course_name": course_name,
        "credit": credit,
        "status": status,
    }
    if description is not None:
        payload["description"] = description or None
    if teacher_id is not None:
        payload["teacher_id"] = teacher_id
    return post_json("/api/academic/courses", payload=payload, token=token)


def update_course_status(course_id: int, status: str, token: str) -> Any:
    return request_json("PATCH", f"/api/academic/courses/{course_id}/status", params={"status": status}, token=token)


def list_classes(
    token: str,
    status: Optional[str] = None,
    semester: Optional[str] = None,
    teacher_id: Optional[int] = None,
    course_id: Optional[int] = None,
) -> Any:
    params = {}
    if status:
        params["status"] = status
    if semester:
        params["semester"] = semester
    if teacher_id is not None:
        params["teacher_id"] = teacher_id
    if course_id is not None:
        params["course_id"] = course_id
    return get_json("/api/academic/classes", token=token, params=params)


def create_teaching_class(
    token: str,
    course_id: int,
    semester: str,
    class_name: str,
    capacity: int,
    start_week: int,
    end_week: int,
    location: Optional[str] = None,
    teacher_id: Optional[int] = None,
    schedules: Optional[list] = None,
) -> Any:
    """
    POST /api/academic/classes

    TeachingClassCreateIn requires a non-empty schedules list in the current backend.
    Schedule item follows ScheduleIn: weekday/start_time/end_time/week_start/week_end/classroom.
    """
    payload = {
        "course_id": course_id,
        "semester": semester,
        "class_name": class_name,
        "capacity": capacity,
        "start_week": start_week,
        "end_week": end_week,
        "schedules": schedules or [],
    }
    if location is not None:
        payload["location"] = location or None
    if teacher_id is not None:
        payload["teacher_id"] = teacher_id
    return post_json("/api/academic/classes", payload=payload, token=token)


def update_class_status(class_id: int, status: str, token: str) -> Any:
    return request_json("PATCH", f"/api/academic/classes/{class_id}/status", params={"status": status}, token=token)


def get_class_students(class_id: int, token: str) -> Any:
    return get_json(f"/api/academic/classes/{class_id}/students", token=token)


def create_teacher(
    token: str,
    user_id: int,
    teacher_no: str,
    teacher_name: str,
    department: Optional[str] = None,
    title: Optional[str] = None,
) -> Any:
    payload = {
        "user_id": user_id,
        "teacher_no": teacher_no,
        "teacher_name": teacher_name,
    }
    if department is not None:
        payload["department"] = department or None
    if title is not None:
        payload["title"] = title or None
    return post_json("/api/academic/teachers", payload=payload, token=token)


def update_teacher(token: str, teacher_id: int, payload: dict) -> Any:
    return request_json("PATCH", f"/api/academic/teachers/{teacher_id}", json_data=payload, token=token)
