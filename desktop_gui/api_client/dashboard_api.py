from typing import Any

from desktop_gui.api_client.http_client import get_json


def get_dashboard(user_id: int, token: str) -> Any:
    return get_json(f"/api/dashboard/{user_id}", token=token)


def get_knowledge_cards(user_id: int, token: str) -> Any:
    return get_json(f"/api/knowledge-cards/{user_id}", token=token)


def get_due_reviews(user_id: int, token: str) -> Any:
    return get_json(
        f"/api/education/reviews/{user_id}",
        token=token,
        params={"due_only": True},
    )


def get_admin_dashboard_stats(token: str) -> Any:
    return get_json("/api/admin/dashboard/stats", token=token)


def get_admin_roles(token: str) -> Any:
    return get_json("/api/admin/roles", token=token)


def get_admin_permissions(token: str) -> Any:
    return get_json("/api/admin/permissions", token=token)


def get_admin_menus(token: str) -> Any:
    return get_json("/api/admin/menus", token=token)
