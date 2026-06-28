import json
import traceback
from typing import Any, Optional

import PySimpleGUI as sg

from desktop_gui.api_client.academic_api import (
    drop_enrollment,
    enroll_class,
    get_available_enrollments,
    get_my_enrollments,
    get_teacher_by_user,
    get_teacher_courses,
    list_classes,
    list_courses,
    update_course_status,
)
from desktop_gui.api_client.user_api import update_my_student_info


course_state = {
    "role": "student",
    "available": [],
    "mine": [],
    "teacher": None,
    "teacher_courses": [],
    "teacher_classes": [],
    "missing_student_profile": False,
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
        for key in ("items", "records", "list", "classes", "courses", "enrollments", "available", "data"):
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


def get_class_id(item: Any) -> Optional[int]:
    return to_int_or_none(deep_get(item, ("class_id", "teaching_class_id", "id")))


def get_course_id(item: Any) -> Optional[int]:
    return to_int_or_none(deep_get(item, ("course_id", "id")))


def get_enrollment_id(item: Any) -> Optional[int]:
    return to_int_or_none(deep_get(item, ("enrollment_id", "enroll_id", "id")))


def get_teacher_id(data: Any) -> Optional[int]:
    return to_int_or_none(deep_get(data, ("teacher_id", "id")))


def course_name(item: Any) -> str:
    return safe_text(deep_get(item, ("course_name", "name", "title", "course_title", "class_name")))


def teacher_name(item: Any) -> str:
    return safe_text(deep_get(item, ("teacher_name", "teacher", "teacher_username", "created_by")))


def available_to_row(item: dict) -> list:
    return [
        safe_text(get_class_id(item)), course_name(item), safe_text(deep_get(item, ("course_code", "code"))),
        teacher_name(item), safe_text(deep_get(item, ("semester",))), safe_text(deep_get(item, ("capacity",))),
        safe_text(deep_get(item, ("current_count",))), safe_text(deep_get(item, ("status",))),
    ]


def mine_to_row(item: dict) -> list:
    return [
        safe_text(get_enrollment_id(item)), safe_text(get_class_id(item)), course_name(item), teacher_name(item),
        safe_text(deep_get(item, ("semester",))), safe_text(deep_get(item, ("status", "enrollment_status"))),
        safe_text(deep_get(item, ("score", "final_score"))),
    ]


def teacher_course_to_row(item: dict) -> list:
    return [
        safe_text(get_course_id(item)), safe_text(deep_get(item, ("course_code", "code"))),
        course_name(item), safe_text(deep_get(item, ("credit",))), safe_text(deep_get(item, ("status",))),
        safe_text(deep_get(item, ("description",)))[:38],
    ]


def teacher_class_to_row(item: dict) -> list:
    return [
        safe_text(get_class_id(item)), safe_text(deep_get(item, ("course_name",))), safe_text(deep_get(item, ("class_name",))),
        safe_text(deep_get(item, ("semester",))), safe_text(deep_get(item, ("current_count",))),
        safe_text(deep_get(item, ("capacity",))), safe_text(deep_get(item, ("status",))),
    ]


def make_course_layout():
    return [
        [sg.Text("课程中心", font=("Arial", 22, "bold"), text_color="#1F2937"), sg.Push(), sg.Button("刷新课程数据", key="-COURSE_REFRESH-", button_color=("white", "#2B6CB0"))],
        [sg.Text("student 显示选课中心；teacher 显示负责课程和教学班概览。创建新班级请到“教学班管理”。", text_color="#666666", font=("Arial", 11))],
        [sg.HorizontalSeparator()],
        [sg.Text("当前模式：", font=("Arial", 12, "bold")), sg.Text("", key="-COURSE_MODE_TEXT-", font=("Arial", 12, "bold"), text_color="#2B6CB0")],
        [
            sg.Frame(
                "学生端：学生档案补全 / 选课前置条件",
                [
                    [sg.Text("学号", size=(8, 1)), sg.Input("", key="-COURSE_STUDENT_NO-", size=(18, 1)), sg.Text("姓名", size=(8, 1)), sg.Input("", key="-COURSE_STUDENT_NAME-", size=(18, 1)), sg.Text("年级", size=(8, 1)), sg.Input("", key="-COURSE_GRADE-", size=(10, 1))],
                    [sg.Text("专业", size=(8, 1)), sg.Input("", key="-COURSE_MAJOR-", size=(18, 1)), sg.Text("班级", size=(8, 1)), sg.Input("", key="-COURSE_CLASS_NAME-", size=(18, 1)), sg.Button("保存学生档案", key="-COURSE_SAVE_STUDENT_PROFILE-", button_color=("white", "#2F855A"))],
                ],
                key="-COURSE_STUDENT_PROFILE_FRAME-",
                expand_x=True,
                visible=False,
                pad=(0, 6),
            )
        ],
        [
            sg.Frame(
                "教师端：负责课程",
                [[sg.Table(values=[], headings=["课程ID", "课程代码", "课程名称", "学分", "状态", "描述"], key="-TEACHER_COURSE_TABLE-", num_rows=8, auto_size_columns=False, col_widths=[8, 12, 24, 8, 10, 38], justification="left", enable_events=True, expand_x=True)]],
                key="-TEACHER_COURSE_FRAME-",
                expand_x=True,
                visible=False,
                pad=(0, 6),
            )
        ],
        [
            sg.Frame(
                "教师端：负责教学班概览",
                [[sg.Table(values=[], headings=["班级ID", "课程名", "班级名", "学期", "已选", "容量", "状态"], key="-TEACHER_CLASS_TABLE-", num_rows=7, auto_size_columns=False, col_widths=[8, 22, 22, 16, 8, 8, 10], justification="left", enable_events=True, expand_x=True)]],
                key="-TEACHER_CLASS_FRAME-",
                expand_x=True,
                visible=False,
                pad=(0, 6),
            )
        ],
        [
            sg.Frame(
                "学生端：可选教学班 / 可选课程",
                [[sg.Table(values=[], headings=["班级ID", "课程名称", "课程代码", "教师", "学期", "容量", "已选", "状态"], key="-COURSE_AVAILABLE_TABLE-", num_rows=7, auto_size_columns=False, col_widths=[8, 22, 12, 14, 14, 8, 8, 10], justification="left", enable_events=True, expand_x=True)], [sg.Button("加入选中课程", key="-COURSE_ENROLL-", button_color=("white", "#2F855A"))]],
                key="-COURSE_AVAILABLE_FRAME-",
                expand_x=True,
                visible=False,
            )
        ],
        [
            sg.Frame(
                "学生端：我的已选课程",
                [[sg.Table(values=[], headings=["选课ID", "班级ID", "课程名称", "教师", "学期", "状态", "成绩"], key="-COURSE_MY_TABLE-", num_rows=5, auto_size_columns=False, col_widths=[9, 9, 24, 14, 14, 10, 10], justification="left", enable_events=True, expand_x=True)], [sg.Text("退课原因"), sg.Input("", key="-COURSE_DROP_REASON-", size=(40, 1)), sg.Button("退选选中课程", key="-COURSE_DROP-", button_color=("white", "#B00020"))]],
                key="-COURSE_MY_FRAME-",
                expand_x=True,
                visible=False,
            )
        ],
        [sg.Frame("详情 / 接口返回", [[sg.Multiline("", key="-COURSE_DETAIL_BOX-", size=(96, 9), disabled=True, autoscroll=True, font=("Menlo", 10))]], expand_x=True)],
    ]


def set_course_mode_visible(window: sg.Window, mode: str):
    is_student = mode == "student"
    for key, visible in (
        ("-COURSE_STUDENT_PROFILE_FRAME-", is_student),
        ("-COURSE_AVAILABLE_FRAME-", is_student),
        ("-COURSE_MY_FRAME-", is_student),
        ("-TEACHER_COURSE_FRAME-", not is_student),
        ("-TEACHER_CLASS_FRAME-", not is_student),
    ):
        try:
            window[key].update(visible=visible)
        except Exception:
            pass


def is_student_profile_missing_error(error_text: str) -> bool:
    return "Student profile not found" in error_text or "student profile not found" in error_text.lower()


def load_student_course_data(token: str) -> dict:
    result = {"ok": True, "mode": "student", "available_response": None, "my_response": None, "available": [], "mine": [], "missing_student_profile": False, "error": ""}
    try:
        result["available_response"] = get_available_enrollments(token)
        result["available"] = extract_list(result["available_response"])
    except Exception as exc:
        result["ok"] = False
        result["error"] += f"GET /api/academic/enrollments/available 调用失败：{exc}\n"
    try:
        result["my_response"] = get_my_enrollments(token, status="enrolled")
        result["mine"] = extract_list(result["my_response"])
    except Exception as exc:
        error_text = str(exc)
        result["ok"] = False
        result["error"] += f"GET /api/academic/enrollments/me 调用失败：{error_text}\n"
        if is_student_profile_missing_error(error_text):
            result["missing_student_profile"] = True
    return result


def load_teacher_course_data(user_id: int, token: str) -> dict:
    result = {"ok": True, "mode": "teacher", "teacher_response": None, "teacher_id": None, "courses_response": None, "classes_response": None, "courses": [], "classes": [], "error": ""}
    try:
        result["teacher_response"] = get_teacher_by_user(user_id, token)
        teacher_id = get_teacher_id(result["teacher_response"])
        result["teacher_id"] = teacher_id
        if teacher_id is not None:
            result["courses_response"] = get_teacher_courses(teacher_id, token)
            result["courses"] = extract_list(result["courses_response"])
            result["classes_response"] = list_classes(token=token, teacher_id=teacher_id)
            result["classes"] = extract_list(result["classes_response"])
        else:
            result["ok"] = False
            result["error"] += "当前 teacher 账号没有 teacher_id，无法加载负责课程和教学班。\n"
    except Exception as exc:
        result["ok"] = False
        result["error"] += str(exc)
        result["traceback"] = traceback.format_exc()
    return result


def load_course_data(token: str, user_id: Optional[int] = None, role: str = "student") -> dict:
    return load_teacher_course_data(user_id=user_id, token=token) if (role or "").lower() == "teacher" else load_student_course_data(token=token)


def begin_load_courses(window: sg.Window, token: str, user_id: Optional[int] = None, role: str = "student"):
    window["-STATUS-"].update("正在加载课程中心...")
    window.perform_long_operation(lambda: load_course_data(token=token, user_id=user_id, role=role), "-COURSE_LOADED-")


def update_course_page(window: sg.Window, result: dict):
    if not isinstance(result, dict):
        window["-STATUS-"].update("课程中心加载结果异常。")
        return
    mode = result.get("mode", "student")
    course_state["role"] = mode
    set_course_mode_visible(window, mode)
    if mode == "teacher":
        courses = result.get("courses", [])
        classes = result.get("classes", [])
        course_state["teacher"] = result.get("teacher_response")
        course_state["teacher_courses"] = courses
        course_state["teacher_classes"] = classes
        window["-COURSE_MODE_TEXT-"].update("教师端课程概览")
        window["-TEACHER_COURSE_TABLE-"].update(values=[teacher_course_to_row(item) for item in courses])
        window["-TEACHER_CLASS_TABLE-"].update(values=[teacher_class_to_row(item) for item in classes])
        raw = ""
        if result.get("error"):
            raw += "接口调用提示：\n" + result.get("error", "") + "\n"
        raw += f"教师ID：{result.get('teacher_id')}\n课程数量：{len(courses)}\n教学班数量：{len(classes)}\n\n"
        raw += "Teacher 返回：\n" + pretty_json(result.get("teacher_response"))
        raw += "\n\nTeacher Courses 返回：\n" + pretty_json(result.get("courses_response"))
        raw += "\n\nClasses 返回：\n" + pretty_json(result.get("classes_response"))
        window["-COURSE_DETAIL_BOX-"].update(raw)
        window["-STATUS-"].update("教师端课程概览加载完成。" if result.get("ok") else "教师端课程概览加载失败，请查看详情。")
        return
    available = result.get("available", [])
    mine = result.get("mine", [])
    course_state["available"] = available
    course_state["mine"] = mine
    course_state["missing_student_profile"] = bool(result.get("missing_student_profile"))
    window["-COURSE_MODE_TEXT-"].update("学生端选课中心")
    window["-COURSE_AVAILABLE_TABLE-"].update(values=[available_to_row(item) for item in available])
    window["-COURSE_MY_TABLE-"].update(values=[mine_to_row(item) for item in mine])
    raw = ""
    if result.get("missing_student_profile"):
        raw += "检测到当前 student 账号还没有学生档案，请先补全学生档案。\n\n"
    if result.get("error"):
        raw += "接口调用提示：\n" + result.get("error", "") + "\n"
    raw += f"可选课程数量：{len(available)}\n我的课程数量：{len(mine)}\n\nAvailable 返回：\n" + pretty_json(result.get("available_response"))
    raw += "\n\nMy Enrollments 返回：\n" + pretty_json(result.get("my_response"))
    window["-COURSE_DETAIL_BOX-"].update(raw)
    window["-STATUS-"].update("学生端选课中心加载完成。" if result.get("ok") else "学生端选课中心部分接口失败，请查看详情。")


def get_selected_available(values: dict) -> Optional[dict]:
    selected = values.get("-COURSE_AVAILABLE_TABLE-")
    if not isinstance(selected, list) or not selected:
        return None
    items = course_state.get("available", [])
    return items[selected[0]] if 0 <= selected[0] < len(items) else None


def get_selected_mine(values: dict) -> Optional[dict]:
    selected = values.get("-COURSE_MY_TABLE-")
    if not isinstance(selected, list) or not selected:
        return None
    items = course_state.get("mine", [])
    return items[selected[0]] if 0 <= selected[0] < len(items) else None




DAY_NAME_MAP = {
    "monday": 1,
    "mon": 1,
    "星期一": 1,
    "周一": 1,
    "tuesday": 2,
    "tue": 2,
    "星期二": 2,
    "周二": 2,
    "wednesday": 3,
    "wed": 3,
    "星期三": 3,
    "周三": 3,
    "thursday": 4,
    "thu": 4,
    "星期四": 4,
    "周四": 4,
    "friday": 5,
    "fri": 5,
    "星期五": 5,
    "周五": 5,
    "saturday": 6,
    "sat": 6,
    "星期六": 6,
    "周六": 6,
    "sunday": 7,
    "sun": 7,
    "星期日": 7,
    "星期天": 7,
    "周日": 7,
    "周天": 7,
}

DAY_LABELS = {
    1: "周一",
    2: "周二",
    3: "周三",
    4: "周四",
    5: "周五",
    6: "周六",
    7: "周日",
}


def normalize_text(value: Any) -> str:
    return str(value or "").strip().lower()


def parse_weekday(value: Any) -> Optional[int]:
    if isinstance(value, int) and 1 <= value <= 7:
        return value
    text = str(value or "").strip()
    if not text:
        return None
    if text.isdigit():
        number = int(text)
        return number if 1 <= number <= 7 else None
    return DAY_NAME_MAP.get(text.lower()) or DAY_NAME_MAP.get(text)


def parse_minutes(value: Any) -> Optional[int]:
    text = str(value or "").strip()
    if not text:
        return None
    if "T" in text:
        text = text.split("T", 1)[1]
    if len(text) >= 5 and ":" in text:
        text = text[:5]
    parts = text.split(":")
    if len(parts) < 2:
        return None
    try:
        hour = int(parts[0])
        minute = int(parts[1])
    except Exception:
        return None
    if not (0 <= hour <= 23 and 0 <= minute <= 59):
        return None
    return hour * 60 + minute


def minutes_label(total: Optional[int]) -> str:
    if total is None:
        return "未知"
    return f"{total // 60:02d}:{total % 60:02d}"


def week_range_for_schedule(item: dict, schedule: dict) -> tuple:
    class_start = to_int_or_none(deep_get(item, ("start_week", "week_start"))) or 1
    class_end = to_int_or_none(deep_get(item, ("end_week", "week_end"))) or 99
    sched_start = to_int_or_none(deep_get(schedule, ("week_start", "start_week"))) or class_start
    sched_end = to_int_or_none(deep_get(schedule, ("week_end", "end_week"))) or class_end
    return sched_start, sched_end


def week_ranges_overlap(a_start: int, a_end: int, b_start: int, b_end: int) -> bool:
    return max(a_start, b_start) <= min(a_end, b_end)


def time_ranges_overlap(a_start: int, a_end: int, b_start: int, b_end: int) -> bool:
    return a_start < b_end and b_start < a_end


def normalize_schedules(item: Any) -> list:
    if not isinstance(item, dict):
        return []
    schedules = item.get("schedules") or item.get("schedule") or []
    if isinstance(schedules, dict):
        schedules = [schedules]
    if not isinstance(schedules, list):
        return []
    normalized = []
    for schedule in schedules:
        if not isinstance(schedule, dict):
            continue
        weekday = parse_weekday(schedule.get("weekday") or schedule.get("day") or schedule.get("week_day"))
        start_text = schedule.get("start_time") or schedule.get("start")
        end_text = schedule.get("end_time") or schedule.get("end")
        if (not start_text or not end_text) and schedule.get("time"):
            time_text = str(schedule.get("time") or "")
            if "-" in time_text:
                start_text, end_text = [part.strip() for part in time_text.split("-", 1)]
        start_minutes = parse_minutes(start_text)
        end_minutes = parse_minutes(end_text)
        if weekday is None or start_minutes is None or end_minutes is None:
            continue
        week_start, week_end = week_range_for_schedule(item, schedule)
        normalized.append({
            "weekday": weekday,
            "start": start_minutes,
            "end": end_minutes,
            "week_start": week_start,
            "week_end": week_end,
            "label": f"{DAY_LABELS.get(weekday, '周?')} {minutes_label(start_minutes)}-{minutes_label(end_minutes)} 第{week_start}-{week_end}周",
        })
    return normalized


def describe_class(item: Any) -> str:
    if not isinstance(item, dict):
        return "未知课程"
    name = course_name(item)
    class_name = safe_text(deep_get(item, ("class_name",)), "")
    teacher = teacher_name(item)
    bits = []
    if name and name != "暂无":
        bits.append(f"《{name}》")
    if class_name:
        bits.append(class_name)
    if teacher and teacher != "暂无":
        bits.append(f"教师：{teacher}")
    return " / ".join(bits) if bits else pretty_json(item)


def course_same(left: dict, right: dict) -> bool:
    left_course_id = get_course_id(left)
    right_course_id = get_course_id(right)
    if left_course_id is not None and right_course_id is not None and left_course_id == right_course_id:
        return True
    left_name = normalize_text(course_name(left))
    right_name = normalize_text(course_name(right))
    return bool(left_name and right_name and left_name != "暂无" and left_name == right_name)


def find_enrollment_conflict(target: dict, mine: list) -> Optional[str]:
    target_class_id = get_class_id(target)
    target_course_id = get_course_id(target)
    target_schedules = normalize_schedules(target)

    for enrolled in mine or []:
        status_text = normalize_text(deep_get(enrolled, ("enroll_status", "status", "enrollment_status")))
        if status_text and status_text not in ("enrolled", "active", "open", "暂无"):
            continue
        enrolled_class_id = get_class_id(enrolled)
        if target_class_id is not None and enrolled_class_id is not None and target_class_id == enrolled_class_id:
            return "你已经加入过这个教学班，不能重复选课。\n\n已选课程：" + describe_class(enrolled)

    for enrolled in mine or []:
        status_text = normalize_text(deep_get(enrolled, ("enroll_status", "status", "enrollment_status")))
        if status_text and status_text not in ("enrolled", "active", "open", "暂无"):
            continue
        if course_same(target, enrolled):
            if get_class_id(target) != get_class_id(enrolled):
                return (
                    "你已经选过同一门课程的其他教学班，不能重复选同一门课程。\n\n"
                    f"准备加入：{describe_class(target)}\n"
                    f"已选课程：{describe_class(enrolled)}"
                )

    if target_schedules:
        for enrolled in mine or []:
            status_text = normalize_text(deep_get(enrolled, ("enroll_status", "status", "enrollment_status")))
            if status_text and status_text not in ("enrolled", "active", "open", "暂无"):
                continue
            enrolled_schedules = normalize_schedules(enrolled)
            for target_slot in target_schedules:
                for enrolled_slot in enrolled_schedules:
                    if target_slot["weekday"] != enrolled_slot["weekday"]:
                        continue
                    if not week_ranges_overlap(target_slot["week_start"], target_slot["week_end"], enrolled_slot["week_start"], enrolled_slot["week_end"]):
                        continue
                    if time_ranges_overlap(target_slot["start"], target_slot["end"], enrolled_slot["start"], enrolled_slot["end"]):
                        return (
                            "选课时间冲突，不能加入该教学班。\n\n"
                            f"准备加入：{describe_class(target)}\n"
                            f"上课时间：{target_slot['label']}\n\n"
                            f"已选课程：{describe_class(enrolled)}\n"
                            f"冲突时间：{enrolled_slot['label']}"
                        )
    return None


def popup_course_warning(title: str, message: str):
    try:
        sg.popup_error(message, title=title, keep_on_top=True)
    except Exception:
        pass


def get_selected_teacher_course(values: dict) -> Optional[dict]:
    selected = values.get("-TEACHER_COURSE_TABLE-")
    if not isinstance(selected, list) or not selected:
        return None
    items = course_state.get("teacher_courses", [])
    return items[selected[0]] if 0 <= selected[0] < len(items) else None


def show_available_detail(window: sg.Window, values: dict):
    item = get_selected_available(values)
    if item:
        window["-COURSE_DETAIL_BOX-"].update("可选课程详情：\n\n" + pretty_json(item))


def show_my_course_detail(window: sg.Window, values: dict):
    item = get_selected_mine(values)
    if item:
        window["-COURSE_DETAIL_BOX-"].update("我的课程详情：\n\n" + pretty_json(item))


def show_teacher_course_detail(window: sg.Window, values: dict):
    item = get_selected_teacher_course(values)
    if item:
        window["-COURSE_DETAIL_BOX-"].update("教师课程详情：\n\n" + pretty_json(item))


def enroll_selected_course(token: str, item: dict) -> dict:
    try:
        class_id = get_class_id(item)
        if class_id is None:
            return {"ok": False, "message": "选中课程没有 class_id，无法加入。"}
        data = enroll_class(class_id, token)
        return {"ok": True, "message": f"加入课程成功，class_id={class_id}", "data": data}
    except Exception as exc:
        return {"ok": False, "message": str(exc), "traceback": traceback.format_exc()}


def begin_enroll_selected_course(window: sg.Window, token: str, values: dict):
    item = get_selected_available(values)
    if not item:
        message = "请先选择一门可选课程。"
        window["-STATUS-"].update(message)
        popup_course_warning("无法加入课程", message)
        return
    if course_state.get("missing_student_profile"):
        message = "当前账号缺少学生档案，请先补全学生档案再选课。"
        window["-STATUS-"].update(message)
        popup_course_warning("无法加入课程", message)
        return

    conflict = find_enrollment_conflict(item, course_state.get("mine", []))
    if conflict:
        window["-COURSE_DETAIL_BOX-"].update("加入课程前检测到冲突：\n\n" + conflict + "\n\n已阻止本次加入请求，未调用后端接口。")
        window["-STATUS-"].update("加入课程失败：存在选课冲突。")
        popup_course_warning("加入课程冲突", conflict)
        return

    class_id = get_class_id(item)
    window["-STATUS-"].update(f"正在加入课程 class_id={class_id}...")
    window.perform_long_operation(lambda: enroll_selected_course(token, item), "-COURSE_ENROLL_DONE-")


def drop_selected_course(token: str, item: dict, drop_reason: str) -> dict:
    try:
        enrollment_id = get_enrollment_id(item)
        if enrollment_id is None:
            return {"ok": False, "message": "选中课程没有 enrollment_id，无法退课。"}
        data = drop_enrollment(enrollment_id=enrollment_id, token=token, drop_reason=drop_reason or None)
        return {"ok": True, "message": f"退课成功，enrollment_id={enrollment_id}", "data": data}
    except Exception as exc:
        return {"ok": False, "message": str(exc), "traceback": traceback.format_exc()}


def begin_drop_selected_course(window: sg.Window, token: str, values: dict):
    item = get_selected_mine(values)
    if not item:
        window["-STATUS-"].update("请先选择一门已选课程。")
        return
    window.perform_long_operation(lambda: drop_selected_course(token, item, values.get("-COURSE_DROP_REASON-", "").strip()), "-COURSE_DROP_DONE-")


def build_student_profile_payload(values: dict) -> dict:
    student_no = values.get("-COURSE_STUDENT_NO-", "").strip()
    student_name = values.get("-COURSE_STUDENT_NAME-", "").strip()
    if not student_no:
        raise ValueError("学号 student_no 不能为空。")
    if not student_name:
        raise ValueError("姓名 student_name 不能为空。")
    payload = {
        "student_no": student_no,
        "student_name": student_name,
        "major": values.get("-COURSE_MAJOR-", "").strip() or None,
        "class_name": values.get("-COURSE_CLASS_NAME-", "").strip() or None,
    }
    grade_text = values.get("-COURSE_GRADE-", "").strip()
    payload["grade"] = int(grade_text) if grade_text.isdigit() else None
    return payload


def save_course_student_profile(token: str, values: dict) -> dict:
    try:
        payload = build_student_profile_payload(values)
        data = update_my_student_info(token, payload)
        return {"ok": True, "message": "学生档案保存成功。", "payload": payload, "data": data}
    except Exception as exc:
        return {"ok": False, "message": str(exc), "traceback": traceback.format_exc()}


def begin_save_course_student_profile(window: sg.Window, token: str, values: dict):
    window.perform_long_operation(lambda: save_course_student_profile(token, values), "-COURSE_STUDENT_PROFILE_DONE-")


def begin_create_teacher_course(window: sg.Window, token: str, values: dict):
    window["-COURSE_DETAIL_BOX-"].update("课程创建已移到“教学班管理”：创建教学班时会自动复用已有课程或新建课程。")
    window["-STATUS-"].update("请到教学班管理创建课程班级。")


def begin_update_teacher_course_status(window: sg.Window, token: str, values: dict):
    item = get_selected_teacher_course(values)
    if not item:
        window["-STATUS-"].update("请先选择一门教师课程。")
        return
    course_id = get_course_id(item)
    if course_id is None:
        window["-STATUS-"].update("选中课程没有 course_id。")
        return
    status = values.get("-TEACHER_COURSE_STATUS-", "active")
    window.perform_long_operation(lambda: {"ok": True, "message": f"课程状态已更新为 {status}", "data": update_course_status(course_id, status, token)}, "-TEACHER_UPDATE_COURSE_STATUS_DONE-")


def apply_course_profile_save_result(window: sg.Window, result: dict):
    apply_course_action_result(window, result)


def apply_course_action_result(window: sg.Window, result: dict):
    if not isinstance(result, dict):
        window["-STATUS-"].update("操作结果异常。")
        return
    if result.get("ok"):
        text = result.get("message", "操作成功。")
        if result.get("payload") is not None:
            text += "\n\n提交 payload：\n" + pretty_json(result.get("payload"))
        text += "\n\n接口返回：\n" + pretty_json(result.get("data"))
        window["-COURSE_DETAIL_BOX-"].update(text)
        window["-STATUS-"].update(result.get("message", "操作成功。"))
    else:
        message = result.get("message", "操作失败。")
        text = message
        if result.get("traceback"):
            text += "\n\n" + result.get("traceback")
        window["-COURSE_DETAIL_BOX-"].update(text)
        window["-STATUS-"].update(message)
        popup_course_warning("课程操作失败", message)
