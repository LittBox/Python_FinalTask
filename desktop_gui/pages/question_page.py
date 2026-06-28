import json
import traceback
from typing import Any, Optional

import PySimpleGUI as sg

from desktop_gui.api_client.education_api import (
    create_question,
    delete_question,
    list_questions,
    update_question,
)
from desktop_gui.api_client.knowledge_api import get_all_points


QUESTION_TYPE_LABELS = ["全部", "单选题", "多选题", "判断题", "填空题", "简答题"]
QUESTION_TYPE_ALIASES = {
    "single_choice": "单选题",
    "single": "单选题",
    "choice": "单选题",
    "单选": "单选题",
    "单选题": "单选题",
    "multiple_choice": "多选题",
    "multi_choice": "多选题",
    "multiple": "多选题",
    "多选": "多选题",
    "多选题": "多选题",
    "judge": "判断题",
    "true_false": "判断题",
    "judgement": "判断题",
    "判断": "判断题",
    "判断题": "判断题",
    "blank": "填空题",
    "fill_blank": "填空题",
    "fill_in_blank": "填空题",
    "填空": "填空题",
    "填空题": "填空题",
    "short_answer": "简答题",
    "essay": "简答题",
    "简答": "简答题",
    "简答题": "简答题",
}


question_state = {
    "items": [],
    "all_items": [],
    "selected_question": None,
    "knowledge_items": [],
    "knowledge_id_to_name": {},
    "knowledge_name_to_id": {},
    "last_filters": {},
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
            "questions",
            "items",
            "records",
            "list",
            "points",
            "knowledge",
            "knowledge_points",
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


def to_int_or_none(value: Any) -> Optional[int]:
    if isinstance(value, int):
        return value
    if isinstance(value, str) and value.strip().isdigit():
        return int(value.strip())
    return None


def get_question_id(item: Any) -> Optional[int]:
    return to_int_or_none(deep_get(item, ("question_id", "id")))


def get_knowledge_id(item: Any) -> Optional[int]:
    return to_int_or_none(deep_get(item, ("knowledge_id",)))


def normalize_question_type(value: Any) -> str:
    raw = safe_text(value, default="")
    key = raw.strip()
    if not key:
        return "暂无"
    return QUESTION_TYPE_ALIASES.get(key, QUESTION_TYPE_ALIASES.get(key.lower(), key))


def get_question_type_value(label: str) -> Optional[str]:
    """创建/更新时直接使用界面中文题型；后端当前数据也是中文题型。"""
    label = (label or "").strip()
    if not label or label == "全部":
        return None
    return normalize_question_type(label)


def get_knowledge_name_by_id(knowledge_id: Any) -> str:
    kid = to_int_or_none(knowledge_id)
    if kid is None:
        return "未关联知识点"
    return question_state.get("knowledge_id_to_name", {}).get(kid, f"知识点 {kid}")


def get_knowledge_options() -> list:
    names = sorted(question_state.get("knowledge_name_to_id", {}).keys())
    return ["全部"] + names


def question_to_row(item: dict) -> list:
    knowledge_id = deep_get(item, ("knowledge_id",), default=None)
    knowledge_name = get_knowledge_name_by_id(knowledge_id)
    return [
        safe_text(get_question_id(item)),
        knowledge_name,
        normalize_question_type(deep_get(item, ("question_type", "type"))),
        safe_text(deep_get(item, ("difficulty",))),
        safe_text(deep_get(item, ("stem", "question", "content")))[:48],
        safe_text(deep_get(item, ("answer", "correct_answer")))[:16],
    ]


def make_question_layout():
    return [
        [
            sg.Text("题库管理", font=("Arial", 22, "bold"), text_color="#1F2937"),
            sg.Push(),
            sg.Button("刷新题库", key="-QUESTION_REFRESH-", button_color=("white", "#2B6CB0")),
        ],
        [
            sg.Text(
                "教师端页面：查询、创建、更新、删除题目。筛选会按知识点名称、题型、难度真实过滤当前题库结果。",
                text_color="#666666",
                font=("Arial", 11),
            )
        ],
        [sg.HorizontalSeparator()],
        [
            sg.Frame(
                "筛选题目",
                [
                    [
                        sg.Text("知识点"),
                        sg.Combo(
                            ["全部"],
                            default_value="全部",
                            key="-QUESTION_FILTER_KNOWLEDGE_NAME-",
                            size=(32, 1),
                            readonly=True,
                        ),
                        sg.Text("题型"),
                        sg.Combo(
                            QUESTION_TYPE_LABELS,
                            default_value="全部",
                            key="-QUESTION_FILTER_TYPE-",
                            size=(12, 1),
                            readonly=True,
                        ),
                        sg.Text("难度"),
                        sg.Combo(
                            ["全部", "1", "2", "3", "4", "5"],
                            default_value="全部",
                            key="-QUESTION_FILTER_DIFFICULTY-",
                            size=(8, 1),
                            readonly=True,
                        ),
                        sg.Button("查询", key="-QUESTION_SEARCH-", button_color=("white", "#2B6CB0")),
                        sg.Button("清除筛选", key="-QUESTION_CLEAR_FILTER-"),
                    ]
                ],
                expand_x=True,
                pad=(0, 6),
            )
        ],
        [
            sg.Frame(
                "创建 / 编辑题目",
                [
                    [
                        sg.Text("题目ID"),
                        sg.Input("", key="-QUESTION_ID-", size=(8, 1), disabled=True),
                        sg.Text("知识点"),
                        sg.Combo([], key="-QUESTION_KNOWLEDGE_NAME-", size=(32, 1), readonly=True),
                        sg.Text("题型"),
                        sg.Combo(
                            QUESTION_TYPE_LABELS[1:],
                            default_value="单选题",
                            key="-QUESTION_TYPE-",
                            size=(12, 1),
                            readonly=True,
                        ),
                        sg.Text("难度"),
                        sg.Combo(["1", "2", "3", "4", "5"], default_value="1", key="-QUESTION_DIFFICULTY-", size=(6, 1), readonly=True),
                    ],
                    [sg.Text("题干", size=(8, 1)), sg.Multiline("", key="-QUESTION_STEM-", size=(86, 4), font=("Arial", 11))],
                    [
                        sg.Text("A"),
                        sg.Input("", key="-QUESTION_OPTION_A-", size=(20, 1)),
                        sg.Text("B"),
                        sg.Input("", key="-QUESTION_OPTION_B-", size=(20, 1)),
                        sg.Text("C"),
                        sg.Input("", key="-QUESTION_OPTION_C-", size=(20, 1)),
                        sg.Text("D"),
                        sg.Input("", key="-QUESTION_OPTION_D-", size=(20, 1)),
                    ],
                    [
                        sg.Text("答案", size=(8, 1)),
                        sg.Input("", key="-QUESTION_ANSWER-", size=(20, 1)),
                        sg.Text("解析"),
                        sg.Input("", key="-QUESTION_EXPLANATION-", size=(50, 1)),
                    ],
                    [
                        sg.Button("创建题目", key="-QUESTION_CREATE-", button_color=("white", "#2F855A")),
                        sg.Button("更新选中题目", key="-QUESTION_UPDATE-", button_color=("white", "#805AD5")),
                        sg.Button("删除选中题目", key="-QUESTION_DELETE-", button_color=("white", "#B00020")),
                        sg.Button("清空表单", key="-QUESTION_CLEAR_FORM-"),
                    ],
                ],
                expand_x=True,
                pad=(0, 6),
            )
        ],
        [
            sg.Frame(
                "题目列表",
                [
                    [
                        sg.Table(
                            values=[],
                            headings=["题目ID", "知识点", "题型", "难度", "题干", "答案"],
                            key="-QUESTION_TABLE-",
                            num_rows=12,
                            auto_size_columns=False,
                            col_widths=[9, 28, 12, 8, 52, 16],
                            justification="left",
                            enable_events=True,
                            expand_x=True,
                        )
                    ],
                    [sg.Button("查看题目详情", key="-QUESTION_DETAIL-", button_color=("white", "#2B6CB0"))],
                ],
                expand_x=True,
            )
        ],
        [sg.Frame("详情 / 接口返回", [[sg.Multiline("", key="-QUESTION_DETAIL_BOX-", size=(96, 10), disabled=True, autoscroll=True, font=("Menlo", 10))]], expand_x=True)],
    ]


def rebuild_knowledge_maps(knowledge_response: Any):
    items = extract_list(knowledge_response)
    id_to_name = {}
    name_to_id = {}
    seen_labels = set()

    for item in items:
        kid = to_int_or_none(deep_get(item, ("knowledge_id", "id")))
        name = deep_get(item, ("name", "knowledge_name", "title", "point_name"), default=None)
        subject = deep_get(item, ("subject",), default=None)

        if kid is None or not name:
            continue

        label = str(name)
        if subject and str(subject) != str(name):
            label = f"{name}（{subject}）"

        if label in seen_labels:
            label = f"{label} #{kid}"

        seen_labels.add(label)
        id_to_name[kid] = label
        name_to_id[label] = kid

    question_state["knowledge_items"] = items
    question_state["knowledge_id_to_name"] = id_to_name
    question_state["knowledge_name_to_id"] = name_to_id


def resolve_filter_knowledge_id(filters: dict) -> Optional[int]:
    name = (filters.get("knowledge_name") or "全部").strip()
    if not name or name == "全部":
        return None
    return question_state.get("knowledge_name_to_id", {}).get(name)


def item_matches_filters(item: dict, filters: dict) -> bool:
    knowledge_name = (filters.get("knowledge_name") or "全部").strip()
    question_type = (filters.get("question_type") or "全部").strip()
    difficulty = (filters.get("difficulty") or "全部").strip()

    if knowledge_name and knowledge_name != "全部":
        selected_id = question_state.get("knowledge_name_to_id", {}).get(knowledge_name)
        item_kid = get_knowledge_id(item)
        if selected_id is None or item_kid != selected_id:
            return False

    if question_type and question_type != "全部":
        item_type = normalize_question_type(deep_get(item, ("question_type", "type"), default=""))
        if item_type != normalize_question_type(question_type):
            return False

    if difficulty and difficulty != "全部":
        item_diff = deep_get(item, ("difficulty",), default=None)
        if str(item_diff).strip() != difficulty:
            return False

    return True


def apply_local_filters(items: list, filters: dict) -> list:
    return [item for item in items if isinstance(item, dict) and item_matches_filters(item, filters)]


def read_filters_from_values(values: dict) -> dict:
    return {
        "knowledge_name": values.get("-QUESTION_FILTER_KNOWLEDGE_NAME-", "全部"),
        "question_type": values.get("-QUESTION_FILTER_TYPE-", "全部"),
        "difficulty": values.get("-QUESTION_FILTER_DIFFICULTY-", "全部"),
    }


def load_question_data(token: str, filters: Optional[dict] = None) -> dict:
    filters = filters or {"knowledge_name": "全部", "question_type": "全部", "difficulty": "全部"}
    result = {
        "ok": True,
        "response": None,
        "knowledge_response": None,
        "items": [],
        "all_items": [],
        "filters": filters,
        "error": "",
    }

    try:
        result["knowledge_response"] = get_all_points(token)
        rebuild_knowledge_maps(result["knowledge_response"])
    except Exception as exc:
        result["ok"] = False
        result["error"] += f"GET /api/knowledge/all-points 调用失败：{exc}\n"

    try:
        response = list_questions(
            user_id=None,
            knowledge_id=None,
            token=token,
            question_type=None,
            difficulty=None,
            include_answer=True,
        )
        all_items = extract_list(response)
        filtered_items = apply_local_filters(all_items, filters)
        result["response"] = response
        result["all_items"] = all_items
        result["items"] = filtered_items
    except Exception as exc:
        result["ok"] = False
        result["error"] += str(exc)
        result["traceback"] = traceback.format_exc()

    return result


def begin_load_questions(window: sg.Window, token: str, knowledge_id: Optional[int] = None, question_type: Optional[str] = None, difficulty: Optional[int] = None):
    """兼容旧调用。刷新题库时默认不带筛选。"""
    filters = {"knowledge_name": "全部", "question_type": "全部", "difficulty": "全部"}
    if question_type:
        filters["question_type"] = normalize_question_type(question_type)
    if difficulty is not None:
        filters["difficulty"] = str(difficulty)
    window["-STATUS-"].update("正在加载题库管理...")
    window.perform_long_operation(lambda: load_question_data(token, filters), "-QUESTION_LOADED-")


def begin_search_questions(window: sg.Window, token: str, values: dict):
    filters = read_filters_from_values(values)
    window["-STATUS-"].update("正在按筛选条件查询题库...")
    window.perform_long_operation(lambda: load_question_data(token, filters), "-QUESTION_LOADED-")


def update_question_page(window: sg.Window, result: dict):
    if not isinstance(result, dict):
        window["-STATUS-"].update("题库加载结果异常。")
        return

    if not result.get("ok") and not result.get("all_items"):
        text = result.get("error", "题库加载失败。")
        if result.get("traceback"):
            text += "\n\n" + result.get("traceback")
        window["-QUESTION_DETAIL_BOX-"].update(text)
        window["-STATUS-"].update("题库加载失败。")
        return

    all_items = result.get("all_items", [])
    items = result.get("items", [])
    filters = result.get("filters") or {"knowledge_name": "全部", "question_type": "全部", "difficulty": "全部"}

    question_state["all_items"] = all_items
    question_state["items"] = items
    question_state["last_filters"] = filters
    question_state["selected_question"] = None

    options = get_knowledge_options()
    current_filter_name = filters.get("knowledge_name", "全部")
    if current_filter_name not in options:
        current_filter_name = "全部"

    try:
        window["-QUESTION_FILTER_KNOWLEDGE_NAME-"].update(values=options, value=current_filter_name)
        window["-QUESTION_FILTER_TYPE-"].update(value=filters.get("question_type", "全部"))
        window["-QUESTION_FILTER_DIFFICULTY-"].update(value=str(filters.get("difficulty", "全部")))
        window["-QUESTION_KNOWLEDGE_NAME-"].update(values=options[1:])
    except Exception:
        pass

    window["-QUESTION_TABLE-"].update(values=[question_to_row(item) for item in items])

    raw = ""
    if result.get("error"):
        raw += "接口调用提示：\n" + result.get("error", "") + "\n"

    raw += "筛选条件：\n"
    raw += pretty_json(filters)
    raw += "\n\n筛选结果：\n"
    raw += pretty_json({"全部题目数量": len(all_items), "筛选后题目数量": len(items), "知识点数量": len(question_state.get("knowledge_id_to_name", {}))})
    raw += "\n\nQuestions 返回：\n" + pretty_json(result.get("response"))
    raw += "\n\nKnowledge 返回：\n" + pretty_json(result.get("knowledge_response"))

    window["-QUESTION_DETAIL_BOX-"].update(raw)
    window["-STATUS-"].update(f"题库查询完成：共 {len(all_items)} 题，筛选后 {len(items)} 题。")


def get_selected_question(values: dict) -> Optional[dict]:
    selected = values.get("-QUESTION_TABLE-")
    if not isinstance(selected, list) or not selected:
        return None
    items = question_state.get("items", [])
    return items[selected[0]] if 0 <= selected[0] < len(items) else None


def fill_question_form(window: sg.Window, item: dict):
    question_state["selected_question"] = item
    kid = deep_get(item, ("knowledge_id",), default=None)
    knowledge_name = get_knowledge_name_by_id(kid)

    window["-QUESTION_ID-"].update(safe_text(get_question_id(item), default=""))
    window["-QUESTION_KNOWLEDGE_NAME-"].update("" if knowledge_name.startswith("知识点 ") else knowledge_name)
    window["-QUESTION_TYPE-"].update(normalize_question_type(deep_get(item, ("question_type", "type"), default="单选题")))
    window["-QUESTION_DIFFICULTY-"].update(safe_text(deep_get(item, ("difficulty",), default="1")))
    window["-QUESTION_STEM-"].update(safe_text(deep_get(item, ("stem", "question", "content"), default="")))
    window["-QUESTION_OPTION_A-"].update(safe_text(deep_get(item, ("option_a",), default="")))
    window["-QUESTION_OPTION_B-"].update(safe_text(deep_get(item, ("option_b",), default="")))
    window["-QUESTION_OPTION_C-"].update(safe_text(deep_get(item, ("option_c",), default="")))
    window["-QUESTION_OPTION_D-"].update(safe_text(deep_get(item, ("option_d",), default="")))
    window["-QUESTION_ANSWER-"].update(safe_text(deep_get(item, ("answer", "correct_answer"), default="")))
    window["-QUESTION_EXPLANATION-"].update(safe_text(deep_get(item, ("explanation",), default="")))


def show_question_detail(window: sg.Window, values: dict):
    item = get_selected_question(values)
    if not item:
        window["-STATUS-"].update("请先选择一道题目。")
        return
    fill_question_form(window, item)
    window["-QUESTION_DETAIL_BOX-"].update("题目详情：\n\n" + pretty_json(item))
    window["-STATUS-"].update("题目详情已显示，知识点已按名称回填。")


def clear_question_form(window: sg.Window):
    for key in (
        "-QUESTION_ID-",
        "-QUESTION_STEM-",
        "-QUESTION_OPTION_A-",
        "-QUESTION_OPTION_B-",
        "-QUESTION_OPTION_C-",
        "-QUESTION_OPTION_D-",
        "-QUESTION_ANSWER-",
        "-QUESTION_EXPLANATION-",
    ):
        window[key].update("")
    window["-QUESTION_KNOWLEDGE_NAME-"].update("")
    window["-QUESTION_TYPE-"].update("单选题")
    window["-QUESTION_DIFFICULTY-"].update("1")
    question_state["selected_question"] = None
    window["-STATUS-"].update("题目表单已清空。")


def resolve_knowledge_id(values: dict, partial: bool = False) -> Optional[int]:
    name = values.get("-QUESTION_KNOWLEDGE_NAME-", "").strip()
    if name and name in question_state.get("knowledge_name_to_id", {}):
        return question_state["knowledge_name_to_id"][name]
    if partial:
        return None
    raise ValueError("请选择知识点名称。")


def build_question_payload(values: dict, partial: bool = False) -> dict:
    payload = {}

    knowledge_id = resolve_knowledge_id(values, partial=partial)
    if knowledge_id is not None:
        payload["knowledge_id"] = knowledge_id

    qtype = get_question_type_value(values.get("-QUESTION_TYPE-", ""))
    stem = values.get("-QUESTION_STEM-", "").strip()
    answer = values.get("-QUESTION_ANSWER-", "").strip()
    diff_text = values.get("-QUESTION_DIFFICULTY-", "").strip()

    if qtype:
        payload["question_type"] = qtype
    elif not partial:
        raise ValueError("题型不能为空。")

    if stem:
        payload["stem"] = stem
    elif not partial:
        raise ValueError("题干不能为空。")

    for key, api_key in (
        ("-QUESTION_OPTION_A-", "option_a"),
        ("-QUESTION_OPTION_B-", "option_b"),
        ("-QUESTION_OPTION_C-", "option_c"),
        ("-QUESTION_OPTION_D-", "option_d"),
    ):
        value = values.get(key, "").strip()
        if value:
            payload[api_key] = value
        elif not partial:
            payload[api_key] = None

    if answer:
        payload["answer"] = answer
    elif not partial:
        raise ValueError("答案不能为空。")

    explanation = values.get("-QUESTION_EXPLANATION-", "").strip()
    if explanation:
        payload["explanation"] = explanation
    elif not partial:
        payload["explanation"] = None

    if diff_text:
        if not diff_text.isdigit():
            raise ValueError("难度必须是数字。")
        payload["difficulty"] = int(diff_text)
    elif not partial:
        payload["difficulty"] = 1

    return payload


def create_question_action(token: str, values: dict) -> dict:
    try:
        payload = build_question_payload(values, partial=False)
        data = create_question(token=token, payload=payload)
        return {"ok": True, "message": "题目创建成功。", "payload": payload, "data": data}
    except Exception as exc:
        return {"ok": False, "message": str(exc), "traceback": traceback.format_exc()}


def begin_create_question(window: sg.Window, token: str, values: dict):
    window["-STATUS-"].update("正在创建题目...")
    window.perform_long_operation(lambda: create_question_action(token, values), "-QUESTION_CREATE_DONE-")


def update_question_action(token: str, values: dict) -> dict:
    try:
        qid_text = values.get("-QUESTION_ID-", "").strip()
        if not qid_text.isdigit():
            return {"ok": False, "message": "请先选择一道题目。"}
        payload = build_question_payload(values, partial=True)
        data = update_question(question_id=int(qid_text), token=token, payload=payload)
        return {"ok": True, "message": f"题目 {qid_text} 更新成功。", "payload": payload, "data": data}
    except Exception as exc:
        return {"ok": False, "message": str(exc), "traceback": traceback.format_exc()}


def begin_update_question(window: sg.Window, token: str, values: dict):
    window["-STATUS-"].update("正在更新题目...")
    window.perform_long_operation(lambda: update_question_action(token, values), "-QUESTION_UPDATE_DONE-")


def delete_question_action(token: str, values: dict) -> dict:
    try:
        qid_text = values.get("-QUESTION_ID-", "").strip()
        if not qid_text.isdigit():
            return {"ok": False, "message": "请先选择一道题目。"}
        data = delete_question(question_id=int(qid_text), token=token)
        return {"ok": True, "message": f"题目 {qid_text} 删除成功。", "data": data}
    except Exception as exc:
        return {"ok": False, "message": str(exc), "traceback": traceback.format_exc()}


def begin_delete_question(window: sg.Window, token: str, values: dict):
    window["-STATUS-"].update("正在删除题目...")
    window.perform_long_operation(lambda: delete_question_action(token, values), "-QUESTION_DELETE_DONE-")


def apply_question_action_result(window: sg.Window, result: dict):
    if not isinstance(result, dict):
        window["-STATUS-"].update("操作结果异常。")
        return
    if result.get("ok"):
        text = result.get("message", "操作成功。")
        if result.get("payload") is not None:
            text += "\n\n提交 payload：\n" + pretty_json(result.get("payload"))
        text += "\n\n接口返回：\n" + pretty_json(result.get("data"))
        window["-QUESTION_DETAIL_BOX-"].update(text)
        window["-STATUS-"].update(result.get("message", "操作成功。"))
    else:
        text = result.get("message", "操作失败。")
        if result.get("traceback"):
            text += "\n\n" + result.get("traceback")
        window["-QUESTION_DETAIL_BOX-"].update(text)
        window["-STATUS-"].update(result.get("message", "操作失败。"))
