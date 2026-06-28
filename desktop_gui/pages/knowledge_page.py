import json
import traceback
from typing import Any, Optional, Tuple

import PySimpleGUI as sg

from desktop_gui.api_client.knowledge_api import (
    get_all_points,
    get_knowledge_detail,
    get_knowledge_repository,
    join_knowledge,
)


knowledge_state = {
    "items": [],
    "all_items": [],
    "subjects": [],
    "selected_knowledge_id": None,
    "selected_item": None,
    "current_subject": "全部",
    "current_query": "",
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


def get_obj_id(obj: Any) -> Optional[int]:
    obj = unwrap_data(obj)

    if isinstance(obj, dict):
        for key in ("knowledge_id", "id", "point_id"):
            value = obj.get(key)
            if isinstance(value, int):
                return value
            if isinstance(value, str) and value.isdigit():
                return int(value)

    return None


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
            "knowledge_points",
            "points",
            "items",
            "records",
            "list",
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


def extract_subjects(response: Any, items: list) -> list:
    data = unwrap_data(response)
    subjects = []

    if isinstance(data, dict):
        for key in ("subjects", "subject_options", "subject_list"):
            value = data.get(key)
            if isinstance(value, list):
                for item in value:
                    text = str(item).strip()
                    if text and text not in subjects:
                        subjects.append(text)

    for item in items:
        if isinstance(item, dict):
            subject = item.get("subject") or item.get("course_name") or item.get("category")
            if subject and str(subject) not in subjects:
                subjects.append(str(subject))

    return sorted(subjects)


def get_item_name(item: Any) -> str:
    if not isinstance(item, dict):
        return str(item)
    return safe_text(
        item.get("name")
        or item.get("knowledge_name")
        or item.get("title")
        or item.get("point_name"),
        default="",
    )


def get_item_subject(item: Any) -> str:
    if not isinstance(item, dict):
        return ""
    return safe_text(
        item.get("subject") or item.get("course_name") or item.get("category"),
        default="",
    )


def normalize_filter_text(value: Any) -> Optional[str]:
    if value is None:
        return None
    text = str(value).strip()
    if not text or text == "全部":
        return None
    return text


def parse_filter_values(subject: Any = None, q: Optional[str] = None) -> Tuple[Optional[str], Optional[str]]:
    """
    兼容旧 main_window 调用：如果 subject 传进来的是 values 字典，
    就从字典里读取 -KNOWLEDGE_SUBJECT- 和 -KNOWLEDGE_SEARCH-。
    """
    if isinstance(subject, dict):
        values = subject
        subject = values.get("-KNOWLEDGE_SUBJECT-", "全部")
        q = values.get("-KNOWLEDGE_SEARCH-", "")

    subject_text = normalize_filter_text(subject)
    query_text = normalize_filter_text(q)

    return subject_text, query_text


def filter_items(items: list, subject: Optional[str] = None, q: Optional[str] = None) -> list:
    subject = normalize_filter_text(subject)
    query = normalize_filter_text(q)

    filtered = []

    for item in items:
        if not isinstance(item, dict):
            continue

        item_subject = get_item_subject(item)
        if subject and item_subject != subject:
            continue

        if query:
            haystack = " ".join(
                [
                    str(get_obj_id(item) or ""),
                    get_item_name(item),
                    item_subject,
                    safe_text(item.get("description"), default=""),
                    safe_text(item.get("difficulty"), default=""),
                ]
            ).lower()
            if query.lower() not in haystack:
                continue

        filtered.append(item)

    return filtered


def item_to_row(item: dict) -> list:
    knowledge_id = get_obj_id(item)
    name = get_item_name(item)
    subject = get_item_subject(item)
    difficulty = item.get("difficulty")

    mastery_value = deep_get(
        item,
        (
            "mastery",
            "mastery_prob",
            "mastery_probability",
            "knowledge_mastery",
            "p_mastery",
            "score",
        ),
    )
    mastery = normalize_mastery(mastery_value)
    mastery_text = "暂无" if mastery is None else f"{int(mastery * 100)}%"

    attempts = deep_get(item, ("attempts", "try_count", "answer_count"), default="暂无")
    correct_attempts = deep_get(item, ("correct_attempts", "correct_count"), default="暂无")

    return [
        safe_text(knowledge_id),
        safe_text(name),
        safe_text(subject),
        safe_text(difficulty),
        mastery_text,
        safe_text(attempts),
        safe_text(correct_attempts),
    ]


def make_knowledge_layout():
    return [
        [
            sg.Text("知识仓库", font=("Arial", 22, "bold"), text_color="#1F2937"),
            sg.Push(),
            sg.Button("刷新知识仓库", key="-KNOWLEDGE_REFRESH-", button_color=("white", "#2B6CB0")),
        ],
        [
            sg.Text(
                "根据 /api/knowledge/repository/{user_id} 展示知识点；学科筛选会同时传 subject 参数并在前端二次过滤。",
                text_color="#666666",
                font=("Arial", 11),
            )
        ],
        [sg.HorizontalSeparator()],
        [
            sg.Text("学科", size=(5, 1)),
            sg.Combo(
                values=["全部"],
                default_value="全部",
                key="-KNOWLEDGE_SUBJECT-",
                size=(22, 1),
                readonly=True,
                enable_events=True,
            ),
            sg.Text("搜索", size=(5, 1)),
            sg.Input("", key="-KNOWLEDGE_SEARCH-", size=(28, 1), enable_events=False),
            sg.Button("查询", key="-KNOWLEDGE_SEARCH_BTN-", button_color=("white", "#2B6CB0")),
            sg.Button("清空", key="-KNOWLEDGE_CLEAR_SEARCH-"),
        ],
        [
            sg.Table(
                values=[],
                headings=["ID", "知识点", "学科", "难度", "Mastery", "尝试", "正确"],
                key="-KNOWLEDGE_TABLE-",
                num_rows=14,
                auto_size_columns=False,
                col_widths=[8, 24, 14, 8, 10, 8, 8],
                justification="left",
                enable_events=True,
                expand_x=True,
            )
        ],
        [
            sg.Button("查看详情", key="-KNOWLEDGE_DETAIL-", button_color=("white", "#2B6CB0")),
            sg.Button("加入该知识点", key="-KNOWLEDGE_JOIN-", button_color=("white", "#2F855A")),
            sg.Button("开始练习该知识点", key="-KNOWLEDGE_START_PRACTICE-", button_color=("white", "#805AD5")),
        ],
        [
            sg.Frame(
                "知识点详情 / 学习状态",
                [
                    [
                        sg.Multiline(
                            "",
                            key="-KNOWLEDGE_DETAIL_BOX-",
                            size=(94, 12),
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


def load_knowledge_data(
    user_id: int,
    token: str,
    subject: Optional[str] = None,
    q: Optional[str] = None,
) -> dict:
    subject, q = parse_filter_values(subject, q)

    result = {
        "ok": True,
        "repository": None,
        "all_repository": None,
        "items": [],
        "all_items": [],
        "subjects": [],
        "current_subject": subject or "全部",
        "current_q": q or "",
        "error": "",
        "api_called": "",
    }

    try:
        # 先拿完整数据，用于稳定生成学科下拉和本地二次过滤。
        all_repository = get_knowledge_repository(user_id=user_id, token=token)
        all_items = extract_list(all_repository)

        if not all_items:
            all_repository = get_all_points(token=token)
            all_items = extract_list(all_repository)

        # 再按接口文档把 subject/q 真实传给后端。
        if subject or q:
            repository = get_knowledge_repository(
                user_id=user_id,
                token=token,
                subject=subject,
                q=q,
            )
            backend_items = extract_list(repository)
            candidate_items = backend_items if backend_items else all_items
            api_called = f"GET /api/knowledge/repository/{user_id}?subject={subject or ''}&q={q or ''}"
        else:
            repository = all_repository
            candidate_items = all_items
            api_called = f"GET /api/knowledge/repository/{user_id}"

        # 不完全信任后端筛选结果，再按当前学科和搜索词做一次前端过滤。
        items = filter_items(candidate_items, subject=subject, q=q)

        subjects = extract_subjects(all_repository, all_items)

        result["repository"] = repository
        result["all_repository"] = all_repository
        result["all_items"] = all_items
        result["items"] = items
        result["subjects"] = subjects
        result["api_called"] = api_called

    except Exception as exc:
        result["ok"] = False
        result["error"] = str(exc)
        result["traceback"] = traceback.format_exc()

    return result


def begin_load_knowledge(
    window: sg.Window,
    user_id: int,
    token: str,
    subject: Optional[str] = None,
    q: Optional[str] = None,
):
    subject, q = parse_filter_values(subject, q)
    window["-STATUS-"].update("正在加载知识仓库...")
    window.perform_long_operation(
        lambda: load_knowledge_data(user_id, token, subject, q),
        "-KNOWLEDGE_LOADED-",
    )


def update_knowledge_page(window: sg.Window, result: dict):
    if not isinstance(result, dict):
        window["-STATUS-"].update("知识仓库加载结果异常。")
        return

    if not result.get("ok"):
        window["-STATUS-"].update(f"知识仓库加载失败：{result.get('error', '')}")
        window["-KNOWLEDGE_DETAIL_BOX-"].update(result.get("traceback", result.get("error", "")))
        return

    items = result.get("items", [])
    all_items = result.get("all_items", [])
    subjects = result.get("subjects", [])
    current_subject = result.get("current_subject", "全部") or "全部"
    current_q = result.get("current_q", "") or ""

    knowledge_state["items"] = items
    knowledge_state["all_items"] = all_items
    knowledge_state["subjects"] = subjects
    knowledge_state["selected_knowledge_id"] = None
    knowledge_state["selected_item"] = None
    knowledge_state["current_subject"] = current_subject
    knowledge_state["current_query"] = current_q

    subject_values = ["全部"] + subjects
    if current_subject not in subject_values:
        current_subject = "全部"

    window["-KNOWLEDGE_SUBJECT-"].update(values=subject_values, value=current_subject)
    window["-KNOWLEDGE_SEARCH-"].update(current_q)
    window["-KNOWLEDGE_TABLE-"].update(values=[item_to_row(item) for item in items])
    window["-KNOWLEDGE_DETAIL_BOX-"].update(
        "知识仓库加载完成。\n\n"
        f"当前学科：{current_subject}\n"
        f"搜索关键词：{current_q or '无'}\n"
        f"全部知识点数量：{len(all_items)}\n"
        f"筛选后数量：{len(items)}\n"
        f"学科数量：{len(subjects)}\n"
        f"实际调用接口：{result.get('api_called', '')}\n\n"
        "说明：后端返回后，前端又按学科名称做了二次过滤，所以不会再混入其他学科。\n"
        "请选择一行知识点，然后点击“查看详情”“加入该知识点”或“开始练习该知识点”。"
    )
    window["-STATUS-"].update(f"知识仓库加载完成，筛选后 {len(items)} 个知识点。")


def get_selected_item(values: dict) -> Optional[dict]:
    selected = values.get("-KNOWLEDGE_TABLE-")

    if not isinstance(selected, list) or not selected:
        return None

    index = selected[0]
    items = knowledge_state.get("items", [])

    if 0 <= index < len(items):
        return items[index]

    return None


def begin_load_knowledge_detail(
    window: sg.Window,
    user_id: int,
    token: str,
    item: dict,
):
    knowledge_id = get_obj_id(item)

    if knowledge_id is None:
        window["-STATUS-"].update("当前知识点没有 knowledge_id，无法查询详情。")
        return

    knowledge_state["selected_knowledge_id"] = knowledge_id
    knowledge_state["selected_item"] = item

    window["-STATUS-"].update(f"正在加载知识点详情：{knowledge_id}")
    window.perform_long_operation(
        lambda: {
            "ok": True,
            "knowledge_id": knowledge_id,
            "detail": get_knowledge_detail(knowledge_id, user_id, token),
        },
        "-KNOWLEDGE_DETAIL_LOADED-",
    )


def update_knowledge_detail(window: sg.Window, result: dict):
    if not isinstance(result, dict) or not result.get("ok"):
        window["-STATUS-"].update("知识点详情加载失败。")
        window["-KNOWLEDGE_DETAIL_BOX-"].update(pretty_json(result))
        return

    detail = result.get("detail")
    knowledge_id = result.get("knowledge_id")

    window["-KNOWLEDGE_DETAIL_BOX-"].update(
        f"知识点 ID：{knowledge_id}\n\n"
        f"{pretty_json(detail)}"
    )
    window["-STATUS-"].update("知识点详情加载完成。")


def begin_join_knowledge(
    window: sg.Window,
    user_id: int,
    token: str,
    item: dict,
):
    knowledge_id = get_obj_id(item)

    if knowledge_id is None:
        window["-STATUS-"].update("当前知识点没有 knowledge_id，无法加入。")
        return

    window["-STATUS-"].update(f"正在加入知识点：{knowledge_id}")
    window.perform_long_operation(
        lambda: {
            "ok": True,
            "knowledge_id": knowledge_id,
            "result": join_knowledge(knowledge_id, user_id, token),
        },
        "-KNOWLEDGE_JOIN_DONE-",
    )


def update_join_result(window: sg.Window, result: dict):
    if not isinstance(result, dict) or not result.get("ok"):
        window["-STATUS-"].update("加入知识点失败。")
        window["-KNOWLEDGE_DETAIL_BOX-"].update(pretty_json(result))
        return

    window["-KNOWLEDGE_DETAIL_BOX-"].update(
        f"已加入知识点：{result.get('knowledge_id')}\n\n"
        f"接口返回：\n{pretty_json(result.get('result'))}"
    )
    window["-STATUS-"].update("加入知识点成功。")
