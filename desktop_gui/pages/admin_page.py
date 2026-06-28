import csv
import json
import traceback
from datetime import datetime
from pathlib import Path
from typing import Any, Optional

import PySimpleGUI as sg

from desktop_gui.api_client.admin_api import (
    assign_role_to_user,
    delete_admin_user,
    get_admin_dashboard_stats,
    list_admin_users,
    list_roles,
    update_admin_user,
    update_admin_user_role,
    update_admin_user_status,
)


admin_state = {
    "accounts": [],
    "filtered_accounts": [],
    "roles": [],
    "selected_account": None,
    "last_result": {},
}


ROLE_OPTIONS = ["全部", "student", "teacher", "admin"]
STATUS_OPTIONS = ["active", "inactive", "deleted"]


def unwrap_data(data: Any) -> Any:
    if isinstance(data, dict) and "data" in data:
        return data.get("data")
    return data


def pretty_json(data: Any) -> str:
    try:
        return json.dumps(data, ensure_ascii=False, indent=2)
    except Exception:
        return str(data)


def safe_text(value: Any, default: str = "") -> str:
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
        for key in ("items", "records", "list", "users", "accounts", "roles", "data"):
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


def get_user_id(item: Any) -> Optional[int]:
    return to_int_or_none(deep_get(item, ("user_id", "id", "uid")))


def get_role_name(item: Any) -> str:
    role = deep_get(item, ("role", "role_name", "user_role", "roleName"), default="")
    return safe_text(role).lower()


def get_total_accounts(stats: Any) -> Optional[int]:
    value = deep_get(
        stats,
        ("user_count", "users_count", "total_users", "account_count", "accounts_count", "total_accounts"),
        default=None,
    )
    if isinstance(value, int):
        return value
    if isinstance(value, str) and value.isdigit():
        return int(value)
    return None


def normalize_account(item: dict) -> dict:
    student = item.get("student") if isinstance(item.get("student"), dict) else {}
    teacher = item.get("teacher") if isinstance(item.get("teacher"), dict) else {}
    role = get_role_name(item)

    number = item.get("number") or ""
    display_name = item.get("display_name") or ""
    profile_type = item.get("profile_type") or "account"
    extra = ""

    if role == "student" or student:
        number = number or student.get("student_no") or ""
        display_name = display_name or student.get("student_name") or ""
        extra = student.get("major") or student.get("class_name") or ""
        profile_type = "student" if student else profile_type
    if role == "teacher" or teacher:
        number = number or teacher.get("teacher_no") or ""
        display_name = display_name or teacher.get("teacher_name") or ""
        extra = teacher.get("department") or teacher.get("title") or ""
        profile_type = "teacher" if teacher else profile_type

    return {
        "user_id": get_user_id(item),
        "username": safe_text(item.get("username")),
        "email": safe_text(item.get("email")),
        "avatar": safe_text(item.get("avatar")),
        "role": role,
        "status": safe_text(item.get("status"), "未知"),
        "profile_type": profile_type,
        "number": safe_text(number),
        "display_name": safe_text(display_name) or safe_text(item.get("username")),
        "extra": safe_text(extra),
        "raw": item,
    }


def account_to_row(item: dict) -> list:
    return [
        safe_text(item.get("user_id")),
        safe_text(item.get("username")),
        safe_text(item.get("role")),
        safe_text(item.get("email")),
        safe_text(item.get("status"), "未知"),
        safe_text(item.get("profile_type")),
        safe_text(item.get("number")),
        safe_text(item.get("display_name")),
        safe_text(item.get("extra")),
    ]


def make_admin_layout():
    return [
        [
            sg.Text("账号管理", font=("Arial", 22, "bold"), text_color="#1F2937"),
            sg.Push(),
            sg.Button("刷新账号", key="-ADMIN_REFRESH-", button_color=("white", "#2B6CB0")),
        ],
        [
            sg.Text(
                "管理员端：真实读取 /api/admin/users，显示 username，并支持角色筛选、身份修改、删除/停用、导出名单。",
                text_color="#666666",
                font=("Arial", 11),
            )
        ],
        [sg.HorizontalSeparator()],
        [
            sg.Frame(
                "账号列表",
                [
                    [
                        sg.Text("角色筛选"),
                        sg.Combo(ROLE_OPTIONS, default_value="全部", key="-ADMIN_FILTER_ROLE-", size=(12, 1), readonly=True),
                        sg.Text("关键词"),
                        sg.Input("", key="-ADMIN_FILTER_KEYWORD-", size=(26, 1), tooltip="支持 username、email、姓名、编号"),
                        sg.Button("应用筛选", key="-ADMIN_VIEW_ROLE_PERMISSIONS-", button_color=("white", "#2B6CB0")),
                        sg.Button("导出当前名单", key="-ADMIN_BIND_PERMISSION_MENU-", button_color=("white", "#4A5568")),
                    ],
                    [
                        sg.Table(
                            values=[],
                            headings=["用户ID", "用户名", "角色", "邮箱", "状态", "档案", "编号", "姓名", "院系/专业"],
                            key="-ADMIN_ROLE_TABLE-",
                            num_rows=18,
                            auto_size_columns=False,
                            col_widths=[8, 18, 10, 24, 10, 10, 14, 14, 18],
                            justification="left",
                            enable_events=True,
                            expand_x=True,
                        )
                    ],
                ],
                expand_x=True,
            )
        ],
        [
            sg.Frame(
                "账号操作",
                [
                    [
                        sg.Text("用户ID", size=(8, 1)),
                        sg.Input("", key="-ADMIN_SELECTED_USER_ID-", size=(10, 1), disabled=True),
                        sg.Text("用户名"),
                        sg.Input("", key="-ADMIN_ACCOUNT_USERNAME-", size=(18, 1)),
                        sg.Text("邮箱"),
                        sg.Input("", key="-ADMIN_ACCOUNT_EMAIL-", size=(26, 1)),
                    ],
                    [
                        sg.Text("当前角色", size=(8, 1)),
                        sg.Input("", key="-ADMIN_CURRENT_ROLE-", size=(10, 1), disabled=True),
                        sg.Text("改为"),
                        sg.Combo(["student", "teacher", "admin"], key="-ADMIN_NEW_ROLE-", size=(12, 1), readonly=True),
                        sg.Button("修改身份", key="-ADMIN_ASSIGN_USER_ROLE-", button_color=("white", "#2F855A")),
                        sg.Text("状态"),
                        sg.Combo(STATUS_OPTIONS, default_value="active", key="-ADMIN_NEW_STATUS-", size=(12, 1), readonly=True),
                        sg.Button("更新状态", key="-ADMIN_PERMISSION_UPDATE-", button_color=("white", "#805AD5")),
                        sg.Button("删除账号", key="-ADMIN_ROLE_DELETE-", button_color=("white", "#B00020")),
                    ],
                    [
                        sg.Button("保存基础资料", key="-ADMIN_ROLE_UPDATE-", button_color=("white", "#2B6CB0")),
                        sg.Text("说明：删除账号调用 DELETE /api/admin/users/{user_id}，不是前端假删除。", text_color="#666666"),
                    ],
                ],
                expand_x=True,
                pad=(0, 8),
            )
        ],
        [
            sg.Frame(
                "接口返回 / 操作结果",
                [
                    [
                        sg.Multiline(
                            "",
                            key="-ADMIN_DETAIL_BOX-",
                            size=(110, 13),
                            disabled=True,
                            autoscroll=True,
                            font=("Menlo", 10),
                        )
                    ]
                ],
                expand_x=True,
            )
        ],
    ]


def load_admin_data(token: str) -> dict:
    result = {
        "ok": True,
        "stats": None,
        "accounts_response": None,
        "roles_response": None,
        "accounts": [],
        "roles": [],
        "error": "",
    }

    try:
        result["stats"] = get_admin_dashboard_stats(token)
    except Exception as exc:
        result["ok"] = False
        result["error"] += f"GET /api/admin/dashboard/stats 调用失败：{exc}\n"

    try:
        result["accounts_response"] = list_admin_users(token, include_deleted=True)
        result["accounts"] = [normalize_account(item) for item in extract_list(result["accounts_response"])]
    except Exception as exc:
        result["ok"] = False
        result["error"] += f"GET /api/admin/users 调用失败：{exc}\n"

    try:
        result["roles_response"] = list_roles(token)
        result["roles"] = extract_list(result["roles_response"])
    except Exception as exc:
        result["ok"] = False
        result["error"] += f"GET /api/admin/roles 调用失败：{exc}\n"

    return result


def begin_load_admin(window: sg.Window, token: str):
    window["-STATUS-"].update("正在加载账号管理...")
    window.perform_long_operation(lambda: load_admin_data(token), "-ADMIN_LOADED-")


def apply_account_filter(accounts: list, role_filter: str, keyword: str) -> list:
    role_filter = (role_filter or "全部").strip()
    keyword = (keyword or "").strip().lower()

    result = []
    for item in accounts:
        if role_filter != "全部" and item.get("role") != role_filter:
            continue
        if keyword:
            haystack = " ".join(str(item.get(key) or "") for key in (
                "user_id", "username", "email", "role", "status", "profile_type", "number", "display_name", "extra"
            )).lower()
            if keyword not in haystack:
                continue
        result.append(item)
    return result


def refresh_account_table(window: sg.Window, role_filter: str = "全部", keyword: str = ""):
    items = apply_account_filter(admin_state.get("accounts", []), role_filter, keyword)
    admin_state["filtered_accounts"] = items
    window["-ADMIN_ROLE_TABLE-"].update(values=[account_to_row(item) for item in items])
    return items


def update_admin_page(window: sg.Window, result: dict):
    if not isinstance(result, dict):
        window["-STATUS-"].update("账号管理加载结果异常。")
        return

    accounts = result.get("accounts", [])
    roles = result.get("roles", [])
    stats = result.get("stats")

    admin_state["accounts"] = accounts
    admin_state["filtered_accounts"] = accounts
    admin_state["roles"] = roles
    admin_state["last_result"] = result

    refresh_account_table(window, "全部", "")

    total_accounts = get_total_accounts(stats)
    role_counts = {}
    for item in accounts:
        role = item.get("role") or "unknown"
        role_counts[role] = role_counts.get(role, 0) + 1

    raw = ""
    if result.get("error"):
        raw += "接口调用提示：\n" + result.get("error", "") + "\n"

    raw += "账号管理提取结果：\n"
    raw += pretty_json({
        "account_rows": len(accounts),
        "total_users_from_stats": total_accounts,
        "role_counts_from_accounts": role_counts,
        "role_definitions": len(roles),
    })
    raw += "\n\nStats 返回：\n" + pretty_json(result.get("stats"))
    raw += "\n\nAdmin Users 返回：\n" + pretty_json(result.get("accounts_response"))
    raw += "\n\nRoles 返回：\n" + pretty_json(result.get("roles_response"))
    raw += "\n\n说明：当前页面不再调用 /api/auth/info/{user_id}，username 来自 GET /api/admin/users。"

    window["-ADMIN_DETAIL_BOX-"].update(raw)
    if result.get("ok"):
        window["-STATUS-"].update("账号管理加载完成。")
    else:
        window["-STATUS-"].update("账号管理部分接口失败，请查看详情。")


def get_selected_account(values: dict) -> Optional[dict]:
    selected = values.get("-ADMIN_ROLE_TABLE-")
    if not isinstance(selected, list) or not selected:
        return None
    index = selected[0]
    items = admin_state.get("filtered_accounts", [])
    if 0 <= index < len(items):
        return items[index]
    return None


def fill_role_form(window: sg.Window, values: dict):
    item = get_selected_account(values)
    if not item:
        return
    admin_state["selected_account"] = item
    user_id = item.get("user_id")
    role = item.get("role") or "student"
    status = item.get("status") or "active"

    window["-ADMIN_SELECTED_USER_ID-"].update("" if user_id is None else str(user_id))
    window["-ADMIN_ACCOUNT_USERNAME-"].update(safe_text(item.get("username")))
    window["-ADMIN_ACCOUNT_EMAIL-"].update(safe_text(item.get("email")))
    window["-ADMIN_CURRENT_ROLE-"].update(role)
    window["-ADMIN_NEW_ROLE-"].update(role if role in ("student", "teacher", "admin") else "student")
    window["-ADMIN_NEW_STATUS-"].update(status if status in STATUS_OPTIONS else "active")
    window["-ADMIN_DETAIL_BOX-"].update("账号详情：\n\n" + pretty_json(item))
    window["-STATUS-"].update("已选择账号。")


# 兼容 main_window 旧事件入口，这两个在账号管理简化页不使用。
def fill_permission_form(window: sg.Window, values: dict):
    return


def fill_menu_form(window: sg.Window, values: dict):
    return


def get_selected_user_id(values: dict) -> Optional[int]:
    user_id = to_int_or_none(values.get("-ADMIN_SELECTED_USER_ID-"))
    if user_id is not None:
        return user_id
    item = get_selected_account(values)
    return item.get("user_id") if item else None


def admin_action(token: str, values: dict, action_name: str) -> dict:
    try:
        user_id = get_selected_user_id(values)
        if user_id is None:
            return {"ok": False, "message": "请先选择一个账号。"}

        if action_name == "assign_user_role":
            new_role = values.get("-ADMIN_NEW_ROLE-", "").strip()
            if not new_role:
                return {"ok": False, "message": "请选择要修改成的角色。"}
            data = update_admin_user_role(token, user_id, new_role)
            return {"ok": True, "message": f"用户 {user_id} 身份已修改为 {new_role}。", "data": data}

        if action_name == "update_role":
            username = values.get("-ADMIN_ACCOUNT_USERNAME-", "").strip() or None
            email = values.get("-ADMIN_ACCOUNT_EMAIL-", "").strip() or None
            data = update_admin_user(token, user_id, username=username, email=email)
            return {"ok": True, "message": f"用户 {user_id} 基础资料已保存。", "data": data}

        if action_name == "update_permission":
            status = values.get("-ADMIN_NEW_STATUS-", "active")
            data = update_admin_user_status(token, user_id, status)
            return {"ok": True, "message": f"用户 {user_id} 状态已更新为 {status}。", "data": data}

        if action_name == "delete_role":
            data = delete_admin_user(token, user_id)
            return {"ok": True, "message": f"用户 {user_id} 已删除。", "data": data}

        # 兼容旧事件，不再用于账号管理。
        if action_name in {
            "create_role", "delete_permission", "create_permission", "create_menu", "update_menu", "delete_menu",
            "assign_role_permission", "remove_role_permission", "remove_permission_menu",
        }:
            return {"ok": False, "message": "账号管理简化页不再使用该操作。"}

        return {"ok": False, "message": "未知账号操作。"}

    except Exception as exc:
        return {"ok": False, "message": str(exc), "traceback": traceback.format_exc()}


def begin_admin_action(window: sg.Window, token: str, values: dict, action_name: str):
    if action_name == "bind_permission_menu":
        export_accounts(window, values)
        return
    window["-STATUS-"].update("正在执行账号操作...")
    window.perform_long_operation(lambda: admin_action(token, values, action_name), "-ADMIN_ACTION_DONE-")


def filter_accounts_action(values: dict) -> dict:
    role_filter = values.get("-ADMIN_FILTER_ROLE-", "全部")
    keyword = values.get("-ADMIN_FILTER_KEYWORD-", "")
    items = apply_account_filter(admin_state.get("accounts", []), role_filter, keyword)
    return {"ok": True, "items": items, "message": f"筛选完成，共 {len(items)} 条。"}


def begin_load_role_permissions(window: sg.Window, token: str, values: dict):
    # 复用旧 main_window 事件入口：现在这个按钮表示“应用筛选”。
    window.perform_long_operation(lambda: filter_accounts_action(values), "-ADMIN_ROLE_PERMISSIONS_LOADED-")


def update_role_permissions(window: sg.Window, result: dict):
    if not isinstance(result, dict):
        window["-STATUS-"].update("筛选结果异常。")
        return
    if not result.get("ok"):
        window["-STATUS-"].update(result.get("message", "筛选失败。"))
        return
    items = result.get("items", [])
    admin_state["filtered_accounts"] = items
    window["-ADMIN_ROLE_TABLE-"].update(values=[account_to_row(item) for item in items])
    window["-ADMIN_DETAIL_BOX-"].update(result.get("message", "筛选完成。") + "\n\n当前筛选结果：\n" + pretty_json(items))
    window["-STATUS-"].update(result.get("message", "筛选完成。"))


def export_accounts(window: sg.Window, values: dict):
    """
    导出当前筛选后的账号名单。

    不再弹出文件保存框，避免 macOS / PySimpleGUI 文件对话框不稳定导致点击无反应。
    直接写入项目目录下 exports/admin_accounts_时间戳.csv。
    """
    try:
        role_filter = values.get("-ADMIN_FILTER_ROLE-", "全部")
        keyword = values.get("-ADMIN_FILTER_KEYWORD-", "")

        items = admin_state.get("filtered_accounts") or []
        if not items:
            items = apply_account_filter(admin_state.get("accounts", []), role_filter, keyword)

        # 确保导出内容和当前筛选条件一致。
        items = apply_account_filter(admin_state.get("accounts", []), role_filter, keyword)
        admin_state["filtered_accounts"] = items
        window["-ADMIN_ROLE_TABLE-"].update(values=[account_to_row(item) for item in items])

        project_root = Path.cwd()
        export_dir = project_root / "exports"
        export_dir.mkdir(parents=True, exist_ok=True)

        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        role_part = "all" if role_filter == "全部" else role_filter
        out_path = export_dir / f"admin_accounts_{role_part}_{timestamp}.csv"

        headers = [
            "user_id",
            "username",
            "role",
            "email",
            "status",
            "profile_type",
            "number",
            "display_name",
            "extra",
        ]

        with out_path.open("w", newline="", encoding="utf-8-sig") as f:
            writer = csv.writer(f)
            writer.writerow(headers)
            for item in items:
                writer.writerow(account_to_row(item))

        window["-ADMIN_DETAIL_BOX-"].update(
            "导出成功。\n"
            f"导出路径：{out_path}\n"
            f"导出数量：{len(items)}\n"
            f"角色筛选：{role_filter}\n"
            f"关键词：{keyword or '无'}\n\n"
            "CSV 使用 utf-8-sig 编码，Excel/WPS 可直接打开。"
        )
        window["-STATUS-"].update(f"账号名单导出成功：{out_path}")

    except Exception as exc:
        window["-ADMIN_DETAIL_BOX-"].update(str(exc) + "\n\n" + traceback.format_exc())
        window["-STATUS-"].update("账号名单导出失败。")


def apply_admin_action_result(window: sg.Window, result: dict):
    if not isinstance(result, dict):
        window["-STATUS-"].update("操作结果异常。")
        return
    if result.get("ok"):
        window["-STATUS-"].update(result.get("message", "操作成功。"))
        window["-ADMIN_DETAIL_BOX-"].update(result.get("message", "操作成功。") + "\n\n接口返回：\n" + pretty_json(result.get("data")))
    else:
        text = result.get("message", "操作失败。")
        if result.get("traceback"):
            text += "\n\n" + result.get("traceback")
        window["-STATUS-"].update(result.get("message", "操作失败。"))
        window["-ADMIN_DETAIL_BOX-"].update(text)
