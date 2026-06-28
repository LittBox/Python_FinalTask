import PySimpleGUI as sg


ROLE_NAV_ITEMS = {
    "student": [
        ("首页", "-NAV_DASHBOARD-"),
        ("选课中心", "-NAV_COURSE-"),
        ("知识仓库", "-NAV_KNOWLEDGE-"),
        ("智能刷题", "-NAV_PRACTICE-"),
        ("复习计划", "-NAV_REVIEW-"),
        ("学习报告", "-NAV_REPORT-"),
        ("作业中心", "-NAV_TASK-"),
        ("考试中心", "-NAV_EXAM-"),
        ("个人中心", "-NAV_PROFILE-"),
    ],
    "teacher": [
        ("首页", "-NAV_DASHBOARD-"),
        ("课程管理", "-NAV_COURSE-"),
        ("教学班管理", "-NAV_CLASS-"),
        ("题库管理", "-NAV_QUESTION-"),
        ("作业管理", "-NAV_TASK-"),
        ("考试管理", "-NAV_EXAM-"),
        ("个人中心", "-NAV_PROFILE-"),
    ],
    "admin": [
        ("首页", "-NAV_DASHBOARD-"),
        ("系统管理", "-NAV_ADMIN-"),
        ("个人中心", "-NAV_PROFILE-"),
    ],
}

ACTIVE_COLOR = ("white", "#2B6CB0")
NORMAL_COLOR = ("#1F2937", "#EEF3FA")
LOGOUT_COLOR = ("white", "#B00020")
SIDEBAR_BG = "#F5F8FD"


def normalize_role(role: str) -> str:
    role = (role or "student").strip().lower()
    return role if role in ROLE_NAV_ITEMS else "student"


def get_nav_items_by_role(role: str):
    return ROLE_NAV_ITEMS[normalize_role(role)]


def make_sidebar(active_key: str = "-NAV_DASHBOARD-", role: str = "student"):
    """Create the role-aware sidebar."""
    role = normalize_role(role)
    rows = [
        [
            sg.Text(
                "EduLoop",
                font=("Arial", 24, "bold"),
                text_color="#2B6CB0",
                background_color=SIDEBAR_BG,
                pad=((8, 8), (18, 2)),
            )
        ],
        [
            sg.Text(
                "智慧教学辅助系统",
                font=("Arial", 10),
                text_color="#666666",
                background_color=SIDEBAR_BG,
                pad=((8, 8), (0, 8)),
            )
        ],
        [
            sg.Text(
                f"当前角色：{role}",
                font=("Arial", 9),
                text_color="#555555",
                background_color=SIDEBAR_BG,
                pad=((8, 8), (0, 14)),
            )
        ],
    ]

    for label, key in get_nav_items_by_role(role):
        rows.append(
            [
                sg.Button(
                    label,
                    key=key,
                    size=(18, 1),
                    border_width=0,
                    button_color=ACTIVE_COLOR if key == active_key else NORMAL_COLOR,
                    font=("Arial", 12, "bold"),
                    pad=((10, 10), (5, 5)),
                    mouseover_colors=("white", "#2C5282"),
                )
            ]
        )

    rows.append([sg.HorizontalSeparator(pad=((8, 8), (8, 8)))])
    rows.append([sg.Push()])
    rows.append(
        [
            sg.Button(
                "退出登录",
                key="-LOGOUT-",
                size=(18, 1),
                border_width=0,
                button_color=LOGOUT_COLOR,
                font=("Arial", 12, "bold"),
                pad=((10, 10), (12, 14)),
            )
        ]
    )

    return sg.Column(
        rows,
        key="-SIDEBAR-",
        size=(210, 790),
        background_color=SIDEBAR_BG,
        vertical_alignment="top",
        element_justification="center",
        pad=(0, 0),
        expand_y=True,
    )


def set_sidebar_active(window: sg.Window, active_key: str, role: str = "student"):
    """Update highlight only for navigation buttons visible for the current role."""
    for _, key in get_nav_items_by_role(role):
        if key in window.AllKeysDict:
            window[key].update(button_color=ACTIVE_COLOR if key == active_key else NORMAL_COLOR)
