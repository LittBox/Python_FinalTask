import json
import time
import traceback
from typing import Any, Optional

import PySimpleGUI as sg

from desktop_gui.api_client.education_api import (
    generate_answer_analysis,
    get_next_question,
    get_progress,
    list_questions,
    request_hint,
    submit_answer,
)
from desktop_gui.api_client.knowledge_api import get_knowledge_detail, join_knowledge


practice_state = {
    "knowledge_id": None,
    "knowledge_name": "",
    "knowledge_item": None,
    "questions": [],
    "question_labels": [],
    "current_index": 0,
    "current_options": [],
    "question_started_at": None,
    "mastery": 0.0,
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


def get_obj_id(obj: Any, default=None):
    obj = unwrap_data(obj)

    if isinstance(obj, dict):
        for key in ("question_id", "knowledge_id", "id", "point_id"):
            value = obj.get(key)
            if isinstance(value, int):
                return value
            if isinstance(value, str) and value.isdigit():
                return int(value)

    return default


def get_knowledge_id_from_item(item: Any) -> Optional[int]:
    item = unwrap_data(item)

    if isinstance(item, dict):
        for key in ("knowledge_id", "id", "point_id"):
            value = item.get(key)
            if isinstance(value, int):
                return value
            if isinstance(value, str) and value.isdigit():
                return int(value)

    return None


def get_knowledge_name_from_item(item: Any) -> str:
    item = unwrap_data(item)

    if isinstance(item, dict):
        for key in ("name", "knowledge_name", "title", "point_name"):
            value = item.get(key)
            if value:
                return str(value)

    return ""


def extract_list(data: Any) -> list:
    data = unwrap_data(data)

    if isinstance(data, list):
        return data

    if isinstance(data, dict):
        for key in ("questions", "items", "records", "list", "data"):
            value = data.get(key)
            if isinstance(value, list):
                return value

        for value in data.values():
            found = extract_list(value)
            if found:
                return found

    return []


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


def extract_mastery_value(data: Any) -> Optional[float]:
    data = unwrap_data(data)

    if isinstance(data, dict):
        for key in (
            "mastery",
            "mastery_prob",
            "mastery_probability",
            "knowledge_mastery",
            "p_mastery",
            "score",
        ):
            if key in data:
                return normalize_mastery(data.get(key))

        for value in data.values():
            found = extract_mastery_value(value)
            if found is not None:
                return found

    if isinstance(data, list):
        for item in data:
            found = extract_mastery_value(item)
            if found is not None:
                return found

    return None


def extract_mastery_for_knowledge(data: Any, knowledge_id: Optional[int]) -> Optional[float]:
    data = unwrap_data(data)

    if knowledge_id is not None:
        if isinstance(data, dict):
            current_id = get_knowledge_id_from_item(data)
            if current_id == knowledge_id:
                found = extract_mastery_value(data)
                if found is not None:
                    return found

            for value in data.values():
                found = extract_mastery_for_knowledge(value, knowledge_id)
                if found is not None:
                    return found

        if isinstance(data, list):
            for item in data:
                found = extract_mastery_for_knowledge(item, knowledge_id)
                if found is not None:
                    return found

    return extract_mastery_value(data)


def get_question_stem(question: dict) -> str:
    for key in ("stem", "question", "title", "content"):
        value = question.get(key)
        if value:
            return str(value)
    return "暂无题干"


def get_question_options(question: dict) -> list:
    raw_options = question.get("options")

    if isinstance(raw_options, list):
        letters = ["A", "B", "C", "D"]
        return [(letters[i], str(item)) for i, item in enumerate(raw_options[:4])]

    if isinstance(raw_options, dict):
        result = []
        for key in ("A", "B", "C", "D", "a", "b", "c", "d"):
            if key in raw_options:
                result.append((key.upper(), str(raw_options[key])))
        return result

    result = []
    for letter, key in (
        ("A", "option_a"),
        ("B", "option_b"),
        ("C", "option_c"),
        ("D", "option_d"),
    ):
        value = question.get(key)
        if value:
            result.append((letter, str(value)))

    return result


def get_correct_answer(question: dict) -> Optional[str]:
    for key in ("answer", "correct_answer", "standard_answer"):
        value = question.get(key)
        if value:
            return str(value).strip()
    return None


def get_selected_answer(values: dict) -> Optional[str]:
    for idx, key in enumerate(("-PRACTICE_OPT_A-", "-PRACTICE_OPT_B-", "-PRACTICE_OPT_C-", "-PRACTICE_OPT_D-")):
        if values.get(key):
            options = practice_state.get("current_options", [])
            if idx < len(options):
                return options[idx][0]
    return None


def is_answer_correct(user_answer: str, correct_answer: Optional[str]) -> Optional[bool]:
    if not correct_answer:
        return None

    ua = str(user_answer).strip().upper()
    ca = str(correct_answer).strip().upper()

    if ua == ca:
        return True

    for letter, text in practice_state.get("current_options", []):
        if ua == letter.upper() and ca == str(text).strip().upper():
            return True

    return False


def extract_analysis_text(data: Any) -> str:
    data = unwrap_data(data)

    if isinstance(data, str):
        return data.strip()

    if isinstance(data, dict):
        for key in (
            "analysis",
            "answer_analysis",
            "ai_analysis",
            "explanation",
            "explain",
            "feedback",
            "comment",
            "解析",
            "result",
            "text",
            "message",
        ):
            value = data.get(key)
            if isinstance(value, str) and value.strip():
                return value.strip()

        for value in data.values():
            found = extract_analysis_text(value)
            if found:
                return found

    if isinstance(data, list):
        for item in data:
            found = extract_analysis_text(item)
            if found:
                return found

    return ""



def deep_find_value(data: Any, keys: tuple) -> Any:
    """在后端返回的嵌套结构里递归查找字段。"""
    data = unwrap_data(data)

    if isinstance(data, dict):
        for key in keys:
            if key in data and data.get(key) is not None:
                return data.get(key)
        for value in data.values():
            found = deep_find_value(value, keys)
            if found is not None:
                return found

    if isinstance(data, list):
        for item in data:
            found = deep_find_value(item, keys)
            if found is not None:
                return found

    return None


def normalize_bool(value: Any) -> Optional[bool]:
    if isinstance(value, bool):
        return value
    if isinstance(value, (int, float)) and value in (0, 1):
        return bool(value)
    if isinstance(value, str):
        text = value.strip().lower()
        if text in ("true", "1", "yes", "y", "correct", "right", "正确"):
            return True
        if text in ("false", "0", "no", "n", "wrong", "incorrect", "错误"):
            return False
    return None


def extract_correct_answer_from_submit(submit_result: Any, fallback: Optional[str]) -> Optional[str]:
    value = deep_find_value(
        submit_result,
        (
            "correct_answer",
            "standard_answer",
            "right_answer",
            "answer",
            "correct",
        ),
    )
    if value is not None and not isinstance(value, bool):
        text = str(value).strip()
        if text:
            return text
    return fallback


def extract_is_correct_from_submit(
    submit_result: Any,
    user_answer: str,
    correct_answer: Optional[str],
    fallback: Optional[bool],
) -> Optional[bool]:
    value = deep_find_value(
        submit_result,
        (
            "is_correct",
            "correct",
            "is_right",
            "right",
            "passed",
            "result",
            "answer_correct",
        ),
    )
    normalized = normalize_bool(value)
    if normalized is not None:
        return normalized

    local = is_answer_correct(user_answer, correct_answer)
    if local is not None:
        return local

    return fallback


def build_judgement_text(result: dict, analysis_text: str = "") -> str:
    user_answer = result.get("user_answer")
    correct_answer = result.get("correct_answer")
    is_correct = result.get("is_correct")

    if is_correct is True:
        status = "✅ 回答正确"
    elif is_correct is False:
        status = "❌ 回答错误"
    else:
        status = "📌 已提交答案，后端暂未返回明确对错"

    text = (
        f"{status}\n\n"
        f"你的答案：{user_answer or '暂无'}\n"
        f"正确答案：{correct_answer or '暂无'}\n"
        f"答题耗时：{result.get('time_spent') or '暂无'} 秒\n"
        f"quality_q：{result.get('quality_q') or '暂无'}\n"
    )

    if analysis_text:
        text += f"\nAI 解析：\n{analysis_text}"
    else:
        text += "\nAI 解析：\n⏳ AI 解析生成中，请稍候..."

    if result.get("error"):
        text += "\n\n接口调用提示：\n" + result.get("error")

    return text


def make_question_label(question: dict, idx: int, recommended: bool = False) -> str:
    qid = get_obj_id(question, default=idx)
    prefix = "推荐" if recommended else str(idx)
    return f"{prefix}. 题目ID:{qid}"


def reorder_questions_by_recommendation(questions: list, next_question_response: Any) -> list:
    next_question = unwrap_data(next_question_response)

    if not isinstance(next_question, dict):
        return questions

    next_id = get_obj_id(next_question)
    if next_id is None:
        return questions

    matched = []
    others = []

    for question in questions:
        if get_obj_id(question) == next_id:
            matched.append(question)
        else:
            others.append(question)

    if matched:
        return matched + others

    return [next_question] + questions



def make_practice_layout():
    left_panel = sg.Frame(
        "推荐题目顺序",
        [
            [
                sg.Listbox(
                    values=[],
                    key="-PRACTICE_ORDER-",
                    size=(25, 22),
                    enable_events=True,
                    font=("Arial", 11),
                    background_color="#F8FAFC",
                )
            ],
            [
                sg.Button(
                    "获取下一道推荐题",
                    key="-PRACTICE_RECOMMEND-",
                    size=(18, 1),
                    button_color=("white", "#4A5568"),
                )
            ],
        ],
        size=(245, 520),
        pad=((0, 8), (6, 0)),
        relief=sg.RELIEF_SOLID,
    )

    center_panel = sg.Frame(
        "题目作答区",
        [
            [
                sg.Text(
                    "",
                    key="-PRACTICE_QUESTION_TITLE-",
                    text_color="#2B6CB0",
                    font=("Arial", 12, "bold"),
                    size=(60, 1),
                )
            ],
            [
                sg.Multiline(
                    "",
                    key="-PRACTICE_STEM-",
                    size=(62, 6),
                    disabled=True,
                    font=("Arial", 12),
                    background_color="#FFFFFF",
                    no_scrollbar=False,
                )
            ],
            [sg.Radio("", "PRACTICE_ANSWER", key="-PRACTICE_OPT_A-", visible=False, font=("Arial", 11))],
            [sg.Radio("", "PRACTICE_ANSWER", key="-PRACTICE_OPT_B-", visible=False, font=("Arial", 11))],
            [sg.Radio("", "PRACTICE_ANSWER", key="-PRACTICE_OPT_C-", visible=False, font=("Arial", 11))],
            [sg.Radio("", "PRACTICE_ANSWER", key="-PRACTICE_OPT_D-", visible=False, font=("Arial", 11))],
            [
                sg.Button("提交答案", key="-PRACTICE_SUBMIT-", button_color=("white", "#2F855A")),
                sg.Button("请求提示", key="-PRACTICE_HINT-", button_color=("white", "#4A5568")),
                sg.Button("上一题", key="-PRACTICE_PREV-"),
                sg.Button("下一题", key="-PRACTICE_NEXT-"),
            ],
            [
                sg.Text(
                    "AI 解析 / Analysis",
                    font=("Arial", 13, "bold"),
                    text_color="#1F2937",
                    pad=((0, 0), (10, 2)),
                )
            ],
            [
                sg.Multiline(
                    "",
                    key="-PRACTICE_ANALYSIS-",
                    size=(62, 12),
                    disabled=True,
                    font=("Arial", 11),
                    autoscroll=True,
                    background_color="#FFFFFF",
                )
            ],
        ],
        size=(590, 520),
        pad=((0, 8), (6, 0)),
        relief=sg.RELIEF_SOLID,
    )

    right_panel = sg.Frame(
        "知识点掌握",
        [
            [
                sg.Graph(
                    canvas_size=(190, 190),
                    graph_bottom_left=(0, 0),
                    graph_top_right=(190, 190),
                    key="-PRACTICE_MASTERY_GRAPH-",
                    background_color="white",
                    pad=((0, 0), (4, 4)),
                )
            ],
            [
                sg.Text(
                    "Mastery：0%",
                    key="-PRACTICE_MASTERY_TEXT-",
                    font=("Arial", 13, "bold"),
                    text_color="#1F2937",
                    size=(24, 1),
                )
            ],
            [
                sg.Text(
                    "学习状态",
                    font=("Arial", 12, "bold"),
                    text_color="#1F2937",
                    pad=((0, 0), (8, 2)),
                )
            ],
            [
                sg.Multiline(
                    "",
                    key="-PRACTICE_KNOWLEDGE_INFO-",
                    size=(30, 15),
                    disabled=True,
                    font=("Menlo", 9),
                    background_color="#FFFFFF",
                    autoscroll=True,
                )
            ],
        ],
        size=(260, 520),
        pad=((0, 0), (6, 0)),
        relief=sg.RELIEF_SOLID,
    )

    return [
        [
            sg.Text("智能刷题", font=("Arial", 22, "bold"), text_color="#1F2937"),
            sg.Push(),
            sg.Button("刷新当前知识点", key="-PRACTICE_REFRESH-", button_color=("white", "#2B6CB0")),
        ],
        [
            sg.Text(
                "从知识仓库选择知识点后进入本页，也可以手动输入 knowledge_id 加载。",
                text_color="#666666",
                font=("Arial", 11),
            )
        ],
        [sg.HorizontalSeparator()],
        [
            sg.Text("Knowledge ID", font=("Arial", 11)),
            sg.Input("", key="-PRACTICE_KNOWLEDGE_ID-", size=(12, 1), font=("Arial", 11)),
            sg.Button("加载练习", key="-PRACTICE_LOAD_BY_ID-", button_color=("white", "#2B6CB0")),
            sg.Text(
                "",
                key="-PRACTICE_KNOWLEDGE_TITLE-",
                text_color="#2B6CB0",
                font=("Arial", 12, "bold"),
                pad=((12, 0), (0, 0)),
            ),
        ],
        [
            left_panel,
            center_panel,
            right_panel,
        ],
    ]

def prepare_practice_page(window: sg.Window):
    if not practice_state.get("knowledge_id"):
        window["-PRACTICE_ANALYSIS-"].update("请先从知识仓库选择知识点，或手动输入 knowledge_id 后点击“加载练习”。")
        draw_mastery_gauge(window, 0.0)



def draw_mastery_gauge(window: sg.Window, mastery: float):
    mastery = normalize_mastery(mastery)
    if mastery is None:
        mastery = 0.0

    graph = window["-PRACTICE_MASTERY_GRAPH-"]
    canvas = graph.Widget
    canvas.delete("all")

    x1, y1, x2, y2 = 32, 32, 158, 158
    center_x, center_y = 95, 95

    canvas.create_oval(x1, y1, x2, y2, outline="#E5E7EB", width=14)
    canvas.create_arc(
        x1,
        y1,
        x2,
        y2,
        start=90,
        extent=-360 * mastery,
        style="arc",
        outline="#2B6CB0",
        width=14,
    )
    canvas.create_text(
        center_x,
        center_y,
        text=f"{int(mastery * 100)}%",
        font=("Arial", 22, "bold"),
        fill="#1F2937",
    )

    window["-PRACTICE_MASTERY_TEXT-"].update(f"Mastery：{int(mastery * 100)}%")

def load_practice_data(user_id: int, token: str, knowledge_id: int, knowledge_item: Optional[dict] = None) -> dict:
    result = {
        "ok": True,
        "knowledge_id": knowledge_id,
        "knowledge_item": knowledge_item,
        "join_result": None,
        "detail": None,
        "progress": None,
        "next_question": None,
        "questions_response": None,
        "questions": [],
        "error": "",
    }

    try:
        try:
            result["join_result"] = join_knowledge(knowledge_id, user_id, token)
        except Exception as exc:
            result["error"] += f"POST /api/knowledge/{knowledge_id}/join 调用提示：{exc}\n"

        try:
            result["detail"] = get_knowledge_detail(knowledge_id, user_id, token)
        except Exception as exc:
            result["error"] += f"GET /api/knowledge/detail/{knowledge_id} 调用失败：{exc}\n"

        try:
            result["next_question"] = get_next_question(user_id, token, knowledge_id=knowledge_id)
        except Exception as exc:
            result["error"] += f"GET /api/education/next-question/{user_id} 调用失败：{exc}\n"

        try:
            result["questions_response"] = list_questions(user_id, knowledge_id, token, include_answer=True)
            questions = extract_list(result["questions_response"])
            questions = reorder_questions_by_recommendation(questions, result["next_question"])
            result["questions"] = questions
        except Exception as exc:
            result["error"] += f"GET /api/education/questions 调用失败：{exc}\n"

        try:
            result["progress"] = get_progress(user_id, token)
        except Exception as exc:
            result["error"] += f"GET /api/education/progress/{user_id} 调用失败：{exc}\n"

        if not result["questions"]:
            result["ok"] = False
            result["error"] += "当前知识点没有题目数据。\n"

    except Exception as exc:
        result["ok"] = False
        result["error"] += str(exc)
        result["traceback"] = traceback.format_exc()

    return result


def begin_load_practice_from_item(window: sg.Window, user_id: int, token: str, item: dict):
    knowledge_id = get_knowledge_id_from_item(item)

    if knowledge_id is None:
        window["-STATUS-"].update("当前知识点没有 knowledge_id，无法进入刷题。")
        return

    window["-STATUS-"].update(f"正在加载知识点 {knowledge_id} 的练习题...")
    window["-PRACTICE_KNOWLEDGE_ID-"].update(str(knowledge_id))
    window.perform_long_operation(
        lambda: load_practice_data(user_id, token, knowledge_id, item),
        "-PRACTICE_LOADED-",
    )


def begin_load_practice_by_input(window: sg.Window, user_id: int, token: str, values: dict):
    text = values.get("-PRACTICE_KNOWLEDGE_ID-", "").strip()

    if not text.isdigit():
        window["-STATUS-"].update("请输入有效的 knowledge_id。")
        return

    knowledge_id = int(text)
    window["-STATUS-"].update(f"正在加载知识点 {knowledge_id} 的练习题...")
    window.perform_long_operation(
        lambda: load_practice_data(user_id, token, knowledge_id, None),
        "-PRACTICE_LOADED-",
    )


def update_practice_loaded(window: sg.Window, result: dict):
    if not isinstance(result, dict):
        window["-STATUS-"].update("刷题页加载结果异常。")
        return

    if not result.get("ok"):
        window["-STATUS-"].update("刷题页加载失败。")
        window["-PRACTICE_ANALYSIS-"].update(result.get("error", "加载失败。"))
        return

    knowledge_id = result.get("knowledge_id")
    knowledge_item = result.get("knowledge_item") or {}
    detail = result.get("detail")
    progress = result.get("progress")
    questions = result.get("questions", [])

    practice_state["knowledge_id"] = knowledge_id
    practice_state["knowledge_item"] = knowledge_item
    practice_state["knowledge_name"] = get_knowledge_name_from_item(knowledge_item)
    practice_state["questions"] = questions
    practice_state["question_labels"] = [
        make_question_label(question, idx, recommended=(idx == 1))
        for idx, question in enumerate(questions, start=1)
    ]
    practice_state["current_index"] = 0

    mastery = extract_mastery_for_knowledge(progress, knowledge_id)
    if mastery is None:
        mastery = extract_mastery_for_knowledge(detail, knowledge_id)
    if mastery is None:
        mastery = 0.0

    practice_state["mastery"] = mastery

    title = practice_state["knowledge_name"] or f"知识点 {knowledge_id}"
    window["-PRACTICE_KNOWLEDGE_TITLE-"].update(f"当前知识点：{title}")
    window["-PRACTICE_ORDER-"].update(values=practice_state["question_labels"], set_to_index=[0])
    window["-PRACTICE_KNOWLEDGE_INFO-"].update(
        f"knowledge_id: {knowledge_id}\n"
        f"name: {title}\n"
        f"mastery: {int(mastery * 100)}%\n\n"
        f"detail:\n{pretty_json(detail)}"
    )
    draw_mastery_gauge(window, mastery)
    render_current_question(window)

    if result.get("error"):
        window["-STATUS-"].update("练习加载完成，但部分接口有提示。")
        window["-PRACTICE_ANALYSIS-"].update(result.get("error"))
    else:
        window["-STATUS-"].update("练习加载完成。")


def render_current_question(window: sg.Window):
    questions = practice_state.get("questions", [])
    index = practice_state.get("current_index", 0)

    if not questions:
        return

    if index < 0:
        index = 0
    if index >= len(questions):
        index = len(questions) - 1

    practice_state["current_index"] = index

    question = questions[index]
    qid = get_obj_id(question, default="")
    stem = get_question_stem(question)
    options = get_question_options(question)

    practice_state["current_options"] = options
    practice_state["question_started_at"] = time.time()

    window["-PRACTICE_QUESTION_TITLE-"].update(f"第 {index + 1} 题 / 共 {len(questions)} 题    题目ID：{qid}")
    window["-PRACTICE_STEM-"].update(stem)
    window["-PRACTICE_ANALYSIS-"].update("请选择答案后提交。")

    radio_keys = ["-PRACTICE_OPT_A-", "-PRACTICE_OPT_B-", "-PRACTICE_OPT_C-", "-PRACTICE_OPT_D-"]
    for key in radio_keys:
        window[key].update(value=False, visible=False, text="")

    for idx, (letter, text) in enumerate(options[:4]):
        window[radio_keys[idx]].update(text=f"{letter}. {text}", visible=True, value=False)

    labels = practice_state.get("question_labels", [])
    if labels and index < len(labels):
        window["-PRACTICE_ORDER-"].update(set_to_index=[index])


def goto_question(window: sg.Window, index: int):
    questions = practice_state.get("questions", [])
    if not questions:
        return

    practice_state["current_index"] = max(0, min(index, len(questions) - 1))
    render_current_question(window)


def select_question_from_order(window: sg.Window, values: dict):
    selected = values.get("-PRACTICE_ORDER-")
    if not isinstance(selected, list) or not selected:
        return

    label = selected[0]
    labels = practice_state.get("question_labels", [])
    if label in labels:
        goto_question(window, labels.index(label))


def begin_next_recommended(window: sg.Window, user_id: int, token: str):
    knowledge_id = practice_state.get("knowledge_id")
    if knowledge_id is None:
        window["-STATUS-"].update("请先加载知识点。")
        return

    window["-STATUS-"].update("正在获取下一道推荐题...")
    window.perform_long_operation(
        lambda: {
            "ok": True,
            "question": unwrap_data(get_next_question(user_id, token, knowledge_id=knowledge_id)),
        },
        "-PRACTICE_NEXT_RECOMMENDED_DONE-",
    )


def update_next_recommended(window: sg.Window, result: dict):
    if not isinstance(result, dict) or not result.get("ok"):
        window["-STATUS-"].update("获取推荐题失败。")
        window["-PRACTICE_ANALYSIS-"].update(pretty_json(result))
        return

    question = result.get("question")
    if not isinstance(question, dict):
        window["-STATUS-"].update("后端没有返回推荐题目。")
        return

    qid = get_obj_id(question)
    questions = practice_state.get("questions", [])

    for index, old_question in enumerate(questions):
        if get_obj_id(old_question) == qid:
            goto_question(window, index)
            window["-STATUS-"].update(f"已切换到推荐题目：{qid}")
            return

    questions.insert(0, question)
    practice_state["questions"] = questions
    practice_state["question_labels"] = [
        make_question_label(q, idx, recommended=(idx == 1))
        for idx, q in enumerate(questions, start=1)
    ]
    window["-PRACTICE_ORDER-"].update(values=practice_state["question_labels"], set_to_index=[0])
    goto_question(window, 0)
    window["-STATUS-"].update(f"已加载新的推荐题目：{qid}")


def begin_submit_current_answer(window: sg.Window, user_id: int, token: str, values: dict):
    questions = practice_state.get("questions", [])
    index = practice_state.get("current_index", 0)

    if not questions:
        window["-STATUS-"].update("当前没有题目。")
        return

    question = questions[index]
    question_id = get_obj_id(question)

    if question_id is None:
        window["-STATUS-"].update("当前题目没有 question_id，无法提交。")
        return

    user_answer = get_selected_answer(values)
    if not user_answer:
        window["-STATUS-"].update("请先选择一个答案。")
        return

    correct_answer = get_correct_answer(question)
    correct = is_answer_correct(user_answer, correct_answer)
    quality_q = 5 if correct is True else 2 if correct is False else 4

    started_at = practice_state.get("question_started_at")
    time_spent = round(time.time() - started_at, 2) if started_at else None

    window["-STATUS-"].update("正在提交答案，请稍候...")
    window.perform_long_operation(
        lambda: submit_current_answer_data(
            user_id=user_id,
            token=token,
            question=question,
            question_id=question_id,
            user_answer=user_answer,
            correct_answer=correct_answer,
            is_correct=correct,
            quality_q=quality_q,
            time_spent=time_spent,
        ),
        "-PRACTICE_SUBMIT_DONE-",
    )


def submit_current_answer_data(
    user_id: int,
    token: str,
    question: dict,
    question_id: int,
    user_answer: str,
    correct_answer: Optional[str],
    is_correct: Optional[bool],
    quality_q: int,
    time_spent: Optional[float],
) -> dict:
    """只负责提交答案和刷新掌握度，不在这里请求 AI 解析。"""
    knowledge_id = practice_state.get("knowledge_id")

    result = {
        "ok": True,
        "submit_result": None,
        "detail": None,
        "progress": None,
        "question": question,
        "question_id": question_id,
        "knowledge_id": knowledge_id,
        "user_id": user_id,
        "user_answer": user_answer,
        "correct_answer": correct_answer,
        "is_correct": is_correct,
        "quality_q": quality_q,
        "time_spent": time_spent,
        "error": "",
    }

    try:
        submit_result = submit_answer(
            user_id=user_id,
            question_id=question_id,
            user_answer=user_answer,
            quality_q=quality_q,
            time_spent_seconds=time_spent,
            token=token,
        )
        result["submit_result"] = submit_result
        result["correct_answer"] = extract_correct_answer_from_submit(submit_result, correct_answer)
        result["is_correct"] = extract_is_correct_from_submit(
            submit_result,
            user_answer=user_answer,
            correct_answer=result.get("correct_answer"),
            fallback=is_correct,
        )
    except Exception as exc:
        result["ok"] = False
        result["error"] += f"POST /api/education/submit 调用失败：{exc}\n"

    if knowledge_id is not None:
        try:
            result["detail"] = get_knowledge_detail(knowledge_id, user_id, token)
        except Exception as exc:
            result["error"] += f"GET /api/knowledge/detail/{knowledge_id} 调用失败：{exc}\n"

        try:
            result["progress"] = get_progress(user_id, token)
        except Exception as exc:
            result["error"] += f"GET /api/education/progress/{user_id} 调用失败：{exc}\n"

    return result

def update_submit_result(window: sg.Window, result: dict):
    if not isinstance(result, dict):
        window["-STATUS-"].update("提交结果异常。")
        return

    window["-PRACTICE_ANALYSIS-"].update(build_judgement_text(result))

    knowledge_id = practice_state.get("knowledge_id")
    mastery = extract_mastery_for_knowledge(result.get("progress"), knowledge_id)
    if mastery is None:
        mastery = extract_mastery_for_knowledge(result.get("detail"), knowledge_id)

    if mastery is not None:
        practice_state["mastery"] = mastery
        draw_mastery_gauge(window, mastery)

    window["-PRACTICE_KNOWLEDGE_INFO-"].update(
        f"knowledge_id: {knowledge_id}\n"
        f"name: {practice_state.get('knowledge_name') or '暂无'}\n"
        f"mastery: {int((practice_state.get('mastery') or 0) * 100)}%\n\n"
        f"detail:\n{pretty_json(result.get('detail'))}"
    )

    if result.get("ok"):
        window["-STATUS-"].update("已判题，正在生成 AI 解析...")
    else:
        window["-STATUS-"].update("答案提交失败，AI 解析不会影响判题结果。")

    begin_generate_answer_analysis(window, result)


def generate_answer_analysis_data(result: dict) -> dict:
    question = result.get("question") or {}
    knowledge_id = result.get("knowledge_id") or practice_state.get("knowledge_id")

    analysis_result = None
    error = ""
    try:
        analysis_result = generate_answer_analysis(
            learner_id=str(result.get("user_id") or "default"),
            knowledge_id=str(knowledge_id or ""),
            question=get_question_stem(question) if isinstance(question, dict) else "暂无题干",
            user_answer=str(result.get("user_answer") or ""),
            correct_answer=str(result.get("correct_answer") or "暂无标准答案"),
            is_correct=result.get("is_correct"),
        )
    except Exception as exc:
        error = f"POST /api/tutor/answer-analysis 调用失败：{exc}"

    return {
        "ok": not bool(error),
        "base_result": result,
        "analysis_result": analysis_result,
        "error": error,
    }


def begin_generate_answer_analysis(window: sg.Window, result: dict):
    window.perform_long_operation(
        lambda: generate_answer_analysis_data(result),
        "-PRACTICE_ANALYSIS_DONE-",
    )


def update_analysis_result(window: sg.Window, result: dict):
    if not isinstance(result, dict):
        window["-STATUS-"].update("AI 解析结果异常。")
        return

    base_result = result.get("base_result") or {}
    analysis_text = extract_analysis_text(result.get("analysis_result"))

    if not analysis_text:
        if result.get("error"):
            analysis_text = "AI 解析接口异常，但判题结果已正常返回。\n" + result.get("error")
        else:
            analysis_text = "后端未返回单独的 AI 解析文本。"

    window["-PRACTICE_ANALYSIS-"].update(build_judgement_text(base_result, analysis_text=analysis_text))

    if result.get("ok"):
        window["-STATUS-"].update("判题结果和 AI 解析已返回。")
    else:
        window["-STATUS-"].update("判题结果已返回，AI 解析接口异常。")

def request_hint_data(user_id: int, knowledge_id: int, token: str, question_id: Optional[int]) -> dict:
    try:
        return {
            "ok": True,
            "hint": request_hint(user_id, knowledge_id, token, question_id=question_id),
            "error": "",
        }
    except Exception as exc:
        return {
            "ok": False,
            "hint": None,
            "error": f"POST /api/education/hint 调用失败：{exc}",
        }


def begin_request_hint(window: sg.Window, user_id: int, token: str):
    knowledge_id = practice_state.get("knowledge_id")
    questions = practice_state.get("questions", [])
    index = practice_state.get("current_index", 0)

    if knowledge_id is None or not questions:
        window["-STATUS-"].update("请先加载题目。")
        return

    question_id = get_obj_id(questions[index])

    window["-STATUS-"].update("正在请求提示...")
    window["-PRACTICE_ANALYSIS-"].update("⏳ 正在生成提示，请稍候...")
    window.perform_long_operation(
        lambda: request_hint_data(user_id, knowledge_id, token, question_id),
        "-PRACTICE_HINT_DONE-",
    )


def update_hint_result(window: sg.Window, result: dict):
    if not isinstance(result, dict) or not result.get("ok"):
        window["-STATUS-"].update("请求提示失败，但不会影响继续答题。")
        error = result.get("error") if isinstance(result, dict) else "未知错误"
        window["-PRACTICE_ANALYSIS-"].update(
            "提示接口异常，不能生成提示。\n\n"
            f"接口调用提示：\n{error}"
        )
        return

    hint_text = extract_analysis_text(result.get("hint"))
    if not hint_text:
        hint_text = pretty_json(result.get("hint"))

    window["-PRACTICE_ANALYSIS-"].update(f"提示：\n\n{hint_text}")
    window["-STATUS-"].update("提示已返回。")
