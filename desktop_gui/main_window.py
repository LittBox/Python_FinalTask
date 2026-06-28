import traceback

import PySimpleGUI as sg

from desktop_gui.api_client.tutor_api import request_answer_analysis
from desktop_gui.config import APP_TITLE, WINDOW_SIZE, BACKEND_BASE_URL
from windows.auth_window import fail_popup, success_popup


def build_layout():
    """
    构建 PySimpleGUI 图形界面布局。
    当前版本重点实现学生端 AI 答题解析闭环。
    """
    sg.theme("LightBlue2")

    header = [
        [sg.Text("EduLoop 智慧教学辅助系统", font=("Arial", 20, "bold"))],
        [sg.Text("Python PySimpleGUI 图形化客户端", font=("Arial", 12))],
        [sg.Text(f"后端地址：{BACKEND_BASE_URL}", text_color="#555555")],
        [sg.HorizontalSeparator()],
    ]

    input_area = [
        [
            sg.Text("学生 ID", size=(12, 1)),
            sg.Input("21", key="-LEARNER_ID-", size=(20, 1)),
            sg.Text("知识点 ID", size=(12, 1)),
            sg.Input("106", key="-KNOWLEDGE_ID-", size=(20, 1)),
        ],
        [
            sg.Text("题目内容", size=(12, 1)),
            sg.Multiline(
                "谓词逻辑常用于人工智能中的哪一类任务？",
                key="-QUESTION-",
                size=(78, 4),
            ),
        ],
        [
            sg.Text("学生答案", size=(12, 1)),
            sg.Input("图像压缩", key="-USER_ANSWER-", size=(68, 1)),
        ],
        [
            sg.Text("正确答案", size=(12, 1)),
            sg.Input("知识表示", key="-CORRECT_ANSWER-", size=(68, 1)),
        ],
        [
            sg.Checkbox("本题答对", key="-IS_CORRECT-", default=False),
        ],
        [
            sg.Button("生成 AI 答题解析", key="-ANALYZE-", button_color=("white", "#2B6CB0")),
            sg.Button("清空结果", key="-CLEAR-"),
            sg.Button("退出", key="-EXIT-"),
        ],
    ]

    output_area = [
        [sg.Text("AI 答题解析结果", font=("Arial", 14, "bold"))],
        [
            sg.Multiline(
                "",
                key="-OUTPUT-",
                size=(100, 18),
                autoscroll=True,
                disabled=False,
            )
        ],
    ]

    tips = [
        [sg.HorizontalSeparator()],
        [
            sg.Text(
                "提示：请先启动 FastAPI 后端，再点击“生成 AI 答题解析”。",
                text_color="#666666",
            )
        ],
        [
            sg.Text(
                "后端启动命令：uvicorn app.main:app --reload --port 8000",
                text_color="#666666",
            )
        ],
    ]

    return header + input_area + output_area + tips


def main():
    window = sg.Window(
        APP_TITLE,
        build_layout(),
        size=WINDOW_SIZE,
        resizable=True,
        finalize=True,
    )

    while True:
        event, values = window.read()

        if event in (sg.WINDOW_CLOSED, "-EXIT-"):
            break

        if event == "-CLEAR-":
            window["-OUTPUT-"].update("")
            continue

        if event == "-ANALYZE-":
            learner_id = values.get("-LEARNER_ID-", "").strip()
            knowledge_id = values.get("-KNOWLEDGE_ID-", "").strip()
            question = values.get("-QUESTION-", "").strip()
            user_answer = values.get("-USER_ANSWER-", "").strip()
            correct_answer = values.get("-CORRECT_ANSWER-", "").strip()
            is_correct = bool(values.get("-IS_CORRECT-", False))

            if not learner_id or not knowledge_id or not question or not user_answer or not correct_answer:
                fail_popup("请完整填写学生 ID、知识点 ID、题目、学生答案和正确答案。")
                continue

            window["-OUTPUT-"].update("正在请求后端 AI 答题解析，请稍候...\n")
            window.refresh()

            try:
                analysis = request_answer_analysis(
                    learner_id=learner_id,
                    knowledge_id=knowledge_id,
                    question=question,
                    user_answer=user_answer,
                    correct_answer=correct_answer,
                    is_correct=is_correct,
                )

                window["-OUTPUT-"].update(analysis)

            except Exception as exc:
                error_text = (
                    "调用后端接口失败。\n\n"
                    f"错误信息：{exc}\n\n"
                    "请检查：\n"
                    "1. FastAPI 后端是否已经启动；\n"
                    "2. 后端地址是否为 http://127.0.0.1:8000；\n"
                    "3. /api/tutor/answer-analysis 接口是否存在；\n"
                    "4. 后端 .env 中模型 API Key 是否配置正确。\n\n"
                    "详细错误：\n"
                    f"{traceback.format_exc()}"
                )
                window["-OUTPUT-"].update(error_text)

    window.close()


if __name__ == "__main__":
    main()
