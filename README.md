# EduLoop 智慧教学辅助系统

EduLoop 是一个面向教学管理与个性化学习辅导的智慧教育系统。项目采用 **FastAPI 后端服务 + PySimpleGUI 桌面客户端** 的结构，围绕学生、教师、课程、教学班、题库、考试、作业、知识点、学习报告等核心业务模块展开，并引入事件驱动的 5-Agent 个性化学习机制，用于完成学习评估、提示生成、学习路径规划和互动反馈。

---

## 1. 项目功能概述

系统主要包含以下功能模块：

| 模块 | 功能说明 |
| --- | --- |
| 用户与鉴权 | 用户注册、登录、当前用户信息、密码修改、用户状态管理 |
| 角色与权限 | 角色、菜单、权限、用户角色、角色权限、权限菜单绑定 |
| 教学管理 | 学生、教师、课程、教学班、选课、退课、成绩维护 |
| 知识点管理 | 知识点创建、修改、删除、知识仓库、加入知识点 |
| 题库与练习 | 题目管理、提交答案、获取下一题、学习进度、答题历史 |
| 考试管理 | 创建考试、组卷、进入考试、提交考试、成绩复核 |
| 作业管理 | 作业题库、作业发布、学生提交、教师批改 |
| 学习报告 | 学习仪表盘、知识卡片、学习报告生成 |
| 智能辅导 | 答案分析、提示生成、解释答案、对话式学习辅助 |
| 桌面客户端 | 登录、注册、首页仪表盘、课程、班级、题库、考试、作业、知识库、报告等页面 |

---

## 2. 技术栈

### 后端

- Python 3.11
- FastAPI
- Uvicorn
- SQLAlchemy 2.x Async ORM
- Alembic 数据库迁移
- PostgreSQL / asyncpg
- Pydantic v2
- python-jose JWT 鉴权
- passlib / bcrypt 密码加密
- Redis 配置预留
- OpenAI SDK / DeepSeek API 调用
- LangGraph / LangChain OpenAI 依赖预留

### 桌面端

- PySimpleGUI
- requests
- pandas
- matplotlib

### 测试与辅助工具

- pytest / pytest-asyncio（测试文件已包含，运行测试前需安装）
- py_compile 项目自检脚本
- PyInstaller 桌面端打包依赖

---

## 3. 项目目录结构

```text
EduLoop/
├── app/                         # FastAPI 后端主目录
│   ├── main.py                   # 后端应用入口，注册路由与中间件
│   ├── agents/                   # 5-Agent 智能学习模块
│   ├── api/                      # Agent 编排器与 WebSocket
│   ├── config/                   # 环境变量与系统配置
│   ├── core/                     # 事件总线、学习者模型、知识图谱、间隔复习等核心逻辑
│   ├── dao/                      # 数据访问层
│   ├── db/                       # 数据库连接、Base、模型定义
│   ├── dependencies/             # FastAPI 依赖注入
│   ├── routers/                  # API 路由层
│   ├── schemas/                  # Pydantic 请求与响应模型
│   ├── services/                 # 业务服务层
│   └── utils/                    # 工具函数
│
├── desktop_gui/                  # PySimpleGUI 桌面客户端
│   ├── api_client/               # 后端接口请求封装
│   ├── components/               # 桌面端复用组件
│   ├── pages/                    # 业务页面
│   ├── windows/                  # 主窗口、登录窗口、练习窗口
│   ├── config.py                 # 桌面端配置
│   └── session_store.py          # 登录会话本地存储
│
├── alembic/                      # 数据库迁移目录
│   ├── env.py
│   └── versions/                 # 迁移脚本
│
├── tests/                        # 测试用例
├── docs/                         # OpenAPI 文档导出
├── scripts/                      # 辅助脚本
├── requirements.txt              # Python 依赖
├── run_gui.py                    # 桌面端启动入口
├── create_tables.py              # 数据表创建脚本
├── Dockerfile                    # Docker 构建文件
└── alembic.ini                   # Alembic 配置文件
```

---

## 4. 环境准备

### 4.1 创建虚拟环境

macOS / Linux：

```bash
python3 -m venv .venv
source .venv/bin/activate
```

Windows PowerShell：

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
```

### 4.2 安装依赖

```bash
pip install -r requirements.txt
```

如果需要运行测试，建议额外安装：

```bash
pip install pytest pytest-asyncio
```

---

## 5. 环境变量配置

项目通过 `.env` 文件读取数据库、JWT 密钥和大模型 API 配置。建议在项目根目录创建 `.env` 文件：

```env
DATABASE_URL=postgresql+asyncpg://用户名:密码@localhost:5432/数据库名
SECRET_KEY=请替换为随机安全字符串
DEEPSEEK_MODEL=deepseek-chat
DEEPSEEK_API_KEY=你的 DeepSeek API Key

# 以下变量当前配置类中已有预留，可按需要启用
OPENAI_API_KEY=
OPENAI_MODEL=gpt-4o
MINIMAX_API_KEY=
MINIMAX_MODEL=MiniMax-M2.7
REDIS_URL=redis://localhost:6379/0
API_PORT=8000
LOG_LEVEL=INFO
```

> 注意：`.env` 中可能包含数据库密码和 API Key，不建议提交到公开仓库或报告附件中。提交项目前应确认 `.gitignore` 已忽略 `.env`。

---

## 6. 数据库初始化

项目使用 SQLAlchemy Async ORM 和 Alembic 管理数据库结构。推荐优先使用 Alembic 迁移：

```bash
alembic upgrade head
```

如果需要直接根据模型创建数据表，可以尝试运行：

```bash
python create_tables.py
```

如果发现 `create_tables.py` 没有创建完整表结构，需要确保在创建表前导入全部模型，例如在脚本中加入：

```python
import app.db.models  # 确保 Base.metadata 能收集所有模型
```

---

## 7. 启动后端服务

在项目根目录执行：

```bash
uvicorn app.main:app --reload --host 0.0.0.0 --port 8000
```

或者：

```bash
python -m app.main
```

启动成功后，可以访问：

- API 文档：`http://127.0.0.1:8000/docs`
- ReDoc 文档：`http://127.0.0.1:8000/redoc`
- 健康检查：`http://127.0.0.1:8000/api/health`

---

## 8. 启动桌面客户端

后端服务启动后，在另一个终端运行：

```bash
python run_gui.py
```

桌面端默认连接地址为：

```text
http://127.0.0.1:8000
```

如果后端地址发生变化，可以通过环境变量指定：

```bash
export EDULOOP_API_BASE_URL=http://127.0.0.1:8000
python run_gui.py
```

---

## 9. 核心 API 模块

所有主要业务接口统一挂载在 `/api` 前缀下。

| 模块 | 路由前缀 | 说明 |
| --- | --- | --- |
| 鉴权 | `/api/auth` | 登录、注册、当前用户、修改密码、用户状态 |
| 个人中心 | `/api/user` | 用户资料查看与修改 |
| 教学管理 | `/api/academic` | 学生、教师、课程、教学班、选课、成绩 |
| 知识点 | `/api/knowledge` | 知识点与知识仓库 |
| 教育练习 | `/api/education` | 题库、答题、进度、报告、智能问答 |
| 考试 | `/api/exams` | 考试创建、组卷、考试提交、成绩复核 |
| 作业 | `/api/tasks` | 作业题库、发布、提交、批改 |
| 管理后台 | `/api/admin` | 用户、角色、权限、菜单、后台统计 |
| 学习仪表盘 | `/api/dashboard/{user_id}` | 用户学习概览 |
| 健康检查 | `/api/health` | 服务状态检查 |
| 智能辅导 | `/api/tutor` | 答案分析 |
| WebSocket | `/ws/{learner_id}` | 学习过程实时通信 |

---

## 10. 智能学习 Agent 架构

EduLoop 的个性化学习模块采用事件驱动的 5-Agent Mesh 架构。系统通过 `EventBus` 进行事件发布与订阅，不同 Agent 根据事件类型异步响应，实现低耦合的学习辅导流程。

### 10.1 Agent 列表

| Agent | 职责 |
| --- | --- |
| Assessment Agent | 根据学生答题情况评估知识点掌握度 |
| Tutor Agent | 生成苏格拉底式教学反馈与讲解 |
| Curriculum Agent | 根据学习状态规划后续学习路径 |
| Hint Agent | 根据学生需要提供分级提示 |
| Engagement Agent | 监测互动状态，生成鼓励或节奏调整建议 |

### 10.2 学习状态更新

系统通过 `LearnerModel` 维护学生在各知识点上的掌握状态，核心思想包括：

- 使用 BKT（Bayesian Knowledge Tracing）更新掌握概率；
- 使用 Beta 分布参数 `alpha`、`beta` 表示学习状态的不确定性；
- 根据答题正确率、连续正确次数、练习次数等信息更新 `mastery`；
- 将学习状态持久化到 `learner_states` 表中；
- 结合间隔复习逻辑生成后续复习安排。

---

## 11. 常用运行流程

### 11.1 本地开发流程

```bash
# 1. 创建并激活虚拟环境
python3 -m venv .venv
source .venv/bin/activate

# 2. 安装依赖
pip install -r requirements.txt

# 3. 配置 .env
cp .env.example .env  # 如果没有 .env.example，请手动创建 .env

# 4. 执行数据库迁移
alembic upgrade head

# 5. 启动后端
uvicorn app.main:app --reload --port 8000

# 6. 启动桌面端
python run_gui.py
```

### 11.2 桌面端自检

项目提供了桌面端 Python 文件语法自检脚本：

```bash
python scripts/check_project.py
```

该脚本会检查 `desktop_gui/` 目录和 `run_gui.py` 是否存在语法错误。

### 11.3 运行测试

```bash
pytest tests
```

如果测试依赖缺失，先安装：

```bash
pip install pytest pytest-asyncio
```

---

## 12. Docker 部署说明

项目包含 `Dockerfile`，可用于构建后端镜像：

```bash
docker build -t eduloop .
docker run -p 8000:8000 --env-file .env eduloop
```

需要注意的是，当前 `Dockerfile` 中的启动命令为：

```dockerfile
CMD ["python", "-m", "api.main"]
```

而项目实际后端入口是：

```text
app/main.py
```

因此如果使用 Docker 启动失败，建议将其修改为：

```dockerfile
CMD ["python", "-m", "app.main"]
```

或：

```dockerfile
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000"]
```

---

## 13. 报告展示建议

在课程报告或项目答辩中，可以按照以下逻辑介绍本项目：

1. **项目背景**：传统教学系统偏重管理，缺少对学生学习过程的动态建模与个性化反馈。
2. **系统目标**：构建集教学管理、学习练习、考试作业、知识点追踪和智能辅导于一体的智慧教学辅助系统。
3. **系统架构**：后端采用 FastAPI 分层架构，桌面端通过 API 与后端通信，智能学习模块采用事件驱动的 5-Agent Mesh 架构。
4. **核心创新点**：引入学习者模型、BKT 掌握度更新、间隔复习、知识图谱和多 Agent 协作机制。
5. **功能实现**：围绕用户、课程、班级、题库、考试、作业、学习报告等模块进行演示。
6. **运行效果**：展示登录界面、仪表盘、题库、练习提交、学习报告和智能反馈页面。
7. **不足与改进**：可继续完善 Docker 部署、单元测试覆盖率、前端交互体验、Agent 推理质量和数据库初始化脚本。

---

## 14. 注意事项与已知问题

1. 压缩包中包含 `.env`、`__pycache__`、`.DS_Store` 等文件，正式提交或打包时建议删除。
2. `.env` 文件包含敏感配置，不应上传到公开仓库。
3. `Dockerfile` 的默认启动模块可能需要从 `api.main` 改为 `app.main`。
4. `create_tables.py` 如果无法创建完整表结构，应确认是否导入了 `app.db.models`。
5. 测试目录存在，但 `requirements.txt` 中未显式列出 `pytest` 和 `pytest-asyncio`，运行测试前可能需要额外安装。
6. `import.py` 中包含本机绝对路径，用于导入题库 CSV。换机运行时需要修改为实际 CSV 路径。
7. 大模型相关功能依赖 DeepSeek API Key，未配置时智能分析接口可能无法正常返回结果。

---

## 15. 后续优化方向

- 增加 `.env.example`，规范环境变量模板；
- 完善 Docker Compose，统一启动后端、数据库和 Redis；
- 补充数据库初始化数据脚本，方便演示和测试；
- 扩大单元测试与接口测试覆盖范围；
- 优化桌面端页面布局和错误提示；
- 将 Agent 事件链可视化，便于展示学习反馈过程；
- 对知识点掌握度、复习计划、学习报告生成逻辑进行进一步优化；
- 增强日志记录，区分开发环境与生产环境配置。

---

## 16. 项目启动命令速查

```bash
# 创建环境
python3 -m venv .venv
source .venv/bin/activate

# 安装依赖
pip install -r requirements.txt

# 数据库迁移
alembic upgrade head

# 启动后端
uvicorn app.main:app --reload --port 8000

# 启动桌面端
python run_gui.py

# 自检桌面端
python scripts/check_project.py

# 运行测试
pytest tests
```

---

## 17. 项目总结

EduLoop 将教学管理系统与个性化学习辅助机制结合起来，既实现了常规教学业务中的用户、课程、班级、题库、考试和作业管理，也通过学习者模型、知识点掌握度追踪、间隔复习和多 Agent 协作机制，为学生提供更具针对性的学习反馈。项目结构清晰，后端 API 模块划分完整，桌面客户端覆盖主要业务页面，适合作为智慧教育系统、个性化学习平台或教学辅助工具的课程设计与报告展示项目。
