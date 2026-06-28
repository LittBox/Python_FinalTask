import json
import traceback
from typing import Any, Optional

import PySimpleGUI as sg

from desktop_gui.api_client.academic_api import (
    create_course,
    create_teaching_class,
    get_class_students,
    get_teacher_by_user,
    list_classes,
    list_courses,
    update_class_status,
)


class_state = {
    "teacher_id": None,
    "classes": [],
    "students": [],
    "last_action_detail": "",
    "last_action_ok": None,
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
        for key in ("items", "records", "list", "classes", "students", "courses", "data"):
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


def to_float(value: Any, label: str) -> float:
    try:
        number = float(str(value).strip())
    except Exception as exc:
        raise ValueError(f"{label} 必须是数字。") from exc
    if number <= 0:
        raise ValueError(f"{label} 必须大于 0。")
    return number


def require_int(value: Any, label: str) -> int:
    text = str(value or "").strip()
    if not text.isdigit():
        raise ValueError(f"{label} 必须是正整数。")
    number = int(text)
    if number <= 0:
        raise ValueError(f"{label} 必须大于 0。")
    return number


def get_teacher_id(data: Any) -> Optional[int]:
    return to_int_or_none(deep_get(data, ("teacher_id", "id")))


def get_class_id(item: Any) -> Optional[int]:
    return to_int_or_none(deep_get(item, ("class_id", "teaching_class_id", "id")))


def get_course_id(item: Any) -> Optional[int]:
    return to_int_or_none(deep_get(item, ("course_id", "id")))


def weekday_label(value: Any) -> str:
    mapping = {
        1: "周一",
        2: "周二",
        3: "周三",
        4: "周四",
        5: "周五",
        6: "周六",
        7: "周日",
    }
    number = to_int_or_none(value)
    if number in mapping:
        return mapping[number]
    text = str(value or "").strip()
    return text or "未排课"


def schedule_summary(item: Any) -> str:
    schedules = deep_get(item, ("schedules", "schedule"), default=None)
    if not isinstance(schedules, list) or not schedules:
        return "未排课"

    parts = []
    for schedule in schedules[:4]:
        if not isinstance(schedule, dict):
            continue
        weekday = schedule.get("weekday") or schedule.get("day") or schedule.get("week_day")
        start_time = schedule.get("start_time") or ""
        end_time = schedule.get("end_time") or ""
        time_text = schedule.get("time") or (f"{start_time}-{end_time}" if start_time or end_time else "")
        parts.append(f"{weekday_label(weekday)} {time_text}".strip())

    if len(schedules) > 4:
        parts.append(f"等{len(schedules)}节")

    return "；".join(parts) if parts else "未排课"


def class_to_row(item: dict) -> list:
    return [
        safe_text(get_class_id(item)),
        safe_text(deep_get(item, ("course_id",))),
        safe_text(deep_get(item, ("course_name", "course", "course_title"))),
        safe_text(deep_get(item, ("class_name", "name"))),
        safe_text(deep_get(item, ("semester",))),
        safe_text(deep_get(item, ("capacity",))),
        safe_text(deep_get(item, ("current_count",))),
        schedule_summary(item),
        safe_text(deep_get(item, ("location",))),
        safe_text(deep_get(item, ("status",))),
    ]


def student_to_row(item: dict) -> list:
    return [
        safe_text(deep_get(item, ("student_id", "id"))),
        safe_text(deep_get(item, ("student_no", "stu_no"))),
        safe_text(deep_get(item, ("student_name", "name"))),
        safe_text(deep_get(item, ("major",))),
        safe_text(deep_get(item, ("grade",))),
        safe_text(deep_get(item, ("class_name",))),
        safe_text(deep_get(item, ("status", "enrollment_status"))),
    ]


def make_class_layout():
    return [
        [
            sg.Text("教学班管理", font=("Arial", 22, "bold"), text_color="#1F2937"),
            sg.Push(),
            sg.Button("刷新教学班", key="-CLASS_REFRESH-", button_color=("white", "#2B6CB0")),
        ],
        [
            sg.Text(
                "教师创建教学班时，系统会先按课程代码/课程名称复用已有课程；没有则先创建课程，再创建教学班。",
                text_color="#666666",
                font=("Arial", 11),
            )
        ],
        [sg.HorizontalSeparator()],
        [
            sg.Frame(
                "创建教学班：课程信息 + 班级信息",
                [
                    [
                        sg.Text("课程代码"),
                        sg.Input("", key="-CLASS_COURSE_CODE-", size=(12, 1)),
                        sg.Text("课程名称"),
                        sg.Input("", key="-CLASS_COURSE_NAME-", size=(20, 1)),
                        sg.Text("学分"),
                        sg.Input("2", key="-CLASS_CREDIT-", size=(6, 1)),
                        sg.Text("课程描述"),
                        sg.Input("", key="-CLASS_COURSE_DESC-", size=(24, 1)),
                    ],
                    [
                        sg.Text("学期"),
                        sg.Input("2026春季学期", key="-CLASS_SEMESTER-", size=(14, 1)),
                        sg.Text("班级名"),
                        sg.Input("", key="-CLASS_NAME-", size=(18, 1)),
                        sg.Text("容量"),
                        sg.Input("50", key="-CLASS_CAPACITY-", size=(7, 1)),
                        sg.Text("地点"),
                        sg.Input("", key="-CLASS_LOCATION-", size=(18, 1)),
                    ],
                    [
                        sg.Text("起始周"),
                        sg.Input("1", key="-CLASS_START_WEEK-", size=(7, 1)),
                        sg.Text("结束周"),
                        sg.Input("16", key="-CLASS_END_WEEK-", size=(7, 1)),
                        sg.Text("上课安排，每行一节课"),
                        sg.Button("创建教学班", key="-CLASS_CREATE-", button_color=("white", "#2F855A")),
                    ],
                    [
                        sg.Text("排课"),
                        sg.Multiline(
                            "1 08:30-10:10\n3 08:30-10:10\n5 08:30-10:10",
                            key="-CLASS_SCHEDULES-",
                            size=(74, 3),
                            font=("Menlo", 10),
                            tooltip="每行一节课：1 08:30-10:10。也支持：周一 08:30-10:10 或 1,08:30,10:10。",
                        ),
                    ],
                    [
                        sg.Text(
                            "示例：1 08:30-10:10 表示周一；3 14:00-15:40 表示周三。多节课就写多行。",
                            text_color="#666666",
                            font=("Arial", 10),
                        ),
                    ],
                ],
                expand_x=True,
                pad=(0, 6),
            )
        ],
        [
            sg.Frame(
                "筛选与状态",
                [
                    [
                        sg.Text("状态"),
                        sg.Combo(["全部", "open", "closed", "active", "inactive"], default_value="全部", key="-CLASS_FILTER_STATUS-", size=(12, 1), readonly=True),
                        sg.Text("学期"),
                        sg.Input("", key="-CLASS_FILTER_SEMESTER-", size=(18, 1)),
                        sg.Text("课程ID"),
                        sg.Input("", key="-CLASS_FILTER_COURSE_ID-", size=(8, 1)),
                        sg.Button("按条件查询", key="-CLASS_SEARCH-"),
                        sg.Text("更新状态"),
                        sg.Combo(["open", "closed", "active", "inactive"], default_value="open", key="-CLASS_NEW_STATUS-", size=(10, 1), readonly=True),
                        sg.Button("更新选中班级状态", key="-CLASS_UPDATE_STATUS-", button_color=("white", "#805AD5")),
                    ]
                ],
                expand_x=True,
                pad=(0, 6),
            )
        ],
        [
            sg.Frame(
                "教学班列表",
                [
                    [
                        sg.Table(
                            values=[],
                            headings=["班级ID", "课程ID", "课程名", "班级名", "学期", "容量", "已选", "上课安排", "地点", "状态"],
                            key="-CLASS_TABLE-",
                            num_rows=10,
                            auto_size_columns=False,
                            col_widths=[8, 8, 16, 18, 14, 7, 7, 24, 14, 9],
                            justification="left",
                            enable_events=True,
                            expand_x=True,
                        )
                    ],
                    [
                        sg.Button("查看班级详情", key="-CLASS_DETAIL-", button_color=("white", "#2B6CB0")),
                        sg.Button("查看班级学生", key="-CLASS_STUDENTS-", button_color=("white", "#4A5568")),
                    ],
                ],
                expand_x=True,
            )
        ],
        [
            sg.Frame(
                "班级学生",
                [
                    [
                        sg.Table(
                            values=[],
                            headings=["学生ID", "学号", "姓名", "专业", "年级", "班级", "状态"],
                            key="-CLASS_STUDENT_TABLE-",
                            num_rows=7,
                            auto_size_columns=False,
                            col_widths=[9, 14, 14, 18, 8, 16, 10],
                            justification="left",
                            enable_events=True,
                            expand_x=True,
                        )
                    ]
                ],
                expand_x=True,
            )
        ],
        [
            sg.Frame(
                "详情 / 接口返回",
                [[sg.Multiline("", key="-CLASS_DETAIL_BOX-", size=(96, 9), disabled=True, autoscroll=True, font=("Menlo", 10))]],
                expand_x=True,
            )
        ],
    ]


def load_class_data(user_id: int, token: str, status: Optional[str] = None, semester: Optional[str] = None, course_id: Optional[int] = None) -> dict:
    result = {"ok": True, "teacher_response": None, "teacher_id": None, "classes_response": None, "classes": [], "error": ""}
    try:
        teacher_response = get_teacher_by_user(user_id, token)
        teacher_id = get_teacher_id(teacher_response)
        result["teacher_response"] = teacher_response
        result["teacher_id"] = teacher_id
        class_state["teacher_id"] = teacher_id

        if teacher_id is None:
            result["ok"] = False
            result["error"] += "当前 teacher 账号还没有 teacher_id，请先在个人中心补全教师档案。\n"
            return result

        classes_response = list_classes(token=token, status=status, semester=semester, teacher_id=teacher_id, course_id=course_id)
        result["classes_response"] = classes_response
        result["classes"] = extract_list(classes_response)
    except Exception as exc:
        result["ok"] = False
        result["error"] += str(exc)
        result["traceback"] = traceback.format_exc()
    return result


def begin_load_classes(window: sg.Window, user_id: int, token: str, status: Optional[str] = None, semester: Optional[str] = None, course_id: Optional[int] = None):
    window["-STATUS-"].update("正在加载教学班管理...")
    window.perform_long_operation(lambda: load_class_data(user_id, token, status=status, semester=semester, course_id=course_id), "-CLASS_LOADED-")


def update_class_page(window: sg.Window, result: dict):
    if not isinstance(result, dict):
        window["-STATUS-"].update("教学班管理加载结果异常。")
        return
    classes = result.get("classes", [])
    class_state["teacher_id"] = result.get("teacher_id")
    class_state["classes"] = classes
    window["-CLASS_TABLE-"].update(values=[class_to_row(item) for item in classes])

    raw = ""
    last_action_detail = class_state.get("last_action_detail") or ""
    if last_action_detail:
        raw += "最近一次操作结果：\n"
        raw += last_action_detail
        raw += "\n\n------------------------------\n\n"

    if result.get("error"):
        raw += "接口调用提示：\n" + result.get("error", "") + "\n"
    raw += f"teacher_id: {result.get('teacher_id')}\n教学班数量：{len(classes)}\n\nTeacher 返回：\n"
    raw += pretty_json(result.get("teacher_response"))
    raw += "\n\nClasses 返回：\n" + pretty_json(result.get("classes_response"))
    window["-CLASS_DETAIL_BOX-"].update(raw)
    window["-STATUS-"].update("教学班管理加载完成。" if result.get("ok") else "教学班管理加载失败，请查看详情。")

def get_selected_class(values: dict) -> Optional[dict]:
    selected = values.get("-CLASS_TABLE-")
    if not isinstance(selected, list) or not selected:
        return None
    items = class_state.get("classes", [])
    return items[selected[0]] if 0 <= selected[0] < len(items) else None


def show_class_detail(window: sg.Window, values: dict):
    item = get_selected_class(values)
    if not item:
        window["-STATUS-"].update("请先选择一个教学班。")
        return
    window["-CLASS_DETAIL_BOX-"].update("教学班详情：\n\n" + pretty_json(item))
    window["-STATUS-"].update("已显示教学班详情。")


def find_existing_course(token: str, course_code: str, course_name: str) -> tuple[Optional[dict], Any]:
    query = course_code or course_name or None
    response = list_courses(token=token, q=query)
    courses = extract_list(response)

    code_norm = course_code.strip().lower()
    name_norm = course_name.strip().lower()

    for item in courses:
        item_code = str(deep_get(item, ("course_code", "code"), "")).strip().lower()
        item_name = str(deep_get(item, ("course_name", "name", "title"), "")).strip().lower()
        if code_norm and item_code == code_norm:
            return item, response
        if name_norm and item_name == name_norm:
            return item, response

    return None, response


def normalize_weekday(value: str) -> int:
    text = str(value or "").strip()
    mapping = {
        "1": 1,
        "周一": 1,
        "星期一": 1,
        "一": 1,
        "mon": 1,
        "monday": 1,
        "2": 2,
        "周二": 2,
        "星期二": 2,
        "二": 2,
        "tue": 2,
        "tuesday": 2,
        "3": 3,
        "周三": 3,
        "星期三": 3,
        "三": 3,
        "wed": 3,
        "wednesday": 3,
        "4": 4,
        "周四": 4,
        "星期四": 4,
        "四": 4,
        "thu": 4,
        "thursday": 4,
        "5": 5,
        "周五": 5,
        "星期五": 5,
        "五": 5,
        "fri": 5,
        "friday": 5,
        "6": 6,
        "周六": 6,
        "星期六": 6,
        "六": 6,
        "sat": 6,
        "saturday": 6,
        "7": 7,
        "周日": 7,
        "周天": 7,
        "星期日": 7,
        "星期天": 7,
        "日": 7,
        "天": 7,
        "sun": 7,
        "sunday": 7,
    }
    key = text.lower()
    if key in mapping:
        return mapping[key]
    if text and text[0].isdigit():
        number = int(text[0])
        if 1 <= number <= 7:
            return number
    raise ValueError(f"无法识别星期：{value}。请使用 1-7、周一、周二等格式。")


def parse_schedule_line(line: str) -> tuple[int, str, str]:
    raw = str(line or "").strip()
    if not raw:
        raise ValueError("排课行不能为空。")

    # 支持：1,08:30,10:10
    if "," in raw or "，" in raw:
        parts = [part.strip() for part in raw.replace("，", ",").split(",") if part.strip()]
        if len(parts) != 3:
            raise ValueError(f"排课格式错误：{raw}。逗号格式应为：1,08:30,10:10。")
        weekday = normalize_weekday(parts[0])
        start_time = parts[1]
        end_time = parts[2]
    else:
        parts = raw.split()
        if len(parts) < 2:
            raise ValueError(f"排课格式错误：{raw}。请写成：1 08:30-10:10。")
        weekday = normalize_weekday(parts[0])
        time_part = parts[1]
        if "-" not in time_part:
            raise ValueError(f"排课时间格式错误：{raw}。时间应为：08:30-10:10。")
        start_time, end_time = [item.strip() for item in time_part.split("-", 1)]

    if ":" not in start_time or ":" not in end_time:
        raise ValueError(f"排课时间格式错误：{raw}。时间应为 HH:MM，例如 08:30-10:10。")
    if start_time >= end_time:
        raise ValueError(f"排课时间错误：{raw}。下课时间必须晚于上课时间。")

    return weekday, start_time, end_time


def build_schedules(values: dict, start_week: int, end_week: int, location: str) -> list:
    schedule_text = str(values.get("-CLASS_SCHEDULES-", "") or "").strip()
    if not schedule_text:
        raise ValueError("上课安排 schedules 不能为空。请至少填写一行，例如：1 08:30-10:10。")

    schedules = []
    seen = set()
    for line_no, line in enumerate(schedule_text.splitlines(), start=1):
        line = line.strip()
        if not line:
            continue

        weekday, start_time, end_time = parse_schedule_line(line)
        key = (weekday, start_time, end_time)
        if key in seen:
            continue
        seen.add(key)

        schedules.append(
            {
                "weekday": weekday,
                "day": weekday,
                "start_time": start_time,
                "end_time": end_time,
                "time": f"{start_time}-{end_time}",
                "week_start": start_week,
                "week_end": end_week,
                "classroom": location or None,
            }
        )

    if not schedules:
        raise ValueError("上课安排 schedules 不能为空。请至少填写一行有效排课。")

    return schedules



def is_class_conflict_error(message: str) -> bool:
    """
    判断创建教学班时的冲突类错误。
    主要覆盖：课程/班级重复、排课时间冲突、教室冲突、教师时间冲突等后端返回。
    """
    text = str(message or "").lower()
    keywords = (
        "conflict",
        "duplicate",
        "already exists",
        "exists",
        "unique",
        "schedule",
        "time overlap",
        "overlap",
        "冲突",
        "重复",
        "已存在",
        "时间冲突",
        "排课冲突",
        "教室冲突",
        "教师冲突",
        "班级已存在",
        "课程已存在",
    )
    return any(key in text for key in keywords)


def build_conflict_popup_message(result: dict) -> str:
    message = result.get("message", "创建教学班失败。")
    payload = result.get("payload") or {}

    schedules = None
    if isinstance(payload, dict):
        schedules = (payload.get("teaching_class") or {}).get("schedules")

    lines = [
        "创建教学班失败，可能存在排课或班级冲突。",
        "",
        "请检查以下内容：",
        "1. 同一教师同一时间是否已经有课。",
        "2. 同一教室同一时间是否已经被占用。",
        "3. 同一课程、学期、班级名是否已经存在。",
        "4. 上课安排 schedules 是否填写正确。",
        "",
        "后端返回：",
        str(message),
    ]

    if schedules:
        lines.append("")
        lines.append("本次提交的上课安排：")
        lines.append(pretty_json(schedules))

    return "\n".join(lines)

def create_class_action(token: str, values: dict) -> dict:
    try:
        teacher_id = class_state.get("teacher_id")
        if teacher_id is None:
            return {"ok": False, "message": "当前账号没有 teacher_id，不能创建教学班。请先进入个人中心补全教师档案，然后刷新教学班页面。"}

        course_code = values.get("-CLASS_COURSE_CODE-", "").strip()
        course_name = values.get("-CLASS_COURSE_NAME-", "").strip()
        course_desc = values.get("-CLASS_COURSE_DESC-", "").strip()
        credit = to_float(values.get("-CLASS_CREDIT-", "2"), "学分 credit")

        if not course_code and not course_name:
            return {"ok": False, "message": "课程代码或课程名称至少填写一个。"}
        if not course_code:
            course_code = course_name
        if not course_name:
            course_name = course_code

        semester = values.get("-CLASS_SEMESTER-", "").strip()
        class_name = values.get("-CLASS_NAME-", "").strip()
        location = values.get("-CLASS_LOCATION-", "").strip()
        capacity = require_int(values.get("-CLASS_CAPACITY-", ""), "容量 capacity")
        start_week = require_int(values.get("-CLASS_START_WEEK-", ""), "起始周 start_week")
        end_week = require_int(values.get("-CLASS_END_WEEK-", ""), "结束周 end_week")

        if not semester:
            return {"ok": False, "message": "学期 semester 不能为空。"}
        if not class_name:
            return {"ok": False, "message": "班级名 class_name 不能为空。"}
        if end_week < start_week:
            return {"ok": False, "message": "结束周不能小于起始周。"}

        existing_course, course_search_response = find_existing_course(token, course_code, course_name)
        created_course_response = None

        if existing_course:
            course_id = get_course_id(existing_course)
            course_source = "复用已有课程"
        else:
            created_course_response = create_course(
                token=token,
                course_code=course_code,
                course_name=course_name,
                credit=credit,
                description=course_desc or None,
                teacher_id=teacher_id,
                status="active",
            )
            course_id = get_course_id(created_course_response)
            course_source = "新建课程"

        if course_id is None:
            return {
                "ok": False,
                "message": "无法从课程查询/创建接口返回中提取 course_id，教学班未创建。",
                "course_search_response": course_search_response,
                "created_course_response": created_course_response,
                "existing_course": existing_course,
            }

        schedules = build_schedules(values, start_week=start_week, end_week=end_week, location=location)

        class_payload = {
            "course_id": course_id,
            "teacher_id": teacher_id,
            "semester": semester,
            "class_name": class_name,
            "capacity": capacity,
            "location": location or None,
            "start_week": start_week,
            "end_week": end_week,
            "schedules": schedules,
        }
        class_response = create_teaching_class(token=token, **class_payload)

        return {
            "ok": True,
            "message": f"教学班创建成功：{course_source}，course_id={course_id}。",
            "payload": {
                "course": {
                    "course_code": course_code,
                    "course_name": course_name,
                    "credit": credit,
                    "description": course_desc or None,
                    "teacher_id": teacher_id,
                    "source": course_source,
                },
                "teaching_class": class_payload,
            },
            "course_search_response": course_search_response,
            "created_course_response": created_course_response,
            "class_response": class_response,
        }
    except Exception as exc:
        message = str(exc)
        return {
            "ok": False,
            "message": message,
            "traceback": traceback.format_exc(),
            "is_conflict": is_class_conflict_error(message),
        }


def begin_create_class(window: sg.Window, token: str, values: dict):
    window["-STATUS-"].update("正在创建教学班...")
    window.perform_long_operation(lambda: create_class_action(token, values), "-CLASS_CREATE_DONE-")


def update_class_status_action(token: str, values: dict) -> dict:
    try:
        item = get_selected_class(values)
        if not item:
            return {"ok": False, "message": "请先选择一个教学班。"}
        class_id = get_class_id(item)
        if class_id is None:
            return {"ok": False, "message": "选中教学班没有 class_id。"}
        status = values.get("-CLASS_NEW_STATUS-", "open")
        data = update_class_status(class_id=class_id, status=status, token=token)
        return {"ok": True, "message": f"教学班状态已更新为 {status}。", "data": data}
    except Exception as exc:
        return {"ok": False, "message": str(exc), "traceback": traceback.format_exc()}


def begin_update_class_status(window: sg.Window, token: str, values: dict):
    window["-STATUS-"].update("正在更新教学班状态...")
    window.perform_long_operation(lambda: update_class_status_action(token, values), "-CLASS_UPDATE_STATUS_DONE-")


def load_class_students_action(token: str, values: dict) -> dict:
    try:
        item = get_selected_class(values)
        if not item:
            return {"ok": False, "message": "请先选择一个教学班。"}
        class_id = get_class_id(item)
        if class_id is None:
            return {"ok": False, "message": "选中教学班没有 class_id。"}
        data = get_class_students(class_id, token)
        students = extract_list(data)
        return {"ok": True, "message": f"班级学生加载完成，class_id={class_id}。", "class_id": class_id, "students_response": data, "students": students}
    except Exception as exc:
        return {"ok": False, "message": str(exc), "traceback": traceback.format_exc()}


def begin_load_class_students(window: sg.Window, token: str, values: dict):
    window["-STATUS-"].update("正在加载班级学生...")
    window.perform_long_operation(lambda: load_class_students_action(token, values), "-CLASS_STUDENTS_LOADED-")


def update_class_students(window: sg.Window, result: dict):
    if not isinstance(result, dict) or not result.get("ok"):
        text = result.get("message", "班级学生加载失败。") if isinstance(result, dict) else "班级学生加载失败。"
        if isinstance(result, dict) and result.get("traceback"):
            text += "\n\n" + result.get("traceback")
        window["-CLASS_DETAIL_BOX-"].update(text)
        window["-STATUS-"].update("班级学生加载失败。")
        return
    students = result.get("students", [])
    class_state["students"] = students
    window["-CLASS_STUDENT_TABLE-"].update(values=[student_to_row(item) for item in students])
    window["-CLASS_DETAIL_BOX-"].update(f"班级 ID：{result.get('class_id')}\n学生数量：{len(students)}\n\n接口返回：\n{pretty_json(result.get('students_response'))}")
    window["-STATUS-"].update("班级学生加载完成。")


def format_class_action_result(result: dict) -> str:
    if not isinstance(result, dict):
        return "操作结果异常。"

    if result.get("ok"):
        text = result.get("message", "操作成功。")
        if result.get("payload") is not None:
            text += "\n\n提交 payload：\n" + pretty_json(result.get("payload"))
        if result.get("course_search_response") is not None:
            text += "\n\n课程查询返回：\n" + pretty_json(result.get("course_search_response"))
        if result.get("created_course_response") is not None:
            text += "\n\n课程创建返回：\n" + pretty_json(result.get("created_course_response"))
        if result.get("class_response") is not None:
            text += "\n\n教学班创建返回：\n" + pretty_json(result.get("class_response"))
        elif result.get("data") is not None:
            text += "\n\n接口返回：\n" + pretty_json(result.get("data"))
        return text

    text = result.get("message", "操作失败。")
    if result.get("payload") is not None:
        text += "\n\n提交 payload：\n" + pretty_json(result.get("payload"))
    if result.get("course_search_response") is not None:
        text += "\n\n课程查询返回：\n" + pretty_json(result.get("course_search_response"))
    if result.get("created_course_response") is not None:
        text += "\n\n课程创建返回：\n" + pretty_json(result.get("created_course_response"))
    if result.get("existing_course") is not None:
        text += "\n\n匹配到的课程：\n" + pretty_json(result.get("existing_course"))
    if result.get("class_response") is not None:
        text += "\n\n教学班创建返回：\n" + pretty_json(result.get("class_response"))
    if result.get("traceback"):
        text += "\n\n" + result.get("traceback")
    return text


def apply_class_action_result(window: sg.Window, result: dict):
    if not isinstance(result, dict):
        window["-STATUS-"].update("操作结果异常。")
        return

    text = format_class_action_result(result)
    class_state["last_action_detail"] = text
    class_state["last_action_ok"] = bool(result.get("ok"))

    if result.get("ok") and result.get("class_response") is not None:
        class_data = unwrap_data(result.get("class_response"))
        if isinstance(class_data, dict):
            current = list(class_state.get("classes", []))
            new_class_id = get_class_id(class_data)
            exists = False
            if new_class_id is not None:
                exists = any(get_class_id(item) == new_class_id for item in current if isinstance(item, dict))
            if not exists:
                current.append(class_data)
                class_state["classes"] = current
                try:
                    window["-CLASS_TABLE-"].update(values=[class_to_row(item) for item in current])
                except Exception:
                    pass

    window["-CLASS_DETAIL_BOX-"].update(text)
    window["-STATUS-"].update(result.get("message", "操作成功。") if result.get("ok") else result.get("message", "操作失败。"))

    if not result.get("ok") and result.get("is_conflict"):
        sg.popup_error(
            build_conflict_popup_message(result),
            title="创建冲突提示",
            keep_on_top=True,
        )
