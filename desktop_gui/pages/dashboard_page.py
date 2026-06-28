import json
from typing import Any, Optional

import PySimpleGUI as sg

from desktop_gui.api_client.academic_api import (
    get_teacher_by_user,
    get_teacher_courses,
    list_classes,
)
from desktop_gui.api_client.dashboard_api import (
    get_admin_dashboard_stats,
    get_admin_menus,
    get_admin_permissions,
    get_admin_roles,
    get_dashboard,
    get_due_reviews,
    get_knowledge_cards,
)
from desktop_gui.api_client.education_api import list_questions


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


def to_number(value: Any) -> Optional[float]:
    if value is None or isinstance(value, bool):
        return None
    if isinstance(value, (int, float)):
        return float(value)
    if isinstance(value, str):
        text = value.strip().replace("%", "")
        if not text:
            return None
        try:
            return float(text)
        except Exception:
            return None
    return None


def display_count(value: Any) -> str:
    number = to_number(value)
    return "未返回" if number is None else str(int(number))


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
            "items", "records", "list", "data", "cards", "knowledge_cards",
            "reviews", "roles", "permissions", "menus", "courses", "classes", "questions",
        ):
            value = data.get(key)
            if isinstance(value, list):
                return value
        for value in data.values():
            found = extract_list(value)
            if found:
                return found
    return []


def get_role_count(stats: Any, role_name: str) -> Optional[int]:
    data = unwrap_data(stats)
    target = role_name.lower().strip()
    direct_keys = (
        f"{target}_count", f"{target}s_count", f"{target}_user_count",
        f"{target}_account_count", f"{target}_accounts",
    )
    number = to_number(deep_get(data, direct_keys, default=None))
    if number is not None:
        return int(number)
    if not isinstance(data, dict):
        return None
    for key in ("roles", "role_counts", "user_role_counts", "role_distribution", "account_role_counts"):
        role_data = data.get(key)
        if isinstance(role_data, dict):
            for name, count in role_data.items():
                if str(name).lower().strip() == target:
                    number = to_number(count)
                    return int(number) if number is not None else None
        if isinstance(role_data, list):
            for item in role_data:
                if not isinstance(item, dict):
                    continue
                name = item.get("role") or item.get("role_name") or item.get("name") or item.get("type")
                if str(name).lower().strip() == target:
                    count = item.get("count") or item.get("total") or item.get("num") or item.get("user_count")
                    number = to_number(count)
                    return int(number) if number is not None else None
    return None


def get_total_accounts(stats: Any) -> Optional[int]:
    data = unwrap_data(stats)
    number = to_number(deep_get(data, ("total_users", "user_count", "total_accounts"), default=None))
    if number is not None:
        return int(number)
    role_values = [get_role_count(stats, "student"), get_role_count(stats, "teacher"), get_role_count(stats, "admin")]
    if all(value is not None for value in role_values):
        return sum(role_values)
    return None


def normalize_percent(value: Any) -> Optional[float]:
    number = to_number(value)
    if number is None:
        return None
    if number <= 1:
        number *= 100
    return max(0.0, min(100.0, number))


def get_card_mastery(item: Any) -> Optional[float]:
    return normalize_percent(deep_get(item, (
        "mastery_percent", "mastery", "mastery_prob", "mastery_probability", "knowledge_mastery", "p_mastery", "score",
    )))


def get_card_attempts(item: Any) -> int:
    number = to_number(deep_get(item, ("attempts", "answer_count", "try_count", "total_answers", "practice_count"), default=0))
    return int(number) if number is not None else 0


def extract_total_answers(dashboard: Any, cards: list) -> int:
    number = to_number(deep_get(dashboard, (
        "total_answers", "answered_count", "answer_count", "practice_count", "total_practice", "total_attempts",
    )))
    if number is not None:
        return int(number)
    return sum(get_card_attempts(item) for item in cards)


def extract_avg_mastery(dashboard: Any, cards: list) -> Optional[float]:
    percent = normalize_percent(deep_get(dashboard, (
        "avg_mastery", "average_mastery", "mastery", "mastery_percent", "avg_mastery_percent",
    )))
    if percent is not None:
        return percent
    values = [get_card_mastery(item) for item in cards]
    values = [value for value in values if value is not None]
    return None if not values else sum(values) / len(values)


def extract_review_count(dashboard: Any, reviews_response: Any) -> int:
    number = to_number(deep_get(dashboard, ("review_count", "due_reviews", "due_review_count", "pending_reviews", "reviews_count")))
    if number is not None:
        return int(number)
    return len(extract_list(reviews_response))


def student_card_row(item: Any) -> list:
    if not isinstance(item, dict):
        return [safe_text(item), "暂无", "暂无", "暂无"]
    name = item.get("name") or item.get("knowledge_name") or item.get("title") or item.get("point_name")
    subject = item.get("subject") or item.get("course_name") or item.get("category")
    mastery = get_card_mastery(item)
    status = item.get("status") or item.get("state") or item.get("level") or item.get("learning_state")
    return [safe_text(name), safe_text(subject), "暂无" if mastery is None else f"{int(mastery)}%", safe_text(status)]


def generic_row(name: str, item_type: str, value: Any, note: str = "") -> list:
    return [safe_text(name), safe_text(item_type), safe_text(value), safe_text(note)]


def make_stat_frame(title_key: str, value_key: str, desc_key: str):
    return sg.Frame(
        "",
        [
            [sg.Text("", key=title_key, font=("Arial", 11), text_color="#666666", size=(18, 1))],
            [sg.Text("0", key=value_key, font=("Arial", 23, "bold"), text_color="#2B6CB0", size=(10, 1))],
            [sg.Text("", key=desc_key, font=("Arial", 10), text_color="#888888", size=(18, 1))],
        ],
        size=(205, 105),
        pad=(5, 5),
        relief=sg.RELIEF_SOLID,
    )


def make_dashboard_layout(role: str = "student"):
    return [
        [
            sg.Text("首页 Dashboard", key="-DASHBOARD_TITLE-", font=("Arial", 22, "bold"), text_color="#1F2937"),
            sg.Push(),
            sg.Button("刷新首页", key="-DASHBOARD_REFRESH-", button_color=("white", "#2B6CB0")),
        ],
        [sg.Text("", key="-DASHBOARD_SUBTITLE-", text_color="#666666", font=("Arial", 11))],
        [sg.HorizontalSeparator()],
        [
            make_stat_frame("-DASH_CARD_1_TITLE-", "-DASH_CARD_1_VALUE-", "-DASH_CARD_1_DESC-"),
            make_stat_frame("-DASH_CARD_2_TITLE-", "-DASH_CARD_2_VALUE-", "-DASH_CARD_2_DESC-"),
            make_stat_frame("-DASH_CARD_3_TITLE-", "-DASH_CARD_3_VALUE-", "-DASH_CARD_3_DESC-"),
            make_stat_frame("-DASH_CARD_4_TITLE-", "-DASH_CARD_4_VALUE-", "-DASH_CARD_4_DESC-"),
        ],
        [
            make_stat_frame("-DASH_CARD_5_TITLE-", "-DASH_CARD_5_VALUE-", "-DASH_CARD_5_DESC-"),
            make_stat_frame("-DASH_CARD_6_TITLE-", "-DASH_CARD_6_VALUE-", "-DASH_CARD_6_DESC-"),
            make_stat_frame("-DASH_CARD_7_TITLE-", "-DASH_CARD_7_VALUE-", "-DASH_CARD_7_DESC-"),
            make_stat_frame("-DASH_CARD_8_TITLE-", "-DASH_CARD_8_VALUE-", "-DASH_CARD_8_DESC-"),
        ],
        [
            sg.Frame(
                "数据明细",
                [[sg.Table(values=[], headings=["名称 / ID", "类型 / 学科", "数值 / Mastery", "说明 / 状态"], key="-DASHBOARD_MAIN_TABLE-", num_rows=10, auto_size_columns=False, col_widths=[28, 22, 18, 32], justification="left", enable_events=True, expand_x=True)]],
                expand_x=True,
                pad=(0, 10),
            )
        ],
        [
            sg.Frame(
                "接口返回摘要",
                [[sg.Multiline("", key="-DASHBOARD_RAW-", size=(96, 10), disabled=True, autoscroll=True, font=("Menlo", 10))]],
                expand_x=True,
            )
        ],
    ]


def update_stat_card(window: sg.Window, index: int, title: str, value: Any, desc: str):
    window[f"-DASH_CARD_{index}_TITLE-"].update(title)
    window[f"-DASH_CARD_{index}_VALUE-"].update(str(value))
    window[f"-DASH_CARD_{index}_DESC-"].update(desc)


def load_student_dashboard_data(user_id: int, token: str) -> dict:
    result = {"ok": True, "role": "student", "dashboard": None, "knowledge_cards": None, "reviews": None, "error": ""}
    try:
        result["dashboard"] = get_dashboard(user_id, token)
    except Exception as exc:
        result["ok"] = False
        result["error"] += f"GET /api/dashboard/{user_id} 调用失败：{exc}\n"
    try:
        result["knowledge_cards"] = get_knowledge_cards(user_id, token)
    except Exception as exc:
        result["ok"] = False
        result["error"] += f"GET /api/knowledge-cards/{user_id} 调用失败：{exc}\n"
    try:
        result["reviews"] = get_due_reviews(user_id, token)
    except Exception as exc:
        result["ok"] = False
        result["error"] += f"GET /api/education/reviews/{user_id}?due_only=true 调用失败：{exc}\n"
    return result


def load_admin_dashboard_data(token: str) -> dict:
    result = {"ok": True, "role": "admin", "stats": None, "roles_response": None, "permissions_response": None, "menus_response": None, "roles": [], "permissions": [], "menus": [], "error": ""}
    try:
        result["stats"] = get_admin_dashboard_stats(token)
    except Exception as exc:
        result["ok"] = False
        result["error"] += f"GET /api/admin/dashboard/stats 调用失败：{exc}\n"
    for name, func, response_key, list_key in (
        ("roles", get_admin_roles, "roles_response", "roles"),
        ("permissions", get_admin_permissions, "permissions_response", "permissions"),
        ("menus", get_admin_menus, "menus_response", "menus"),
    ):
        try:
            response = func(token)
            result[response_key] = response
            result[list_key] = extract_list(response)
        except Exception as exc:
            result["ok"] = False
            result["error"] += f"GET /api/admin/{name} 调用失败：{exc}\n"
    return result


def get_teacher_id(teacher_response: Any) -> Optional[int]:
    value = deep_get(teacher_response, ("teacher_id", "id"), default=None)
    number = to_number(value)
    return int(number) if number is not None else None


def load_teacher_dashboard_data(user_id: int, token: str) -> dict:
    result = {
        "ok": True,
        "role": "teacher",
        "teacher_response": None,
        "teacher_id": None,
        "courses_response": None,
        "classes_response": None,
        "questions_response": None,
        "courses": [],
        "classes": [],
        "questions": [],
        "error": "",
    }
    try:
        result["teacher_response"] = get_teacher_by_user(user_id, token)
        result["teacher_id"] = get_teacher_id(result["teacher_response"])
    except Exception as exc:
        result["ok"] = False
        result["error"] += f"GET /api/academic/teachers/by-user/{user_id} 调用失败：{exc}\n"

    teacher_id = result.get("teacher_id")
    try:
        if teacher_id is not None:
            result["courses_response"] = get_teacher_courses(teacher_id, token)
            result["courses"] = extract_list(result["courses_response"])
        else:
            result["error"] += "当前账号没有教师档案 teacher_id，无法统计负责课程。\n"
    except Exception as exc:
        result["ok"] = False
        result["error"] += f"GET /api/academic/teachers/{{teacher_id}}/courses 调用失败：{exc}\n"

    try:
        if teacher_id is not None:
            result["classes_response"] = list_classes(token=token, teacher_id=teacher_id)
            result["classes"] = extract_list(result["classes_response"])
        else:
            result["classes_response"] = None
    except Exception as exc:
        result["ok"] = False
        result["error"] += f"GET /api/academic/classes?teacher_id=... 调用失败：{exc}\n"

    try:
        result["questions_response"] = list_questions(token=token, include_answer=True)
        result["questions"] = extract_list(result["questions_response"])
    except Exception as exc:
        result["ok"] = False
        result["error"] += f"GET /api/education/questions 调用失败：{exc}\n"

    return result


def begin_load_dashboard(window: sg.Window, user_id: int, token: str, role: str = "student"):
    role = (role or "student").lower().strip()
    window["-STATUS-"].update("正在加载首页 Dashboard...")
    if role == "admin":
        window.perform_long_operation(lambda: load_admin_dashboard_data(token), "-DASHBOARD_LOADED-")
    elif role == "teacher":
        window.perform_long_operation(lambda: load_teacher_dashboard_data(user_id, token), "-DASHBOARD_LOADED-")
    else:
        window.perform_long_operation(lambda: load_student_dashboard_data(user_id, token), "-DASHBOARD_LOADED-")


def update_admin_dashboard_page(window: sg.Window, result: dict):
    stats = result.get("stats")
    roles = result.get("roles", [])
    permissions = result.get("permissions", [])
    menus = result.get("menus", [])
    total_accounts = get_total_accounts(stats)
    student_count = get_role_count(stats, "student")
    teacher_count = get_role_count(stats, "teacher")
    admin_count = get_role_count(stats, "admin")
    course_count = deep_get(stats, ("course_count", "courses_count", "total_courses"))
    class_count = deep_get(stats, ("class_count", "classes_count", "total_classes"))
    question_count = deep_get(stats, ("question_count", "questions_count", "total_questions"))
    window["-DASHBOARD_TITLE-"].update("管理员首页")
    window["-DASHBOARD_SUBTITLE-"].update("根据 /api/admin/dashboard/stats 的 roles 角色分布统计账号数量。")
    update_stat_card(window, 1, "账号总数", display_count(total_accounts), "stats.total_users")
    update_stat_card(window, 2, "学生账号", display_count(student_count), "stats.roles.student")
    update_stat_card(window, 3, "教师账号", display_count(teacher_count), "stats.roles.teacher")
    update_stat_card(window, 4, "管理员账号", display_count(admin_count), "stats.roles.admin")
    update_stat_card(window, 5, "课程数", display_count(course_count), "stats.course_count")
    update_stat_card(window, 6, "教学班数", display_count(class_count), "stats.class_count")
    update_stat_card(window, 7, "题目数", display_count(question_count), "stats.question_count")
    update_stat_card(window, 8, "角色定义", len(roles), "GET /api/admin/roles")
    rows = [
        generic_row("账号总数", "账号统计", display_count(total_accounts), "total_users"),
        generic_row("学生账号", "账号统计", display_count(student_count), "roles.student"),
        generic_row("教师账号", "账号统计", display_count(teacher_count), "roles.teacher"),
        generic_row("管理员账号", "账号统计", display_count(admin_count), "roles.admin"),
        generic_row("课程数", "业务统计", display_count(course_count), "course_count"),
        generic_row("教学班数", "业务统计", display_count(class_count), "class_count"),
        generic_row("题目数", "业务统计", display_count(question_count), "question_count"),
        generic_row("角色定义数", "权限体系", len(roles), "GET /api/admin/roles"),
        generic_row("权限定义数", "权限体系", len(permissions), "GET /api/admin/permissions"),
        generic_row("菜单定义数", "权限体系", len(menus), "GET /api/admin/menus"),
    ]
    window["-DASHBOARD_MAIN_TABLE-"].update(values=rows)
    raw = ""
    if result.get("error"):
        raw += "接口调用提示：\n" + result.get("error", "") + "\n"
    raw += "管理员首页提取结果：\n" + pretty_json({
        "total_accounts": display_count(total_accounts),
        "student_accounts": display_count(student_count),
        "teacher_accounts": display_count(teacher_count),
        "admin_accounts": display_count(admin_count),
        "course_count": display_count(course_count),
        "class_count": display_count(class_count),
        "question_count": display_count(question_count),
        "role_definition_count": len(roles),
        "permission_definition_count": len(permissions),
        "menu_definition_count": len(menus),
    })
    raw += "\n\nAdmin Stats 返回：\n" + pretty_json(stats)
    raw += "\n\nRoles 返回：\n" + pretty_json(result.get("roles_response"))
    raw += "\n\nPermissions 返回：\n" + pretty_json(result.get("permissions_response"))
    raw += "\n\nMenus 返回：\n" + pretty_json(result.get("menus_response"))
    window["-DASHBOARD_RAW-"].update(raw)
    window["-STATUS-"].update("管理员首页加载完成。" if result.get("ok") else "管理员首页部分接口失败，请查看详情。")


def update_teacher_dashboard_page(window: sg.Window, result: dict):
    teacher_id = result.get("teacher_id")
    courses = result.get("courses", [])
    classes = result.get("classes", [])
    questions = result.get("questions", [])
    open_classes = [item for item in classes if str(deep_get(item, ("status",), "")).lower() in ("open", "active")]
    student_capacity = sum(int(to_number(deep_get(item, ("current_count",), 0)) or 0) for item in classes)
    window["-DASHBOARD_TITLE-"].update("教师首页")
    window["-DASHBOARD_SUBTITLE-"].update("根据教师档案、教师课程、教学班和题库接口展示教师教学概览。")
    update_stat_card(window, 1, "负责教学班", len(classes), "GET /api/academic/classes")
    update_stat_card(window, 2, "负责课程", len(courses), "GET /api/academic/teachers/{id}/courses")
    update_stat_card(window, 3, "题库题目", len(questions), "GET /api/education/questions")
    update_stat_card(window, 4, "在读学生", student_capacity, "classes.current_count")
    update_stat_card(window, 5, "开放班级", len(open_classes), "open / active")
    update_stat_card(window, 6, "教师ID", "未绑定" if teacher_id is None else teacher_id, "teacher_id")
    update_stat_card(window, 7, "接口状态", "正常" if result.get("ok") else "部分失败", "api status")
    update_stat_card(window, 8, "角色", "teacher", "role")
    rows = []
    for item in classes:
        rows.append(generic_row(
            deep_get(item, ("class_name", "name"), "未命名教学班"),
            "教学班",
            f"已选 {safe_text(deep_get(item, ('current_count',), 0))}/{safe_text(deep_get(item, ('capacity',), '未知'))}",
            f"课程ID {safe_text(deep_get(item, ('course_id',), '未知'))} | {safe_text(deep_get(item, ('status',), '未知'))}",
        ))
    if not rows:
        rows.append(generic_row("暂无教学班", "教学概览", "0", "请先在教学班管理中创建教学班"))
    window["-DASHBOARD_MAIN_TABLE-"].update(values=rows[:50])
    raw = ""
    if result.get("error"):
        raw += "接口调用提示：\n" + result.get("error", "") + "\n"
    raw += "教师首页提取结果：\n" + pretty_json({
        "teacher_id": teacher_id,
        "course_count": len(courses),
        "class_count": len(classes),
        "question_count": len(questions),
        "student_count_in_classes": student_capacity,
        "open_class_count": len(open_classes),
    })
    raw += "\n\nTeacher 返回：\n" + pretty_json(result.get("teacher_response"))
    raw += "\n\nTeacher Courses 返回：\n" + pretty_json(result.get("courses_response"))
    raw += "\n\nClasses 返回：\n" + pretty_json(result.get("classes_response"))
    raw += "\n\nQuestions 返回：\n" + pretty_json(result.get("questions_response"))
    window["-DASHBOARD_RAW-"].update(raw)
    window["-STATUS-"].update("教师首页加载完成。" if result.get("ok") else "教师首页部分接口失败，请查看详情。")


def update_student_dashboard_page(window: sg.Window, result: dict):
    dashboard = result.get("dashboard")
    cards_response = result.get("knowledge_cards")
    reviews_response = result.get("reviews")
    cards = extract_list(cards_response)
    total_answers = extract_total_answers(dashboard, cards)
    avg_mastery = extract_avg_mastery(dashboard, cards)
    review_count = extract_review_count(dashboard, reviews_response)
    knowledge_count = len(cards)
    window["-DASHBOARD_TITLE-"].update("首页 Dashboard")
    window["-DASHBOARD_SUBTITLE-"].update("根据学习接口展示学生学习概览。")
    update_stat_card(window, 1, "累计答题", total_answers, "answered")
    update_stat_card(window, 2, "平均掌握度", "暂无" if avg_mastery is None else f"{int(avg_mastery)}%", "mastery")
    update_stat_card(window, 3, "待复习", review_count, "reviews")
    update_stat_card(window, 4, "知识点卡片", knowledge_count, "knowledge cards")
    update_stat_card(window, 5, "学习模式", "学生", "student")
    update_stat_card(window, 6, "接口状态", "正常" if result.get("ok") else "部分失败", "api status")
    update_stat_card(window, 7, "数据来源", "学习接口", "dashboard")
    update_stat_card(window, 8, "角色", "student", "role")
    window["-DASHBOARD_MAIN_TABLE-"].update(values=[student_card_row(item) for item in cards[:50]])
    raw_text = ""
    if result.get("error"):
        raw_text += "接口调用提示：\n" + result.get("error", "") + "\n"
    raw_text += "首页卡片提取结果：\n" + pretty_json({
        "total_answers": total_answers,
        "avg_mastery": None if avg_mastery is None else round(avg_mastery, 2),
        "review_count": review_count,
        "knowledge_count": knowledge_count,
    })
    raw_text += "\n\nDashboard 返回：\n" + pretty_json(dashboard)
    raw_text += "\n\nKnowledge Cards 返回：\n" + pretty_json(cards_response)
    raw_text += "\n\nDue Reviews 返回：\n" + pretty_json(reviews_response)
    window["-DASHBOARD_RAW-"].update(raw_text)
    window["-STATUS-"].update("学生首页 Dashboard 加载完成。" if result.get("ok") else "学生首页部分接口失败。")


def update_dashboard_page(window: sg.Window, result: dict):
    if not isinstance(result, dict):
        window["-STATUS-"].update("首页加载结果异常。")
        return
    role = result.get("role", "student")
    if role == "admin":
        update_admin_dashboard_page(window, result)
    elif role == "teacher":
        update_teacher_dashboard_page(window, result)
    else:
        update_student_dashboard_page(window, result)
