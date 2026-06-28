import traceback
from typing import Optional
import json

import PySimpleGUI as sg

from desktop_gui.api_client.auth_api import (
    extract_token,
    extract_user_info,
    get_me,
    login,
    logout,
    pretty_json,
    register,
)
from desktop_gui.config import APP_TITLE, BACKEND_BASE_URL, WINDOW_SIZE
from desktop_gui.session_store import clear_session, get_token, save_session


ROLE_OPTIONS = ["不指定", "student", "teacher", "admin"]
REGISTER_ROLE_OPTIONS = ["student", "teacher", "admin"]


def center_row(*elements):
    """生成水平居中的一行。"""
    return [sg.Push(), *elements, sg.Push()]


def make_layout():
    sg.theme("LightBlue2")

    login_tab = [
        [sg.Text("")],
        center_row(
            sg.Text("用户名", size=(8, 1), font=("Arial", 13)),
            sg.Input("", key="-LOGIN_USERNAME-", size=(34, 1), font=("Arial", 13)),
        ),
        center_row(
            sg.Text("密码", size=(8, 1), font=("Arial", 13)),
            sg.Input("", key="-LOGIN_PWD-", size=(34, 1), font=("Arial", 13), password_char="*"),
        ),
        center_row(
            sg.Text("角色", size=(8, 1), font=("Arial", 13)),
            sg.Combo(
                ROLE_OPTIONS,
                default_value="student",
                key="-LOGIN_ROLE-",
                readonly=True,
                size=(32, 1),
                font=("Arial", 13),
            ),
        ),
        [sg.Text("")],
        center_row(
            sg.Button("登录", key="-LOGIN-", size=(12, 2), button_color=("white", "#2B6CB0")),
            sg.Button("查看当前用户", key="-ME-", size=(12, 2)),
            sg.Button("退出登录", key="-LOGOUT-", size=(12, 2)),
        ),
        center_row(
            sg.Text(
                "说明：role 不为空时，后端会校验登录角色是否匹配。",
                text_color="#666666",
                font=("Arial", 11),
            )
        ),
    ]

    register_tab = [
        [sg.Text("")],
        center_row(
            sg.Text("用户名", size=(8, 1), font=("Arial", 13)),
            sg.Input("", key="-REG_USERNAME-", size=(34, 1), font=("Arial", 13)),
        ),
        center_row(
            sg.Text("密码", size=(8, 1), font=("Arial", 13)),
            sg.Input("", key="-REG_PWD-", size=(34, 1), font=("Arial", 13), password_char="*"),
        ),
        center_row(
            sg.Text("确认密码", size=(8, 1), font=("Arial", 13)),
            sg.Input("", key="-REG_PWD2-", size=(34, 1), font=("Arial", 13), password_char="*"),
        ),
        center_row(
            sg.Text("角色", size=(8, 1), font=("Arial", 13)),
            sg.Combo(
                REGISTER_ROLE_OPTIONS,
                default_value="student",
                key="-REG_ROLE-",
                readonly=True,
                size=(32, 1),
                font=("Arial", 13),
            ),
        ),
        center_row(
            sg.Text("邮箱", size=(8, 1), font=("Arial", 13)),
            sg.Input("", key="-REG_EMAIL-", size=(34, 1), font=("Arial", 13)),
        ),
        center_row(
            sg.Text("头像 URL", size=(8, 1), font=("Arial", 13)),
            sg.Input("", key="-REG_AVATAR-", size=(34, 1), font=("Arial", 13)),
        ),
        [sg.Text("")],
        center_row(
            sg.Button("注册", key="-REGISTER-", size=(12, 2), button_color=("white", "#2F855A")),
        ),
        center_row(
            sg.Text(
                "说明：注册接口最少需要 username 和 pwd；role 默认 student。",
                text_color="#666666",
                font=("Arial", 11),
            )
        ),
    ]

    session_tab = [
        center_row(sg.Text("当前 Token", font=("Arial", 12, "bold"))),
        center_row(sg.Multiline("", key="-TOKEN_BOX-", size=(74, 4), disabled=False)),
        center_row(sg.Text("接口返回 / 用户信息", font=("Arial", 12, "bold"))),
        center_row(sg.Multiline("", key="-OUTPUT-", size=(74, 13), disabled=False, autoscroll=True)),
    ]

    auth_card = [
        [
            sg.Text(
                "用户登录 / 注册",
                font=("Arial", 24, "bold"),
                text_color="#2B6CB0",
                justification="center",
                expand_x=True,
            )
        ],
        [
            sg.Text(
                "请登录或注册账号，登录成功后系统会保存 token。",
                font=("Arial", 12),
                text_color="#666666",
                justification="center",
                expand_x=True,
            )
        ],
        [sg.Text("")],
        [
            sg.TabGroup(
                [
                    [
                        sg.Tab("登录", login_tab, element_justification="center"),
                        sg.Tab("注册", register_tab, element_justification="center"),
                        sg.Tab("登录状态", session_tab, element_justification="center"),
                    ]
                ],
                key="-AUTH_TAB_GROUP-",
                size=(700, 360),
            )
        ],
        [sg.HorizontalSeparator()],
        center_row(
            sg.Button("清空输出", key="-CLEAR-", size=(12, 1)),
            sg.Button("关闭", key="-CLOSE-", size=(12, 1)),
        ),
    ]

    layout = [
        [
            sg.Text("EduLoop 智慧教学辅助系统", font=("Arial", 20, "bold")),
        ],
        [sg.Text("Python PySimpleGUI 鉴权页", font=("Arial", 12))],
        [sg.Text(f"后端地址：{BACKEND_BASE_URL}", text_color="#555555")],
        [sg.HorizontalSeparator()],
        [sg.VPush()],
        [
            sg.Push(),
            sg.Column(
                auth_card,
                key="-AUTH_CARD-",
                size=(760, 500),
                vertical_alignment="center",
                pad=(0, 0),
            ),
            sg.Push(),
        ],
        [sg.VPush()],
    ]

    return layout


def refresh_token_box(window: sg.Window):
    token = get_token()
    window["-TOKEN_BOX-"].update(token or "")


def show_output(window: sg.Window, title: str, data):
    window["-OUTPUT-"].update(f"{title}\n\n{pretty_json(data)}")


def show_error(window: sg.Window, title: str, exc: Exception):
    text = (
        f"{title}\n\n"
        f"错误信息：{exc}\n\n"
        "排查建议：\n"
        "1. 确认 FastAPI 后端已经启动；\n"
        "2. 确认后端地址是 http://127.0.0.1:8000；\n"
        "3. 确认数据库中存在该用户；\n"
        "4. 确认用户名、密码、角色是否正确；\n"
        "5. 如果访问 /api/auth/me，请确认已经成功登录并保存 token。\n\n"
        "详细错误：\n"
        f"{traceback.format_exc()}"
    )
    window["-OUTPUT-"].update(text)


def run_auth_window() -> Optional[dict]:
    window = sg.Window(
        APP_TITLE,
        make_layout(),
        size=WINDOW_SIZE,
        resizable=True,
        finalize=True,
    )

    refresh_token_box(window)

    session_user = None

    while True:
        event, values = window.read()

        if event in (sg.WINDOW_CLOSED, "-CLOSE-"):
            break

        if event == "-CLEAR-":
            window["-OUTPUT-"].update("")
            continue

        if event == "-LOGIN-":
            username = values.get("-LOGIN_USERNAME-", "").strip()
            pwd = values.get("-LOGIN_PWD-", "").strip()
            role = values.get("-LOGIN_ROLE-", "student")

            if not username or not pwd:
                fail_popup("请填写用户名和密码。")
                continue

            try:
                result = login(username=username, pwd=pwd, role=role)
                token = extract_token(result)

                if token:
                    user_info = {}
                    try:
                        me_result = get_me(token)
                        user_info = extract_user_info(me_result)
                    except Exception:
                        user_info = {}

                    save_session(token, user_info)
                    session_user = user_info
                    refresh_token_box(window)
                    show_output(window, "登录成功，已保存 token。接口返回如下：", result)
                    success_popup("登录成功。")
                    break
                else:
                    show_output(
                        window,
                        "登录接口已返回，但没有从响应中提取到 token。请查看后端实际返回字段：",
                        result,
                    )
                    fail_popup("登录接口有返回，但未识别到 token。请看登录状态页输出。")

            except Exception as exc:
                fail_popup(get_friendly_error_message(exc, "登录失败，请检查账号、密码或角色。"))
                show_error(window, "登录失败。", exc)

        if event == "-REGISTER-":
            username = values.get("-REG_USERNAME-", "").strip()
            pwd = values.get("-REG_PWD-", "").strip()
            pwd2 = values.get("-REG_PWD2-", "").strip()
            role = values.get("-REG_ROLE-", "student")
            email = values.get("-REG_EMAIL-", "").strip()
            avatar = values.get("-REG_AVATAR-", "").strip()

            if not username or not pwd:
                fail_popup("注册至少需要填写用户名和密码。")
                continue

            if pwd != pwd2:
                fail_popup("两次输入的密码不一致。")
                continue

            try:
                result = register(
                    username=username,
                    pwd=pwd,
                    role=role,
                    email=email or None,
                    avatar=avatar or None,
                )
                show_output(window, "注册接口调用成功。接口返回如下：", result)
                success_popup("注册完成，请切换到登录页登录。")

            except Exception as exc:
                fail_popup(get_friendly_error_message(exc, "注册失败，请检查用户名、密码或角色。"))
                show_error(window, "注册失败。", exc)

        if event == "-ME-":
            token = get_token()
            if not token:
                fail_popup("当前没有 token，请先登录。")
                continue

            try:
                result = get_me(token)
                session_user = extract_user_info(result)
                save_session(token, session_user)
                show_output(window, "当前登录用户信息：", result)

            except Exception as exc:
                fail_popup(get_friendly_error_message(exc, "获取当前用户失败，请重新登录。"))
                show_error(window, "获取当前用户失败。", exc)

        if event == "-LOGOUT-":
            token = get_token()

            try:
                if token:
                    result = logout(token)
                else:
                    result = {"message": "本地没有 token，仅清理本地登录状态。"}

                clear_session()
                session_user = None
                refresh_token_box(window)
                show_output(window, "已退出登录，本地 token 已清理。接口返回如下：", result)
                success_popup("已退出登录。")

            except Exception as exc:
                clear_session()
                session_user = None
                refresh_token_box(window)
                fail_popup(get_friendly_error_message(exc, "退出登录失败，请稍后重试。"))
                show_error(window, "退出登录失败。", exc)

    window.close()
    return session_user


def success_popup(message: str):
    layout = [
        [sg.VPush()],
        [
            sg.Push(),
            sg.Text(
                message,
                font=("Arial", 16),
                justification="center",
            ),
            sg.Push(),
        ],
        [
            sg.Push(),
            sg.Button("确定", key="-OK-", size=(10, 1)),
            sg.Push(),
        ],
        [sg.VPush()],
    ]

    popup = sg.Window(
        "提示",
        layout,
        size=(460, 260),
        modal=True,
        keep_on_top=True,
        finalize=True,
    )

    while True:
        event, _ = popup.read()
        if event in (sg.WINDOW_CLOSED, "-OK-"):
            break

    popup.close()


def fail_popup(message: str):
    layout = [
        [sg.VPush()],
        [
            sg.Push(),
            sg.Text(
                message,
                font=("Arial", 16),
                text_color="#B00020",
                justification="center",
            ),
            sg.Push(),
        ],
        [
            sg.Push(),
            sg.Button("确定", key="-OK-", size=(10, 1), button_color=("white", "#B00020")),
            sg.Push(),
        ],
        [sg.VPush()],
    ]

    popup = sg.Window(
        "错误提示",
        layout,
        size=(460, 260),
        modal=True,
        keep_on_top=True,
        finalize=True,
    )

    while True:
        event, _ = popup.read()
        if event in (sg.WINDOW_CLOSED, "-OK-"):
            break

    popup.close()


def get_friendly_error_message(exc: Exception, default_message: str = "操作失败，请稍后重试。") -> str:
    """
    将后端接口错误转换成用户能看懂的提示语。
    """
    error_text = str(exc)

    if "Invalid username or password" in error_text:
        return "用户名、密码或角色不正确，请重新输入。"

    if "HTTP 401" in error_text:
        return "登录状态无效或账号信息错误，请重新登录。"

    if "HTTP 403" in error_text:
        return "当前账号没有权限执行该操作。"

    if "HTTP 422" in error_text:
        return "提交的信息格式不正确，请检查输入内容。"

    if "HTTP 500" in error_text:
        return "后端服务异常，请检查服务器日志。"

    if "无法连接后端服务" in error_text or "Connection refused" in error_text:
        return "无法连接后端服务，请先启动 FastAPI 后端。"

    try:
        start = error_text.find("{")
        if start != -1:
            json_text = error_text[start:]
            data = json.loads(json_text)
            message = data.get("message") or data.get("detail")
            if message:
                return str(message)
    except Exception:
        pass

    return default_message


if __name__ == "__main__":
    run_auth_window()
