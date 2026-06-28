import json
import re
import traceback
from typing import Any, Optional

import PySimpleGUI as sg

from desktop_gui.api_client.academic_api import get_teacher_by_user
from desktop_gui.api_client.task_api import (
    create_task_bank_item,
    delete_task_bank_item,
    delete_task_release,
    get_my_task_submissions,
    grade_task_submission,
    list_task_bank,
    list_task_releases,
    list_task_submissions,
    release_task,
    submit_task,
    update_task_bank_item,
    update_task_release,
)


task_state = {
    "role": "student",
    "teacher_id": None,
    "bank": [],
    "releases": [],
    "submissions": [],
}


def unwrap_data(data: Any) -> Any:
    if isinstance(data, dict) and "data" in data:
        return data.get("data")
    return data


def pretty_json(data: Any) -> str:
    try:
        return json.dumps(data, ensure_ascii=False, indent=2)
    except Exception:
        return str(data)


def safe_text(value: Any, default: str = "暂无") -> str:
    if value is None:
        return default
    text = str(value).strip()
    return text if text else default


def deep_get(data: Any, keys: tuple, default: Any = None) -> Any:
    data = unwrap_data(data)
    if isinstance(data, dict):
        for key in keys:
            if key in data and data.get(key) is not None:
                return data.get(key)
        for value in data.values():
            found = deep_get(value, keys, default=None)
            if found is not None:
                return found
    if isinstance(data, list):
        for item in data:
            found = deep_get(item, keys, default=None)
            if found is not None:
                return found
    return default


def extract_list(data: Any) -> list:
    data = unwrap_data(data)
    if isinstance(data, list):
        return data
    if isinstance(data, dict):
        for key in (
            "items", "records", "list", "tasks", "task_bank", "bank",
            "releases", "submissions", "data",
        ):
            value = data.get(key)
            if isinstance(value, list):
                return value
        for value in data.values():
            found = extract_list(value)
            if found:
                return found
    return []


def to_int_or_none(value: Any) -> Optional[int]:
    if isinstance(value, int):
        return value
    if isinstance(value, str) and value.strip().isdigit():
        return int(value.strip())
    return None


def get_teacher_id(data: Any) -> Optional[int]:
    return to_int_or_none(deep_get(data, ("teacher_id", "id")))


def get_task_id(item: Any) -> Optional[int]:
    return to_int_or_none(deep_get(item, ("task_id", "id")))


def get_task_publish_id(item: Any) -> Optional[int]:
    return to_int_or_none(deep_get(item, ("task_publish_id", "publish_id", "release_id", "id")))


def get_submit_id(item: Any) -> Optional[int]:
    return to_int_or_none(deep_get(item, ("submit_id", "submission_id", "id")))


def task_content(item: Any) -> str:
    return safe_text(deep_get(item, ("task_content", "content", "title", "description"), default="暂无"))


def bank_to_row(item: dict) -> list:
    return [
        safe_text(get_task_id(item)),
        safe_text(deep_get(item, ("course_id",), default="暂无")),
        safe_text(deep_get(item, ("course_name", "course"), default="暂无")),
        safe_text(deep_get(item, ("teacher_id",), default="暂无")),
        safe_text(deep_get(item, ("task_type", "type"), default="暂无")),
        task_content(item)[:44],
    ]


def release_to_row(item: dict) -> list:
    return [
        safe_text(get_task_publish_id(item)),
        safe_text(deep_get(item, ("task_id",), default="暂无")),
        safe_text(deep_get(item, ("course_name", "course"), default="暂无")),
        safe_text(deep_get(item, ("task_type", "type"), default="暂无")),
        task_content(item)[:42],
        safe_text(deep_get(item, ("deadline", "due_time", "end_time"), default="暂无")),
    ]


def submission_to_row(item: dict) -> list:
    return [
        safe_text(get_submit_id(item)),
        safe_text(deep_get(item, ("task_publish_id", "publish_id", "release_id"), default="暂无")),
        safe_text(deep_get(item, ("student_name",), default="暂无")),
        safe_text(deep_get(item, ("student_no",), default="暂无")),
        safe_text(deep_get(item, ("answer_content", "content", "answer"), default="暂无"))[:34],
        safe_text(deep_get(item, ("score",), default="暂无")),
        safe_text(deep_get(item, ("comment", "teacher_comment"), default="暂无"))[:20],
        safe_text(deep_get(item, ("submitted_at", "submit_time", "created_at"), default="暂无")),
    ]


def parse_deadline_value(deadline: Any) -> tuple[str, str, str]:
    text = "" if deadline is None else str(deadline).strip()
    if not text:
        return "", "23", "59"
    date_match = re.search(r"(\d{4}-\d{2}-\d{2})", text)
    time_match = re.search(r"[T\s](\d{1,2}):(\d{1,2})", text)
    date_text = date_match.group(1) if date_match else ""
    hour_text = "23"
    minute_text = "59"
    if time_match:
        hour_text = time_match.group(1).zfill(2)
        minute_text = time_match.group(2).zfill(2)
    return date_text, hour_text, minute_text


def compose_deadline_from_values(values: dict) -> str:
    date_text = str(values.get("-TASK_RELEASE_DATE-", "") or "").strip()
    hour_text = str(values.get("-TASK_RELEASE_HOUR-", "") or "").strip()
    minute_text = str(values.get("-TASK_RELEASE_MINUTE-", "") or "").strip()

    if not date_text:
        raise ValueError("请选择截止日期，不能手动留空。")
    if not re.fullmatch(r"\d{4}-\d{2}-\d{2}", date_text):
        raise ValueError("截止日期格式不正确，请使用日期选择按钮选择日期。")
    if not hour_text.isdigit():
        raise ValueError("请选择截止小时。")
    if not minute_text.isdigit():
        raise ValueError("请选择截止分钟。")

    hour = int(hour_text)
    minute = int(minute_text)
    if not 0 <= hour <= 23:
        raise ValueError("截止小时必须在 00 到 23 之间。")
    if not 0 <= minute <= 59:
        raise ValueError("截止分钟必须在 00 到 59 之间。")
    return f"{date_text}T{hour:02d}:{minute:02d}:00"


def require_deadline_or_popup(window: sg.Window, values: dict) -> Optional[dict]:
    try:
        deadline = compose_deadline_from_values(values)
    except Exception as exc:
        message = str(exc)
        window["-STATUS-"].update(message)
        sg.popup_error("截止时间未选择", message, "请通过“选择日期”按钮选择日期，再选择小时和分钟。")
        return None
    new_values = dict(values)
    new_values["-TASK_RELEASE_DEADLINE-"] = deadline
    if "-TASK_RELEASE_DEADLINE-" in window.AllKeysDict:
        window["-TASK_RELEASE_DEADLINE-"].update(deadline)
    return new_values


def update_if_exists(window: sg.Window, key: str, *args, **kwargs):
    if key in window.AllKeysDict:
        window[key].update(*args, **kwargs)


def make_header():
    return [
        [
            sg.Text("作业中心", font=("Arial", 22, "bold"), text_color="#1F2937"),
            sg.Push(),
            sg.Button("刷新作业", key="-TASK_REFRESH-", button_color=("white", "#2B6CB0")),
        ],
        [sg.Text("student 角色查看和提交作业；teacher 角色管理题库、发布作业和批改学生提交。", text_color="#666666", font=("Arial", 11))],
        [sg.HorizontalSeparator()],
        [sg.Text("当前模式：", font=("Arial", 12, "bold")), sg.Text("", key="-TASK_MODE_TEXT-", font=("Arial", 12, "bold"), text_color="#2B6CB0")],
    ]


def make_student_panel():
    return [
        [
            sg.Frame(
                "已发布作业",
                [
                    [sg.Table(values=[], headings=["发布ID", "Task ID", "课程", "类型", "内容", "截止时间"], key="-TASK_RELEASE_TABLE-", num_rows=8, auto_size_columns=False, col_widths=[9, 9, 16, 10, 48, 24], justification="left", enable_events=True, expand_x=True)],
                    [sg.Button("查看发布详情", key="-TASK_RELEASE_DETAIL-", button_color=("white", "#2B6CB0"))],
                ],
                expand_x=True,
                pad=(0, 8),
            )
        ],
        [
            sg.Frame(
                "提交作业",
                [
                    [sg.Text("选中发布ID"), sg.Input("", key="-TASK_SELECTED_PUBLISH_ID-", size=(12, 1), disabled=True), sg.Button("提交答案", key="-TASK_SUBMIT-", button_color=("white", "#2F855A"))],
                    [sg.Multiline("", key="-TASK_ANSWER_CONTENT-", size=(96, 4), font=("Arial", 11), autoscroll=True, tooltip="这里填写 answer_content")],
                ],
                expand_x=True,
                pad=(0, 8),
            )
        ],
        [
            sg.Frame(
                "我的提交记录",
                [[sg.Table(values=[], headings=["提交ID", "发布ID", "学生", "学号", "提交内容", "分数", "评语", "提交时间"], key="-TASK_SUBMISSION_TABLE-", num_rows=7, auto_size_columns=False, col_widths=[8, 8, 12, 12, 34, 8, 16, 24], justification="left", enable_events=True, expand_x=True)]],
                expand_x=True,
                pad=(0, 8),
            )
        ],
        [
            sg.Frame(
                "详情 / 接口返回",
                [[sg.Multiline("", key="-TASK_DETAIL_BOX-", size=(96, 9), disabled=True, autoscroll=True, font=("Menlo", 10))]],
                expand_x=True,
                pad=(0, 8),
            )
        ],
    ]


def make_teacher_panel():
    return [
        [
            sg.Frame(
                "创建 / 编辑作业题库",
                [
                    [sg.Text("Task ID"), sg.Input("", key="-TASK_BANK_ID-", size=(8, 1), disabled=True), sg.Text("课程ID"), sg.Input("", key="-TASK_BANK_COURSE_ID-", size=(10, 1)), sg.Text("类型"), sg.Combo(["homework", "quiz", "project", "practice"], default_value="homework", key="-TASK_BANK_TYPE-", size=(12, 1), readonly=True), sg.Button("创建题库条目", key="-TASK_BANK_CREATE-", button_color=("white", "#2F855A")), sg.Button("更新选中题库条目", key="-TASK_BANK_UPDATE-", button_color=("white", "#805AD5")), sg.Button("删除选中题库条目", key="-TASK_BANK_DELETE-", button_color=("white", "#B00020"))],
                    [sg.Text("作业内容"), sg.Multiline("", key="-TASK_BANK_CONTENT-", size=(86, 4), font=("Arial", 11))],
                ],
                expand_x=True,
                pad=(0, 8),
            )
        ],
        [
            sg.Frame(
                "作业题库",
                [
                    [sg.Text("筛选课程ID"), sg.Input("", key="-TASK_BANK_FILTER_COURSE_ID-", size=(10, 1)), sg.Button("查询题库", key="-TASK_BANK_SEARCH-", button_color=("white", "#2B6CB0"))],
                    [sg.Table(values=[], headings=["Task ID", "课程ID", "课程", "教师ID", "类型", "作业内容"], key="-TASK_BANK_TABLE-", num_rows=6, auto_size_columns=False, col_widths=[9, 9, 16, 9, 10, 44], justification="left", enable_events=True, expand_x=True)],
                ],
                expand_x=True,
                pad=(0, 8),
            )
        ],
        [
            sg.Frame(
                "发布作业",
                [
                    [sg.Text("选中 Task ID"), sg.Input("", key="-TASK_RELEASE_TASK_ID-", size=(10, 1)), sg.Text("截止日期"), sg.Input("", key="-TASK_RELEASE_DATE-", size=(12, 1), readonly=True), sg.CalendarButton("选择日期", target="-TASK_RELEASE_DATE-", format="%Y-%m-%d", close_when_date_chosen=True, button_color=("white", "#4A5568")), sg.Text("时间"), sg.Combo([f"{i:02d}" for i in range(24)], default_value="23", key="-TASK_RELEASE_HOUR-", size=(5, 1), readonly=True), sg.Text(":"), sg.Combo([f"{i:02d}" for i in range(60)], default_value="59", key="-TASK_RELEASE_MINUTE-", size=(5, 1), readonly=True)],
                    [sg.Text("生成 deadline"), sg.Input("", key="-TASK_RELEASE_DEADLINE-", size=(24, 1), disabled=True), sg.Button("发布选中作业", key="-TASK_RELEASE_CREATE-", button_color=("white", "#2F855A")), sg.Button("更新选中发布截止时间", key="-TASK_RELEASE_UPDATE-", button_color=("white", "#805AD5")), sg.Button("删除选中发布", key="-TASK_RELEASE_DELETE-", button_color=("white", "#B00020"))],
                ],
                expand_x=True,
                pad=(0, 8),
            )
        ],
        [
            sg.Frame(
                "已发布作业",
                [[sg.Table(values=[], headings=["发布ID", "Task ID", "课程", "类型", "内容", "截止时间"], key="-TASK_RELEASE_TABLE-", num_rows=6, auto_size_columns=False, col_widths=[9, 9, 16, 10, 48, 24], justification="left", enable_events=True, expand_x=True)], [sg.Button("查看发布详情", key="-TASK_RELEASE_DETAIL-", button_color=("white", "#2B6CB0"))]],
                expand_x=True,
                pad=(0, 8),
            )
        ],
        [
            sg.Frame(
                "学生提交记录 / 待批改作业",
                [[sg.Table(values=[], headings=["提交ID", "发布ID", "学生", "学号", "提交内容", "分数", "评语", "提交时间"], key="-TASK_SUBMISSION_TABLE-", num_rows=7, auto_size_columns=False, col_widths=[8, 8, 12, 12, 34, 8, 16, 24], justification="left", enable_events=True, expand_x=True)]],
                expand_x=True,
                pad=(0, 8),
            )
        ],
        [
            sg.Frame(
                "批改作业",
                [
                    [sg.Text("选中提交ID"), sg.Input("", key="-TASK_GRADE_SUBMIT_ID-", size=(10, 1), disabled=True), sg.Text("分数 score"), sg.Input("", key="-TASK_GRADE_SCORE-", size=(10, 1)), sg.Text("评语 comment"), sg.Input("", key="-TASK_GRADE_COMMENT-", size=(42, 1)), sg.Button("批改选中提交", key="-TASK_GRADE_SUBMIT-", button_color=("white", "#805AD5"))],
                    [sg.Text("说明：这里显示所有学生提交记录，调用教师端 /api/tasks/submissions 获取。", text_color="#666666", font=("Arial", 10))],
                ],
                expand_x=True,
                pad=(0, 8),
            )
        ],
        [
            sg.Frame(
                "详情 / 接口返回",
                [[sg.Multiline("", key="-TASK_DETAIL_BOX-", size=(96, 9), disabled=True, autoscroll=True, font=("Menlo", 10))]],
                expand_x=True,
                pad=(0, 8),
            )
        ],
    ]


def make_task_layout(role: str = "student"):
    role = (role or "student").lower().strip()
    layout = make_header()
    if role in ("teacher", "admin"):
        layout += make_teacher_panel()
    else:
        layout += make_student_panel()
    return layout


def load_student_task_data(token: str) -> dict:
    result = {"ok": True, "mode": "student", "releases_response": None, "submissions_response": None, "releases": [], "submissions": [], "error": ""}
    try:
        result["releases_response"] = list_task_releases(token)
        result["releases"] = extract_list(result["releases_response"])
    except Exception as exc:
        result["ok"] = False
        result["error"] += f"GET /api/tasks/releases 调用失败：{exc}\n"
    try:
        result["submissions_response"] = get_my_task_submissions(token)
        result["submissions"] = extract_list(result["submissions_response"])
    except Exception as exc:
        result["ok"] = False
        result["error"] += f"GET /api/tasks/submissions/me 调用失败：{exc}\n"
    return result


def load_teacher_task_data(user_id: int, token: str, course_id: Optional[int] = None) -> dict:
    result = {"ok": True, "mode": "teacher", "teacher_response": None, "teacher_id": None, "bank_response": None, "releases_response": None, "submissions_response": None, "bank": [], "releases": [], "submissions": [], "error": ""}
    try:
        result["teacher_response"] = get_teacher_by_user(user_id, token)
        teacher_id = get_teacher_id(result["teacher_response"])
        result["teacher_id"] = teacher_id
        task_state["teacher_id"] = teacher_id

        result["bank_response"] = list_task_bank(token=token, course_id=course_id, teacher_id=teacher_id)
        result["bank"] = extract_list(result["bank_response"])

        result["releases_response"] = list_task_releases(token=token)
        result["releases"] = extract_list(result["releases_response"])

        result["submissions_response"] = list_task_submissions(token=token)
        result["submissions"] = extract_list(result["submissions_response"])
    except Exception as exc:
        result["ok"] = False
        result["error"] += str(exc)
        result["traceback"] = traceback.format_exc()
    return result


def load_task_data(token: str, user_id: Optional[int] = None, role: str = "student", course_id: Optional[int] = None) -> dict:
    role = (role or "student").lower()
    if role in ("teacher", "admin"):
        return load_teacher_task_data(user_id=user_id, token=token, course_id=course_id)
    return load_student_task_data(token)


def begin_load_tasks(window: sg.Window, token: str, user_id: Optional[int] = None, role: str = "student", course_id: Optional[int] = None):
    window["-STATUS-"].update("正在加载作业中心...")
    window.perform_long_operation(lambda: load_task_data(token=token, user_id=user_id, role=role, course_id=course_id), "-TASK_LOADED-")


def set_task_role_visibility(window: sg.Window, mode: str):
    # 现在作业中心按角色直接生成不同布局，这里保留函数名兼容旧主窗口。
    return None


def update_task_page(window: sg.Window, result: dict):
    if not isinstance(result, dict):
        window["-STATUS-"].update("作业中心加载结果异常。")
        return

    mode = result.get("mode", "student")
    task_state["role"] = mode
    releases = result.get("releases", [])
    submissions = result.get("submissions", [])
    bank = result.get("bank", [])

    task_state["releases"] = releases
    task_state["submissions"] = submissions
    task_state["bank"] = bank

    update_if_exists(window, "-TASK_RELEASE_TABLE-", values=[release_to_row(item) for item in releases])
    update_if_exists(window, "-TASK_SUBMISSION_TABLE-", values=[submission_to_row(item) for item in submissions])
    update_if_exists(window, "-TASK_BANK_TABLE-", values=[bank_to_row(item) for item in bank])

    if mode == "teacher":
        update_if_exists(window, "-TASK_MODE_TEXT-", "教师端作业管理")
        raw = ""
        if result.get("error"):
            raw += "接口调用提示：\n" + result.get("error", "") + "\n"
        raw += f"teacher_id: {result.get('teacher_id')}\n"
        raw += f"题库数量：{len(bank)}\n发布数量：{len(releases)}\n学生提交数量：{len(submissions)}\n\n"
        raw += "Teacher 返回：\n" + pretty_json(result.get("teacher_response"))
        raw += "\n\nTask Bank 返回：\n" + pretty_json(result.get("bank_response"))
        raw += "\n\nReleases 返回：\n" + pretty_json(result.get("releases_response"))
        raw += "\n\nSubmissions 返回：\n" + pretty_json(result.get("submissions_response"))
        update_if_exists(window, "-TASK_DETAIL_BOX-", raw)
        window["-STATUS-"].update("教师端作业中心加载完成。" if result.get("ok") else "教师端作业中心部分接口失败。")
        return

    update_if_exists(window, "-TASK_MODE_TEXT-", "学生端作业中心")
    raw = ""
    if result.get("error"):
        raw += "接口调用提示：\n" + result.get("error", "") + "\n"
    raw += f"已发布作业数量：{len(releases)}\n我的提交数量：{len(submissions)}\n\n"
    raw += "Task Releases 返回：\n" + pretty_json(result.get("releases_response"))
    raw += "\n\nMy Submissions 返回：\n" + pretty_json(result.get("submissions_response"))
    update_if_exists(window, "-TASK_DETAIL_BOX-", raw)
    window["-STATUS-"].update("学生端作业中心加载完成。" if result.get("ok") else "学生端作业中心部分接口失败。")


def get_selected_bank_item(values: dict) -> Optional[dict]:
    selected = values.get("-TASK_BANK_TABLE-")
    if not isinstance(selected, list) or not selected:
        return None
    index = selected[0]
    items = task_state.get("bank", [])
    return items[index] if 0 <= index < len(items) else None


def get_selected_release(values: dict) -> Optional[dict]:
    selected = values.get("-TASK_RELEASE_TABLE-")
    if not isinstance(selected, list) or not selected:
        return None
    index = selected[0]
    releases = task_state.get("releases", [])
    return releases[index] if 0 <= index < len(releases) else None


def get_selected_submission(values: dict) -> Optional[dict]:
    selected = values.get("-TASK_SUBMISSION_TABLE-")
    if not isinstance(selected, list) or not selected:
        return None
    index = selected[0]
    submissions = task_state.get("submissions", [])
    return submissions[index] if 0 <= index < len(submissions) else None


def fill_bank_form(window: sg.Window, item: dict):
    task_id = get_task_id(item)
    update_if_exists(window, "-TASK_BANK_ID-", "" if task_id is None else str(task_id))
    update_if_exists(window, "-TASK_BANK_COURSE_ID-", safe_text(deep_get(item, ("course_id",), default="")))
    update_if_exists(window, "-TASK_BANK_TYPE-", safe_text(deep_get(item, ("task_type", "type"), default="homework")))
    update_if_exists(window, "-TASK_BANK_CONTENT-", task_content(item))
    update_if_exists(window, "-TASK_RELEASE_TASK_ID-", "" if task_id is None else str(task_id))


def show_bank_detail(window: sg.Window, values: dict):
    item = get_selected_bank_item(values)
    if not item:
        return
    fill_bank_form(window, item)
    update_if_exists(window, "-TASK_DETAIL_BOX-", "作业题库详情：\n\n" + pretty_json(item))
    window["-STATUS-"].update("已显示题库详情，并已填入发布 Task ID。")


def show_release_detail(window: sg.Window, values: dict):
    item = get_selected_release(values)
    if not item:
        window["-STATUS-"].update("请先选择一条已发布作业。")
        return
    publish_id = get_task_publish_id(item)
    task_id = deep_get(item, ("task_id",), default=None)
    deadline = deep_get(item, ("deadline", "due_time", "end_time"), default="")
    date_text, hour_text, minute_text = parse_deadline_value(deadline)
    update_if_exists(window, "-TASK_SELECTED_PUBLISH_ID-", "" if publish_id is None else str(publish_id))
    update_if_exists(window, "-TASK_RELEASE_TASK_ID-", "" if task_id is None else str(task_id))
    update_if_exists(window, "-TASK_RELEASE_DATE-", date_text)
    update_if_exists(window, "-TASK_RELEASE_HOUR-", hour_text)
    update_if_exists(window, "-TASK_RELEASE_MINUTE-", minute_text)
    update_if_exists(window, "-TASK_RELEASE_DEADLINE-", f"{date_text}T{hour_text}:{minute_text}:00" if date_text else "")
    update_if_exists(window, "-TASK_DETAIL_BOX-", "已发布作业详情：\n\n" + pretty_json(item))
    window["-STATUS-"].update("已显示作业发布详情。")


def show_submission_detail(window: sg.Window, values: dict):
    item = get_selected_submission(values)
    if not item:
        return
    submit_id = get_submit_id(item)
    score = deep_get(item, ("score",), default="")
    comment = deep_get(item, ("comment", "teacher_comment"), default="")
    update_if_exists(window, "-TASK_GRADE_SUBMIT_ID-", "" if submit_id is None else str(submit_id))
    update_if_exists(window, "-TASK_GRADE_SCORE-", "" if score is None else str(score))
    update_if_exists(window, "-TASK_GRADE_COMMENT-", "" if comment is None else str(comment))
    update_if_exists(window, "-TASK_DETAIL_BOX-", "提交记录详情：\n\n" + pretty_json(item))
    window["-STATUS-"].update("已显示提交记录详情。")


def build_bank_payload(values: dict, partial: bool = False) -> dict:
    course_id_text = values.get("-TASK_BANK_COURSE_ID-", "").strip()
    task_type = values.get("-TASK_BANK_TYPE-", "homework")
    task_content_value = values.get("-TASK_BANK_CONTENT-", "").strip()
    payload = {}
    if course_id_text:
        if not course_id_text.isdigit():
            raise ValueError("课程ID course_id 必须是数字。")
        payload["course_id"] = int(course_id_text)
    elif not partial:
        raise ValueError("课程ID course_id 不能为空。")
    if task_type:
        payload["task_type"] = task_type
    elif not partial:
        payload["task_type"] = "homework"
    if task_content_value:
        payload["task_content"] = task_content_value
    elif not partial:
        raise ValueError("作业内容 task_content 不能为空。")
    return payload


def create_bank_action(token: str, values: dict) -> dict:
    try:
        payload = build_bank_payload(values, partial=False)
        data = create_task_bank_item(token=token, course_id=payload["course_id"], task_type=payload.get("task_type", "homework"), task_content=payload["task_content"])
        return {"ok": True, "message": "作业题库条目创建成功。", "payload": payload, "data": data}
    except Exception as exc:
        return {"ok": False, "message": str(exc), "traceback": traceback.format_exc()}


def begin_create_bank_item(window: sg.Window, token: str, values: dict):
    window["-STATUS-"].update("正在创建作业题库条目...")
    window.perform_long_operation(lambda: create_bank_action(token, values), "-TASK_BANK_CREATE_DONE-")


def update_bank_action(token: str, values: dict) -> dict:
    try:
        task_id_text = values.get("-TASK_BANK_ID-", "").strip()
        if not task_id_text.isdigit():
            return {"ok": False, "message": "请先选择一个作业题库条目。"}
        payload = build_bank_payload(values, partial=True)
        data = update_task_bank_item(token=token, task_id=int(task_id_text), payload=payload)
        return {"ok": True, "message": f"作业题库条目 {task_id_text} 更新成功。", "payload": payload, "data": data}
    except Exception as exc:
        return {"ok": False, "message": str(exc), "traceback": traceback.format_exc()}


def begin_update_bank_item(window: sg.Window, token: str, values: dict):
    window["-STATUS-"].update("正在更新作业题库条目...")
    window.perform_long_operation(lambda: update_bank_action(token, values), "-TASK_BANK_UPDATE_DONE-")


def delete_bank_action(token: str, values: dict) -> dict:
    try:
        task_id_text = values.get("-TASK_BANK_ID-", "").strip()
        if not task_id_text.isdigit():
            return {"ok": False, "message": "请先选择一个作业题库条目。"}
        data = delete_task_bank_item(token=token, task_id=int(task_id_text))
        return {"ok": True, "message": f"作业题库条目 {task_id_text} 删除成功。", "data": data}
    except Exception as exc:
        return {"ok": False, "message": str(exc), "traceback": traceback.format_exc()}


def begin_delete_bank_item(window: sg.Window, token: str, values: dict):
    window["-STATUS-"].update("正在删除作业题库条目...")
    window.perform_long_operation(lambda: delete_bank_action(token, values), "-TASK_BANK_DELETE_DONE-")


def release_task_action(token: str, values: dict) -> dict:
    try:
        task_id_text = values.get("-TASK_RELEASE_TASK_ID-", "").strip()
        deadline = compose_deadline_from_values(values)
        if not task_id_text.isdigit():
            return {"ok": False, "message": "Task ID 必须是数字。请先选择题库条目，或手动填写 Task ID。"}
        data = release_task(token=token, task_id=int(task_id_text), deadline=deadline)
        return {"ok": True, "message": f"作业发布成功，task_id={task_id_text}。", "payload": {"task_id": int(task_id_text), "deadline": deadline}, "data": data}
    except Exception as exc:
        return {"ok": False, "message": str(exc), "traceback": traceback.format_exc()}


def begin_release_task(window: sg.Window, token: str, values: dict):
    checked_values = require_deadline_or_popup(window, values)
    if checked_values is None:
        return
    window["-STATUS-"].update("正在发布作业...")
    window.perform_long_operation(lambda: release_task_action(token, checked_values), "-TASK_RELEASE_CREATE_DONE-")


def update_release_action(token: str, values: dict) -> dict:
    try:
        item = get_selected_release(values)
        if not item:
            return {"ok": False, "message": "请先选择一个已发布作业。"}
        publish_id = get_task_publish_id(item)
        if publish_id is None:
            return {"ok": False, "message": "选中发布记录没有 task_publish_id。"}
        deadline = compose_deadline_from_values(values)
        data = update_task_release(token=token, task_publish_id=publish_id, deadline=deadline)
        return {"ok": True, "message": f"发布记录 {publish_id} 更新成功。", "payload": {"deadline": deadline}, "data": data}
    except Exception as exc:
        return {"ok": False, "message": str(exc), "traceback": traceback.format_exc()}


def begin_update_release(window: sg.Window, token: str, values: dict):
    checked_values = require_deadline_or_popup(window, values)
    if checked_values is None:
        return
    window["-STATUS-"].update("正在更新作业发布记录...")
    window.perform_long_operation(lambda: update_release_action(token, checked_values), "-TASK_RELEASE_UPDATE_DONE-")


def delete_release_action(token: str, values: dict) -> dict:
    try:
        item = get_selected_release(values)
        if not item:
            return {"ok": False, "message": "请先选择一个已发布作业。"}
        publish_id = get_task_publish_id(item)
        if publish_id is None:
            return {"ok": False, "message": "选中发布记录没有 task_publish_id。"}
        data = delete_task_release(token=token, task_publish_id=publish_id)
        return {"ok": True, "message": f"发布记录 {publish_id} 删除成功。", "data": data}
    except Exception as exc:
        return {"ok": False, "message": str(exc), "traceback": traceback.format_exc()}


def begin_delete_release(window: sg.Window, token: str, values: dict):
    window["-STATUS-"].update("正在删除作业发布记录...")
    window.perform_long_operation(lambda: delete_release_action(token, values), "-TASK_RELEASE_DELETE_DONE-")


def grade_selected_submission_action(token: str, values: dict) -> dict:
    try:
        submit_id_text = values.get("-TASK_GRADE_SUBMIT_ID-", "").strip()
        score_text = values.get("-TASK_GRADE_SCORE-", "").strip()
        comment = values.get("-TASK_GRADE_COMMENT-", "").strip()
        if not submit_id_text.isdigit():
            return {"ok": False, "message": "请先选择一条提交记录，或提交ID无效。"}
        if not score_text:
            return {"ok": False, "message": "分数 score 不能为空。"}
        try:
            score = float(score_text)
        except Exception:
            return {"ok": False, "message": "分数 score 必须是数字。"}
        if score < 0:
            return {"ok": False, "message": "分数 score 不能小于 0。"}
        data = grade_task_submission(token=token, submit_id=int(submit_id_text), score=score, comment=comment or None)
        return {"ok": True, "message": f"作业提交 {submit_id_text} 批改成功。", "payload": {"score": score, "comment": comment or None}, "data": data}
    except Exception as exc:
        return {"ok": False, "message": str(exc), "traceback": traceback.format_exc()}


def begin_grade_selected_submission(window: sg.Window, token: str, values: dict):
    window["-STATUS-"].update("正在批改作业...")
    window.perform_long_operation(lambda: grade_selected_submission_action(token, values), "-TASK_GRADE_DONE-")


def submit_selected_task(token: str, publish_id: int, answer_content: str) -> dict:
    try:
        if not answer_content.strip():
            return {"ok": False, "message": "提交内容 answer_content 不能为空。"}
        data = submit_task(task_publish_id=publish_id, answer_content=answer_content.strip(), token=token)
        return {"ok": True, "message": f"作业提交成功，task_publish_id={publish_id}", "data": data}
    except Exception as exc:
        return {"ok": False, "message": str(exc), "traceback": traceback.format_exc()}


def begin_submit_selected_task(window: sg.Window, token: str, values: dict):
    publish_id_text = values.get("-TASK_SELECTED_PUBLISH_ID-", "").strip()
    if not publish_id_text:
        item = get_selected_release(values)
        publish_id = get_task_publish_id(item) if item else None
    else:
        publish_id = to_int_or_none(publish_id_text)
    if publish_id is None:
        window["-STATUS-"].update("请先选择一条已发布作业。")
        return
    answer_content = values.get("-TASK_ANSWER_CONTENT-", "")
    window["-STATUS-"].update("正在提交作业...")
    window.perform_long_operation(lambda: submit_selected_task(token, publish_id, answer_content), "-TASK_SUBMIT_DONE-")


def apply_task_action_result(window: sg.Window, result: dict):
    if not isinstance(result, dict):
        window["-STATUS-"].update("操作结果异常。")
        return
    if result.get("ok"):
        text = result.get("message", "操作成功。")
        if result.get("payload") is not None:
            text += "\n\n提交 payload：\n" + pretty_json(result.get("payload"))
        text += "\n\n接口返回：\n" + pretty_json(result.get("data"))
        window["-STATUS-"].update(result.get("message", "操作成功。"))
        update_if_exists(window, "-TASK_DETAIL_BOX-", text)
    else:
        text = result.get("message", "操作失败。")
        if result.get("traceback"):
            text += "\n\n" + result.get("traceback")
        window["-STATUS-"].update(result.get("message", "操作失败。"))
        update_if_exists(window, "-TASK_DETAIL_BOX-", text)
