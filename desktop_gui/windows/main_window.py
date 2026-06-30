import traceback
from typing import Any, Optional

import PySimpleGUI as sg

from desktop_gui.api_client.auth_api import extract_user_info, get_me, logout
from desktop_gui.api_client.system_api import health_check
from desktop_gui.components.sidebar import make_sidebar, set_sidebar_active
from desktop_gui.config import BACKEND_BASE_URL
from desktop_gui.pages.dashboard_page import make_dashboard_layout, begin_load_dashboard, update_dashboard_page
from desktop_gui.pages.admin_page import (
    make_admin_layout,
    begin_load_admin,
    update_admin_page,
    fill_role_form,
    fill_permission_form,
    fill_menu_form,
    begin_admin_action,
    begin_load_role_permissions,
    update_role_permissions,
    apply_admin_action_result,
)
from desktop_gui.pages.course_page import (
    make_course_layout,
    begin_load_courses,
    update_course_page,
    show_available_detail,
    show_my_course_detail,
    show_teacher_course_detail,
    begin_enroll_selected_course,
    begin_drop_selected_course,
    begin_save_course_student_profile,
    begin_create_teacher_course,
    begin_update_teacher_course_status,
    apply_course_profile_save_result,
    apply_course_action_result,
)
from desktop_gui.pages.class_page import (
    make_class_layout,
    begin_load_classes,
    update_class_page,
    show_class_detail,
    begin_create_class,
    begin_update_class_status,
    begin_load_class_students,
    update_class_students,
    apply_class_action_result,
)
from desktop_gui.pages.question_page import (
    make_question_layout,
    begin_load_questions,
    begin_search_questions,
    update_question_page,
    show_question_detail as show_bank_question_detail,
    clear_question_form,
    begin_create_question,
    begin_update_question,
    begin_delete_question,
    apply_question_action_result,
)
from desktop_gui.pages.knowledge_page import (
    make_knowledge_layout,
    begin_load_knowledge,
    update_knowledge_page,
    get_selected_item,
    begin_load_knowledge_detail,
    update_knowledge_detail,
    begin_join_knowledge,
    update_join_result,
)
from desktop_gui.pages.practice_page import (
    make_practice_layout,
    prepare_practice_page,
    begin_load_practice_from_item,
    begin_load_practice_by_input,
    update_practice_loaded,
    render_current_question,
    goto_question,
    select_question_from_order,
    begin_next_recommended,
    update_next_recommended,
    begin_submit_current_answer,
    update_submit_result,
    update_analysis_result,
    begin_request_hint,
    update_hint_result,
    practice_state,
)
from desktop_gui.pages.review_page import (
    make_review_layout,
    begin_load_reviews,
    update_review_page,
    update_review_detail,
    get_selected_review_item,
    build_practice_item_from_review,
)
from desktop_gui.pages.report_page import make_report_layout, begin_load_report, update_report_page
from desktop_gui.pages.task_page import (
    make_task_layout,
    begin_load_tasks,
    update_task_page,
    show_bank_detail,
    show_release_detail,
    show_submission_detail,
    begin_create_bank_item,
    begin_update_bank_item,
    begin_delete_bank_item,
    begin_release_task,
    begin_update_release,
    begin_delete_release,
    begin_submit_selected_task,
    begin_grade_selected_submission,
    apply_task_action_result,
)
from desktop_gui.pages.exam_page import (
    make_exam_layout,
    begin_load_exams,
    update_exam_page,
    show_exam_detail,
    begin_create_exam,
    begin_update_exam,
    begin_delete_exam,
    begin_load_exam_questions,
    update_exam_questions,
    begin_add_exam_question,
    begin_remove_exam_question,
    begin_start_selected_exam,
    update_started_exam,
    show_question_detail as show_exam_question_detail,
    show_subject_bank_question_detail,
    save_current_answer,
    begin_submit_current_exam,
    begin_review_exam_submission,
    begin_load_submission_detail,
    update_submission_detail,
    apply_exam_action_result,
    show_submission_detail as show_exam_submission_detail,
    show_submission_answer_detail,
)
from desktop_gui.pages.profile_page import (
    make_profile_layout,
    begin_load_profile,
    update_profile_page,
    begin_save_basic_profile,
    begin_save_student_profile,
    begin_change_password,
    apply_profile_action_result,
)
from desktop_gui.session_store import clear_session, get_token, save_session
from desktop_gui.windows.auth_window import fail_popup, run_auth_window


APP_TITLE = "EduLoop 智慧教学辅助系统"
WINDOW_SIZE = (1380, 820)


#
PAGE_DASHBOARD = "-PAGE_DASHBOARD-"
PAGE_ADMIN = "-PAGE_ADMIN-"
PAGE_COURSE = "-PAGE_COURSE-"
PAGE_CLASS = "-PAGE_CLASS-"
PAGE_QUESTION = "-PAGE_QUESTION-"
PAGE_KNOWLEDGE = "-PAGE_KNOWLEDGE-"
PAGE_PRACTICE = "-PAGE_PRACTICE-"
PAGE_REVIEW = "-PAGE_REVIEW-"
PAGE_REPORT = "-PAGE_REPORT-"
PAGE_TASK = "-PAGE_TASK-"
PAGE_EXAM = "-PAGE_EXAM-"
PAGE_PROFILE = "-PAGE_PROFILE-"

#
PAGE_KEYS = (
    PAGE_DASHBOARD,
    PAGE_ADMIN,
    PAGE_COURSE,
    PAGE_CLASS,
    PAGE_QUESTION,
    PAGE_KNOWLEDGE,
    PAGE_PRACTICE,
    PAGE_REVIEW,
    PAGE_REPORT,
    PAGE_TASK,
    PAGE_EXAM,
    PAGE_PROFILE,
)


NAV_TO_PAGE = {
    "-NAV_DASHBOARD-": PAGE_DASHBOARD,
    "-NAV_ADMIN-": PAGE_ADMIN,
    "-NAV_COURSE-": PAGE_COURSE,
    "-NAV_CLASS-": PAGE_CLASS,
    "-NAV_QUESTION-": PAGE_QUESTION,
    "-NAV_KNOWLEDGE-": PAGE_KNOWLEDGE,
    "-NAV_PRACTICE-": PAGE_PRACTICE,
    "-NAV_REVIEW-": PAGE_REVIEW,
    "-NAV_REPORT-": PAGE_REPORT,
    "-NAV_TASK-": PAGE_TASK,
    "-NAV_EXAM-": PAGE_EXAM,
    "-NAV_PROFILE-": PAGE_PROFILE,
}

#角色页面
ROLE_PAGES = {
    "student": {
        PAGE_DASHBOARD,
        PAGE_COURSE,
        PAGE_KNOWLEDGE,
        PAGE_PRACTICE,
        PAGE_REVIEW,
        PAGE_REPORT,
        PAGE_TASK,
        PAGE_EXAM,
        PAGE_PROFILE,
    },
    "teacher": {
        PAGE_DASHBOARD,
        PAGE_COURSE,
        PAGE_CLASS,
        PAGE_QUESTION,
        PAGE_TASK,
        PAGE_EXAM,
        PAGE_PROFILE,
    },
    "admin": {
        PAGE_DASHBOARD,
        PAGE_ADMIN,
        PAGE_PROFILE,
    },
}


state = {
    "token": None,
    "user_info": {},
    "user_id": None,
    "active_page": PAGE_DASHBOARD,
}


#把数据解包
def unwrap_data(data: Any) -> Any:
    if isinstance(data, dict) and "data" in data:
        return data.get("data")
    return data


#提取用户ID
def extract_user_id(data: Any) -> Optional[int]:
    data = unwrap_data(data)

    if isinstance(data, dict):
        for key in ("user_id", "id", "uid"):
            value = data.get(key)
            if isinstance(value, int):
                return value
            if isinstance(value, str) and value.isdigit():
                return int(value)

        for value in data.values():
            found = extract_user_id(value)
            if found is not None:
                return found

    return None

#提取用户角色
def extract_role(data: Any) -> str:
    data = unwrap_data(data)

    if isinstance(data, dict):
        for key in ("role", "role_name", "user_role"):
            value = data.get(key)
            if value:
                return str(value).strip().lower()

        roles = data.get("roles")
        if isinstance(roles, list) and roles:
            first = roles[0]
            if isinstance(first, str):
                return first.strip().lower()
            if isinstance(first, dict):
                value = first.get("role") or first.get("role_name") or first.get("name")
                if value:
                    return str(value).strip().lower()

        for value in data.values():
            found = extract_role(value)
            if found:
                return found

    return ""

#获取当前用户角色
def get_current_role() -> str:
    role = extract_role(state.get("user_info") or {})
    return role if role in ROLE_PAGES else "student"


#根据角色判断是否可以进入页面
def can_enter_page(window: sg.Window, page_key: str) -> bool:
    role = get_current_role()
    if page_key in ROLE_PAGES.get(role, set()):
        return True

    window["-STATUS-"].update(f"当前角色是 {role}，不能进入该页面。")
    return False

#获取当前用户信息
def get_current_user(token: str) -> dict:
    me_result = get_me(token)
    user_info = extract_user_info(me_result)
    if not user_info:
        unwrapped = unwrap_data(me_result)
        user_info = unwrapped if isinstance(unwrapped, dict) else {}

    user_id = extract_user_id(user_info)
    if user_id is None:
        user_id = extract_user_id(me_result)

    if user_id is None:
        raise RuntimeError("无法从 /api/auth/me 返回结果中提取 user_id。")

    save_session(token, user_info)
    return {"user_id": user_id, "user_info": user_info, "raw": me_result}


#检查是否已登录
def require_login() -> bool:
    token = get_token()

    if not token:
        run_auth_window()
        token = get_token()

    if not token:
        return False

    try:
        info = get_current_user(token)
    except Exception as exc:
        clear_session()
        fail_popup(f"登录状态失效，请重新登录。\n{exc}")
        run_auth_window()
        token = get_token()
        if not token:
            return False
        info = get_current_user(token)

    state["token"] = token
    state["user_info"] = info.get("user_info", {})
    state["user_id"] = info.get("user_id")
    state["active_page"] = PAGE_DASHBOARD
    return True

#
def page(layout, key: str, visible: bool = False):
    return sg.pin(
        sg.Column(
            layout,
            key=key,
            visible=visible,
            size=(1130, 745),
            pad=(0, 0),
            vertical_alignment="top",
            scrollable=True,
            expand_x=True,
            expand_y=True,
        )
    )


#创建布局
def make_layout():
    sg.theme("LightBlue2")

    user_info = state.get("user_info") or {}
    username = user_info.get("username") or user_info.get("name") or "当前用户"
    role = get_current_role()
    user_id = state.get("user_id")

    top_bar = [
        [
            sg.Text(
                f"当前用户：{username}    角色：{role}    用户ID：{user_id}",
                font=("Arial", 12),
                text_color="#555555",
            ),
            sg.Push(),
            sg.Text(f"后端：{BACKEND_BASE_URL}", font=("Arial", 10), text_color="#777777"),
            sg.Button("后端自检", key="-HEALTH_CHECK-", button_color=("white", "#4A5568")),
            sg.Button("刷新当前页", key="-REFRESH_PAGE-"),
        ],
        [sg.HorizontalSeparator()],
    ]

    content = [
        [
            page(make_dashboard_layout(role=role), PAGE_DASHBOARD, visible=True),
            page(make_admin_layout(), PAGE_ADMIN),
            page(make_course_layout(), PAGE_COURSE),
            page(make_class_layout(), PAGE_CLASS),
            page(make_question_layout(), PAGE_QUESTION),
            page(make_knowledge_layout(), PAGE_KNOWLEDGE),
            page(make_practice_layout(), PAGE_PRACTICE),
            page(make_review_layout(), PAGE_REVIEW),
            page(make_report_layout(), PAGE_REPORT),
            page(make_task_layout(role=role), PAGE_TASK),
            page(make_exam_layout(role=role), PAGE_EXAM),
            page(make_profile_layout(role=role), PAGE_PROFILE),
        ]
    ]

    right_area = sg.Column(
        top_bar + content + [[sg.HorizontalSeparator()], [sg.Text("", key="-STATUS-", text_color="#666666")]],
        size=(1150, 800),
        pad=((12, 0), (8, 0)),
        vertical_alignment="top",
        expand_x=True,
        expand_y=True,
    )

    return [[make_sidebar(active_key="-NAV_DASHBOARD-", role=role), sg.VSeparator(), right_area]]

#
def force_redraw(window: sg.Window):
    window.refresh()
    try:
        window.TKroot.update_idletasks()
    except Exception:
        pass


def load_page_data(window: sg.Window, page_key: str):
    token = state["token"]
    user_id = state["user_id"]
    role = get_current_role()

    if page_key == PAGE_DASHBOARD:
        begin_load_dashboard(window, user_id, token, role=role)
    elif page_key == PAGE_ADMIN:
        begin_load_admin(window, token)
    elif page_key == PAGE_COURSE:
        begin_load_courses(window, token, user_id=user_id, role=role)
    elif page_key == PAGE_CLASS:
        begin_load_classes(window, user_id, token)
    elif page_key == PAGE_QUESTION:
        begin_load_questions(window, token)
    elif page_key == PAGE_KNOWLEDGE:
        begin_load_knowledge(window, user_id, token)
    elif page_key == PAGE_PRACTICE:
        prepare_practice_page(window)
    elif page_key == PAGE_REVIEW:
        begin_load_reviews(window, user_id, token, due_only=True)
    elif page_key == PAGE_REPORT:
        begin_load_report(window, user_id, token)
    elif page_key == PAGE_TASK:
        begin_load_tasks(window, token, user_id=user_id, role=role)
    elif page_key == PAGE_EXAM:
        begin_load_exams(window, token, status="published", role=role)
    elif page_key == PAGE_PROFILE:
        begin_load_profile(window, user_id, token, role=role)


def show_page(window: sg.Window, page_key: str):
    if not can_enter_page(window, page_key):
        return

    for key in PAGE_KEYS:
        if key in window.AllKeysDict:
            window[key].update(visible=False)

    window[page_key].update(visible=True)
    state["active_page"] = page_key

    for nav_key, target_page in NAV_TO_PAGE.items():
        if target_page == page_key:
            set_sidebar_active(window, nav_key, role=get_current_role())
            break

    window["-STATUS-"].update("")
    force_redraw(window)
    load_page_data(window, page_key)


def refresh_active_page(window: sg.Window):
    active = state.get("active_page", PAGE_DASHBOARD)
    if can_enter_page(window, active):
        load_page_data(window, active)


def get_exam_status(values: dict):
    status = values.get("-EXAM_STATUS-", "published")
    return None if status == "全部" else status


def handle_async_event(window: sg.Window, event: str, values: dict) -> bool:
    try:
        if event == "-DASHBOARD_LOADED-":
            update_dashboard_page(window, values[event])
            return True
        if event == "-ADMIN_LOADED-":
            update_admin_page(window, values[event])
            return True
        if event == "-ADMIN_ACTION_DONE-":
            apply_admin_action_result(window, values[event])
            begin_load_admin(window, state["token"])
            return True
        if event == "-ADMIN_ROLE_PERMISSIONS_LOADED-":
            update_role_permissions(window, values[event])
            return True
        if event == "-COURSE_LOADED-":
            update_course_page(window, values[event])
            return True
        if event in ("-COURSE_ENROLL_DONE-", "-COURSE_DROP_DONE-"):
            apply_course_action_result(window, values[event])
            begin_load_courses(window, state["token"], user_id=state["user_id"], role=get_current_role())
            return True
        if event == "-COURSE_STUDENT_PROFILE_DONE-":
            apply_course_profile_save_result(window, values[event])
            begin_load_courses(window, state["token"], user_id=state["user_id"], role=get_current_role())
            return True
        if event in ("-TEACHER_CREATE_COURSE_DONE-", "-TEACHER_UPDATE_COURSE_STATUS_DONE-"):
            apply_course_action_result(window, values[event])
            begin_load_courses(window, state["token"], user_id=state["user_id"], role=get_current_role())
            return True
        if event == "-CLASS_LOADED-":
            update_class_page(window, values[event])
            return True
        if event == "-CLASS_CREATE_DONE-":
            result = values[event]
            apply_class_action_result(window, result)
            if isinstance(result, dict) and result.get("ok"):
                begin_load_classes(window, state["user_id"], state["token"])
            return True
        if event == "-CLASS_UPDATE_STATUS_DONE-":
            result = values[event]
            apply_class_action_result(window, result)
            if isinstance(result, dict) and result.get("ok"):
                begin_load_classes(window, state["user_id"], state["token"])
            return True
        if event == "-CLASS_STUDENTS_LOADED-":
            update_class_students(window, values[event])
            return True
        if event == "-QUESTION_LOADED-":
            update_question_page(window, values[event])
            return True
        if event in ("-QUESTION_CREATE_DONE-", "-QUESTION_UPDATE_DONE-", "-QUESTION_DELETE_DONE-"):
            apply_question_action_result(window, values[event])
            begin_load_questions(window, state["token"])
            return True
        if event == "-KNOWLEDGE_LOADED-":
            update_knowledge_page(window, values[event])
            return True
        if event == "-KNOWLEDGE_DETAIL_LOADED-":
            update_knowledge_detail(window, values[event])
            return True
        if event == "-KNOWLEDGE_JOIN_DONE-":
            update_join_result(window, values[event])
            begin_load_knowledge(window, state["user_id"], state["token"])
            return True
        if event == "-PRACTICE_LOADED-":
            update_practice_loaded(window, values[event])
            return True
        if event == "-PRACTICE_NEXT_RECOMMENDED_DONE-":
            update_next_recommended(window, values[event])
            return True
        if event == "-PRACTICE_SUBMIT_DONE-":
            update_submit_result(window, values[event])
            return True
        if event == "-PRACTICE_ANALYSIS_DONE-":
            update_analysis_result(window, values[event])
            return True
        if event == "-PRACTICE_HINT_DONE-":
            update_hint_result(window, values[event])
            return True
        if event == "-REVIEW_LOADED-":
            update_review_page(window, values[event])
            return True
        if event == "-REPORT_LOADED-":
            update_report_page(window, values[event])
            return True
        if event == "-TASK_LOADED-":
            update_task_page(window, values[event])
            return True
        if event in (
            "-TASK_BANK_CREATE_DONE-",
            "-TASK_BANK_UPDATE_DONE-",
            "-TASK_BANK_DELETE_DONE-",
            "-TASK_RELEASE_CREATE_DONE-",
            "-TASK_RELEASE_UPDATE_DONE-",
            "-TASK_RELEASE_DELETE_DONE-",
            "-TASK_SUBMIT_DONE-",
            "-TASK_GRADE_DONE-",
        ):
            apply_task_action_result(window, values[event])
            begin_load_tasks(window, state["token"], user_id=state["user_id"], role=get_current_role())
            return True
        if event == "-EXAM_LOADED-":
            update_exam_page(window, values[event])
            return True
        if event == "-EXAM_START_DONE-":
            update_started_exam(window, values[event])
            return True
        if event == "-EXAM_QUESTIONS_LOADED-":
            update_exam_questions(window, values[event])
            return True
        if event == "-EXAM_SUBMISSION_DETAIL_LOADED-":
            update_submission_detail(window, values[event])
            return True
        if event in ("-EXAM_ADD_QUESTION_DONE-", "-EXAM_REMOVE_QUESTION_DONE-"):
            apply_exam_action_result(window, values[event])
            result = values[event]
            if isinstance(result, dict) and result.get("ok"):
                begin_load_exam_questions(window, state["token"], values)
            return True
        if event == "-EXAM_REVIEW_DONE-":
            apply_exam_action_result(window, values[event])
            # 老师批改后，刷新当前考试的学生提交列表，保证学生分数/评语立即更新。
            begin_load_exam_questions(window, state["token"], values)
            return True
        if event in (
            "-EXAM_CREATE_DONE-",
            "-EXAM_UPDATE_DONE-",
            "-EXAM_DELETE_DONE-",
            "-EXAM_SUBMIT_DONE-",
        ):
            apply_exam_action_result(window, values[event])
            begin_load_exams(window, state["token"], status=get_exam_status(values), role=get_current_role())
            return True
        if event == "-PROFILE_LOADED-":
            update_profile_page(window, values[event])
            return True
        if event in ("-PROFILE_SAVE_DONE-", "-STUDENT_SAVE_DONE-", "-PROFILE_PASSWORD_DONE-"):
            apply_profile_action_result(window, values[event])
            return True
        if event == "-HEALTH_CHECK_DONE-":
            window["-STATUS-"].update(f"后端服务正常：{values[event]}")
            return True
    except Exception:
        window["-STATUS-"].update("页面处理失败，请查看终端日志。")
        print(traceback.format_exc())
        return True

    return False


def handle_admin_event(window: sg.Window, event: str, values: dict) -> bool:
    admin_actions = {
        "-ADMIN_ROLE_CREATE-": "create_role",
        "-ADMIN_ROLE_UPDATE-": "update_role",
        "-ADMIN_ROLE_DELETE-": "delete_role",
        "-ADMIN_PERMISSION_CREATE-": "create_permission",
        "-ADMIN_PERMISSION_UPDATE-": "update_permission",
        "-ADMIN_PERMISSION_DELETE-": "delete_permission",
        "-ADMIN_MENU_CREATE-": "create_menu",
        "-ADMIN_MENU_UPDATE-": "update_menu",
        "-ADMIN_MENU_DELETE-": "delete_menu",
        "-ADMIN_ASSIGN_USER_ROLE-": "assign_user_role",
        "-ADMIN_ASSIGN_ROLE_PERMISSION-": "assign_role_permission",
        "-ADMIN_REMOVE_ROLE_PERMISSION-": "remove_role_permission",
        "-ADMIN_BIND_PERMISSION_MENU-": "bind_permission_menu",
        "-ADMIN_REMOVE_PERMISSION_MENU-": "remove_permission_menu",
    }

    if event == "-ADMIN_REFRESH-":
        begin_load_admin(window, state["token"])
        return True
    if event == "-ADMIN_ROLE_TABLE-":
        fill_role_form(window, values)
        return True
    if event == "-ADMIN_PERMISSION_TABLE-":
        fill_permission_form(window, values)
        return True
    if event == "-ADMIN_MENU_TABLE-":
        fill_menu_form(window, values)
        return True
    if event in admin_actions:
        begin_admin_action(window, state["token"], values, admin_actions[event])
        return True
    if event == "-ADMIN_VIEW_ROLE_PERMISSIONS-":
        begin_load_role_permissions(window, state["token"], values)
        return True
    return False


def handle_page_event(window: sg.Window, event: str, values: dict) -> bool:
    if handle_admin_event(window, event, values):
        return True

    if event == "-DASHBOARD_REFRESH-":
        begin_load_dashboard(window, state["user_id"], state["token"], role=get_current_role())
        return True

    if event == "-COURSE_REFRESH-":
        begin_load_courses(window, state["token"], user_id=state["user_id"], role=get_current_role())
        return True
    if event == "-COURSE_AVAILABLE_TABLE-":
        show_available_detail(window, values)
        return True
    if event == "-COURSE_MY_TABLE-":
        show_my_course_detail(window, values)
        return True
    if event == "-TEACHER_COURSE_TABLE-":
        show_teacher_course_detail(window, values)
        return True
    if event == "-COURSE_SAVE_STUDENT_PROFILE-":
        begin_save_course_student_profile(window, state["token"], values)
        return True
    if event == "-TEACHER_CREATE_COURSE-":
        begin_create_teacher_course(window, state["token"], values)
        return True
    if event == "-TEACHER_UPDATE_COURSE_STATUS-":
        begin_update_teacher_course_status(window, state["token"], values)
        return True
    if event == "-COURSE_ENROLL-":
        begin_enroll_selected_course(window, state["token"], values)
        return True
    if event == "-COURSE_DROP-":
        begin_drop_selected_course(window, state["token"], values)
        return True

    if event == "-CLASS_REFRESH-":
        begin_load_classes(window, state["user_id"], state["token"])
        return True
    if event == "-CLASS_SEARCH-":
        status = values.get("-CLASS_FILTER_STATUS-", "全部")
        status = None if status == "全部" else status
        semester = values.get("-CLASS_FILTER_SEMESTER-", "").strip() or None
        course_id_text = values.get("-CLASS_FILTER_COURSE_ID-", "").strip()
        course_id = int(course_id_text) if course_id_text.isdigit() else None
        begin_load_classes(window, state["user_id"], state["token"], status=status, semester=semester, course_id=course_id)
        return True
    if event in ("-CLASS_TABLE-", "-CLASS_DETAIL-"):
        show_class_detail(window, values)
        return True
    if event == "-CLASS_CREATE-":
        begin_create_class(window, state["token"], values)
        return True
    if event == "-CLASS_UPDATE_STATUS-":
        begin_update_class_status(window, state["token"], values)
        return True
    if event == "-CLASS_STUDENTS-":
        begin_load_class_students(window, state["token"], values)
        return True

    if event == "-QUESTION_REFRESH-":
        begin_load_questions(window, state["token"])
        return True
    if event == "-QUESTION_SEARCH-":
        begin_search_questions(window, state["token"], values)
        return True
    if event == "-QUESTION_CLEAR_FILTER-":
        begin_load_questions(window, state["token"])
        return True
    if event in ("-QUESTION_TABLE-", "-QUESTION_DETAIL-"):
        show_bank_question_detail(window, values)
        return True
    if event == "-QUESTION_CLEAR_FORM-":
        clear_question_form(window)
        return True
    if event == "-QUESTION_CREATE-":
        begin_create_question(window, state["token"], values)
        return True
    if event == "-QUESTION_UPDATE-":
        begin_update_question(window, state["token"], values)
        return True
    if event == "-QUESTION_DELETE-":
        begin_delete_question(window, state["token"], values)
        return True

    if event == "-KNOWLEDGE_REFRESH-":
        begin_load_knowledge(window, state["user_id"], state["token"], values)
        return True
    if event in ("-KNOWLEDGE_SEARCH_BTN-", "-KNOWLEDGE_SUBJECT-"):
        begin_load_knowledge(window, state["user_id"], state["token"], values)
        return True
    if event == "-KNOWLEDGE_CLEAR_SEARCH-":
        try:
            window["-KNOWLEDGE_SUBJECT-"].update(value="全部")
            window["-KNOWLEDGE_SEARCH-"].update("")
        except Exception:
            pass
        begin_load_knowledge(window, state["user_id"], state["token"])
        return True
    if event in ("-KNOWLEDGE_TABLE-", "-KNOWLEDGE_DETAIL-"):
        item = get_selected_item(values)
        if item:
            begin_load_knowledge_detail(window, state["user_id"], state["token"], item)
        else:
            window["-STATUS-"].update("请先选择一个知识点。")
        return True
    if event == "-KNOWLEDGE_JOIN-":
        item = get_selected_item(values)
        if item:
            begin_join_knowledge(window, state["user_id"], state["token"], item)
        else:
            window["-STATUS-"].update("请先选择一个知识点。")
        return True
    if event == "-KNOWLEDGE_START_PRACTICE-":
        item = get_selected_item(values)
        if item:
            show_page(window, PAGE_PRACTICE)
            begin_load_practice_from_item(window, state["user_id"], state["token"], item)
        else:
            window["-STATUS-"].update("请先选择一个知识点。")
        return True

    if event == "-PRACTICE_LOAD_BY_ID-":
        begin_load_practice_by_input(window, state["user_id"], state["token"], values)
        return True
    if event == "-PRACTICE_REFRESH-":
        if practice_state.get("knowledge_id"):
            begin_load_practice_by_input(window, state["user_id"], state["token"], {"-PRACTICE_KNOWLEDGE_ID-": str(practice_state.get("knowledge_id"))})
        else:
            prepare_practice_page(window)
        return True
    if event == "-PRACTICE_ORDER-":
        select_question_from_order(window, values)
        return True
    if event == "-PRACTICE_PREV-":
        goto_question(window, practice_state.get("current_index", 0) - 1)
        return True
    if event == "-PRACTICE_NEXT-":
        goto_question(window, practice_state.get("current_index", 0) + 1)
        return True
    if event == "-PRACTICE_RECOMMEND-":
        begin_next_recommended(window, state["user_id"], state["token"])
        return True
    if event == "-PRACTICE_SUBMIT-":
        begin_submit_current_answer(window, state["user_id"], state["token"], values)
        return True
    if event == "-PRACTICE_HINT-":
        begin_request_hint(window, state["user_id"], state["token"])
        return True

    if event in ("-REVIEW_REFRESH-", "-REVIEW_DUE_ONLY-"):
        begin_load_reviews(window, state["user_id"], state["token"], due_only=values.get("-REVIEW_DUE_ONLY-", True))
        return True
    if event in ("-REVIEW_TABLE-", "-REVIEW_DETAIL-"):
        update_review_detail(window, values)
        return True
    if event == "-REVIEW_START_PRACTICE-":
        item = get_selected_review_item(values)
        practice_item = build_practice_item_from_review(item) if item else None
        if practice_item:
            show_page(window, PAGE_PRACTICE)
            begin_load_practice_from_item(window, state["user_id"], state["token"], practice_item)
        else:
            window["-STATUS-"].update("请先选择一条有效复习记录。")
        return True

    if event == "-REPORT_REFRESH-":
        begin_load_report(window, state["user_id"], state["token"])
        return True

    if event == "-TASK_BANK_SEARCH-":
        course_id_text = values.get("-TASK_BANK_FILTER_COURSE_ID-", "").strip()
        course_id = int(course_id_text) if course_id_text.isdigit() else None
        begin_load_tasks(window, state["token"], user_id=state["user_id"], role=get_current_role(), course_id=course_id)
        return True
    if event == "-TASK_BANK_TABLE-":
        show_bank_detail(window, values)
        return True
    if event == "-TASK_BANK_CREATE-":
        begin_create_bank_item(window, state["token"], values)
        return True
    if event == "-TASK_BANK_UPDATE-":
        begin_update_bank_item(window, state["token"], values)
        return True
    if event == "-TASK_BANK_DELETE-":
        begin_delete_bank_item(window, state["token"], values)
        return True
    if event == "-TASK_RELEASE_CREATE-":
        begin_release_task(window, state["token"], values)
        return True
    if event == "-TASK_RELEASE_UPDATE-":
        begin_update_release(window, state["token"], values)
        return True
    if event == "-TASK_RELEASE_DELETE-":
        begin_delete_release(window, state["token"], values)
        return True
    if event == "-TASK_REFRESH-":
        begin_load_tasks(window, state["token"], user_id=state["user_id"], role=get_current_role())
        return True
    if event in ("-TASK_RELEASE_TABLE-", "-TASK_RELEASE_DETAIL-"):
        show_release_detail(window, values)
        return True
    if event == "-TASK_SUBMISSION_TABLE-":
        show_submission_detail(window, values)
        return True
    if event == "-TASK_SUBMIT-":
        begin_submit_selected_task(window, state["token"], values)
        return True
    if event == "-TASK_GRADE_SUBMIT-":
        begin_grade_selected_submission(window, state["token"], values)
        return True

    if event == "-EXAM_REFRESH-":
        begin_load_exams(window, state["token"], status=get_exam_status(values), role=get_current_role())
        return True
    if event == "-EXAM_CREATE-":
        begin_create_exam(window, state["token"], values)
        return True
    if event == "-EXAM_UPDATE-":
        begin_update_exam(window, state["token"], values)
        return True
    if event == "-EXAM_DELETE-":
        begin_delete_exam(window, state["token"], values)
        return True
    if event in ("-EXAM_LOAD_QUESTIONS-", "-EXAM_BANK_REFRESH-"):
        begin_load_exam_questions(window, state["token"], values)
        return True
    if event == "-EXAM_ADD_QUESTION-":
        begin_add_exam_question(window, state["token"], values)
        return True
    if event == "-EXAM_REMOVE_QUESTION-":
        begin_remove_exam_question(window, state["token"], values)
        return True
    if event == "-EXAM_REVIEW_SUBMIT-":
        begin_review_exam_submission(window, state["token"], values)
        return True
    if event == "-EXAM_TABLE-":
        show_exam_detail(window, values)
        if get_current_role() in ("teacher", "admin"):
            begin_load_exam_questions(window, state["token"], values)
        return True
    if event == "-EXAM_DETAIL-":
        show_exam_detail(window, values)
        if get_current_role() in ("teacher", "admin"):
            begin_load_exam_questions(window, state["token"], values)
        else:
            begin_start_selected_exam(window, state["token"], values)
        return True
    if event == "-EXAM_START-":
        begin_start_selected_exam(window, state["token"], values)
        return True
    if event == "-EXAM_QUESTION_TABLE-":
        show_exam_question_detail(window, values)
        return True
    if event == "-EXAM_BANK_QUESTION_TABLE-":
        show_subject_bank_question_detail(window, values)
        return True
    if event == "-EXAM_SAVE_ANSWER-":
        save_current_answer(window, values)
        return True
    if event == "-EXAM_SUBMIT-":
        begin_submit_current_exam(window, state["token"])
        return True
    if event in ("-EXAM_SUBMISSION_TABLE-", "-EXAM_MY_SUBMISSION_TABLE-"):
        show_exam_submission_detail(window, values)
        return True
    if event == "-EXAM_SUBMISSION_ANSWER_TABLE-":
        show_submission_answer_detail(window, values)
        return True
    if event in ("-EXAM_SUBMISSION_DETAIL-", "-EXAM_MY_SUBMISSION_DETAIL-"):
        begin_load_submission_detail(window, state["token"], values)
        return True

    if event == "-PROFILE_REFRESH-":
        begin_load_profile(window, state["user_id"], state["token"], role=get_current_role())
        return True
    if event == "-PROFILE_SAVE-":
        begin_save_basic_profile(window, state["user_id"], state["token"], values)
        return True
    if event == "-STUDENT_SAVE-":
        begin_save_student_profile(window, state["token"], values, role=get_current_role())
        return True
    if event == "-PROFILE_PASSWORD-":
        begin_change_password(window, state["token"], values)
        return True

    return False


def run_main_window():
    if not require_login():
        return

    window = sg.Window(
        APP_TITLE,
        make_layout(),
        size=WINDOW_SIZE,
        resizable=True,
        finalize=True,
    )

    begin_load_dashboard(window, state["user_id"], state["token"], role=get_current_role())

    while True:
        event, values = window.read()
        if event == sg.WINDOW_CLOSED:
            break

        if handle_async_event(window, event, values):
            continue

        if event in NAV_TO_PAGE:
            show_page(window, NAV_TO_PAGE[event])
            continue

        if handle_page_event(window, event, values):
            continue

        if event == "-HEALTH_CHECK-":
            window["-STATUS-"].update("正在检查后端服务健康状态...")
            window.perform_long_operation(lambda: health_check(), "-HEALTH_CHECK_DONE-")
            continue

        if event == "-REFRESH_PAGE-":
            refresh_active_page(window)
            continue

        if event == "-LOGOUT-":
            try:
                token = state.get("token")
                if token:
                    try:
                        logout(token)
                    except Exception:
                        pass
                clear_session()
                window.close()
                run_main_window()
                return
            except Exception as exc:
                fail_popup(f"退出登录失败：{exc}")

    window.close()


if __name__ == "__main__":
    run_main_window()
