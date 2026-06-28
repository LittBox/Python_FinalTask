import json
import traceback
from typing import Any, Optional

import PySimpleGUI as sg

from desktop_gui.api_client.academic_api import (
    create_teacher,
    get_teacher_by_user,
    update_teacher,
)
from desktop_gui.api_client.user_api import (
    change_password,
    get_my_student_info,
    get_profile,
    update_my_student_info,
    update_profile,
)


def unwrap_data(data: Any) -> Any:
    if isinstance(data, dict) and "data" in data:
        return data.get("data")
    return data


def pretty_json(data: Any) -> str:
    try:
        return json.dumps(data, ensure_ascii=False, indent=2)
    except Exception:
        return str(data)


def deep_get(data: Any, keys: tuple, default: str = "") -> str:
    data = unwrap_data(data)

    if isinstance(data, dict):
        for key in keys:
            value = data.get(key)
            if value is not None:
                return str(value)

        for value in data.values():
            found = deep_get(value, keys, default="")
            if found:
                return found

    if isinstance(data, list):
        for item in data:
            found = deep_get(item, keys, default="")
            if found:
                return found

    return default


def to_int_or_none(value: Any) -> Optional[int]:
    if isinstance(value, int):
        return value
    if isinstance(value, str) and value.strip().isdigit():
        return int(value.strip())
    return None


def make_labeled_input(label: str, key: str, size=(32, 1), password: bool = False):
    return [
        sg.Text(label, size=(12, 1), font=("Arial", 12)),
        sg.Input(
            "",
            key=key,
            size=size,
            font=("Arial", 12),
            password_char="*" if password else "",
        ),
    ]


def make_role_profile_frame(role: str):
    role = (role or "student").lower().strip()
    visible = role in ("student", "teacher")

    return sg.Frame(
        "角色档案",
        [
            [
                sg.Input("", key="-PROFILE_USER_ID-", visible=False),
                sg.Input("", key="-ROLE_PROFILE_ID-", visible=False),
                sg.Input("", key="-ROLE_PROFILE_KIND-", visible=False),
            ],
            [
                sg.Text("", key="-ROLE_PROFILE_HINT-", font=("Arial", 11, "bold"), text_color="#2B6CB0"),
            ],
            [
                sg.Text("编号", key="-ROLE_NO_LABEL-", size=(12, 1), font=("Arial", 12)),
                sg.Input("", key="-ROLE_NO-", size=(32, 1), font=("Arial", 12)),
            ],
            [
                sg.Text("姓名", key="-ROLE_NAME_LABEL-", size=(12, 1), font=("Arial", 12)),
                sg.Input("", key="-ROLE_NAME-", size=(32, 1), font=("Arial", 12)),
            ],
            [
                sg.Text("专业", key="-ROLE_EXTRA1_LABEL-", size=(12, 1), font=("Arial", 12)),
                sg.Input("", key="-ROLE_EXTRA1-", size=(32, 1), font=("Arial", 12)),
            ],
            [
                sg.Text("年级", key="-ROLE_EXTRA2_LABEL-", size=(12, 1), font=("Arial", 12)),
                sg.Input("", key="-ROLE_EXTRA2-", size=(32, 1), font=("Arial", 12)),
            ],
            [
                sg.pin(
                    sg.Column(
                        [[
                            sg.Text("班级", key="-ROLE_EXTRA3_LABEL-", size=(12, 1), font=("Arial", 12)),
                            sg.Input("", key="-ROLE_EXTRA3-", size=(32, 1), font=("Arial", 12)),
                        ]],
                        key="-ROLE_EXTRA3_ROW-",
                        pad=(0, 0),
                        visible=role == "student",
                    )
                ),
            ],
            [
                sg.Text("", size=(12, 1)),
                sg.Button("保存角色档案", key="-STUDENT_SAVE-", button_color=("white", "#2F855A")),
            ],
        ],
        key="-PROFILE_ROLE_FRAME-",
        size=(500, 285),
        pad=(10, 8),
        visible=visible,
    )


def make_profile_layout(role: str = "student"):
    return [
        [
            sg.Text("个人中心", font=("Arial", 22, "bold"), text_color="#1F2937"),
            sg.Push(),
            sg.Button("刷新资料", key="-PROFILE_REFRESH-", button_color=("white", "#2B6CB0")),
        ],
        [
            sg.Text(
                "student 需要补全学生档案；teacher 需要补全教师档案；admin 只维护基础资料。",
                text_color="#666666",
                font=("Arial", 11),
            )
        ],
        [
            sg.Text("当前个人中心模式：", font=("Arial", 12, "bold")),
            sg.Text("", key="-PROFILE_ROLE_MODE-", text_color="#2B6CB0", font=("Arial", 12, "bold")),
        ],
        [sg.HorizontalSeparator()],
        [
            sg.Frame(
                "基础资料",
                [
                    make_labeled_input("用户名", "-PROFILE_USERNAME-"),
                    make_labeled_input("邮箱", "-PROFILE_EMAIL-"),
                    make_labeled_input("头像 URL", "-PROFILE_AVATAR-"),
                    [
                        sg.Text("", size=(12, 1)),
                        sg.Button("保存基础资料", key="-PROFILE_SAVE-", button_color=("white", "#2F855A")),
                    ],
                ],
                size=(440, 185),
                pad=(0, 8),
            ),
            make_role_profile_frame(role),
        ],
        [
            sg.Frame(
                "修改密码",
                [
                    make_labeled_input("原密码", "-PROFILE_OLD_PASSWORD-", password=True),
                    make_labeled_input("新密码", "-PROFILE_NEW_PASSWORD-", password=True),
                    make_labeled_input("确认新密码", "-PROFILE_NEW_PASSWORD2-", password=True),
                    [
                        sg.Text("", size=(12, 1)),
                        sg.Button("修改密码", key="-PROFILE_PASSWORD-", button_color=("white", "#B00020")),
                    ],
                ],
                size=(440, 185),
                pad=(0, 8),
            ),
            sg.Frame(
                "接口返回",
                [
                    [
                        sg.Multiline(
                            "",
                            key="-PROFILE_RAW-",
                            size=(60, 9),
                            disabled=True,
                            autoscroll=True,
                            font=("Menlo", 10),
                        )
                    ]
                ],
                size=(500, 185),
                pad=(10, 8),
            ),
        ],
    ]


def load_profile_data(user_id: int, token: str, role: str = "student") -> dict:
    role = (role or "").lower().strip()

    result = {
        "ok": True,
        "role": role,
        "user_id": user_id,
        "profile": None,
        "student": None,
        "teacher": None,
        "error": "",
        "role_message": "",
    }

    try:
        result["profile"] = get_profile(user_id, token)
    except Exception as exc:
        result["ok"] = False
        result["error"] += f"GET /api/user/profile/{user_id} 调用失败：{exc}\n"

    if role == "student":
        try:
            result["student"] = get_my_student_info(token)
        except Exception as exc:
            result["role_message"] = (
                "当前 student 账号还没有学生档案，需补全学生档案后才能正常选课、查看学习信息。"
            )
            result["error"] += f"GET /api/roles/students/me 调用失败：{exc}\n"

    elif role == "teacher":
        try:
            result["teacher"] = get_teacher_by_user(user_id, token)
            if not get_teacher_id(result["teacher"]):
                result["role_message"] = "当前 teacher 账号还没有教师档案，请先补全教师编号、姓名、院系和职称。"
        except Exception as exc:
            result["teacher"] = None
            result["role_message"] = "当前 teacher 账号还没有教师档案，请先补全教师编号、姓名、院系和职称。"
            result["error"] += f"GET /api/academic/teachers/by-user/{user_id} 调用提示：{exc}\n"

    else:
        result["role_message"] = "admin 不需要学生/教师档案。"

    return result


def get_teacher_id(data: Any) -> Optional[int]:
    value = deep_get(data, ("teacher_id", "id"), default="")
    return to_int_or_none(value)


def get_student_id(data: Any) -> Optional[int]:
    value = deep_get(data, ("student_id", "id"), default="")
    return to_int_or_none(value)


def begin_load_profile(window: sg.Window, user_id: int, token: str, role: str = "student"):
    window["-STATUS-"].update("正在加载个人中心...")
    window.perform_long_operation(
        lambda: load_profile_data(user_id, token, role),
        "-PROFILE_LOADED-",
    )


def configure_role_frame(window: sg.Window, role: str, result: dict):
    role = (role or "").lower().strip()
    user_id = result.get("user_id")
    window["-PROFILE_USER_ID-"].update(str(user_id or ""))
    window["-ROLE_PROFILE_KIND-"].update(role)

    show_role_frame = role in ("student", "teacher")
    try:
        window["-PROFILE_ROLE_FRAME-"].update(visible=show_role_frame)
    except Exception:
        pass

    if role == "student":
        student = result.get("student")
        window["-ROLE_PROFILE_ID-"].update("" if get_student_id(student) is None else str(get_student_id(student)))
        window["-ROLE_PROFILE_HINT-"].update(result.get("role_message") or "学生档案：用于选课、学习进度和刷题记录。")
        window["-ROLE_NO_LABEL-"].update("学号")
        window["-ROLE_NAME_LABEL-"].update("姓名")
        window["-ROLE_EXTRA1_LABEL-"].update("专业")
        window["-ROLE_EXTRA2_LABEL-"].update("年级")
        window["-ROLE_EXTRA3_LABEL-"].update("班级")
        try:
            window["-ROLE_EXTRA3_ROW-"].update(visible=True)
        except Exception:
            pass
        window["-ROLE_NO-"].update(deep_get(student, ("student_no", "stu_no")))
        window["-ROLE_NAME-"].update(deep_get(student, ("student_name", "name")))
        window["-ROLE_EXTRA1-"].update(deep_get(student, ("major",)))
        window["-ROLE_EXTRA2-"].update(deep_get(student, ("grade",)))
        window["-ROLE_EXTRA3-"].update(deep_get(student, ("class_name", "class")))
        window["-STUDENT_SAVE-"].update("保存学生档案")
        return

    if role == "teacher":
        teacher = result.get("teacher")
        teacher_id = get_teacher_id(teacher)
        window["-ROLE_PROFILE_ID-"].update("" if teacher_id is None else str(teacher_id))
        window["-ROLE_PROFILE_HINT-"].update(result.get("role_message") or "教师档案：补全后才能创建课程、教学班、发布作业和考试。")
        window["-ROLE_NO_LABEL-"].update("教师编号")
        window["-ROLE_NAME_LABEL-"].update("教师姓名")
        window["-ROLE_EXTRA1_LABEL-"].update("院系")
        window["-ROLE_EXTRA2_LABEL-"].update("职称")
        try:
            window["-ROLE_EXTRA3_ROW-"].update(visible=False)
        except Exception:
            pass
        window["-ROLE_NO-"].update(deep_get(teacher, ("teacher_no",)))
        window["-ROLE_NAME-"].update(deep_get(teacher, ("teacher_name", "name")))
        window["-ROLE_EXTRA1-"].update(deep_get(teacher, ("department",)))
        window["-ROLE_EXTRA2-"].update(deep_get(teacher, ("title",)))
        window["-ROLE_EXTRA3-"].update("")
        window["-STUDENT_SAVE-"].update("保存教师档案")
        return

    for key in ("-ROLE_NO-", "-ROLE_NAME-", "-ROLE_EXTRA1-", "-ROLE_EXTRA2-", "-ROLE_EXTRA3-", "-ROLE_PROFILE_ID-"):
        try:
            window[key].update("")
        except Exception:
            pass


def update_profile_page(window: sg.Window, result: dict):
    role = result.get("role", "student")
    profile = result.get("profile")

    window["-PROFILE_ROLE_MODE-"].update(f"{role} 个人资料")
    window["-PROFILE_USERNAME-"].update(deep_get(profile, ("username", "name")))
    window["-PROFILE_EMAIL-"].update(deep_get(profile, ("email",)))
    window["-PROFILE_AVATAR-"].update(deep_get(profile, ("avatar", "avatar_url")))

    configure_role_frame(window, role, result)

    raw = ""
    if result.get("role_message"):
        raw += "角色档案提示：\n" + result.get("role_message", "") + "\n\n"

    if result.get("error"):
        raw += "接口调用提示：\n" + result.get("error", "") + "\n"

    raw += "Profile 返回：\n" + pretty_json(profile)

    if role == "student":
        raw += "\n\nStudent 返回：\n" + pretty_json(result.get("student"))
    elif role == "teacher":
        raw += "\n\nTeacher 返回：\n" + pretty_json(result.get("teacher"))
    else:
        raw += "\n\n角色档案返回：\nadmin 不需要学生/教师档案。"

    window["-PROFILE_RAW-"].update(raw)
    window["-STATUS-"].update("个人中心加载完成。" if result.get("ok") else "个人中心部分接口失败，请查看详情。")


def save_basic_profile(user_id: int, token: str, values: dict) -> dict:
    try:
        username = values.get("-PROFILE_USERNAME-", "").strip()
        email = values.get("-PROFILE_EMAIL-", "").strip()
        avatar = values.get("-PROFILE_AVATAR-", "").strip()
        data = update_profile(
            user_id=user_id,
            token=token,
            username=username or None,
            email=email or None,
            avatar=avatar or None,
        )
        return {"ok": True, "message": "基础资料保存成功。", "data": data}
    except Exception as exc:
        return {"ok": False, "message": str(exc), "traceback": traceback.format_exc()}


def begin_save_basic_profile(window: sg.Window, user_id: int, token: str, values: dict):
    window["-STATUS-"].update("正在保存基础资料...")
    window.perform_long_operation(
        lambda: save_basic_profile(user_id, token, values),
        "-PROFILE_SAVE_DONE-",
    )


def save_student_profile_action(token: str, values: dict) -> dict:
    payload = {
        "student_no": values.get("-ROLE_NO-", "").strip() or None,
        "student_name": values.get("-ROLE_NAME-", "").strip() or None,
        "major": values.get("-ROLE_EXTRA1-", "").strip() or None,
        "class_name": values.get("-ROLE_EXTRA3-", "").strip() or None,
    }

    grade_text = values.get("-ROLE_EXTRA2-", "").strip()
    if grade_text:
        if not grade_text.isdigit():
            return {"ok": False, "message": "年级必须是数字。"}
        payload["grade"] = int(grade_text)
    else:
        payload["grade"] = None

    if not payload["student_no"]:
        return {"ok": False, "message": "学号不能为空。"}
    if not payload["student_name"]:
        return {"ok": False, "message": "姓名不能为空。"}

    data = update_my_student_info(token, payload)
    return {"ok": True, "message": "学生档案保存成功。", "payload": payload, "data": data}


def save_teacher_profile_action(token: str, values: dict) -> dict:
    user_id = to_int_or_none(values.get("-PROFILE_USER_ID-", ""))
    teacher_id = to_int_or_none(values.get("-ROLE_PROFILE_ID-", ""))
    teacher_no = values.get("-ROLE_NO-", "").strip()
    teacher_name = values.get("-ROLE_NAME-", "").strip()
    department = values.get("-ROLE_EXTRA1-", "").strip()
    title = values.get("-ROLE_EXTRA2-", "").strip()

    if user_id is None:
        return {"ok": False, "message": "无法获取当前 user_id，不能创建教师档案。"}
    if not teacher_no:
        return {"ok": False, "message": "教师编号不能为空。"}
    if not teacher_name:
        return {"ok": False, "message": "教师姓名不能为空。"}

    if teacher_id is None:
        data = create_teacher(
            token=token,
            user_id=user_id,
            teacher_no=teacher_no,
            teacher_name=teacher_name,
            department=department or None,
            title=title or None,
        )
        return {
            "ok": True,
            "message": "教师档案创建成功。刷新页面后即可使用课程、教学班、作业和考试管理功能。",
            "payload": {
                "user_id": user_id,
                "teacher_no": teacher_no,
                "teacher_name": teacher_name,
                "department": department or None,
                "title": title or None,
            },
            "data": data,
        }

    payload = {
        "teacher_no": teacher_no,
        "teacher_name": teacher_name,
        "department": department or None,
        "title": title or None,
    }
    data = update_teacher(token=token, teacher_id=teacher_id, payload=payload)
    return {
        "ok": True,
        "message": "教师档案更新成功。",
        "payload": payload,
        "data": data,
    }


def save_student_profile(token: str, values: dict, role: str = "student") -> dict:
    role = (role or "").lower().strip()
    try:
        if role == "student":
            return save_student_profile_action(token, values)
        if role == "teacher":
            return save_teacher_profile_action(token, values)
        return {"ok": False, "message": f"当前角色是 {role}，不需要保存学生/教师档案。"}
    except Exception as exc:
        return {"ok": False, "message": str(exc), "traceback": traceback.format_exc()}


def begin_save_student_profile(window: sg.Window, token: str, values: dict, role: str = "student"):
    role = (role or "").lower().strip()
    action_text = "教师档案" if role == "teacher" else "学生档案"
    window["-STATUS-"].update(f"正在保存{action_text}...")
    window.perform_long_operation(
        lambda: save_student_profile(token, values, role),
        "-STUDENT_SAVE_DONE-",
    )


def do_change_password(token: str, values: dict) -> dict:
    try:
        old_password = values.get("-PROFILE_OLD_PASSWORD-", "").strip()
        new_password = values.get("-PROFILE_NEW_PASSWORD-", "").strip()
        new_password2 = values.get("-PROFILE_NEW_PASSWORD2-", "").strip()

        if not old_password or not new_password:
            return {"ok": False, "message": "原密码和新密码不能为空。"}
        if new_password != new_password2:
            return {"ok": False, "message": "两次输入的新密码不一致。"}

        data = change_password(old_password, new_password, token)
        return {"ok": True, "message": "密码修改成功。", "data": data}
    except Exception as exc:
        return {"ok": False, "message": str(exc), "traceback": traceback.format_exc()}


def begin_change_password(window: sg.Window, token: str, values: dict):
    window["-STATUS-"].update("正在修改密码...")
    window.perform_long_operation(
        lambda: do_change_password(token, values),
        "-PROFILE_PASSWORD_DONE-",
    )


def apply_profile_action_result(window: sg.Window, result: dict):
    if not isinstance(result, dict):
        window["-STATUS-"].update("操作结果异常。")
        return

    if result.get("ok"):
        text = result.get("message", "操作成功。")
        if result.get("payload") is not None:
            text += "\n\n提交 payload：\n" + pretty_json(result.get("payload"))
        text += "\n\n接口返回：\n" + pretty_json(result.get("data"))
        window["-STATUS-"].update(result.get("message", "操作成功。"))
        window["-PROFILE_RAW-"].update(text)
    else:
        window["-STATUS-"].update(result.get("message", "操作失败。"))
        text = result.get("message", "操作失败。")
        if result.get("traceback"):
            text += "\n\n" + result.get("traceback")
        window["-PROFILE_RAW-"].update(text)
