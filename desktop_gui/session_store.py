import json
from pathlib import Path
from typing import Any, Optional

SESSION_FILE = Path(__file__).resolve().parent / ".auth_session.json"


def save_session(token: str, user_info: Optional[dict] = None) -> None:
    data = {
        "token": token,
        "user_info": user_info or {},
    }
    SESSION_FILE.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")


def load_session() -> dict:
    if not SESSION_FILE.exists():
        return {}

    try:
        return json.loads(SESSION_FILE.read_text(encoding="utf-8"))
    except Exception:
        return {}


def get_token() -> Optional[str]:
    data = load_session()
    token = data.get("token")
    if isinstance(token, str) and token.strip():
        return token.strip()
    return None


def clear_session() -> None:
    if SESSION_FILE.exists():
        SESSION_FILE.unlink()
