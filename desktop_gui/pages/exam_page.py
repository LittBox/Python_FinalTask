import json
import re
import traceback
from datetime import datetime
from typing import Any, Optional

import PySimpleGUI as sg

from desktop_gui.api_client.education_api import list_questions as list_bank_questions
from desktop_gui.api_client.knowledge_api import get_all_points

from desktop_gui.api_client.exam_api import (
    add_exam_question,
    create_exam,
    delete_exam,
    get_my_exam_submissions,
    get_exam_submission_detail,
    list_exam_classes,
    list_exam_questions,
    list_exam_submissions,
    list_exams,
    remove_exam_question,
    review_exam_submission,
    start_exam,
    submit_exam,
    update_exam,
)


exam_state = {
    "role": "student",
    "classes": [],
    "exams": [],
    "submissions": [],
    "current_exam_id": None,
    "current_exam": None,
    "current_exam_item": None,
    "questions": [],
    "answers": {},
    "bank_questions": [],
    "bank_subject": "",
    "knowledge_points": [],
    "knowledge_id_to_name": {},
    "knowledge_id_to_subject": {},
    "current_submission_detail": None,
    "submission_answer_details": [],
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


def extract_list(data: Any, keys: tuple = ("items", "records", "list", "data")) -> list:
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


def to_int_or_none(value: Any) -> Optional[int]:
    if isinstance(value, int):
        return value
    if isinstance(value, str) and value.strip().isdigit():
        return int(value.strip())
    return None


def get_exam_id(item: Any) -> Optional[int]:
    return to_int_or_none(deep_get(item, ("exam_id", "id", "e_id")))


def get_class_id(item: Any) -> Optional[int]:
    return to_int_or_none(deep_get(item, ("class_id", "teaching_class_id", "id")))


def get_question_id(item: Any) -> Optional[int]:
    return to_int_or_none(deep_get(item, ("question_id", "id", "q_id")))


def get_knowledge_id(item: Any) -> Optional[int]:
    return to_int_or_none(deep_get(item, ("knowledge_id", "knowledgePointId", "kid")))


def get_knowledge_point_id(item: Any) -> Optional[int]:
    return to_int_or_none(deep_get(item, ("knowledge_id", "id", "knowledgePointId", "kid")))


def get_knowledge_name_by_id(knowledge_id: Any) -> str:
    kid = to_int_or_none(knowledge_id)
    if kid is None:
        return "未关联知识点"
    return exam_state.get("knowledge_id_to_name", {}).get(kid, f"知识点 {kid}")


def get_exam_subject(item: Optional[dict] = None, values: Optional[dict] = None) -> str:
    item = item or exam_state.get("current_exam_item") or {}
    subject = deep_get(item, ("course_name", "subject", "course", "course_title"), default="")
    if isinstance(subject, dict):
        subject = subject.get("course_name") or subject.get("name") or ""
    subject = safe_text(subject, default="")
    if not subject and values:
        combo = values.get("-EXAM_CLASS_COMBO-", "") or ""
        # combo format: [3] 计算机网络 / 计算机网络1班 / 2026春季
        if "]" in combo and "/" in combo:
            subject = combo.split("]", 1)[1].split("/", 1)[0].strip()
    return subject.strip()


def build_knowledge_maps(points: list) -> tuple[dict, dict]:
    id_to_name = {}
    id_to_subject = {}
    for point in points or []:
        kid = get_knowledge_point_id(point)
        if kid is None:
            continue
        name = deep_get(point, ("name", "knowledge_name", "title"), default=f"知识点 {kid}")
        subject = deep_get(point, ("subject", "course_name"), default="")
        id_to_name[kid] = safe_text(name, default=f"知识点 {kid}")
        id_to_subject[kid] = safe_text(subject, default="")
    return id_to_name, id_to_subject


def bank_question_to_row(item: dict) -> list:
    knowledge_id = get_knowledge_id(item)
    stem = deep_get(item, ("stem", "question", "title", "content", "q_content", "question_text", "question_content"), default="暂无")
    return [
        safe_text(get_question_id(item)),
        get_knowledge_name_by_id(knowledge_id),
        safe_text(deep_get(item, ("question_type", "type", "q_type"), default="暂无")),
        safe_text(deep_get(item, ("difficulty",), default="暂无")),
        safe_text(stem)[:48],
        safe_text(deep_get(item, ("answer", "correct_answer"), default="暂无"))[:16],
    ]


def get_exam_submit_id(item: Any) -> Optional[int]:
    return to_int_or_none(deep_get(item, ("exam_submit_id", "submit_id", "submission_id", "id")))


def class_display(item: dict) -> str:
    class_id = get_class_id(item)
    course_name = deep_get(item, ("course_name", "course", "course_title"), default="课程")
    class_name = deep_get(item, ("class_name", "name"), default="教学班")
    semester = deep_get(item, ("semester",), default="")
    return f"[{class_id}] {course_name} / {class_name} / {semester}"


def parse_class_id_from_combo(text: str) -> Optional[int]:
    text = (text or "").strip()
    if text.startswith("[") and "]" in text:
        inside = text[1:text.index("]")]
        if inside.isdigit():
            return int(inside)
    if text.isdigit():
        return int(text)
    return None


def exam_to_row(item: dict) -> list:
    return [
        safe_text(get_exam_id(item)),
        safe_text(deep_get(item, ("title", "exam_name", "name"), default="暂无")),
        safe_text(deep_get(item, ("class_id",), default="暂无")),
        safe_text(deep_get(item, ("class_name",), default="暂无")),
        safe_text(deep_get(item, ("course_name", "course", "course_title"), default="暂无")),
        safe_text(deep_get(item, ("exam_type", "type", "e_type"), default="暂无")),
        safe_text(deep_get(item, ("duration_minutes", "duration"), default="暂无")),
        safe_text(deep_get(item, ("status",), default="暂无")),
    ]


def question_to_row(item: dict) -> list:
    question_id = get_question_id(item)
    stem = deep_get(item, ("stem", "question", "title", "content", "q_content", "question_text", "question_content"), default="暂无")
    question_type = deep_get(item, ("question_type", "type", "q_type", "question_type_name"), default="暂无")
    score = deep_get(item, ("score", "question_score"), default="暂无")
    sort_order = deep_get(item, ("sort_order", "sort_no"), default="暂无")
    row = [
        safe_text(question_id),
        safe_text(question_type),
        safe_text(stem)[:46],
        safe_text(score),
        safe_text(sort_order),
    ]
    # “我的答案”只属于学生作答过程，教师端/管理员端的试卷题目表不显示该列。
    # 教师查看学生答案请使用下方“每题作答明细表”。
    if exam_state.get("role") == "student":
        current_answer = exam_state.get("answers", {}).get(str(question_id), "")
        row.append(safe_text(current_answer, default="未作答"))
    return row


def submission_review_status(item: dict) -> str:
    comment = deep_get(item, ("teacher_comment", "comment"), default="")
    reviewed = deep_get(item, ("review_status", "status"), default="")
    if str(reviewed).strip() in ("已批改", "reviewed", "graded"):
        return "已批改"
    if comment is not None and str(comment).strip():
        return "已批改"
    return "待批改"


def submission_to_row(item: dict) -> list:
    return [
        safe_text(get_exam_submit_id(item)),
        safe_text(deep_get(item, ("student_no",), default="暂无")),
        safe_text(deep_get(item, ("student_name",), default="暂无")),
        safe_text(deep_get(item, ("exam_id", "e_id"), default="暂无")),
        safe_text(deep_get(item, ("total_score", "score"), default="暂无")),
        submission_review_status(item),
        safe_text(deep_get(item, ("teacher_comment", "comment"), default="暂无"))[:18],
        safe_text(deep_get(item, ("submitted_at", "submit_time", "created_at"), default="暂无")),
    ]


def my_submission_to_row(item: dict) -> list:
    return [
        safe_text(get_exam_submit_id(item)),
        safe_text(deep_get(item, ("exam_title", "title", "exam_name"), default="暂无")),
        safe_text(deep_get(item, ("class_name",), default="暂无")),
        safe_text(deep_get(item, ("course_name",), default="暂无")),
        safe_text(deep_get(item, ("total_score", "score"), default="暂无")),
        submission_review_status(item),
        safe_text(deep_get(item, ("teacher_comment", "comment"), default="暂无"))[:20],
        safe_text(deep_get(item, ("submitted_at", "submit_time", "created_at"), default="暂无")),
    ]



def get_submission_answer_details(item: Any) -> list:
    """Return per-question answer details in a table-friendly form."""
    item = unwrap_data(item)
    if not isinstance(item, dict):
        return []
    for key in ("answer_details", "question_details", "answers_detail", "details"):
        value = item.get(key)
        if isinstance(value, list):
            return value
    answers = item.get("answers_json") or item.get("answers") or item.get("answer_map")
    if isinstance(answers, dict):
        rows = []
        for qid, ans in answers.items():
            if isinstance(ans, dict):
                row = dict(ans)
                row.setdefault("question_id", qid)
                rows.append(row)
            else:
                rows.append({"question_id": qid, "user_answer": ans})
        return rows
    if isinstance(answers, list):
        return answers
    return []


def judge_text(value: Any) -> str:
    if value is True:
        return "正确"
    if value is False:
        return "错误"
    text = str(value).strip().lower() if value is not None else ""
    if text in ("true", "1", "yes", "y", "correct", "right", "正确"):
        return "正确"
    if text in ("false", "0", "no", "n", "wrong", "incorrect", "错误"):
        return "错误"
    return "未判定"


def answer_detail_to_row(item: dict, index: int) -> list:
    question_id = get_question_id(item)
    stem = deep_get(item, ("stem", "question", "title", "content", "q_content", "question_text", "question_content"), default="暂无")
    question_type = deep_get(item, ("question_type", "type", "q_type", "question_type_name"), default="暂无")
    user_answer = deep_get(item, ("user_answer", "student_answer", "answer_value", "answer"), default="")
    correct_answer = deep_get(item, ("correct_answer", "standard_answer", "right_answer", "answer"), default="暂无")
    # 如果只有 answer 字段且没有 user_answer，answer 更可能是标准答案，不把它重复显示成学生答案。
    if user_answer == correct_answer and not any(k in item for k in ("user_answer", "student_answer", "answer_value")):
        user_answer = "暂无"
    is_correct = deep_get(item, ("is_correct", "correct"), default=None)
    earned_score = deep_get(item, ("earned_score", "score", "question_score"), default="暂无")
    explanation = deep_get(item, ("explanation", "analysis", "解析"), default="暂无")
    return [
        str(index),
        safe_text(question_id),
        safe_text(question_type),
        safe_text(stem)[:34],
        safe_text(user_answer, default="未作答")[:12],
        safe_text(correct_answer)[:12],
        judge_text(is_correct),
        safe_text(earned_score),
        safe_text(explanation)[:28],
    ]


def update_submission_answer_table(window: sg.Window, item: Any):
    details = get_submission_answer_details(item)
    exam_state["current_submission_detail"] = item if isinstance(item, dict) else None
    exam_state["submission_answer_details"] = details
    try:
        window["-EXAM_SUBMISSION_ANSWER_TABLE-"].update(values=[answer_detail_to_row(q, idx) for idx, q in enumerate(details, 1)])
    except Exception:
        pass
    return details


def clear_submission_answer_table(window: sg.Window):
    exam_state["current_submission_detail"] = None
    exam_state["submission_answer_details"] = []
    try:
        window["-EXAM_SUBMISSION_ANSWER_TABLE-"].update(values=[])
    except Exception:
        pass

def get_options_text(question: dict) -> str:
    parts = []
    raw_options = question.get("options") if isinstance(question, dict) else None
    if isinstance(raw_options, dict):
        for key in ("A", "B", "C", "D", "a", "b", "c", "d"):
            if key in raw_options:
                parts.append(f"{key.upper()}. {raw_options[key]}")
    elif isinstance(raw_options, list):
        for idx, value in enumerate(raw_options[:4]):
            letter = chr(ord("A") + idx)
            parts.append(f"{letter}. {value}")
    if isinstance(question, dict):
        for letter, key in (("A", "option_a"), ("B", "option_b"), ("C", "option_c"), ("D", "option_d")):
            value = question.get(key)
            if value:
                parts.append(f"{letter}. {value}")
    return "\n".join(parts)


def build_question_detail_text(question: dict, current_answer: str = "") -> str:
    question_id = get_question_id(question)
    stem = deep_get(question, ("stem", "question", "title", "content", "q_content", "question_text", "question_content"), default="暂无题干")
    options = get_options_text(question)
    score = deep_get(question, ("score", "question_score"), default="暂无")
    sort_order = deep_get(question, ("sort_order", "sort_no"), default="暂无")
    correct_answer = deep_get(question, ("answer", "correct_answer"), default=None)
    user_answer = deep_get(question, ("user_answer",), default=current_answer)
    earned_score = deep_get(question, ("earned_score",), default=None)
    is_correct = deep_get(question, ("is_correct",), default=None)
    text = (
        f"题目ID：{question_id}\n"
        f"分值：{safe_text(score)}    顺序：{safe_text(sort_order)}\n\n"
        f"题干：\n{stem}\n\n"
        f"选项：\n{options if options else '暂无选项'}\n\n"
        f"当前答案：{user_answer or '未作答'}"
    )
    if correct_answer is not None:
        text += f"\n正确答案：{correct_answer}"
    if is_correct is not None:
        text += f"\n是否正确：{'正确' if is_correct else '错误'}"
    if earned_score is not None:
        text += f"\n本题得分：{earned_score}"
    text += "\n\n原始题目数据：\n" + pretty_json(question)
    return text


def make_exam_layout(role: str = "student"):
    role = (role or "student").lower().strip()
    is_student = role == "student"
    is_teacher = role in ("teacher", "admin")
    return [
        [
            sg.Text("考试中心", font=("Arial", 22, "bold"), text_color="#1F2937"),
            sg.Push(),
            sg.Combo(["全部", "published", "draft", "closed"], default_value="published", key="-EXAM_STATUS-", size=(14, 1), readonly=True),
            sg.Button("刷新考试", key="-EXAM_REFRESH-", button_color=("white", "#2B6CB0")),
        ],
        [sg.Text("考试按教学班发布：学生只能看到自己已选教学班的考试；教师只能管理自己教学班的考试。", text_color="#666666", font=("Arial", 11))],
        [sg.HorizontalSeparator()],
        [sg.Text("当前模式：", font=("Arial", 12, "bold")), sg.Text("", key="-EXAM_MODE_TEXT-", font=("Arial", 12, "bold"), text_color="#2B6CB0")],
        [
            sg.Frame(
                "教师端：发布 / 编辑考试",
                [
                    [
                        sg.Text("考试ID"), sg.Input("", key="-EXAM_EDIT_ID-", size=(8, 1), disabled=True),
                        sg.Text("标题"), sg.Input("", key="-EXAM_TITLE-", size=(24, 1)),
                        sg.Text("教学班"), sg.Combo([], key="-EXAM_CLASS_COMBO-", size=(38, 1), readonly=True),
                    ],
                    [
                        sg.Text("时长"), sg.Input("60", key="-EXAM_DURATION-", size=(8, 1)),
                        sg.Text("类型"), sg.Combo(["quiz", "midterm", "final", "practice"], default_value="quiz", key="-EXAM_TYPE-", size=(12, 1), readonly=True),
                        sg.Text("状态"), sg.Combo(["published", "draft", "closed"], default_value="published", key="-EXAM_EDIT_STATUS-", size=(12, 1), readonly=True),
                        sg.Text("开始"), sg.Input("", key="-EXAM_START_TIME-", size=(20, 1), tooltip="2026-07-01T09:00:00"),
                        sg.Text("结束"), sg.Input("", key="-EXAM_END_TIME-", size=(20, 1), tooltip="2026-07-01T10:00:00"),
                    ],
                    [
                        sg.Input("", key="-EXAM_COURSE_ID-", visible=False),
                        sg.Input("", key="-EXAM_CLASS_ID-", visible=False),
                        sg.Button("发布考试", key="-EXAM_CREATE-", button_color=("white", "#2F855A")),
                        sg.Button("更新选中考试", key="-EXAM_UPDATE-", button_color=("white", "#805AD5")),
                        sg.Button("删除选中考试", key="-EXAM_DELETE-", button_color=("white", "#B00020")),
                    ],
                ],
                key="-EXAM_TEACHER_EDIT_FRAME-",
                expand_x=True,
                visible=is_teacher,
                pad=(0, 6),
            )
        ],
        [
            sg.Frame(
                "考试列表",
                [
                    [
                        sg.Table(
                            values=[],
                            headings=["考试ID", "考试名称", "班级ID", "教学班", "课程", "类型", "时长", "状态"],
                            key="-EXAM_TABLE-",
                            num_rows=7,
                            auto_size_columns=False,
                            col_widths=[8, 22, 8, 20, 18, 10, 8, 10],
                            justification="left",
                            enable_events=True,
                            expand_x=True,
                        )
                    ],
                    [
                        sg.Button("查看考试详情", key="-EXAM_DETAIL-", button_color=("white", "#2B6CB0")),
                        sg.Button("学生端：开始选中考试", key="-EXAM_START-", button_color=("white", "#2F855A"), visible=is_student),
                        sg.Button("教师端：加载试卷题目", key="-EXAM_LOAD_QUESTIONS-", button_color=("white", "#4A5568"), visible=is_teacher),
                    ],
                ],
                expand_x=True,
            )
        ],
        [
            sg.Frame(
                "试卷题目",
                [
                    [
                        sg.Text("当前考试ID"), sg.Input("", key="-EXAM_CURRENT_ID-", size=(10, 1), disabled=True),
                        sg.Text("", key="-EXAM_CURRENT_TITLE-", text_color="#2B6CB0", font=("Arial", 12, "bold")),
                    ],
                    [
                        sg.Frame(
                            "教师端：同学科题库选题",
                            [
                                [
                                    sg.Text("当前题库学科："),
                                    sg.Text("请选择考试", key="-EXAM_BANK_SUBJECT_TEXT-", text_color="#2B6CB0", font=("Arial", 11, "bold")),
                                    sg.Push(),
                                    sg.Button("刷新同学科题库", key="-EXAM_BANK_REFRESH-", button_color=("white", "#2B6CB0")),
                                ],
                                [
                                    sg.Table(
                                        values=[],
                                        headings=["题目ID", "知识点", "题型", "难度", "题干", "答案"],
                                        key="-EXAM_BANK_QUESTION_TABLE-",
                                        num_rows=6,
                                        auto_size_columns=False,
                                        col_widths=[9, 20, 10, 8, 44, 12],
                                        justification="left",
                                        enable_events=True,
                                        expand_x=True,
                                    )
                                ],
                                [sg.Text("操作：先选中上方题库题目，再填写分值和顺序，点击“加入选中/输入题目”。系统会限制为当前考试课程对应学科的题目。", text_color="#666666")],
                            ],
                            key="-EXAM_BANK_FRAME-",
                            visible=is_teacher,
                            expand_x=True,
                            pad=(0, 4),
                        )
                    ],
                    [
                        sg.Text("题目ID", visible=is_teacher), sg.Input("", key="-EXAM_ADD_QUESTION_ID-", size=(10, 1), visible=is_teacher, tooltip="可手填，也可从上方同学科题库表选中后自动填入"),
                        sg.Text("分值", visible=is_teacher), sg.Input("10", key="-EXAM_ADD_SCORE-", size=(8, 1), visible=is_teacher),
                        sg.Text("顺序", visible=is_teacher), sg.Input("0", key="-EXAM_ADD_SORT-", size=(8, 1), visible=is_teacher),
                        sg.Button("加入选中/输入题目", key="-EXAM_ADD_QUESTION-", button_color=("white", "#2F855A"), visible=is_teacher),
                        sg.Button("移除选中题目", key="-EXAM_REMOVE_QUESTION-", button_color=("white", "#B00020"), visible=is_teacher),
                    ],
                    [
                        sg.Table(
                            values=[],
                            headings=(["题目ID", "题型", "题干", "分值", "顺序", "我的答案"] if is_student else ["题目ID", "题型", "题干", "分值", "顺序"]),
                            key="-EXAM_QUESTION_TABLE-",
                            num_rows=8,
                            auto_size_columns=False,
                            col_widths=([9, 10, 48, 8, 8, 12] if is_student else [9, 12, 64, 8, 8]),
                            justification="left",
                            enable_events=True,
                            expand_x=True,
                        )
                    ],
                ],
                key="-EXAM_QUESTION_FRAME-",
                expand_x=True,
                pad=(0, 6),
            )
        ],
        [
            sg.Frame(
                "学生端：试卷作答",
                [[sg.Text("答案"), sg.Input("", key="-EXAM_ANSWER_INPUT-", size=(36, 1)), sg.Button("保存本题答案", key="-EXAM_SAVE_ANSWER-", button_color=("white", "#2B6CB0")), sg.Button("提交试卷", key="-EXAM_SUBMIT-", button_color=("white", "#B00020"))]],
                key="-EXAM_STUDENT_ANSWER_FRAME-",
                expand_x=True,
                visible=is_student,
                pad=(0, 6),
            )
        ],
        [
            sg.Frame(
                "学生端：已提交试卷 / 批改情况",
                [
                    [sg.Text("提交后会在这里看到自己的试卷记录；老师批改后，会显示总分和评语。", text_color="#666666")],
                    [
                        sg.Table(
                            values=[],
                            headings=["提交ID", "考试名称", "教学班", "课程", "总分", "状态", "评语", "提交时间"],
                            key="-EXAM_MY_SUBMISSION_TABLE-",
                            num_rows=5,
                            auto_size_columns=False,
                            col_widths=[9, 18, 16, 14, 8, 8, 20, 22],
                            justification="left",
                            enable_events=True,
                            expand_x=True,
                        )
                    ],
                    [sg.Button("查看我提交的试卷", key="-EXAM_MY_SUBMISSION_DETAIL-", button_color=("white", "#2B6CB0"))],
                ],
                key="-EXAM_STUDENT_SUBMISSION_FRAME-",
                expand_x=True,
                visible=is_student,
                pad=(0, 6),
            )
        ],
        [
            sg.Frame(
                "教师端：学生提交 / 批改复核",
                [
                    [
                        sg.Table(
                            values=[],
                            headings=["提交ID", "学号", "姓名", "考试ID", "总分", "状态", "评语", "提交时间"],
                            key="-EXAM_SUBMISSION_TABLE-",
                            num_rows=6,
                            auto_size_columns=False,
                            col_widths=[9, 13, 12, 8, 8, 8, 18, 22],
                            justification="left",
                            enable_events=True,
                            expand_x=True,
                        )
                    ],
                    [
                        sg.Text("提交ID"), sg.Input("", key="-EXAM_REVIEW_SUBMIT_ID-", size=(10, 1)),
                        sg.Text("总分"), sg.Input("", key="-EXAM_REVIEW_SCORE-", size=(10, 1)),
                        sg.Text("评语"), sg.Input("", key="-EXAM_REVIEW_COMMENT-", size=(42, 1)),
                        sg.Button("查看每题作答", key="-EXAM_SUBMISSION_DETAIL-", button_color=("white", "#2B6CB0")),
                        sg.Button("批改 / 复核选中提交", key="-EXAM_REVIEW_SUBMIT-", button_color=("white", "#805AD5")),
                    ],
                ],
                key="-EXAM_TEACHER_REVIEW_FRAME-",
                expand_x=True,
                visible=is_teacher,
                pad=(0, 6),
            )
        ],
        [
            sg.Frame(
                "每题作答明细表",
                [
                    [sg.Text("选中学生提交后，点击“查看每题作答”，这里会用表格显示每一道题；选中表格行可在下方查看完整题干、选项和解析。", text_color="#666666")],
                    [
                        sg.Table(
                            values=[],
                            headings=["序号", "题目ID", "题型", "题干", "学生答案", "正确答案", "判定", "得分", "解析"],
                            key="-EXAM_SUBMISSION_ANSWER_TABLE-",
                            num_rows=6,
                            auto_size_columns=False,
                            col_widths=[5, 8, 12, 34, 12, 12, 8, 8, 28],
                            justification="left",
                            enable_events=True,
                            expand_x=True,
                        )
                    ],
                ],
                key="-EXAM_SUBMISSION_ANSWER_FRAME-",
                expand_x=True,
                pad=(0, 6),
            )
        ],
        [
            sg.Frame(
                "详情 / 提示",
                [[sg.Multiline("", key="-EXAM_DETAIL_BOX-", size=(96, 8), disabled=True, autoscroll=True, font=("Menlo", 10))]],
                expand_x=True,
            )
        ],
    ]


def update_exam_role_visibility(window: sg.Window, role: str):
    role = (role or "student").lower().strip()
    is_student = role == "student"
    is_teacher = role in ("teacher", "admin")
    for key, visible in (
        ("-EXAM_TEACHER_EDIT_FRAME-", is_teacher),
        ("-EXAM_STUDENT_ANSWER_FRAME-", is_student),
        ("-EXAM_STUDENT_SUBMISSION_FRAME-", is_student),
        ("-EXAM_TEACHER_REVIEW_FRAME-", is_teacher),
        ("-EXAM_BANK_FRAME-", is_teacher),
        ("-EXAM_START-", is_student),
        ("-EXAM_LOAD_QUESTIONS-", is_teacher),
    ):
        try:
            window[key].update(visible=visible)
        except Exception:
            pass
    try:
        window["-EXAM_MODE_TEXT-"].update("教师端考试管理" if is_teacher else "学生端考试中心")
    except Exception:
        pass


def load_exam_data(token: str, role: str = "student", status: Optional[str] = "published") -> dict:
    result = {"ok": True, "mode": role, "classes_response": None, "exams_response": None, "submissions_response": None, "classes": [], "exams": [], "submissions": [], "error": ""}
    try:
        classes_response = list_exam_classes(token)
        result["classes_response"] = classes_response
        result["classes"] = extract_list(classes_response, keys=("classes", "items", "records", "list", "data"))
    except Exception as exc:
        result["ok"] = False
        result["error"] += f"GET /api/exams/classes 调用失败：{exc}\n"
    try:
        exams_response = list_exams(token, status=status)
        result["exams_response"] = exams_response
        result["exams"] = extract_list(exams_response, keys=("exams", "items", "records", "list", "data"))
    except Exception as exc:
        result["ok"] = False
        result["error"] += f"GET /api/exams 调用失败：{exc}\n"
    if role == "student":
        try:
            submissions_response = get_my_exam_submissions(token)
            result["submissions_response"] = submissions_response
            result["submissions"] = extract_list(submissions_response, keys=("submissions", "items", "records", "list", "data"))
        except Exception as exc:
            result["error"] += f"GET /api/exams/submissions/me 调用提示：{exc}\n"
    return result


def begin_load_exams(window: sg.Window, token: str, status: Optional[str] = "published", role: str = "student"):
    window["-STATUS-"].update("正在加载考试中心...")
    window.perform_long_operation(lambda: load_exam_data(token, role=role, status=status), "-EXAM_LOADED-")


def update_exam_page(window: sg.Window, result: dict):
    role = result.get("mode", "student")
    update_exam_role_visibility(window, role)
    exam_state["role"] = role
    exam_state["classes"] = result.get("classes", [])
    exam_state["exams"] = result.get("exams", [])
    exam_state["submissions"] = result.get("submissions", [])
    class_values = [class_display(item) for item in exam_state["classes"]]
    try:
        window["-EXAM_CLASS_COMBO-"].update(values=class_values)
        if class_values:
            window["-EXAM_CLASS_COMBO-"].update(value=class_values[0])
    except Exception:
        pass
    window["-EXAM_TABLE-"].update(values=[exam_to_row(item) for item in exam_state["exams"]])
    try:
        window["-EXAM_SUBMISSION_TABLE-"].update(values=[submission_to_row(item) for item in exam_state["submissions"]])
    except Exception:
        pass
    try:
        window["-EXAM_MY_SUBMISSION_TABLE-"].update(values=[my_submission_to_row(item) for item in exam_state["submissions"]])
    except Exception:
        pass
    raw = ""
    if result.get("error"):
        raw += "接口调用提示：\n" + result.get("error", "") + "\n"
    raw += f"可用教学班数量：{len(exam_state['classes'])}\n考试数量：{len(exam_state['exams'])}\n提交记录数量：{len(exam_state['submissions'])}\n\n"
    raw += "Classes 返回：\n" + pretty_json(result.get("classes_response"))
    raw += "\n\nExams 返回：\n" + pretty_json(result.get("exams_response"))
    if role == "student":
        raw += "\n\nMy Submissions 返回：\n" + pretty_json(result.get("submissions_response"))
    window["-EXAM_DETAIL_BOX-"].update(raw)
    window["-STATUS-"].update("考试中心加载完成。" if result.get("ok") else "考试中心部分接口失败，请查看详情。")


def get_selected_exam(values: dict) -> Optional[dict]:
    selected = values.get("-EXAM_TABLE-")
    if not isinstance(selected, list) or not selected:
        return None
    index = selected[0]
    items = exam_state.get("exams", [])
    return items[index] if 0 <= index < len(items) else None


def get_selected_question(values: dict) -> Optional[dict]:
    selected = values.get("-EXAM_QUESTION_TABLE-")
    if not isinstance(selected, list) or not selected:
        return None
    index = selected[0]
    items = exam_state.get("questions", [])
    return items[index] if 0 <= index < len(items) else None


def get_selected_bank_question(values: dict) -> Optional[dict]:
    selected = values.get("-EXAM_BANK_QUESTION_TABLE-")
    if not isinstance(selected, list) or not selected:
        return None
    index = selected[0]
    items = exam_state.get("bank_questions", [])
    return items[index] if 0 <= index < len(items) else None


def get_selected_submission(values: dict) -> Optional[dict]:
    selected = values.get("-EXAM_SUBMISSION_TABLE-")
    if not isinstance(selected, list) or not selected:
        selected = values.get("-EXAM_MY_SUBMISSION_TABLE-")
    if not isinstance(selected, list) or not selected:
        return None
    index = selected[0]
    items = exam_state.get("submissions", [])
    return items[index] if 0 <= index < len(items) else None


def fill_exam_form(window: sg.Window, item: dict):
    exam_id = get_exam_id(item)
    exam_state["current_exam_id"] = exam_id
    exam_state["current_exam_item"] = item
    class_id = get_class_id(item)
    combo = ""
    for cls in exam_state.get("classes", []):
        if get_class_id(cls) == class_id:
            combo = class_display(cls)
            break
    window["-EXAM_EDIT_ID-"].update("" if exam_id is None else str(exam_id))
    window["-EXAM_CURRENT_ID-"].update("" if exam_id is None else str(exam_id))
    window["-EXAM_TITLE-"].update(safe_text(deep_get(item, ("title", "exam_name", "name"), default=""), default=""))
    window["-EXAM_COURSE_ID-"].update(safe_text(deep_get(item, ("course_id",), default=""), default=""))
    window["-EXAM_CLASS_ID-"].update("" if class_id is None else str(class_id))
    if combo:
        window["-EXAM_CLASS_COMBO-"].update(value=combo)
    window["-EXAM_DURATION-"].update(safe_text(deep_get(item, ("duration_minutes", "duration"), default="60")))
    window["-EXAM_TYPE-"].update(safe_text(deep_get(item, ("exam_type", "type", "e_type"), default="quiz")))
    window["-EXAM_EDIT_STATUS-"].update(safe_text(deep_get(item, ("status",), default="published")))
    window["-EXAM_START_TIME-"].update(safe_text(deep_get(item, ("start_time",), default=""), default=""))
    window["-EXAM_END_TIME-"].update(safe_text(deep_get(item, ("end_time",), default=""), default=""))
    window["-EXAM_CURRENT_TITLE-"].update(safe_text(deep_get(item, ("title", "exam_name", "name"), default="")))


def show_exam_detail(window: sg.Window, values: dict):
    item = get_selected_exam(values)
    if not item:
        window["-STATUS-"].update("请先选择一个考试。")
        return
    fill_exam_form(window, item)
    window["-EXAM_DETAIL_BOX-"].update("考试详情：\n\n" + pretty_json(item))
    window["-STATUS-"].update("已显示考试详情。")



def normalize_exam_datetime(value: Any, field_name: str) -> tuple[Optional[str], Optional[str]]:
    """把考试时间输入整理成后端可以接收的 datetime 字符串。

    后端 ExamCreateIn / ExamUpdateIn 的 start_time、end_time 是 datetime 类型，
    不能接收单独的 "08:30"。为了不影响发布考试：
    - 留空：不提交该字段；
    - 完整 ISO 日期时间：原样提交；
    - 常见 "YYYY-MM-DD HH:MM"：转换为 "YYYY-MM-DDTHH:MM:00"；
    - 只有 "HH:MM"：不提交该字段，并返回提示。
    """
    text = safe_text(value, default="").strip()
    if not text:
        return None, None

    # 只有上课时间，不是考试日期时间。后端会 422，所以这里不提交。
    if re.fullmatch(r"\d{1,2}:\d{2}(:\d{2})?", text):
        return None, f"{field_name} 只填写了 {text}，后端要求完整日期时间，本次已自动忽略该字段，避免发布失败。"

    normalized = text.replace(" ", "T", 1) if " " in text and "T" not in text else text
    try:
        # 支持 2026-06-28T08:30、2026-06-28T08:30:00、带时区字符串等常见格式。
        datetime.fromisoformat(normalized.replace("Z", "+00:00"))
        return normalized, None
    except Exception:
        return None, f"{field_name} 格式不是有效日期时间：{text}，本次已自动忽略该字段。建议格式：2026-06-28T08:30:00。"

def build_exam_payload(values: dict, partial: bool = False) -> dict:
    title = values.get("-EXAM_TITLE-", "").strip()
    class_id = parse_class_id_from_combo(values.get("-EXAM_CLASS_COMBO-", "")) or to_int_or_none(values.get("-EXAM_CLASS_ID-", ""))
    duration_text = values.get("-EXAM_DURATION-", "").strip()
    exam_type = values.get("-EXAM_TYPE-", "quiz")
    status = values.get("-EXAM_EDIT_STATUS-", "published")
    start_time = values.get("-EXAM_START_TIME-", "").strip()
    end_time = values.get("-EXAM_END_TIME-", "").strip()
    payload = {}
    if title:
        payload["title"] = title
    elif not partial:
        raise ValueError("考试标题不能为空。")
    if class_id is not None:
        payload["class_id"] = class_id
    elif not partial:
        raise ValueError("请选择要发布考试的教学班。")
    if duration_text:
        if not duration_text.isdigit():
            raise ValueError("考试时长必须是数字。")
        payload["duration_minutes"] = int(duration_text)
    elif not partial:
        payload["duration_minutes"] = 60
    if exam_type:
        payload["exam_type"] = exam_type
    if status:
        payload["status"] = status
    warnings = []
    normalized_start, start_warning = normalize_exam_datetime(start_time, "开始时间")
    normalized_end, end_warning = normalize_exam_datetime(end_time, "结束时间")
    if start_warning:
        warnings.append(start_warning)
    if end_warning:
        warnings.append(end_warning)
    if normalized_start:
        payload["start_time"] = normalized_start
    if normalized_end:
        payload["end_time"] = normalized_end
    if warnings:
        payload["_frontend_warnings"] = warnings
    return payload


def create_exam_action(token: str, values: dict) -> dict:
    try:
        payload = build_exam_payload(values, partial=False)
        api_payload = {k: v for k, v in payload.items() if not k.startswith("_frontend_")}
        data = create_exam(
            token=token,
            title=api_payload["title"],
            class_id=api_payload["class_id"],
            duration_minutes=api_payload.get("duration_minutes", 60),
            exam_type=api_payload.get("exam_type", "quiz"),
            start_time=api_payload.get("start_time"),
            end_time=api_payload.get("end_time"),
            status=api_payload.get("status", "published"),
        )
        message = "考试发布成功。"
        if payload.get("_frontend_warnings"):
            message += " " + " ".join(payload.get("_frontend_warnings") or [])
        return {"ok": True, "message": message, "payload": api_payload, "frontend_warnings": payload.get("_frontend_warnings") or [], "data": data}
    except Exception as exc:
        return {"ok": False, "message": str(exc), "traceback": traceback.format_exc()}


def begin_create_exam(window: sg.Window, token: str, values: dict):
    window["-STATUS-"].update("正在发布考试...")
    window.perform_long_operation(lambda: create_exam_action(token, values), "-EXAM_CREATE_DONE-")


def update_exam_action(token: str, values: dict) -> dict:
    try:
        exam_id_text = values.get("-EXAM_EDIT_ID-", "").strip()
        if not exam_id_text.isdigit():
            return {"ok": False, "message": "请先选择一个考试。"}
        payload = build_exam_payload(values, partial=True)
        api_payload = {k: v for k, v in payload.items() if not k.startswith("_frontend_")}
        data = update_exam(exam_id=int(exam_id_text), token=token, payload=api_payload)
        message = f"考试 {exam_id_text} 更新成功。"
        if payload.get("_frontend_warnings"):
            message += " " + " ".join(payload.get("_frontend_warnings") or [])
        return {"ok": True, "message": message, "payload": api_payload, "frontend_warnings": payload.get("_frontend_warnings") or [], "data": data}
    except Exception as exc:
        return {"ok": False, "message": str(exc), "traceback": traceback.format_exc()}


def begin_update_exam(window: sg.Window, token: str, values: dict):
    window["-STATUS-"].update("正在更新考试...")
    window.perform_long_operation(lambda: update_exam_action(token, values), "-EXAM_UPDATE_DONE-")


def load_subject_question_bank(token: str, subject: str) -> dict:
    """加载当前考试课程同学科的题库题目。

    后端题目接口暂时没有 subject 参数，所以这里按真实接口组合：
    1. GET /api/knowledge/all-points?subject=课程名 拿同学科知识点；
    2. GET /api/education/questions?include_answer=true 拿题库；
    3. 前端按 knowledge_id 二次过滤，只留下同学科题目。
    """
    subject = (subject or "").strip()
    if not subject:
        return {
            "ok": False,
            "subject": "",
            "points_response": None,
            "questions_response": None,
            "points": [],
            "questions": [],
            "message": "当前考试没有课程名称，无法按学科筛选题库。",
        }

    points_response = get_all_points(token=token, subject=subject)
    points = extract_list(points_response, keys=("points", "knowledge_points", "items", "records", "list", "data"))
    id_to_name, id_to_subject = build_knowledge_maps(points)
    knowledge_ids = set(id_to_name.keys())

    questions_response = list_bank_questions(token=token, include_answer=True)
    all_questions = extract_list(questions_response, keys=("questions", "items", "records", "list", "data"))

    filtered = []
    for question in all_questions:
        kid = get_knowledge_id(question)
        if kid in knowledge_ids:
            filtered.append(question)
            continue
        # 兜底：如果题目本身带 subject/course_name 字段，也允许匹配。
        q_subject = safe_text(deep_get(question, ("subject", "course_name"), default=""), default="")
        if q_subject == subject:
            filtered.append(question)

    return {
        "ok": True,
        "subject": subject,
        "points_response": points_response,
        "questions_response": questions_response,
        "points": points,
        "questions": filtered,
        "all_question_count": len(all_questions),
        "knowledge_id_to_name": id_to_name,
        "knowledge_id_to_subject": id_to_subject,
        "message": f"同学科题库加载完成：{subject}，知识点 {len(points)} 个，题目 {len(filtered)} 道。",
    }


def delete_exam_action(token: str, values: dict) -> dict:
    try:
        exam_id_text = values.get("-EXAM_EDIT_ID-", "").strip()
        if not exam_id_text.isdigit():
            return {"ok": False, "message": "请先选择一个考试。"}
        data = delete_exam(exam_id=int(exam_id_text), token=token)
        return {"ok": True, "message": f"考试 {exam_id_text} 删除成功。", "data": data}
    except Exception as exc:
        return {"ok": False, "message": str(exc), "traceback": traceback.format_exc()}


def begin_delete_exam(window: sg.Window, token: str, values: dict):
    window["-STATUS-"].update("正在删除考试...")
    window.perform_long_operation(lambda: delete_exam_action(token, values), "-EXAM_DELETE_DONE-")


def load_exam_questions_action(token: str, values: dict) -> dict:
    try:
        exam_id_text = values.get("-EXAM_CURRENT_ID-", "").strip() or values.get("-EXAM_EDIT_ID-", "").strip()
        if not exam_id_text.isdigit():
            return {"ok": False, "message": "请先选择一个考试。"}
        exam_id = int(exam_id_text)
        questions_response = list_exam_questions(exam_id=exam_id, token=token, include_answer=True)
        questions = extract_list(questions_response, keys=("questions", "exam_questions", "items", "records", "list", "data"))
        submissions_response = None
        submissions = []
        if exam_state.get("role") in ("teacher", "admin"):
            try:
                submissions_response = list_exam_submissions(exam_id, token)
                submissions = extract_list(submissions_response, keys=("submissions", "items", "records", "list", "data"))
            except Exception as exc:
                submissions_response = {"error": str(exc)}
        bank_result = None
        if exam_state.get("role") in ("teacher", "admin"):
            try:
                subject = get_exam_subject(exam_state.get("current_exam_item"), values)
                bank_result = load_subject_question_bank(token, subject)
            except Exception as exc:
                bank_result = {"ok": False, "message": str(exc), "traceback": traceback.format_exc(), "subject": get_exam_subject(exam_state.get("current_exam_item"), values), "questions": [], "points": []}
        return {
            "ok": True,
            "message": f"试卷题目加载完成，exam_id={exam_id}。",
            "exam_id": exam_id,
            "questions_response": questions_response,
            "questions": questions,
            "submissions_response": submissions_response,
            "submissions": submissions,
            "bank_result": bank_result,
        }
    except Exception as exc:
        return {"ok": False, "message": str(exc), "traceback": traceback.format_exc()}


def begin_load_exam_questions(window: sg.Window, token: str, values: dict):
    window["-STATUS-"].update("正在加载试卷题目...")
    window.perform_long_operation(lambda: load_exam_questions_action(token, values), "-EXAM_QUESTIONS_LOADED-")


def update_exam_questions(window: sg.Window, result: dict):
    if not isinstance(result, dict) or not result.get("ok"):
        text = result.get("message", "加载试卷题目失败。") if isinstance(result, dict) else "加载试卷题目失败。"
        if isinstance(result, dict) and result.get("traceback"):
            text += "\n\n" + result.get("traceback")
        window["-EXAM_DETAIL_BOX-"].update(text)
        window["-STATUS-"].update("加载试卷题目失败。")
        return
    questions = result.get("questions", []) or []
    submissions = result.get("submissions", []) or []
    exam_state["questions"] = questions
    exam_state["submissions"] = submissions
    exam_state["current_exam_id"] = result.get("exam_id")
    window["-EXAM_CURRENT_ID-"].update(str(result.get("exam_id")))
    window["-EXAM_QUESTION_TABLE-"].update(values=[question_to_row(item) for item in questions])
    try:
        window["-EXAM_SUBMISSION_TABLE-"].update(values=[submission_to_row(item) for item in submissions])
    except Exception:
        pass
    try:
        window["-EXAM_MY_SUBMISSION_TABLE-"].update(values=[my_submission_to_row(item) for item in submissions])
    except Exception:
        pass

    bank_result = result.get("bank_result") or {}
    bank_questions = bank_result.get("questions", []) or []
    bank_points = bank_result.get("points", []) or []
    exam_state["bank_questions"] = bank_questions
    exam_state["knowledge_points"] = bank_points
    exam_state["bank_subject"] = bank_result.get("subject") or get_exam_subject(exam_state.get("current_exam_item"), {})
    if bank_result.get("knowledge_id_to_name"):
        exam_state["knowledge_id_to_name"] = bank_result.get("knowledge_id_to_name", {})
        exam_state["knowledge_id_to_subject"] = bank_result.get("knowledge_id_to_subject", {})
    else:
        id_to_name, id_to_subject = build_knowledge_maps(bank_points)
        exam_state["knowledge_id_to_name"] = id_to_name
        exam_state["knowledge_id_to_subject"] = id_to_subject
    try:
        window["-EXAM_BANK_QUESTION_TABLE-"].update(values=[bank_question_to_row(item) for item in bank_questions])
        bank_subject_text = exam_state["bank_subject"] or "未识别课程学科"
        window["-EXAM_BANK_SUBJECT_TEXT-"].update(f"{bank_subject_text}（{len(bank_questions)} 道题）")
    except Exception:
        pass

    detail = f"考试ID：{result.get('exam_id')}\n试卷题目数量：{len(questions)}\n学生提交数量：{len(submissions)}\n同学科题库：{exam_state.get('bank_subject') or '未识别'}，可选题目 {len(bank_questions)} 道\n\n"
    if not questions:
        detail += "提示：该考试目前尚未组卷。请从上方“同学科题库选题”中选择题目加入试卷。\n\n"
    if bank_result:
        if bank_result.get("ok"):
            detail += bank_result.get("message", "同学科题库加载完成。") + "\n"
        else:
            detail += "同学科题库加载失败：" + safe_text(bank_result.get("message"), default="未知错误") + "\n"
        detail += f"同学科知识点数量：{len(bank_points)}\n同学科可选题目数量：{len(bank_questions)}\n\n"
    detail += "Questions 返回：\n" + pretty_json(result.get("questions_response"))
    if result.get("submissions_response") is not None:
        detail += "\n\nSubmissions 返回：\n" + pretty_json(result.get("submissions_response"))
    window["-EXAM_DETAIL_BOX-"].update(detail)
    window["-STATUS-"].update("试卷题目和学生提交加载完成。")


def add_exam_question_action(token: str, values: dict) -> dict:
    try:
        exam_id_text = values.get("-EXAM_CURRENT_ID-", "").strip()
        question_id_text = values.get("-EXAM_ADD_QUESTION_ID-", "").strip()
        selected_bank_question = get_selected_bank_question(values)
        selected_bank_id = get_question_id(selected_bank_question) if selected_bank_question else None
        if not question_id_text and selected_bank_id is not None:
            question_id_text = str(selected_bank_id)
        score_text = values.get("-EXAM_ADD_SCORE-", "").strip() or "10"
        sort_text = values.get("-EXAM_ADD_SORT-", "").strip() or "0"
        if not exam_id_text.isdigit():
            return {"ok": False, "message": "请先选择考试。"}
        if not question_id_text.isdigit():
            return {"ok": False, "message": "请先从同学科题库选择题目，或手动输入题目ID。"}
        question_id = int(question_id_text)
        bank_ids = {get_question_id(item) for item in exam_state.get("bank_questions", [])}
        bank_ids.discard(None)
        if bank_ids and question_id not in bank_ids:
            return {
                "ok": False,
                "message": f"题目 {question_id} 不属于当前考试的同学科题库，不能加入。当前学科：{exam_state.get('bank_subject') or '未识别'}。",
            }
        score = float(score_text)
        sort_order = int(sort_text)
        data = add_exam_question(int(exam_id_text), question_id, token, score=score, sort_order=sort_order)
        return {"ok": True, "message": f"题目 {question_id} 已加入考试 {exam_id_text}。", "payload": {"question_id": question_id, "score": score, "sort_order": sort_order}, "data": data}
    except Exception as exc:
        return {"ok": False, "message": str(exc), "traceback": traceback.format_exc()}


def begin_add_exam_question(window: sg.Window, token: str, values: dict):
    window["-STATUS-"].update("正在加入试卷题目...")
    window.perform_long_operation(lambda: add_exam_question_action(token, values), "-EXAM_ADD_QUESTION_DONE-")


def remove_exam_question_action(token: str, values: dict) -> dict:
    try:
        exam_id_text = values.get("-EXAM_CURRENT_ID-", "").strip()
        if not exam_id_text.isdigit():
            return {"ok": False, "message": "请先选择考试。"}
        item = get_selected_question(values)
        if not item:
            return {"ok": False, "message": "请先选择一个试卷题目。"}
        question_id = get_question_id(item)
        if question_id is None:
            return {"ok": False, "message": "选中题目没有 question_id。"}
        data = remove_exam_question(int(exam_id_text), question_id, token)
        return {"ok": True, "message": f"题目 {question_id} 已从考试 {exam_id_text} 移除。", "data": data}
    except Exception as exc:
        return {"ok": False, "message": str(exc), "traceback": traceback.format_exc()}


def begin_remove_exam_question(window: sg.Window, token: str, values: dict):
    window["-STATUS-"].update("正在移除试卷题目...")
    window.perform_long_operation(lambda: remove_exam_question_action(token, values), "-EXAM_REMOVE_QUESTION_DONE-")


def start_selected_exam(token: str, exam_item: dict) -> dict:
    try:
        exam_id = get_exam_id(exam_item)
        if exam_id is None:
            return {"ok": False, "message": "选中考试没有 exam_id，无法开始考试。"}
        data = start_exam(exam_id, token)
        questions = extract_list(data, keys=("questions", "exam_questions", "items", "records", "list", "data"))
        return {"ok": True, "exam_id": exam_id, "exam_item": exam_item, "exam_data": data, "questions": questions}
    except Exception as exc:
        return {"ok": False, "message": str(exc), "traceback": traceback.format_exc()}


def begin_start_selected_exam(window: sg.Window, token: str, values: dict):
    item = get_selected_exam(values)
    if not item:
        window["-STATUS-"].update("请先选择一个考试。")
        return
    window["-STATUS-"].update("正在进入考试...")
    window.perform_long_operation(lambda: start_selected_exam(token, item), "-EXAM_START_DONE-")


def update_started_exam(window: sg.Window, result: dict):
    update_exam_role_visibility(window, "student")
    if not isinstance(result, dict) or not result.get("ok"):
        text = result.get("message", "进入考试失败。") if isinstance(result, dict) else "进入考试失败。"
        if isinstance(result, dict) and result.get("traceback"):
            text += "\n\n" + result.get("traceback")
        window["-STATUS-"].update("进入考试失败。")
        window["-EXAM_DETAIL_BOX-"].update(text)
        return
    exam_id = result.get("exam_id")
    exam_item = result.get("exam_item") or {}
    exam_data = result.get("exam_data")
    questions = result.get("questions", []) or []
    exam_state["current_exam_id"] = exam_id
    exam_state["current_exam"] = exam_data
    exam_state["current_exam_item"] = exam_item
    exam_state["questions"] = questions
    exam_state["answers"] = {}
    title = deep_get(exam_item, ("title", "exam_name", "name"), default=f"考试 {exam_id}")
    window["-EXAM_CURRENT_ID-"].update(str(exam_id))
    window["-EXAM_CURRENT_TITLE-"].update(safe_text(title))
    window["-EXAM_QUESTION_TABLE-"].update(values=[question_to_row(item) for item in questions])
    if not questions:
        window["-EXAM_DETAIL_BOX-"].update(f"已进入考试：{title}\n考试ID：{exam_id}\n题目数量：0\n\n提示：该考试尚未组卷。\n\n试卷接口返回：\n{pretty_json(exam_data)}")
        window["-STATUS-"].update("考试已打开，但当前没有题目。")
        return
    window["-EXAM_DETAIL_BOX-"].update(f"已进入考试：{title}\n考试ID：{exam_id}\n题目数量：{len(questions)}\n\n第一题预览：\n" + build_question_detail_text(questions[0]) + "\n\n试卷接口返回：\n" + pretty_json(exam_data))
    window["-STATUS-"].update("已进入考试，请选择题目并填写答案。")


def show_subject_bank_question_detail(window: sg.Window, values: dict):
    question = get_selected_bank_question(values)
    if not question:
        return
    question_id = get_question_id(question)
    try:
        window["-EXAM_ADD_QUESTION_ID-"].update("" if question_id is None else str(question_id))
    except Exception:
        pass
    knowledge_id = get_knowledge_id(question)
    prefix = (
        f"同学科题库选中题目\n"
        f"当前学科：{exam_state.get('bank_subject') or '未识别'}\n"
        f"知识点：{get_knowledge_name_by_id(knowledge_id)}\n\n"
    )
    window["-EXAM_DETAIL_BOX-"].update(prefix + build_question_detail_text(question))
    window["-STATUS-"].update("已选择同学科题库题目，题目ID已填入。")


def show_question_detail(window: sg.Window, values: dict):
    question = get_selected_question(values)
    if not question:
        return
    question_id = get_question_id(question)
    current_answer = exam_state.get("answers", {}).get(str(question_id), "")
    try:
        window["-EXAM_ANSWER_INPUT-"].update(current_answer)
    except Exception:
        pass
    try:
        window["-EXAM_ADD_QUESTION_ID-"].update("" if question_id is None else str(question_id))
    except Exception:
        pass
    window["-EXAM_DETAIL_BOX-"].update(build_question_detail_text(question, current_answer=current_answer))
    window["-STATUS-"].update("已显示题目详情。")


def save_current_answer(window: sg.Window, values: dict):
    question = get_selected_question(values)
    if not question:
        window["-STATUS-"].update("请先选择一道题目。")
        return
    question_id = get_question_id(question)
    if question_id is None:
        window["-STATUS-"].update("当前题目没有 question_id，无法保存答案。")
        return
    answer = values.get("-EXAM_ANSWER_INPUT-", "").strip()
    if not answer:
        window["-STATUS-"].update("答案不能为空。")
        return
    exam_state["answers"][str(question_id)] = answer
    window["-EXAM_QUESTION_TABLE-"].update(values=[question_to_row(item) for item in exam_state.get("questions", [])])
    window["-EXAM_DETAIL_BOX-"].update("当前试卷 answers：\n\n" + pretty_json(exam_state.get("answers", {})))
    window["-STATUS-"].update(f"已保存题目 {question_id} 的答案。")


def submit_current_exam(token: str) -> dict:
    try:
        exam_id = exam_state.get("current_exam_id")
        answers = exam_state.get("answers", {})
        if exam_id is None:
            return {"ok": False, "message": "当前没有正在作答的考试。"}
        if not answers:
            return {"ok": False, "message": "还没有保存任何题目答案，不能提交空试卷。"}
        data = submit_exam(exam_id=exam_id, answers=answers, token=token)
        return {"ok": True, "message": f"考试提交成功，exam_id={exam_id}", "data": data}
    except Exception as exc:
        return {"ok": False, "message": str(exc), "traceback": traceback.format_exc()}


def begin_submit_current_exam(window: sg.Window, token: str):
    window["-STATUS-"].update("正在提交试卷...")
    window.perform_long_operation(lambda: submit_current_exam(token), "-EXAM_SUBMIT_DONE-")


def review_submission_action(token: str, values: dict) -> dict:
    try:
        submit_id_text = values.get("-EXAM_REVIEW_SUBMIT_ID-", "").strip()
        total_score_text = values.get("-EXAM_REVIEW_SCORE-", "").strip()
        comment = values.get("-EXAM_REVIEW_COMMENT-", "").strip()
        if not submit_id_text.isdigit():
            return {"ok": False, "message": "提交ID exam_submit_id 必须是数字。"}
        if not total_score_text:
            return {"ok": False, "message": "总分 total_score 不能为空。"}
        total_score = float(total_score_text)
        if total_score < 0:
            return {"ok": False, "message": "总分 total_score 不能小于 0。"}
        data = review_exam_submission(int(submit_id_text), total_score, token, teacher_comment=comment or None)
        return {"ok": True, "message": f"考试提交 {submit_id_text} 复核成功。", "payload": {"total_score": total_score, "teacher_comment": comment or None}, "data": data}
    except Exception as exc:
        return {"ok": False, "message": str(exc), "traceback": traceback.format_exc()}


def begin_review_exam_submission(window: sg.Window, token: str, values: dict):
    window["-STATUS-"].update("正在复核考试成绩...")
    window.perform_long_operation(lambda: review_submission_action(token, values), "-EXAM_REVIEW_DONE-")


def load_submission_detail_action(token: str, values: dict) -> dict:
    try:
        item = get_selected_submission(values)
        if not item:
            return {"ok": False, "message": "请先选择一条提交记录。"}
        submit_id = get_exam_submit_id(item)
        if submit_id is None:
            return {"ok": False, "message": "选中记录没有 exam_submit_id，无法查看详情。", "raw": item}
        data = get_exam_submission_detail(submit_id, token)
        detail = unwrap_data(data)
        if not isinstance(detail, dict):
            detail = {"raw": detail}
        return {"ok": True, "message": f"提交 {submit_id} 的每题作答详情加载完成。", "submit_id": submit_id, "data": data, "detail": detail}
    except Exception as exc:
        return {"ok": False, "message": str(exc), "traceback": traceback.format_exc()}


def begin_load_submission_detail(window: sg.Window, token: str, values: dict):
    window["-STATUS-"].update("正在加载该学生每道题作答详情...")
    window.perform_long_operation(lambda: load_submission_detail_action(token, values), "-EXAM_SUBMISSION_DETAIL_LOADED-")


def update_submission_detail(window: sg.Window, result: dict):
    if not isinstance(result, dict) or not result.get("ok"):
        text = result.get("message", "提交详情加载失败。") if isinstance(result, dict) else "提交详情加载失败。"
        if isinstance(result, dict) and result.get("traceback"):
            text += "\n\n" + result.get("traceback")
        window["-EXAM_DETAIL_BOX-"].update(text)
        window["-STATUS-"].update("提交详情加载失败。")
        return
    detail = result.get("detail") or {}
    # 用最新详情替换本地列表中的对应记录，避免后续再次点击只显示旧摘要。
    submit_id = result.get("submit_id")
    if submit_id is not None:
        for idx, item in enumerate(exam_state.get("submissions", [])):
            if get_exam_submit_id(item) == submit_id:
                exam_state["submissions"][idx] = detail
                break
        try:
            window["-EXAM_SUBMISSION_TABLE-"].update(values=[submission_to_row(item) for item in exam_state.get("submissions", [])])
        except Exception:
            pass
        try:
            window["-EXAM_MY_SUBMISSION_TABLE-"].update(values=[my_submission_to_row(item) for item in exam_state.get("submissions", [])])
        except Exception:
            pass
    fill_submission_review_fields(window, detail)
    details = update_submission_answer_table(window, detail)
    text = build_submission_detail_text(detail)
    if details:
        text += f"\n\n已用表格加载 {len(details)} 道题的作答明细。选中上方“每题作答明细表”的某一行，可以在这里查看完整题干、选项和解析。"
    else:
        text += "\n\n没有拿到每题作答明细，接口返回可能只有提交摘要。"
    window["-EXAM_DETAIL_BOX-"].update(text)
    window["-STATUS-"].update(result.get("message", "提交详情加载完成。"))


def apply_exam_action_result(window: sg.Window, result: dict):
    if not isinstance(result, dict):
        window["-STATUS-"].update("操作结果异常。")
        return
    if result.get("ok"):
        text = result.get("message", "操作成功。")
        if result.get("frontend_warnings"):
            text += "\n\n前端提示：\n" + "\n".join(str(x) for x in result.get("frontend_warnings") or [])
        if result.get("payload") is not None:
            text += "\n\n提交 payload：\n" + pretty_json(result.get("payload"))
        text += "\n\n接口返回：\n" + pretty_json(result.get("data"))
        window["-STATUS-"].update(result.get("message", "操作成功。"))
        window["-EXAM_DETAIL_BOX-"].update(text)
    else:
        text = result.get("message", "操作失败。")
        if result.get("traceback"):
            text += "\n\n" + result.get("traceback")
        window["-STATUS-"].update(result.get("message", "操作失败。"))
        window["-EXAM_DETAIL_BOX-"].update(text)
        try:
            sg.popup_error("考试操作失败", text[:1200])
        except Exception:
            pass


def fill_submission_review_fields(window: sg.Window, item: dict):
    submit_id = get_exam_submit_id(item)
    total_score = deep_get(item, ("total_score", "score"), default="")
    comment = deep_get(item, ("teacher_comment", "comment"), default="")
    try:
        window["-EXAM_REVIEW_SUBMIT_ID-"].update("" if submit_id is None else str(submit_id))
        window["-EXAM_REVIEW_SCORE-"].update("" if total_score is None else str(total_score))
        window["-EXAM_REVIEW_COMMENT-"].update("" if comment is None else str(comment))
    except Exception:
        pass


def build_submission_detail_text(item: dict) -> str:
    submit_id = get_exam_submit_id(item)
    student_no = deep_get(item, ("student_no",), default="暂无")
    student_name = deep_get(item, ("student_name",), default="暂无")
    exam_title = deep_get(item, ("exam_title", "title", "exam_name"), default="暂无")
    total_score = deep_get(item, ("total_score", "score"), default="暂无")
    comment = deep_get(item, ("teacher_comment", "comment"), default="暂无")
    submitted_at = deep_get(item, ("submitted_at", "submit_time", "created_at"), default="暂无")
    text = (
        "考试提交记录详情：\n"
        f"提交ID：{safe_text(submit_id)}\n"
        f"考试：{safe_text(exam_title)}\n"
        f"学生：{safe_text(student_name)}（{safe_text(student_no)}）\n"
        f"提交时间：{safe_text(submitted_at)}\n"
        f"批改状态：{submission_review_status(item)}\n"
        f"总分：{safe_text(total_score)}\n"
        f"教师评语：{safe_text(comment)}\n"
    )
    details = get_submission_answer_details(item)
    if details:
        correct_count = sum(1 for q in details if judge_text(deep_get(q, ("is_correct", "correct"), default=None)) == "正确")
        wrong_count = sum(1 for q in details if judge_text(deep_get(q, ("is_correct", "correct"), default=None)) == "错误")
        text += f"\n每题作答：共 {len(details)} 题，正确 {correct_count} 题，错误 {wrong_count} 题。\n"
        text += "明细已经显示在上方表格中，不再把 JSON 堆在这里。\n"
    else:
        answers = item.get("answers_json") or item.get("answers") or []
        if answers:
            text += "\n当前记录只有 answers_json 摘要。点击“查看每题作答”后，会在上方表格中加载完整题干、答案和得分。\n"
        else:
            text += "\n暂无每题作答详情。\n"
    return text


def show_submission_detail(window: sg.Window, values: dict):
    item = get_selected_submission(values)
    if not item:
        return
    fill_submission_review_fields(window, item)
    details = update_submission_answer_table(window, item)
    window["-EXAM_DETAIL_BOX-"].update(build_submission_detail_text(item))
    if details:
        window["-STATUS-"].update("已显示该提交记录的每题作答表格。")
    else:
        window["-STATUS-"].update("已选中提交记录；需要完整题干和每题作答时，点击“查看每题作答”。")



def show_submission_answer_detail(window: sg.Window, values: dict):
    selected = values.get("-EXAM_SUBMISSION_ANSWER_TABLE-") or []
    if not selected:
        return
    idx = selected[0]
    details = exam_state.get("submission_answer_details", []) or []
    if idx < 0 or idx >= len(details):
        return
    item = details[idx]
    user_answer = safe_text(deep_get(item, ("user_answer", "student_answer", "answer_value"), default=""), default="")
    correct_answer = safe_text(deep_get(item, ("correct_answer", "standard_answer", "right_answer", "answer"), default="暂无"))
    is_correct = judge_text(deep_get(item, ("is_correct", "correct"), default=None))
    earned_score = safe_text(deep_get(item, ("earned_score", "score", "question_score"), default="暂无"))
    explanation = safe_text(deep_get(item, ("explanation", "analysis", "解析"), default="暂无"))
    text = (
        f"第 {idx + 1} 题作答详情\n"
        f"判定：{is_correct}\n"
        f"学生答案：{user_answer or '未作答'}\n"
        f"正确答案：{correct_answer}\n"
        f"本题得分：{earned_score}\n\n"
        + build_question_detail_text(item, current_answer=user_answer)
        + f"\n\n解析：\n{explanation}\n"
    )
    window["-EXAM_DETAIL_BOX-"].update(text)
    window["-STATUS-"].update(f"已显示第 {idx + 1} 题完整作答详情。")
