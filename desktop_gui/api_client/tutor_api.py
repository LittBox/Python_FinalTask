from desktop_gui.api_client.http_client import post_json
from desktop_gui.config import ANSWER_ANALYSIS_API


def request_answer_analysis(
    learner_id: str,
    knowledge_id: str,
    question: str,
    user_answer: str,
    correct_answer: str,
    is_correct: bool,
) -> str:
    """
    调用后端 AI 答题解析接口。

    后端接口:
        POST /api/tutor/answer-analysis

    返回:
        AI 解析文本
    """
    payload = {
        "learner_id": learner_id,
        "knowledge_id": knowledge_id,
        "question": question,
        "user_answer": user_answer,
        "correct_answer": correct_answer,
        "is_correct": is_correct,
    }

    result = post_json(ANSWER_ANALYSIS_API, payload)

    # 兼容 README 中的统一响应结构:
    # {
    #   "code": 0,
    #   "message": "OK",
    #   "data": {
    #       "analysis": "..."
    #   }
    # }
    if isinstance(result, dict):
        data = result.get("data", result)
        if isinstance(data, dict):
            return data.get("analysis", str(data))

    return str(result)
