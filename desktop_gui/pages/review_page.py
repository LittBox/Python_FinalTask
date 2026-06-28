import json
import traceback
from typing import Any, Optional

import PySimpleGUI as sg

from desktop_gui.api_client.education_api import get_reviews


review_state = {
    "items": [],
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


def normalize_mastery(value: Any) -> Optional[float]:
    if value is None:
        return None

    try:
        number = float(value)
    except Exception:
        return None

    if number > 1:
        number = number / 100.0

    return max(0.0, min(1.0, number))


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
            "reviews",
            "review_items",
            "items",
            "records",
            "list",
            "schedules",
            "data",
        ):
            value = data.get(key)
            if isinstance(value, list):
                return value

        for value in data.values():
            found = extract_list(value)
            if found:
                return found

    return []


def get_knowledge_id(item: Any) -> Optional[int]:
    item = unwrap_data(item)

    if isinstance(item, dict):
        for key in ("knowledge_id", "id", "point_id"):
            value = item.get(key)
            if isinstance(value, int):
                return value
            if isinstance(value, str) and value.isdigit():
                return int(value)

        for value in item.values():
            found = get_knowledge_id(value)
            if found is not None:
                return found

    return None


def get_knowledge_name(item: Any) -> str:
    item = unwrap_data(item)

    if isinstance(item, dict):
        for key in ("knowledge_name", "name", "title", "point_name"):
            value = item.get(key)
            if value:
                return str(value)

        for value in item.values():
            found = get_knowledge_name(value)
            if found:
                return found

    return ""


def review_to_row(item: dict) -> list:
    knowledge_id = get_knowledge_id(item)
    name = get_knowledge_name(item)

    mastery_value = deep_get(
        item,
        (
            "mastery",
            "mastery_prob",
            "knowledge_mastery",
            "p_mastery",
            "score",
        ),
    )
    mastery = normalize_mastery(mastery_value)
    mastery_text = "暂无" if mastery is None else f"{int(mastery * 100)}%"

    next_review_at = deep_get(
        item,
        (
            "next_review_at",
            "next_review_time",
            "review_at",
            "due_at",
        ),
        default="暂无",
    )

    is_due = deep_get(
        item,
        (
            "is_due",
            "due",
            "need_review",
        ),
        default="暂无",
    )

    overdue_days = deep_get(
        item,
        (
            "overdue_days",
            "days_overdue",
        ),
        default="暂无",
    )

    repetition = deep_get(
        item,
        (
            "repetition",
            "repetitions",
            "review_count",
            "attempts",
        ),
        default="暂无",
    )

    return [
        safe_text(knowledge_id),
        safe_text(name),
        mastery_text,
        safe_text(next_review_at),
        safe_text(is_due),
        safe_text(overdue_days),
        safe_text(repetition),
    ]


def make_review_layout():
    return [
        [
            sg.Text("复习计划", font=("Arial", 22, "bold"), text_color="#1F2937"),
            sg.Push(),
            sg.Checkbox("只看待复习", key="-REVIEW_DUE_ONLY-", default=True, enable_events=True),
            sg.Button("刷新复习计划", key="-REVIEW_REFRESH-", button_color=("white", "#2B6CB0")),
        ],
        [
            sg.Text(
                "根据 /api/education/reviews/{user_id} 展示复习计划，可跳转到智能刷题页。",
                text_color="#666666",
                font=("Arial", 11),
            )
        ],
        [sg.HorizontalSeparator()],
        [
            sg.Table(
                values=[],
                headings=["知识点ID", "知识点", "Mastery", "下次复习时间", "是否到期", "逾期天数", "复习次数"],
                key="-REVIEW_TABLE-",
                num_rows=16,
                auto_size_columns=False,
                col_widths=[10, 24, 10, 22, 10, 10, 10],
                justification="left",
                enable_events=True,
                expand_x=True,
            )
        ],
        [
            sg.Button("查看详情", key="-REVIEW_DETAIL-", button_color=("white", "#2B6CB0")),
            sg.Button("开始复习该知识点", key="-REVIEW_START_PRACTICE-", button_color=("white", "#805AD5")),
        ],
        [
            sg.Frame(
                "复习详情 / 接口返回",
                [
                    [
                        sg.Multiline(
                            "",
                            key="-REVIEW_DETAIL_BOX-",
                            size=(94, 14),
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


def load_review_data(user_id: int, token: str, due_only: bool = True) -> dict:
    result = {
        "ok": True,
        "response": None,
        "items": [],
        "error": "",
    }

    try:
        response = get_reviews(
            user_id=user_id,
            token=token,
            due_only=due_only,
        )
        items = extract_list(response)

        result["response"] = response
        result["items"] = items

    except Exception as exc:
        result["ok"] = False
        result["error"] = str(exc)
        result["traceback"] = traceback.format_exc()

    return result


def begin_load_reviews(window: sg.Window, user_id: int, token: str, due_only: bool = True):
    window["-STATUS-"].update("正在加载复习计划...")
    window.perform_long_operation(
        lambda: load_review_data(user_id, token, due_only),
        "-REVIEW_LOADED-",
    )


def update_review_page(window: sg.Window, result: dict):
    if not isinstance(result, dict):
        window["-STATUS-"].update("复习计划加载结果异常。")
        return

    if not result.get("ok"):
        window["-STATUS-"].update(f"复习计划加载失败：{result.get('error', '')}")
        window["-REVIEW_DETAIL_BOX-"].update(result.get("traceback", result.get("error", "")))
        return

    items = result.get("items", [])
    review_state["items"] = items

    window["-REVIEW_TABLE-"].update(values=[review_to_row(item) for item in items])
    window["-REVIEW_DETAIL_BOX-"].update(
        "复习计划加载完成。\n\n"
        f"复习项数量：{len(items)}\n\n"
        "请选择一条复习记录，然后点击“查看详情”或“开始复习该知识点”。\n\n"
        "原始接口返回：\n"
        f"{pretty_json(result.get('response'))}"
    )
    window["-STATUS-"].update("复习计划加载完成。")


def get_selected_review_item(values: dict) -> Optional[dict]:
    selected = values.get("-REVIEW_TABLE-")

    if not isinstance(selected, list) or not selected:
        return None

    index = selected[0]
    items = review_state.get("items", [])

    if 0 <= index < len(items):
        return items[index]

    return None


def update_review_detail(window: sg.Window, values: dict):
    item = get_selected_review_item(values)

    if not item:
        window["-STATUS-"].update("请先选择一条复习记录。")
        return

    knowledge_id = get_knowledge_id(item)
    name = get_knowledge_name(item)

    window["-REVIEW_DETAIL_BOX-"].update(
        f"知识点 ID：{knowledge_id}\n"
        f"知识点名称：{name or '暂无'}\n\n"
        f"{pretty_json(item)}"
    )
    window["-STATUS-"].update("复习详情已显示。")


def build_practice_item_from_review(item: dict) -> Optional[dict]:
    knowledge_id = get_knowledge_id(item)

    if knowledge_id is None:
        return None

    return {
        "knowledge_id": knowledge_id,
        "name": get_knowledge_name(item) or f"知识点 {knowledge_id}",
    }
