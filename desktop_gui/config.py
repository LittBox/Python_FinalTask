import os

# FastAPI 后端地址
BACKEND_BASE_URL = os.getenv("EDULOOP_API_BASE_URL", "http://127.0.0.1:8000")

# 鉴权接口
AUTH_LOGIN_API = "/api/auth/login"
AUTH_REGISTER_API = "/api/auth/register"
AUTH_ME_API = "/api/auth/me"
AUTH_LOGOUT_API = "/api/auth/logout"

# GUI 配置
APP_TITLE = "EduLoop 智慧教学辅助系统 - 鉴权客户端"
WINDOW_SIZE = (1040, 960)
