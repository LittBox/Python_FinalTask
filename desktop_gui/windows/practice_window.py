import json
import time
import traceback
from typing import Any, Optional

import PySimpleGUI as sg

try:
    from markdown import markdown as markdown_to_html
except Exception:
    markdown_to_html = None

try:
    from tkhtmlview import HTMLScrolledText
except Exception:
    HTMLScrolledText = None

try:
    from tkinter.scrolledtext import ScrolledText
except Exception:
    ScrolledText = None

from desktop_gui.api_client.auth_api import get_me, extract_user_info, login, register, extract_token
from desktop_gui.api_client.http_client import post_json
from desktop_gui.api_client.practice_api import (
    extract_knowledge_items,
    extract_mastery,
    extract_questions,
    extract_subjects,
    extract_user_id,
    get_all_points,
    get_knowledge_detail,
    get_knowledge_repository,
    get_next_question,
    get_obj_id,
    get_obj_name,
    get_progress,
    join_knowledge,
    list_questions,
    normalize_mastery,
    submit_answer,
    unwrap_data,
)
from desktop_gui.config import BACKEND_BASE_URL
from desktop_gui.session_store import get_token, load_session, save_session
from desktop_gui.windows.auth_window import fail_popup, success_popup


APP_TITLE = "EduLoop 智慧教学辅助系统 - 智能刷题练习"
WINDOW_SIZE = (1180, 760)
ROLE_OPTIONS = ["不指定", "student", "teacher", "admin"]

PANEL_KEYS = (
    "-NOT_LOGIN_PANEL-",
    "-AUTH_PANEL-",
    "-LOADING_PANEL-",
    "-SUBJECT_PANEL-",
    "-KNOWLEDGE_PANEL-",
    "-QUIZ_PANEL-",
)

state = {
    "token": None,
    "user_id": None,
    "subjects": [],
    "current_subject": None,
    "knowledge_items": [],
    "knowledge_labels": [],
    "current_knowledge": None,
    "questions": [],
    "question_labels": [],
    "current_question_index": 0,
    "current_options": [],
    "question_started_at": None,
    "mastery": 0.0,
    "analysis_renderer": None,
}


def make_layout():
    """构建智能刷题窗口的整体界面布局。"""
    sg.theme("LightBlue2")
    bg = sg.theme_background_color()

    header = [
        [
            sg.Text("EduLoop 智慧教学辅助系统", font=("Arial", 20, "bold")),
            sg.Push(),
            sg.Button("登录 / 切换账号", key="-OPEN_LOGIN-"),
            sg.Button("刷新", key="-REFRESH-"),
            sg.Button("关闭", key="-CLOSE-"),
        ],
        [sg.Text(f"后端地址：{BACKEND_BASE_URL}", text_color="#666666")],
        [sg.HorizontalSeparator()],
    ]

    not_login_panel = [
        [sg.VPush()],
        [sg.Push(), sg.Text("还未登录，请先登录", font=("Arial", 22, "bold"), text_color="#B00020"), sg.Push()],
        [sg.Push(), sg.Text("登录后才会展示学科卡片、知识点卡片和智能刷题界面。", font=("Arial", 13)), sg.Push()],
        [sg.Push(), sg.Button("去登录", key="-OPEN_LOGIN_2-", size=(16, 2), button_color=("white", "#2B6CB0")), sg.Push()],
        [sg.VPush()],
    ]

    login_tab_layout = [
        [sg.Text("", size=(1, 1))],
        [
            sg.Push(),
            sg.Text("用户名", size=(8, 1), font=("Arial", 13)),
            sg.Input("", key="-INLINE_USERNAME-", size=(32, 1), font=("Arial", 13)),
            sg.Push(),
        ],
        [
            sg.Push(),
            sg.Text("密码", size=(8, 1), font=("Arial", 13)),
            sg.Input("", key="-INLINE_PWD-", size=(32, 1), font=("Arial", 13), password_char="*"),
            sg.Push(),
        ],
        [
            sg.Push(),
            sg.Text("角色", size=(8, 1), font=("Arial", 13)),
            sg.Combo(
                ROLE_OPTIONS,
                default_value="student",
                key="-INLINE_ROLE-",
                readonly=True,
                size=(30, 1),
                font=("Arial", 13),
            ),
            sg.Push(),
        ],
        [sg.Text("", size=(1, 1))],
        [
            sg.Push(),
            sg.Button("登录", key="-INLINE_LOGIN-", size=(12, 2), button_color=("white", "#2B6CB0")),
            sg.Button("返回", key="-INLINE_BACK-", size=(12, 2)),
            sg.Push(),
        ],
    ]

    register_tab_layout = [
        [sg.Text("", size=(1, 1))],
        [
            sg.Push(),
            sg.Text("用户名", size=(8, 1), font=("Arial", 13)),
            sg.Input("", key="-REG_USERNAME-", size=(32, 1), font=("Arial", 13)),
            sg.Push(),
        ],
        [
            sg.Push(),
            sg.Text("密码", size=(8, 1), font=("Arial", 13)),
            sg.Input("", key="-REG_PWD-", size=(32, 1), font=("Arial", 13), password_char="*"),
            sg.Push(),
        ],
        [
            sg.Push(),
            sg.Text("确认密码", size=(8, 1), font=("Arial", 13)),
            sg.Input("", key="-REG_PWD2-", size=(32, 1), font=("Arial", 13), password_char="*"),
            sg.Push(),
        ],
        [
            sg.Push(),
            sg.Text("角色", size=(8, 1), font=("Arial", 13)),
            sg.Combo(["student", "teacher", "admin"], default_value="student", key="-REG_ROLE-", readonly=True, size=(30, 1), font=("Arial", 13)),
            sg.Push(),
        ],
        [
            sg.Push(),
            sg.Text("邮箱", size=(8, 1), font=("Arial", 13)),
            sg.Input("", key="-REG_EMAIL-", size=(32, 1), font=("Arial", 13)),
            sg.Push(),
        ],
        [
            sg.Push(),
            sg.Text("头像", size=(8, 1), font=("Arial", 13)),
            sg.Input("", key="-REG_AVATAR-", size=(32, 1), font=("Arial", 13)),
            sg.Push(),
        ],
        [sg.Text("", size=(1, 1))],
        [
            sg.Push(),
            sg.Button("注册账号", key="-INLINE_REGISTER-", size=(12, 2), button_color=("white", "#2F855A")),
            sg.Button("返回", key="-REGISTER_BACK-", size=(12, 2)),
            sg.Push(),
        ],
    ]

    auth_card = [
        [sg.Push(), sg.Text("用户登录 / 注册", font=("Arial", 25, "bold"), text_color="#2B6CB0"), sg.Push()],
        [
            sg.Push(),
            sg.Text("请先登录，登录后系统会加载学科卡片与个性化练习数据。", font=("Arial", 13), text_color="#666666"),
            sg.Push(),
        ],
        [sg.Text("", size=(1, 1))],
        [
            sg.Push(),
            sg.TabGroup(
                [[
                    sg.Tab("登录", login_tab_layout, element_justification="center"),
                    sg.Tab("注册", register_tab_layout, element_justification="center"),
                ]],
                key="-AUTH_TABS-",
                tab_location="top",
                selected_title_color="#2B6CB0",
                font=("Arial", 12),
                size=(560, 360),
            ),
            sg.Push(),
        ],
    ]

    # 登录/注册整体页面：外层占满内容区，内层 auth_card 在水平和垂直方向居中。
    auth_panel = [
        [
            sg.Column(
                [
                    [sg.VPush()],
                    [
                        sg.Column(
                            auth_card,
                            size=(650, 500),
                            pad=(0, 0),
                            background_color=bg,
                            element_justification="center",
                            vertical_alignment="center",
                        )
                    ],
                    [sg.VPush()],
                ],
                size=(1150, 620),
                pad=(0, 0),
                background_color=bg,
                element_justification="center",
                vertical_alignment="center",
                expand_x=True,
                expand_y=True,
            )
        ]
    ]

    loading_panel = [
        [sg.VPush()],
        [sg.Push(), sg.Text("EduLoop", font=("Arial", 28, "bold"), text_color="#2B6CB0"), sg.Push()],
        [
            sg.Push(),
            sg.Text("正在加载，请稍候...", key="-LOADING_TEXT-", font=("Arial", 18, "bold"), text_color="#1F2937"),
            sg.Push(),
        ],
        [
            sg.Push(),
            sg.ProgressBar(max_value=100, orientation="h", size=(42, 16), key="-LOADING_BAR-"),
            sg.Push(),
        ],
        [
            sg.Push(),
            sg.Text("正在获取登录状态、学科数据、知识点与个性化推荐结果", font=("Arial", 12), text_color="#666666"),
            sg.Push(),
        ],
        [sg.VPush()],
    ]

    subject_panel = [
        [sg.Text("第一步：请选择学科", font=("Arial", 18, "bold"))],
        [sg.Text("这里用学科卡片作为练习入口。选择学科后，会展示对应知识点卡片。", text_color="#666666")],
        [sg.Listbox(values=[], key="-SUBJECT_LIST-", size=(80, 16), enable_events=True, font=("Arial", 14))],
        [sg.Button("进入该学科", key="-ENTER_SUBJECT-", button_color=("white", "#2B6CB0"))],
    ]

    knowledge_panel = [
        [sg.Button("返回学科", key="-BACK_SUBJECTS-"), sg.Text("第二步：请选择知识点", font=("Arial", 18, "bold"))],
        [sg.Text("选择知识点后进入正式三栏式刷题界面。", text_color="#666666")],
        [sg.Listbox(values=[], key="-KNOWLEDGE_LIST-", size=(90, 18), enable_events=True, font=("Arial", 13))],
        [sg.Button("开始练习", key="-START_PRACTICE-", button_color=("white", "#2B6CB0"))],
    ]

    left_col = [
        [sg.Text("推荐题目顺序", font=("Arial", 14, "bold"))],
        [sg.Text("左侧顺序用于展示推荐题目算法", text_color="#666666")],
        [sg.Listbox(values=[], key="-QUESTION_ORDER-", size=(24, 22), enable_events=True, font=("Arial", 12))],
        [sg.Button("获取下一道推荐题", key="-NEXT_RECOMMENDED-", size=(18, 1))],
    ]

    middle_col = [
        [sg.Text("题目作答区", font=("Arial", 16, "bold"))],
        [sg.Text("", key="-QUESTION_TITLE-", font=("Arial", 13, "bold"), text_color="#2B6CB0")],
        [sg.Multiline("", key="-QUESTION_STEM-", size=(58, 7), font=("Arial", 13), disabled=True, no_scrollbar=False)],
        [sg.Radio("", "ANSWER", key="-OPT_A-", font=("Arial", 12))],
        [sg.Radio("", "ANSWER", key="-OPT_B-", font=("Arial", 12))],
        [sg.Radio("", "ANSWER", key="-OPT_C-", font=("Arial", 12))],
        [sg.Radio("", "ANSWER", key="-OPT_D-", font=("Arial", 12))],
        [
            sg.Button("提交答案", key="-SUBMIT_ANSWER-", button_color=("white", "#2F855A")),
            sg.Button("上一题", key="-PREV_Q-"),
            sg.Button("下一题", key="-NEXT_Q-"),
            sg.Button("返回知识点", key="-BACK_KNOWLEDGE-"),
        ],
        [sg.Text("AI 解析 / Analysis", font=("Arial", 13, "bold"))],
        [
            sg.Canvas(
                key="-ANALYSIS_CANVAS-",
                size=(560, 180),
                background_color="white",
                pad=(0, 4),
            )
        ],
    ]

    right_col = [
        [sg.Text("知识点掌握度", font=("Arial", 16, "bold"))],
        [
            sg.Graph(
                canvas_size=(220, 220),
                graph_bottom_left=(0, 0),
                graph_top_right=(220, 220),
                key="-MASTERY_GRAPH-",
                background_color="white",
            )
        ],
        [sg.Text("", key="-MASTERY_TEXT-", font=("Arial", 14, "bold"))],
        [sg.Text("知识点信息", font=("Arial", 13, "bold"))],
        [sg.Multiline("", key="-KNOWLEDGE_INFO-", size=(36, 14), font=("Arial", 11), disabled=True)],
    ]

    quiz_panel = [
        [
            sg.Column(left_col, size=(260, 580), vertical_alignment="top", background_color=bg),
            sg.VSeparator(),
            sg.Column(middle_col, size=(590, 580), vertical_alignment="top", background_color=bg),
            sg.VSeparator(),
            sg.Column(right_col, size=(300, 580), vertical_alignment="top", background_color=bg),
        ]
    ]

    def page(layout, key, justification="left"):
        """将指定布局封装成可切换显示的页面。"""
        return sg.pin(
            sg.Column(
                layout,
                key=key,
                visible=False,
                size=(1150, 620),
                pad=(0, 0),
                background_color=bg,
                element_justification=justification,
                expand_x=True,
                expand_y=True,
            )
        )

    body = [
        [
            page(not_login_panel, "-NOT_LOGIN_PANEL-", "center"),
            page(auth_panel, "-AUTH_PANEL-", "center"),
            page(loading_panel, "-LOADING_PANEL-", "center"),
            page(subject_panel, "-SUBJECT_PANEL-", "left"),
            page(knowledge_panel, "-KNOWLEDGE_PANEL-", "left"),
            page(quiz_panel, "-QUIZ_PANEL-", "left"),
        ],
        [sg.HorizontalSeparator()],
        [sg.Text("", key="-STATUS-", text_color="#666666")],
    ]

    return header + body


def force_redraw(window: sg.Window):
    """强制刷新窗口，确保界面变化立即显示。"""
    window.refresh()
    try:
        window.TKroot.update_idletasks()
    except Exception:
        pass


def show_panel(window: sg.Window, panel_key: str):
    """切换当前可见页面面板。"""
    for key in PANEL_KEYS:
        window[key].update(visible=False)
    window[panel_key].update(visible=True)
    force_redraw(window)


def set_status(window: sg.Window, text: str):
    """更新窗口底部状态提示文本。"""
    window["-STATUS-"].update(text)


def show_loading(window: sg.Window, text: str = "正在加载，请稍候..."):
    """显示加载页面并更新加载提示。"""
    show_panel(window, "-LOADING_PANEL-")
    window["-LOADING_TEXT-"].update(text)
    window["-LOADING_BAR-"].update(20)
    set_status(window, text)
    force_redraw(window)



class MarkdownAnalysisRenderer:
    """
    在 PySimpleGUI 的 Canvas 中嵌入 Markdown 渲染器。
    优先使用 markdown + tkhtmlview 渲染为 HTML；如果依赖缺失，自动退化为普通文本框。
    """

    def __init__(self, window: sg.Window, canvas_key: str = "-ANALYSIS_CANVAS-"):
        """初始化 Markdown 解析渲染器。"""
        self.window = window
        self.canvas_key = canvas_key
        self.canvas = window[canvas_key].TKCanvas
        self.widget = None
        self.window_id = None
        self._build_widget()

    def _build_widget(self):
        """创建用于显示解析内容的文本或 HTML 控件。"""
        self.canvas.delete("all")

        if markdown_to_html is not None and HTMLScrolledText is not None:
            self.widget = HTMLScrolledText(
                self.canvas,
                html="",
                background="white",
            )
        elif ScrolledText is not None:
            self.widget = ScrolledText(
                self.canvas,
                wrap="word",
                bg="white",
                relief="flat",
                font=("Arial", 12),
            )
        else:
            self.widget = None
            return

        self.window_id = self.canvas.create_window(
            0,
            0,
            anchor="nw",
            window=self.widget,
            width=560,
            height=180,
        )
        self.canvas.bind("<Configure>", self._resize)

    def _resize(self, event):
        """根据 Canvas 尺寸变化调整解析控件大小。"""
        if self.window_id is not None:
            self.canvas.itemconfig(self.window_id, width=max(event.width, 200), height=max(event.height, 120))

    def _make_html(self, markdown_text: str) -> str:
        """将 Markdown 文本转换为带样式的 HTML 内容。"""
        body = markdown_to_html(
            markdown_text or "",
            extensions=["extra", "nl2br", "sane_lists"],
            output_format="html5",
        )
        return f"""
        <div style="font-family: Arial, Helvetica, sans-serif; font-size: 14px; line-height: 1.55; color: #1F2937; padding: 10px;">
            {body}
        </div>
        """

    def render(self, markdown_text: str):
        """将 Markdown 解析内容渲染到界面控件中。"""
        if self.widget is None:
            return

        if markdown_to_html is not None and HTMLScrolledText is not None and hasattr(self.widget, "set_html"):
            self.widget.set_html(self._make_html(markdown_text))
            return

        self.widget.configure(state="normal")
        self.widget.delete("1.0", "end")
        self.widget.insert("1.0", markdown_text or "")
        self.widget.configure(state="disabled")


def init_analysis_renderer(window: sg.Window):
    """初始化答题解析区域的 Markdown 渲染器。"""
    state["analysis_renderer"] = MarkdownAnalysisRenderer(window)
    set_analysis_markdown(
        window,
        "## AI 解析 / Analysis\n\n请先选择题目并提交答案，系统会在这里以 Markdown 格式展示答题结果、正确答案、耗时与后端解析。",
    )


def set_analysis_markdown(window: sg.Window, markdown_text: str):
    """更新答题解析区域的 Markdown 内容。"""
    renderer = state.get("analysis_renderer")
    if renderer is None:
        return
    renderer.render(markdown_text)
    force_redraw(window)


def extract_analysis_text(data: Any) -> str:
    """从后端返回中尽量提取 analysis / explanation / feedback 等解析字段。"""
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



def extract_mastery_value(obj: Any) -> Optional[float]:
    """
    从后端返回中提取 mastery。
    找不到返回 None；找到 0 / 0.0 也返回 0.0，避免把 0% 误判成没有数据。
    """
    keys = (
        "mastery",
        "mastery_prob",
        "mastery_probability",
        "p_mastery",
        "knowledge_mastery",
        "mastery_score",
        "score",
    )

    obj = unwrap_data(obj)

    if isinstance(obj, dict):
        for key in keys:
            if key in obj:
                return normalize_mastery(obj.get(key))

        for value in obj.values():
            found = extract_mastery_value(value)
            if found is not None:
                return found

    if isinstance(obj, list):
        for item in obj:
            found = extract_mastery_value(item)
            if found is not None:
                return found

    return None


def extract_mastery_for_knowledge(obj: Any, knowledge_id: Optional[int]) -> Optional[float]:
    """
    优先从当前 knowledge_id 对应的数据中提取 mastery。
    适配 detail / progress / repository 等不同返回结构。
    """
    obj = unwrap_data(obj)

    if knowledge_id is not None:
        if isinstance(obj, dict):
            current_id = get_obj_id(obj)
            if current_id == knowledge_id:
                value = extract_mastery_value(obj)
                if value is not None:
                    return value

            for key in ("knowledge_id", "id"):
                value = obj.get(key)
                if str(value) == str(knowledge_id):
                    mastery = extract_mastery_value(obj)
                    if mastery is not None:
                        return mastery

            for value in obj.values():
                found = extract_mastery_for_knowledge(value, knowledge_id)
                if found is not None:
                    return found

        if isinstance(obj, list):
            for item in obj:
                found = extract_mastery_for_knowledge(item, knowledge_id)
                if found is not None:
                    return found

    return extract_mastery_value(obj)


def call_education_explain_api(
    user_id: int,
    knowledge_id: int,
    question_text: str,
    user_answer: str,
    correct_answer: str,
    is_correct: Optional[bool],
    token: Optional[str],
):
    """
    调用后端智能辅导解释接口：
    POST /api/education/explain
    """
    payload = {
        "user_id": int(user_id),
        "knowledge_id": int(knowledge_id),
        "question": question_text or "",
        "user_answer": user_answer or "",
        "correct_answer": correct_answer or "",
        "is_correct": is_correct,
    }
    return post_json("/api/education/explain", payload=payload, token=token)


def call_tutor_answer_analysis_api(
    user_id: int,
    knowledge_id: int,
    question_text: str,
    user_answer: str,
    correct_answer: str,
    is_correct: Optional[bool],
    token: Optional[str],
):
    """
    调用后端答案分析接口：
    POST /api/tutor/answer-analysis
    """
    payload = {
        "learner_id": str(user_id),
        "knowledge_id": str(knowledge_id),
        "question": question_text or "",
        "user_answer": user_answer or "",
        "correct_answer": correct_answer or "",
        "is_correct": is_correct,
    }
    return post_json("/api/tutor/answer-analysis", payload=payload, token=token)


def append_api_error(errors: list, api_name: str, exc: Exception):
    """记录后端接口调用失败信息。"""
    errors.append(f"{api_name} 调用失败：{exc}")


def format_backend_json(data: Any) -> str:
    """将后端返回数据格式化为可读 JSON 字符串。"""
    try:
        return json.dumps(data, ensure_ascii=False, indent=2)
    except Exception:
        return str(data)


def build_submit_analysis_markdown(result: dict) -> str:
    """根据提交结果生成答题解析 Markdown 文本。"""
    user_answer = result.get("user_answer", "")
    correct_answer = result.get("correct_answer")
    correct = result.get("is_correct")
    if correct is None:
        correct = is_answer_correct(user_answer, correct_answer)

    if correct is True:
        status = "✅ **回答正确**"
    elif correct is False:
        status = "❌ **回答错误**"
    else:
        status = "📌 **答案已提交**"

    correct_part = f"\n- **正确答案**：{correct_answer}" if correct_answer else ""

    explain_text = extract_analysis_text(result.get("explain_result"))
    tutor_text = extract_analysis_text(result.get("tutor_analysis_result"))
    submit_text = extract_analysis_text(result.get("submit_result"))

    analysis_sections = []
    if explain_text:
        analysis_sections.append(f"### 智能辅导解析\n\n{explain_text}")
    if tutor_text and tutor_text != explain_text:
        analysis_sections.append(f"### 答案深度分析\n\n{tutor_text}")
    if not analysis_sections and submit_text:
        analysis_sections.append(f"### 后端解析\n\n{submit_text}")
    if not analysis_sections:
        analysis_sections.append(
            "### AI 解析\n\n已调用 `/api/tutor/answer-analysis`，"
            "但后端没有返回可识别的解析文本。请检查接口返回字段是否包含 analysis / explanation / feedback。"
        )

    api_errors = result.get("api_errors") or []
    error_section = ""
    if api_errors:
        error_lines = "\n".join(f"- {item}" for item in api_errors)
        error_section = f"\n\n### 接口调用提示\n\n{error_lines}"

    mastery = result.get("mastery")
    mastery_part = ""
    if mastery is not None:
        mastery_part = f"\n- **最新 Mastery**：{int(float(mastery) * 100)}%"

    return f"""## 答题结果

{status}

### 作答信息

- **你的答案**：{user_answer}{correct_part}
- **答题耗时**：{result.get('time_spent')} 秒
- **提交质量 quality_q**：{result.get('quality_q')}{mastery_part}

{chr(10).join(analysis_sections)}{error_section}
"""


def draw_mastery_gauge(window: sg.Window, mastery: float):
    """绘制知识点掌握度圆形进度图。"""
    mastery = normalize_mastery(mastery)
    graph = window["-MASTERY_GRAPH-"]
    canvas = graph.Widget
    canvas.delete("all")

    x1, y1, x2, y2 = 35, 35, 185, 185
    center_x, center_y = 110, 110
    canvas.create_oval(x1, y1, x2, y2, outline="#E5E7EB", width=16)
    canvas.create_arc(x1, y1, x2, y2, start=90, extent=-360 * mastery, style="arc", outline="#2B6CB0", width=16)
    canvas.create_text(center_x, center_y, text=f"{int(mastery * 100)}%", font=("Arial", 24, "bold"), fill="#1F2937")
    window["-MASTERY_TEXT-"].update(f"Mastery：{int(mastery * 100)}%")


def get_session_user_id(token: str) -> Optional[int]:
    """从本地会话或用户信息接口获取当前用户 ID。"""
    session = load_session()
    user_info = session.get("user_info", {})
    user_id = extract_user_id(user_info)

    if user_id is not None:
        return user_id

    me_result = get_me(token)
    me_info = extract_user_info(me_result)
    user_id = extract_user_id(me_info)

    if user_id is not None:
        save_session(token, me_info)

    return user_id


def selected_list_value(values: dict, key: str) -> Optional[str]:
    """获取列表控件中当前选中的文本值。"""
    selected = values.get(key)
    if isinstance(selected, list) and selected:
        return selected[0]
    return None


def clean_card_label(label: str) -> str:
    """清理学科或知识点卡片标签中的装饰字符。"""
    return label.replace("📘", "").replace("🧠", "").strip()


def get_question_stem(question: dict) -> str:
    """从题目数据中提取题干文本。"""
    for key in ("stem", "question", "title", "content"):
        value = question.get(key)
        if value:
            return str(value)
    return "暂无题干"


def get_question_options(question: dict) -> list:
    """从题目数据中提取选项列表。"""
    options = []
    raw_options = question.get("options")

    if isinstance(raw_options, list):
        letters = ["A", "B", "C", "D"]
        return [(letters[i], str(item)) for i, item in enumerate(raw_options[:4])]

    if isinstance(raw_options, dict):
        for key in ("A", "B", "C", "D", "a", "b", "c", "d"):
            if key in raw_options:
                options.append((key.upper(), str(raw_options[key])))
        return options

    for letter, key in (("A", "option_a"), ("B", "option_b"), ("C", "option_c"), ("D", "option_d")):
        value = question.get(key)
        if value:
            options.append((letter, str(value)))

    return options


def get_correct_answer(question: dict) -> Optional[str]:
    """从题目数据中提取正确答案。"""
    for key in ("answer", "correct_answer", "standard_answer"):
        value = question.get(key)
        if value:
            return str(value).strip()
    return None


def get_selected_answer(values: dict) -> Optional[str]:
    """获取用户当前选择的答案内容。"""
    options = state.get("current_options", [])
    for i, key in enumerate(("-OPT_A-", "-OPT_B-", "-OPT_C-", "-OPT_D-")):
        if values.get(key) and i < len(options):
            return options[i][1]
    return None


def is_answer_correct(user_answer: str, correct_answer: Optional[str]) -> Optional[bool]:
    """判断用户答案是否与正确答案匹配。"""
    if not correct_answer:
        return None

    ua = str(user_answer).strip()
    ca = str(correct_answer).strip()

    if ua == ca:
        return True

    for letter, text in state.get("current_options", []):
        if ua == text and ca.upper() == letter.upper():
            return True

    return False


def make_question_label(question: dict, idx: int, recommended: bool = False) -> str:
    """生成题目列表中展示的题目标签。"""
    qid = get_obj_id(question, default=idx)
    prefix = "⭐推荐" if recommended else f"{idx}"
    return f"{prefix}. 题目ID:{qid}"


def reorder_questions_by_recommendation(questions: list, next_question: Any) -> list:
    """根据推荐题目调整题目展示顺序。"""
    nq = unwrap_data(next_question)
    if not isinstance(nq, dict):
        return questions

    next_id = get_obj_id(nq)
    if next_id is None:
        return questions

    matched, others = [], []
    for q in questions:
        if get_obj_id(q) == next_id:
            matched.append(q)
        else:
            others.append(q)

    if matched:
        return matched + others

    return [nq] + questions


# =========================
# 后台任务：所有接口请求都放到 perform_long_operation，避免卡住 Tk 主线程
# =========================

def fetch_subjects_data():
    """从后端获取当前用户可练习的学科数据。"""
    token = get_token()
    if not token:
        return {"ok": False, "not_login": True, "message": "当前状态：未登录"}

    try:
        user_id = get_session_user_id(token)
        if user_id is None:
            return {"ok": False, "not_login": True, "message": "登录状态中没有 user_id，请重新登录。"}

        repo = get_knowledge_repository(user_id=user_id, token=token)
        subjects = extract_subjects(repo)

        if not subjects:
            points_result = get_all_points(token=token)
            points = extract_knowledge_items(points_result)
            subjects = []
            for item in points:
                subject = item.get("subject") if isinstance(item, dict) else None
                if subject and subject not in subjects:
                    subjects.append(subject)

        if not subjects:
            subjects = ["暂无学科数据"]

        return {"ok": True, "token": token, "user_id": user_id, "subjects": subjects}

    except Exception as exc:
        return {"ok": False, "not_login": False, "message": str(exc), "traceback": traceback.format_exc()}


def begin_load_subjects(window: sg.Window, text: str = "正在加载学科卡片..."):
    """启动后台任务加载学科数据。"""
    show_loading(window, text)
    window.perform_long_operation(fetch_subjects_data, "-SUBJECTS_LOADED-")


def apply_subjects_result(window: sg.Window, result: dict):
    """将学科加载结果更新到界面和全局状态。"""
    if not isinstance(result, dict):
        fail_popup("加载结果异常。")
        show_panel(window, "-NOT_LOGIN_PANEL-")
        return

    if result.get("not_login"):
        state["token"] = None
        state["user_id"] = None
        show_panel(window, "-NOT_LOGIN_PANEL-")
        set_status(window, result.get("message", "当前状态：未登录"))
        return

    if not result.get("ok"):
        fail_popup("加载学科失败，请检查后端接口。")
        show_panel(window, "-NOT_LOGIN_PANEL-")
        set_status(window, result.get("message", "加载学科失败。"))
        print(result.get("traceback", ""))
        return

    state["token"] = result.get("token")
    state["user_id"] = result.get("user_id")
    state["subjects"] = result.get("subjects", [])

    window["-LOADING_BAR-"].update(100)
    window["-SUBJECT_LIST-"].update(values=[f"📘  {s}" for s in state["subjects"]])
    show_panel(window, "-SUBJECT_PANEL-")
    set_status(window, f"当前状态：已登录，用户 ID：{state['user_id']}")


def fetch_inline_login_data(username: str, pwd: str, role: str):
    """调用登录接口并获取登录后的用户信息。"""
    try:
        login_role = None if role == "不指定" else role
        result = login(username=username, pwd=pwd, role=login_role)
        token = extract_token(result)

        if not token:
            return {"ok": False, "message": "登录接口已返回，但没有获取到 token。", "raw": result}

        try:
            me_result = get_me(token)
            user_info = extract_user_info(me_result)
        except Exception:
            user_info = {}

        return {"ok": True, "token": token, "user_info": user_info, "raw": result}

    except Exception as exc:
        message = str(exc)
        if "Invalid username or password" in message:
            message = "用户名、密码或角色不正确，请重新输入。"
        elif "HTTP 401" in message:
            message = "登录失败，请检查用户名、密码或角色。"
        elif "无法连接后端服务" in message or "Connection refused" in message:
            message = "无法连接后端服务，请先启动 FastAPI 后端。"
        return {"ok": False, "message": message, "traceback": traceback.format_exc()}


def begin_inline_login(window: sg.Window, values: dict):
    """校验登录表单并启动登录任务。"""
    username = values.get("-INLINE_USERNAME-", "").strip()
    pwd = values.get("-INLINE_PWD-", "").strip()
    role = values.get("-INLINE_ROLE-", "student")

    if not username or not pwd:
        fail_popup("请填写用户名和密码。")
        return

    show_loading(window, "正在登录，请稍候...")
    window.perform_long_operation(lambda: fetch_inline_login_data(username, pwd, role), "-INLINE_LOGIN_DONE-")


def apply_inline_login_result(window: sg.Window, result: dict):
    """处理登录结果并进入学科加载流程。"""
    if not isinstance(result, dict):
        fail_popup("登录结果异常。")
        show_panel(window, "-AUTH_PANEL-")
        return

    if not result.get("ok"):
        fail_popup(result.get("message", "登录失败，请重新输入。"))
        show_panel(window, "-AUTH_PANEL-")
        print(result.get("traceback", ""))
        return

    save_session(result.get("token"), result.get("user_info", {}))
    set_status(window, "登录成功，正在加载学科卡片...")
    begin_load_subjects(window, "登录成功，正在加载学科卡片...")


def fetch_inline_register_data(username: str, pwd: str, pwd2: str, role: str, email: str, avatar: str):
    """调用注册接口创建新用户账号。"""
    try:
        if not username or not pwd:
            return {"ok": False, "message": "注册至少需要填写用户名和密码。"}

        if pwd != pwd2:
            return {"ok": False, "message": "两次输入的密码不一致。"}

        result = register(
            username=username,
            pwd=pwd,
            role=role or "student",
            email=email or None,
            avatar=avatar or None,
        )
        return {
            "ok": True,
            "message": "注册成功，请使用新账号登录。",
            "username": username,
            "pwd": pwd,
            "role": role or "student",
            "raw": result,
        }

    except Exception as exc:
        message = str(exc)
        if "already" in message.lower() or "exists" in message.lower() or "重复" in message or "已存在" in message:
            message = "该用户名可能已存在，请更换用户名。"
        elif "HTTP 422" in message:
            message = "注册信息格式不正确，请检查用户名、密码、邮箱或角色。"
        elif "HTTP 500" in message:
            message = "后端注册接口异常，请检查服务器日志。"
        elif "无法连接后端服务" in message or "Connection refused" in message:
            message = "无法连接后端服务，请先启动 FastAPI 后端。"

        return {"ok": False, "message": message, "traceback": traceback.format_exc()}


def begin_inline_register(window: sg.Window, values: dict):
    """校验注册表单并启动注册任务。"""
    username = values.get("-REG_USERNAME-", "").strip()
    pwd = values.get("-REG_PWD-", "").strip()
    pwd2 = values.get("-REG_PWD2-", "").strip()
    role = values.get("-REG_ROLE-", "student")
    email = values.get("-REG_EMAIL-", "").strip()
    avatar = values.get("-REG_AVATAR-", "").strip()

    if not username or not pwd:
        fail_popup("注册至少需要填写用户名和密码。")
        return

    if pwd != pwd2:
        fail_popup("两次输入的密码不一致。")
        return

    show_loading(window, "正在注册账号，请稍候...")
    window.perform_long_operation(
        lambda: fetch_inline_register_data(username, pwd, pwd2, role, email, avatar),
        "-INLINE_REGISTER_DONE-",
    )


def apply_inline_register_result(window: sg.Window, result: dict):
    """处理注册结果并回填登录表单。"""
    if not isinstance(result, dict):
        fail_popup("注册结果异常。")
        show_panel(window, "-AUTH_PANEL-")
        return

    if not result.get("ok"):
        fail_popup(result.get("message", "注册失败，请重新检查信息。"))
        show_panel(window, "-AUTH_PANEL-")
        print(result.get("traceback", ""))
        return

    window["-INLINE_USERNAME-"].update(result.get("username", ""))
    window["-INLINE_PWD-"].update(result.get("pwd", ""))
    window["-INLINE_ROLE-"].update(result.get("role", "student"))
    try:
        window["-AUTH_TABS-"].Widget.select(0)
    except Exception:
        pass

    show_panel(window, "-AUTH_PANEL-")
    set_status(window, "注册成功，已自动填入登录信息。")
    success_popup("注册成功，请点击登录进入系统。")


def fetch_knowledge_data(subject: str, token: str, user_id: int):
    """根据学科从后端获取知识点数据。"""
    try:
        repo = get_knowledge_repository(user_id=user_id, token=token, subject=subject)
        items = extract_knowledge_items(repo)

        if not items:
            all_points = get_all_points(token=token, subject=subject)
            items = extract_knowledge_items(all_points)

        labels = []
        for idx, item in enumerate(items, start=1):
            kid = get_obj_id(item, default=idx)
            name = get_obj_name(item, default=f"知识点 {idx}")
            mastery = extract_mastery(item)
            labels.append(f"🧠  {idx}. {name}    ID:{kid}    Mastery:{int(mastery * 100)}%")

        if not labels:
            labels = ["暂无知识点数据"]

        return {"ok": True, "subject": subject, "items": items, "labels": labels}

    except Exception as exc:
        return {"ok": False, "message": str(exc), "traceback": traceback.format_exc()}


def begin_load_knowledge(window: sg.Window, subject: str):
    """启动后台任务加载指定学科的知识点。"""
    token = state.get("token")
    user_id = state.get("user_id")
    if not token or not user_id:
        show_panel(window, "-NOT_LOGIN_PANEL-")
        return

    show_loading(window, f"正在加载 {subject} 的知识点卡片...")
    window.perform_long_operation(lambda: fetch_knowledge_data(subject, token, user_id), "-KNOWLEDGE_LOADED-")


def apply_knowledge_result(window: sg.Window, result: dict):
    """将知识点加载结果更新到界面和全局状态。"""
    if not isinstance(result, dict) or not result.get("ok"):
        fail_popup("加载知识点失败，请检查知识仓库接口。")
        show_panel(window, "-SUBJECT_PANEL-")
        set_status(window, result.get("message", "加载知识点失败。") if isinstance(result, dict) else "加载知识点失败。")
        if isinstance(result, dict):
            print(result.get("traceback", ""))
        return

    state["current_subject"] = result.get("subject")
    state["knowledge_items"] = result.get("items", [])
    state["knowledge_labels"] = result.get("labels", [])

    window["-KNOWLEDGE_LIST-"].update(values=state["knowledge_labels"])
    show_panel(window, "-KNOWLEDGE_PANEL-")
    set_status(window, f"当前学科：{state['current_subject']}")


def get_selected_knowledge(values: dict) -> Optional[dict]:
    """获取用户当前选中的知识点对象。"""
    label = selected_list_value(values, "-KNOWLEDGE_LIST-")
    if not label or label == "暂无知识点数据":
        return None

    labels = state.get("knowledge_labels", [])
    items = state.get("knowledge_items", [])
    if label in labels:
        idx = labels.index(label)
        if 0 <= idx < len(items):
            return items[idx]
    return None


def fetch_practice_data(knowledge: dict, token: str, user_id: int):
    """加载知识点详情、掌握度和推荐练习题目。"""
    try:
        knowledge_id = get_obj_id(knowledge)
        if knowledge_id is None:
            return {"ok": False, "message": "当前知识点没有 knowledge_id，无法进入练习。"}

        try:
            join_knowledge(knowledge_id=knowledge_id, user_id=user_id, token=token)
        except Exception:
            pass

        detail = get_knowledge_detail(knowledge_id=knowledge_id, user_id=user_id, token=token)
        mastery = extract_mastery_for_knowledge(detail, knowledge_id)
        if mastery is None:
            mastery = 0.0

        next_q = get_next_question(user_id=user_id, knowledge_id=knowledge_id, token=token)
        questions_result = list_questions(user_id=user_id, knowledge_id=knowledge_id, token=token, include_answer=True)
        questions = extract_questions(questions_result)
        questions = reorder_questions_by_recommendation(questions, next_q)

        if not questions:
            return {"ok": False, "message": "当前知识点下暂无题目。"}

        labels = [make_question_label(q, idx, recommended=(idx == 1)) for idx, q in enumerate(questions, start=1)]
        return {"ok": True, "knowledge": knowledge, "detail": detail, "mastery": mastery, "questions": questions, "labels": labels}

    except Exception as exc:
        return {"ok": False, "message": str(exc), "traceback": traceback.format_exc()}


def begin_start_practice(window: sg.Window, knowledge: dict):
    """启动进入练习页面所需的数据加载任务。"""
    token = state.get("token")
    user_id = state.get("user_id")
    if not token or not user_id:
        show_panel(window, "-NOT_LOGIN_PANEL-")
        return

    show_loading(window, "正在生成个性化推荐题目...")
    window.perform_long_operation(lambda: fetch_practice_data(knowledge, token, user_id), "-PRACTICE_LOADED-")


def apply_practice_result(window: sg.Window, result: dict):
    """将练习数据加载结果更新到刷题界面。"""
    if not isinstance(result, dict) or not result.get("ok"):
        fail_popup(result.get("message", "进入刷题页失败，请检查题目接口或推荐题目接口。") if isinstance(result, dict) else "进入刷题页失败。")
        show_panel(window, "-KNOWLEDGE_PANEL-")
        if isinstance(result, dict):
            set_status(window, result.get("message", "进入刷题页失败。"))
            print(result.get("traceback", ""))
        return

    state["current_knowledge"] = result.get("knowledge")
    state["questions"] = result.get("questions", [])
    state["question_labels"] = result.get("labels", [])
    state["current_question_index"] = 0
    state["mastery"] = result.get("mastery", 0.0)

    window["-QUESTION_ORDER-"].update(values=state["question_labels"], set_to_index=[0])
    update_knowledge_info(window, result.get("detail"))
    render_current_question(window)

    show_panel(window, "-QUIZ_PANEL-")
    set_status(window, f"当前知识点：{get_obj_name(state['current_knowledge'])}，已进入推荐刷题模式")


def update_knowledge_info(window: sg.Window, detail: Any):
    """更新右侧知识点信息和掌握度显示。"""
    data = unwrap_data(detail)

    knowledge = state.get("current_knowledge") or {}
    current_knowledge_id = get_obj_id(knowledge)

    mastery_value = extract_mastery_for_knowledge(data, current_knowledge_id)
    if mastery_value is None:
        mastery = state.get("mastery", 0.0)
    else:
        mastery = mastery_value

    state["mastery"] = mastery
    draw_mastery_gauge(window, mastery)

    knowledge_id_display = get_obj_id(knowledge, default="")
    name = get_obj_name(knowledge, default="未知知识点")
    subject = knowledge.get("subject", state.get("current_subject", "")) if isinstance(knowledge, dict) else state.get("current_subject", "")

    info = (
        f"学科：{subject}\n"
        f"知识点：{name}\n"
        f"知识点 ID：{knowledge_id_display}\n"
        f"Mastery：{int(mastery * 100)}%\n\n"
        "说明：右侧圆形进度图展示的是后端 detail/progress 接口返回的当前知识点掌握度。\n"
        "提交答案后会依次调用 submit、answer-analysis、detail、progress 接口并刷新状态。"
    )
    window["-KNOWLEDGE_INFO-"].update(info)


def render_current_question(window: sg.Window):
    """渲染当前题目的题干、选项和解析提示。"""
    questions = state.get("questions", [])
    idx = state.get("current_question_index", 0)
    if not questions or idx < 0 or idx >= len(questions):
        return

    question = questions[idx]
    qid = get_obj_id(question, default="")
    stem = get_question_stem(question)
    options = get_question_options(question)

    state["current_options"] = options
    state["question_started_at"] = time.time()

    window["-QUESTION_TITLE-"].update(f"第 {idx + 1} 题 / 共 {len(questions)} 题    题目ID：{qid}")
    window["-QUESTION_STEM-"].update(stem)
    set_analysis_markdown(
        window,
        "## AI 解析 / Analysis\n\n请先选择答案并提交，系统会在这里展示 Markdown 格式的答题解析。",
    )

    radio_keys = ["-OPT_A-", "-OPT_B-", "-OPT_C-", "-OPT_D-"]
    for radio_key in radio_keys:
        window[radio_key].update(value=False, visible=False, text="")

    for i, (letter, text) in enumerate(options[:4]):
        window[radio_keys[i]].update(text=f"{letter}. {text}", visible=True, value=False)

    labels = state.get("question_labels", [])
    if labels and idx < len(labels):
        window["-QUESTION_ORDER-"].update(set_to_index=[idx])

    force_redraw(window)


def goto_question(window: sg.Window, index: int):
    """切换到指定索引的题目。"""
    questions = state.get("questions", [])
    if not questions:
        return

    state["current_question_index"] = max(0, min(index, len(questions) - 1))
    render_current_question(window)


def fetch_next_recommended_data(token: str, user_id: int, knowledge_id: int):
    """从后端获取下一道推荐题目。"""
    try:
        next_q = get_next_question(user_id=user_id, knowledge_id=knowledge_id, token=token)
        nq = unwrap_data(next_q)
        if not isinstance(nq, dict):
            return {"ok": False, "message": "后端没有返回推荐题目。"}
        return {"ok": True, "question": nq}
    except Exception as exc:
        return {"ok": False, "message": str(exc), "traceback": traceback.format_exc()}


def begin_next_recommended(window: sg.Window):
    """启动获取下一道推荐题目的后台任务。"""
    token = state.get("token")
    user_id = state.get("user_id")
    knowledge = state.get("current_knowledge") or {}
    knowledge_id = get_obj_id(knowledge)

    if not token or not user_id or knowledge_id is None:
        return

    show_loading(window, "正在获取下一道推荐题...")
    window.perform_long_operation(lambda: fetch_next_recommended_data(token, user_id, knowledge_id), "-NEXT_RECOMMENDED_DONE-")


def apply_next_recommended_result(window: sg.Window, result: dict):
    """处理推荐题目结果并切换到对应题目。"""
    if not isinstance(result, dict) or not result.get("ok"):
        fail_popup(result.get("message", "获取推荐题目失败。") if isinstance(result, dict) else "获取推荐题目失败。")
        show_panel(window, "-QUIZ_PANEL-")
        return

    nq = result.get("question")
    next_id = get_obj_id(nq)
    questions = state.get("questions", [])

    for idx, q in enumerate(questions):
        if get_obj_id(q) == next_id:
            show_panel(window, "-QUIZ_PANEL-")
            goto_question(window, idx)
            set_status(window, f"已切换到推荐题目：{next_id}")
            return

    questions.insert(0, nq)
    state["questions"] = questions
    state["question_labels"] = [make_question_label(q, idx, recommended=(idx == 1)) for idx, q in enumerate(questions, start=1)]
    window["-QUESTION_ORDER-"].update(values=state["question_labels"], set_to_index=[0])
    state["current_question_index"] = 0
    show_panel(window, "-QUIZ_PANEL-")
    render_current_question(window)


def fetch_submit_answer_data(question: dict, user_answer: str, time_spent: Optional[float], quality_q: int, correct_answer: Optional[str]):
    """
    提交答案后调用当前后端可正常工作的真实接口：
    1. POST /api/education/submit
    2. POST /api/tutor/answer-analysis
    3. GET  /api/knowledge/detail/{knowledge_id}
    4. GET  /api/education/progress/{user_id}

    注意：/api/education/explain 在当前后端会 500，日志显示
    LearningService 缺少 explain_answer 方法，所以这里不再调用该坏接口，避免页面报错。
    """
    try:
        user_id = state.get("user_id")
        token = state.get("token")
        knowledge = state.get("current_knowledge") or {}
        knowledge_id = get_obj_id(knowledge)
        question_id = get_obj_id(question)

        if not user_id or knowledge_id is None or question_id is None:
            return {"ok": False, "message": "缺少 user_id、knowledge_id 或 question_id，无法调用答题接口。"}

        question_text = get_question_stem(question)
        correct = is_answer_correct(user_answer, correct_answer)

        api_errors = []

        submit_result = submit_answer(
            user_id=user_id,
            question_id=question_id,
            user_answer=user_answer,
            quality_q=quality_q,
            time_spent_seconds=time_spent,
        )

        # 当前后端 /api/education/explain 会 500：
        # AttributeError: LearningService object has no attribute explain_answer
        # 因此 Analysis 使用已经能正常返回 200 的 /api/tutor/answer-analysis。
        explain_result = None

        tutor_analysis_result = None
        try:
            tutor_analysis_result = call_tutor_answer_analysis_api(
                user_id=user_id,
                knowledge_id=knowledge_id,
                question_text=question_text,
                user_answer=user_answer,
                correct_answer=correct_answer or "",
                is_correct=correct,
                token=token,
            )
        except Exception as exc:
            append_api_error(api_errors, "/api/tutor/answer-analysis", exc)

        detail = None
        progress = None
        mastery = None

        if token and user_id and knowledge_id is not None:
            try:
                detail = get_knowledge_detail(knowledge_id=knowledge_id, user_id=user_id, token=token)
                mastery = extract_mastery_for_knowledge(detail, knowledge_id)
            except Exception as exc:
                append_api_error(api_errors, "/api/knowledge/detail/{knowledge_id}", exc)

            try:
                progress = get_progress(user_id=user_id, token=token)
                progress_mastery = extract_mastery_for_knowledge(progress, knowledge_id)
                if progress_mastery is not None:
                    mastery = progress_mastery
            except Exception as exc:
                append_api_error(api_errors, "/api/education/progress/{user_id}", exc)

        return {
            "ok": True,
            "submit_result": submit_result,
            "result": submit_result,
            "explain_result": explain_result,
            "tutor_analysis_result": tutor_analysis_result,
            "detail": detail,
            "progress": progress,
            "mastery": mastery,
            "api_errors": api_errors,
            "user_answer": user_answer,
            "correct_answer": correct_answer,
            "is_correct": correct,
            "time_spent": time_spent,
            "quality_q": quality_q,
        }

    except Exception as exc:
        return {"ok": False, "message": str(exc), "traceback": traceback.format_exc()}


def begin_submit_current_answer(window: sg.Window, values: dict):
    """校验当前答案并启动提交答题任务。"""
    questions = state.get("questions", [])
    idx = state.get("current_question_index", 0)

    if not state.get("token") or not state.get("user_id"):
        show_panel(window, "-NOT_LOGIN_PANEL-")
        return

    if not questions:
        fail_popup("当前没有可提交的题目。")
        return

    question = questions[idx]
    question_id = get_obj_id(question)
    if question_id is None:
        fail_popup("当前题目没有 question_id，无法提交。")
        return

    user_answer = get_selected_answer(values)
    if not user_answer:
        fail_popup("请先选择一个答案。")
        return

    correct_answer = get_correct_answer(question)
    correct = is_answer_correct(user_answer, correct_answer)
    quality_q = 5 if correct is True else 2 if correct is False else 4

    started_at = state.get("question_started_at")
    time_spent = round(time.time() - started_at, 2) if started_at else None

    show_loading(window, "正在提交答案并更新掌握度...")
    window.perform_long_operation(
        lambda: fetch_submit_answer_data(question, user_answer, time_spent, quality_q, correct_answer),
        "-SUBMIT_DONE-",
    )


def apply_submit_result(window: sg.Window, result: dict):
    """处理答题提交结果并刷新解析和掌握度。"""
    show_panel(window, "-QUIZ_PANEL-")

    if not isinstance(result, dict) or not result.get("ok"):
        fail_popup("提交答案失败，请检查后端 submit 接口。")
        message = result.get("message", "提交失败。") if isinstance(result, dict) else "提交失败。"
        set_analysis_markdown(window, f"## 提交失败\n\n❌ {message}")
        if isinstance(result, dict):
            print(result.get("traceback", ""))
        return

    set_analysis_markdown(window, build_submit_analysis_markdown(result))

    mastery = result.get("mastery")
    detail = result.get("detail")
    progress = result.get("progress")

    if mastery is not None:
        state["mastery"] = mastery
        draw_mastery_gauge(window, mastery)
        update_knowledge_info(window, detail or progress or state.get("current_knowledge"))
        set_status(window, f"答案已提交，已调用后端接口并刷新 Mastery：{int(float(mastery) * 100)}%。")
    else:
        set_status(window, "答案已提交，已调用后端接口；但 detail/progress 没有返回可识别的 mastery 字段。")


def show_auth_panel(window: sg.Window):
    """显示登录注册页面。"""
    show_panel(window, "-AUTH_PANEL-")
    set_status(window, "请在当前页面完成登录。")


def run_practice_window():
    """启动智能刷题主窗口并处理事件循环。"""
    window = sg.Window(
        APP_TITLE,
        make_layout(),
        size=WINDOW_SIZE,
        resizable=True,
        finalize=True,
        background_color=sg.theme_background_color(),
    )

    draw_mastery_gauge(window, 0.0)
    init_analysis_renderer(window)
    begin_load_subjects(window, "正在检查登录状态...")

    while True:
        event, values = window.read()

        if event in (sg.WINDOW_CLOSED, "-CLOSE-"):
            break

        if event == "-SUBJECTS_LOADED-":
            apply_subjects_result(window, values["-SUBJECTS_LOADED-"])
            continue

        if event == "-INLINE_LOGIN_DONE-":
            apply_inline_login_result(window, values["-INLINE_LOGIN_DONE-"])
            continue

        if event == "-INLINE_REGISTER_DONE-":
            apply_inline_register_result(window, values["-INLINE_REGISTER_DONE-"])
            continue

        if event == "-KNOWLEDGE_LOADED-":
            apply_knowledge_result(window, values["-KNOWLEDGE_LOADED-"])
            continue

        if event == "-PRACTICE_LOADED-":
            apply_practice_result(window, values["-PRACTICE_LOADED-"])
            continue

        if event == "-NEXT_RECOMMENDED_DONE-":
            apply_next_recommended_result(window, values["-NEXT_RECOMMENDED_DONE-"])
            continue

        if event == "-SUBMIT_DONE-":
            apply_submit_result(window, values["-SUBMIT_DONE-"])
            continue

        if event in ("-OPEN_LOGIN-", "-OPEN_LOGIN_2-"):
            show_auth_panel(window)

        elif event == "-INLINE_LOGIN-":
            begin_inline_login(window, values)

        elif event == "-INLINE_REGISTER-":
            begin_inline_register(window, values)

        elif event in ("-INLINE_BACK-", "-REGISTER_BACK-"):
            if get_token():
                begin_load_subjects(window, "正在返回学科卡片...")
            else:
                show_panel(window, "-NOT_LOGIN_PANEL-")
                set_status(window, "当前状态：未登录")

        elif event == "-REFRESH-":
            begin_load_subjects(window, "正在刷新学科卡片...")

        elif event == "-ENTER_SUBJECT-":
            label = selected_list_value(values, "-SUBJECT_LIST-")
            if not label:
                fail_popup("请先选择一个学科。")
                continue

            subject = clean_card_label(label)
            if subject == "暂无学科数据":
                fail_popup("暂无可用学科数据。")
                continue

            begin_load_knowledge(window, subject)

        elif event == "-BACK_SUBJECTS-":
            show_panel(window, "-SUBJECT_PANEL-")
            set_status(window, "已返回学科页面。")

        elif event == "-START_PRACTICE-":
            knowledge = get_selected_knowledge(values)
            if not knowledge:
                fail_popup("请先选择一个知识点。")
                continue

            begin_start_practice(window, knowledge)

        elif event == "-BACK_KNOWLEDGE-":
            show_panel(window, "-KNOWLEDGE_PANEL-")
            set_status(window, "已返回知识点页面。")

        elif event == "-QUESTION_ORDER-":
            label = selected_list_value(values, "-QUESTION_ORDER-")
            labels = state.get("question_labels", [])
            if label in labels:
                goto_question(window, labels.index(label))

        elif event == "-PREV_Q-":
            goto_question(window, state.get("current_question_index", 0) - 1)

        elif event == "-NEXT_Q-":
            goto_question(window, state.get("current_question_index", 0) + 1)

        elif event == "-NEXT_RECOMMENDED-":
            begin_next_recommended(window)

        elif event == "-SUBMIT_ANSWER-":
            begin_submit_current_answer(window, values)

    window.close()


if __name__ == "__main__":
    run_practice_window()
