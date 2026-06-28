import json
import traceback
from typing import Any, Optional

import PySimpleGUI as sg

from desktop_gui.api_client.education_api import (
    get_answer_history,
    get_learning_report,
    get_progress,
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


def extract_list(data: Any, keys: tuple) -> list:
    data = unwrap_data(data)

    if isinstance(data, list):
        return data

    if isinstance(data, dict):
        for key in keys:
            value = data.get(key)
            if isinstance(value, list):
                return value

        for value in data.values():
            found = extract_list(value, keys)
            if found:
                return found

    return []


def get_knowledge_id(item: Any) -> str:
    return safe_text(
        deep_get(
            item,
            (
                "knowledge_id",
                "id",
                "point_id",
            ),
        )
    )


def get_knowledge_name(item: Any) -> str:
    return safe_text(
        deep_get(
            item,
            (
                "knowledge_name",
                "name",
                "title",
                "point_name",
            ),
        )
    )


def progress_to_row(item: dict) -> list:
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

    subject = deep_get(item, ("subject",), default="暂无")
    attempts = deep_get(item, ("attempts", "answer_count", "try_count"), default="暂无")
    correct_attempts = deep_get(item, ("correct_attempts", "correct_count"), default="暂无")
    streak = deep_get(item, ("streak",), default="暂无")
    confidence = deep_get(item, ("confidence",), default="暂无")

    return [
        get_knowledge_id(item),
        get_knowledge_name(item),
        safe_text(subject),
        mastery_text,
        safe_text(attempts),
        safe_text(correct_attempts),
        safe_text(streak),
        safe_text(confidence),
    ]


def answer_to_row(item: dict) -> list:
    question_id = deep_get(item, ("question_id", "id"), default="暂无")
    knowledge_id = deep_get(item, ("knowledge_id",), default="暂无")
    user_answer = deep_get(item, ("user_answer", "answer"), default="暂无")
    is_correct = deep_get(item, ("is_correct", "correct"), default="暂无")
    quality_q = deep_get(item, ("quality_q", "quality"), default="暂无")
    created_at = deep_get(item, ("created_at", "answered_at", "submit_time", "time"), default="暂无")

    return [
        safe_text(question_id),
        safe_text(knowledge_id),
        safe_text(user_answer),
        safe_text(is_correct),
        safe_text(quality_q),
        safe_text(created_at),
    ]


def calc_average_mastery(progress_items: list) -> Optional[float]:
    values = []

    for item in progress_items:
        mastery = normalize_mastery(
            deep_get(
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
        )
        if mastery is not None:
            values.append(mastery)

    if not values:
        return None

    return sum(values) / len(values)


def calc_accuracy(answer_items: list) -> Optional[float]:
    values = []

    for item in answer_items:
        value = deep_get(item, ("is_correct", "correct"), default=None)

        if isinstance(value, bool):
            values.append(value)
        elif isinstance(value, str):
            text = value.strip().lower()
            if text in ("true", "1", "yes", "正确"):
                values.append(True)
            elif text in ("false", "0", "no", "错误"):
                values.append(False)

    if not values:
        return None

    return sum(1 for item in values if item) / len(values)


def make_report_layout():
    return [
        [
            sg.Text("学习报告", font=("Arial", 22, "bold"), text_color="#1F2937"),
            sg.Push(),
            sg.Button("刷新学习报告", key="-REPORT_REFRESH-", button_color=("white", "#2B6CB0")),
        ],
        [
            sg.Text(
                "根据 /api/education/report/{user_id}、/api/education/progress/{user_id}、/api/education/answers/{user_id} 展示学习统计。",
                text_color="#666666",
                font=("Arial", 11),
            )
        ],
        [sg.HorizontalSeparator()],
        [
            sg.Frame(
                "累计答题",
                [[sg.Text("0", key="-REPORT_TOTAL_ANSWERS-", font=("Arial", 24, "bold"), text_color="#2B6CB0")]],
                size=(210, 90),
            ),
            sg.Frame(
                "正确率",
                [[sg.Text("暂无", key="-REPORT_ACCURACY-", font=("Arial", 24, "bold"), text_color="#2F855A")]],
                size=(210, 90),
            ),
            sg.Frame(
                "平均掌握度",
                [[sg.Text("暂无", key="-REPORT_AVG_MASTERY-", font=("Arial", 24, "bold"), text_color="#805AD5")]],
                size=(210, 90),
            ),
            sg.Frame(
                "知识点数量",
                [[sg.Text("0", key="-REPORT_KNOWLEDGE_COUNT-", font=("Arial", 24, "bold"), text_color="#B7791F")]],
                size=(210, 90),
            ),
        ],
        [
            sg.Frame(
                "知识点 Mastery 可视化",
                [
                    [
                        sg.Graph(
                            canvas_size=(880, 180),
                            graph_bottom_left=(0, 0),
                            graph_top_right=(880, 180),
                            key="-REPORT_MASTERY_GRAPH-",
                            background_color="white",
                        )
                    ]
                ],
                expand_x=True,
            )
        ],
        [
            sg.Frame(
                "知识点掌握情况",
                [
                    [
                        sg.Table(
                            values=[],
                            headings=["知识点ID", "知识点", "学科", "Mastery", "尝试", "正确", "连续", "置信度"],
                            key="-REPORT_PROGRESS_TABLE-",
                            num_rows=8,
                            auto_size_columns=False,
                            col_widths=[9, 22, 12, 10, 8, 8, 8, 10],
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
                "最近答题历史",
                [
                    [
                        sg.Table(
                            values=[],
                            headings=["题目ID", "知识点ID", "我的答案", "是否正确", "quality_q", "时间"],
                            key="-REPORT_ANSWER_TABLE-",
                            num_rows=7,
                            auto_size_columns=False,
                            col_widths=[10, 10, 14, 10, 10, 24],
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
                "接口返回摘要",
                [
                    [
                        sg.Multiline(
                            "",
                            key="-REPORT_RAW-",
                            size=(94, 8),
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


def load_report_data(user_id: int, token: str) -> dict:
    result = {
        "ok": True,
        "report": None,
        "progress": None,
        "answers": None,
        "error": "",
    }

    try:
        result["report"] = get_learning_report(user_id, token)
    except Exception as exc:
        result["ok"] = False
        result["error"] += f"GET /api/education/report/{user_id} 调用失败：{exc}\n"

    try:
        result["progress"] = get_progress(user_id, token)
    except Exception as exc:
        result["ok"] = False
        result["error"] += f"GET /api/education/progress/{user_id} 调用失败：{exc}\n"

    try:
        result["answers"] = get_answer_history(user_id, token, limit=20, offset=0)
    except Exception as exc:
        result["ok"] = False
        result["error"] += f"GET /api/education/answers/{user_id} 调用失败：{exc}\n"

    return result


def begin_load_report(window: sg.Window, user_id: int, token: str):
    window["-STATUS-"].update("正在加载学习报告...")
    window.perform_long_operation(
        lambda: load_report_data(user_id, token),
        "-REPORT_LOADED-",
    )


def draw_mastery_chart(window: sg.Window, progress_items: list):
    graph = window["-REPORT_MASTERY_GRAPH-"]
    canvas = graph.Widget
    canvas.delete("all")

    if not progress_items:
        canvas.create_text(440, 90, text="暂无 mastery 数据", font=("Arial", 16), fill="#666666")
        return

    values = []
    labels = []

    for item in progress_items[:12]:
        mastery = normalize_mastery(
            deep_get(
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
        )
        if mastery is None:
            continue

        labels.append(get_knowledge_name(item)[:6])
        values.append(mastery)

    if not values:
        canvas.create_text(440, 90, text="暂无 mastery 数据", font=("Arial", 16), fill="#666666")
        return

    left = 40
    bottom = 145
    bar_width = 45
    gap = 22
    max_height = 110

    canvas.create_line(30, bottom, 850, bottom, fill="#999999")
    canvas.create_line(30, 25, 30, bottom, fill="#999999")

    for idx, value in enumerate(values):
        x1 = left + idx * (bar_width + gap)
        x2 = x1 + bar_width
        y2 = bottom
        y1 = bottom - value * max_height

        canvas.create_rectangle(x1, y1, x2, y2, fill="#2B6CB0", outline="#2B6CB0")
        canvas.create_text((x1 + x2) / 2, y1 - 10, text=f"{int(value * 100)}%", font=("Arial", 9), fill="#1F2937")
        canvas.create_text((x1 + x2) / 2, bottom + 14, text=labels[idx], font=("Arial", 8), fill="#555555")


def update_report_page(window: sg.Window, result: dict):
    if not isinstance(result, dict):
        window["-STATUS-"].update("学习报告加载结果异常。")
        return

    report = result.get("report")
    progress = result.get("progress")
    answers = result.get("answers")

    progress_items = extract_list(
        progress,
        (
            "progress",
            "states",
            "learner_states",
            "knowledge_states",
            "items",
            "records",
            "list",
            "data",
        ),
    )

    answer_items = extract_list(
        answers,
        (
            "answers",
            "answer_history",
            "history",
            "items",
            "records",
            "list",
            "data",
        ),
    )

    total_answers = deep_get(
        report,
        (
            "total_answers",
            "answered_count",
            "answer_count",
            "practice_count",
        ),
        default=None,
    )
    if total_answers is None:
        total_answers = len(answer_items)

    accuracy = deep_get(
        report,
        (
            "accuracy",
            "correct_rate",
            "correct_ratio",
        ),
        default=None,
    )
    accuracy_value = normalize_mastery(accuracy)
    if accuracy_value is None:
        accuracy_value = calc_accuracy(answer_items)

    avg_mastery = deep_get(
        report,
        (
            "avg_mastery",
            "average_mastery",
            "mastery",
        ),
        default=None,
    )
    avg_mastery_value = normalize_mastery(avg_mastery)
    if avg_mastery_value is None:
        avg_mastery_value = calc_average_mastery(progress_items)

    window["-REPORT_TOTAL_ANSWERS-"].update(str(total_answers))
    window["-REPORT_ACCURACY-"].update("暂无" if accuracy_value is None else f"{int(accuracy_value * 100)}%")
    window["-REPORT_AVG_MASTERY-"].update("暂无" if avg_mastery_value is None else f"{int(avg_mastery_value * 100)}%")
    window["-REPORT_KNOWLEDGE_COUNT-"].update(str(len(progress_items)))

    window["-REPORT_PROGRESS_TABLE-"].update(
        values=[progress_to_row(item) for item in progress_items[:50]]
    )
    window["-REPORT_ANSWER_TABLE-"].update(
        values=[answer_to_row(item) for item in answer_items[:50]]
    )

    draw_mastery_chart(window, progress_items)

    raw = ""
    if result.get("error"):
        raw += "接口调用提示：\n"
        raw += result.get("error", "")
        raw += "\n"

    raw += "Learning Report 返回：\n"
    raw += pretty_json(report)
    raw += "\n\nProgress 返回：\n"
    raw += pretty_json(progress)
    raw += "\n\nAnswer History 返回：\n"
    raw += pretty_json(answers)

    window["-REPORT_RAW-"].update(raw)
    window["-STATUS-"].update("学习报告加载完成。")
