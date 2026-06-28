"""管理员路由。

包含后台统计、账号管理、角色、菜单、权限以及角色权限/权限菜单绑定。
这些接口主要供管理端使用，均要求当前用户为 admin。
"""
from __future__ import annotations

from datetime import date, datetime
from typing import Any

from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, Field
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.dao.UserRoleDAO import UserRoleDAO
from app.dao.userDao import UserDAO
from app.db.database import get_db
from app.db.models.course import Course
from app.db.models.question import Question
from app.db.models.student import Student
from app.db.models.teacher import Teacher
from app.db.models.teaching_class import TeachingClass
from app.db.models.user import User
from app.dependencies.auth import get_current_user
from app.schemas.api_response import api_success
from app.services.menu_service import MenuService
from app.services.permission_service import PermissionService
from app.services.role_service import RoleService

router = APIRouter(prefix="/admin", tags=["admin"])


class RoleIn(BaseModel):
    role_name: str = Field(min_length=1, max_length=20)


class AssignRoleIn(BaseModel):
    user_id: int
    # 兼容旧/新前端：可传 role_name，也可传 role_id。
    role_name: str | None = None
    role_id: int | None = None


class AdminUserUpdateIn(BaseModel):
    username: str | None = Field(default=None, min_length=1, max_length=50)
    email: str | None = None
    avatar: str | None = None
    status: str | None = None
    role_name: str | None = None
    role_id: int | None = None


class AdminUserStatusIn(BaseModel):
    status: str


class MenuIn(BaseModel):
    menu_name: str = Field(min_length=1, max_length=50)
    description: str | None = None


class PermissionIn(BaseModel):
    permission_name: str = Field(min_length=1, max_length=100)
    permission_code: str = Field(min_length=1, max_length=100)
    description: str | None = None


class RolePermissionIn(BaseModel):
    role_id: int
    permission_id: int


class PermissionMenuIn(BaseModel):
    permission_id: int
    menu_id: int


def _require_admin(user: User) -> None:
    """管理员权限校验。"""
    if user.role != "admin":
        raise HTTPException(status_code=403, detail="Admin only")


def _json_value(value: Any) -> Any:
    if isinstance(value, (datetime, date)):
        return value.isoformat()
    return value


def _model_value(obj: Any, name: str, default: Any = None) -> Any:
    return _json_value(getattr(obj, name, default)) if obj is not None else default


async def _resolve_role_name(db: AsyncSession, role_name: str | None = None, role_id: int | None = None) -> str:
    """把 role_id / role_name 解析成 role_name，兼容前端两种传参。"""
    if role_name:
        return role_name.strip()

    if role_id is None:
        raise ValueError("role_name or role_id is required")

    roles = await RoleService(db).list_roles()
    for role in roles:
        if isinstance(role, dict):
            current_role_id = role.get("role_id") or role.get("id")
            current_role_name = role.get("role_name") or role.get("name")
        else:
            current_role_id = getattr(role, "role_id", None) or getattr(role, "id", None)
            current_role_name = getattr(role, "role_name", None) or getattr(role, "name", None)

        if int(current_role_id or -1) == int(role_id):
            if not current_role_name:
                break
            return str(current_role_name)

    raise ValueError(f"Role not found: {role_id}")


async def _effective_role(db: AsyncSession, user: User) -> str:
    """返回登录时实际使用的角色，优先 user_roles，兜底 users.role。"""
    role = getattr(user, "role", None) or "student"
    try:
        user_role = await UserRoleDAO.get_user_role(db, user.user_id)
        if user_role:
            role_name = await UserRoleDAO.get_role_name(db, user_role.role_id)
            if role_name:
                role = role_name
    except Exception:
        # user_roles 不可用时，继续使用 users.role，避免账号列表整体失败。
        pass
    return role


def _student_dict(student: Student | None) -> dict | None:
    if not student:
        return None
    return {
        "student_id": _model_value(student, "student_id"),
        "student_no": _model_value(student, "student_no"),
        "student_name": _model_value(student, "student_name"),
        "major": _model_value(student, "major"),
        "grade": _model_value(student, "grade"),
        "class_name": _model_value(student, "class_name"),
        "is_deleted": _model_value(student, "is_deleted"),
        "created_at": _model_value(student, "created_at"),
        "updated_at": _model_value(student, "updated_at"),
    }


def _teacher_dict(teacher: Teacher | None) -> dict | None:
    if not teacher:
        return None
    return {
        "teacher_id": _model_value(teacher, "teacher_id"),
        "teacher_no": _model_value(teacher, "teacher_no"),
        "teacher_name": _model_value(teacher, "teacher_name"),
        "department": _model_value(teacher, "department"),
        "title": _model_value(teacher, "title"),
        "is_deleted": _model_value(teacher, "is_deleted"),
        "created_at": _model_value(teacher, "created_at"),
        "updated_at": _model_value(teacher, "updated_at"),
    }


async def _account_dict(db: AsyncSession, user: User, student: Student | None = None, teacher: Teacher | None = None) -> dict:
    role = await _effective_role(db, user)

    display_name = user.username
    number = ""
    profile_type = "account"

    if role == "student" and student is not None:
        display_name = getattr(student, "student_name", None) or display_name
        number = getattr(student, "student_no", None) or ""
        profile_type = "student"
    elif role == "teacher" and teacher is not None:
        display_name = getattr(teacher, "teacher_name", None) or display_name
        number = getattr(teacher, "teacher_no", None) or ""
        profile_type = "teacher"
    elif student is not None:
        # 某些历史数据同时存在学生/教师档案，这里仍保留档案信息给前端展示。
        profile_type = "student"
        number = getattr(student, "student_no", None) or number
    elif teacher is not None:
        profile_type = "teacher"
        number = getattr(teacher, "teacher_no", None) or number

    return {
        "user_id": user.user_id,
        "username": user.username,
        "email": getattr(user, "email", None),
        "avatar": getattr(user, "avatar", None),
        "role": role,
        "status": getattr(user, "status", None),
        "display_name": display_name,
        "profile_type": profile_type,
        "number": number,
        "student": _student_dict(student),
        "teacher": _teacher_dict(teacher),
        "created_at": _model_value(user, "created_at"),
        "updated_at": _model_value(user, "updated_at"),
    }


async def _get_account_by_user_id(db: AsyncSession, user_id: int) -> dict:
    stmt = (
        select(User, Student, Teacher)
        .outerjoin(Student, Student.user_id == User.user_id)
        .outerjoin(Teacher, Teacher.user_id == User.user_id)
        .where(User.user_id == user_id)
    )
    row = (await db.execute(stmt)).first()
    if not row:
        raise ValueError("User not found")
    user, student, teacher = row
    return await _account_dict(db, user, student, teacher)


@router.get("/dashboard/stats")
async def get_admin_dashboard_stats(current_user: User = Depends(get_current_user), db: AsyncSession = Depends(get_db)):
    """后台首页统计：用户角色分布、课程数、教学班数、题目数。"""
    _require_admin(current_user)
    role_rows = (await db.execute(select(User.role, func.count(User.user_id)).where(User.status != "deleted").group_by(User.role))).all()
    role_counts = {role: count for role, count in role_rows}
    course_count = await db.scalar(select(func.count(Course.course_id)).where(Course.is_deleted == 0))
    class_count = await db.scalar(select(func.count(TeachingClass.class_id)).where(TeachingClass.is_deleted == 0))
    question_count = await db.scalar(select(func.count(Question.question_id)))
    roles = [{"role": role, "count": int(role_counts.get(role, 0))} for role in ("admin", "teacher", "student")]
    return api_success({
        "total_users": int(sum(item["count"] for item in roles)),
        "roles": roles,
        "course_count": int(course_count or 0),
        "class_count": int(class_count or 0),
        "question_count": int(question_count or 0),
    }, message="Admin dashboard stats fetched successfully")


# =========================
# 账号管理
# =========================
@router.get("/users")
async def list_users(
    role: str | None = Query(default=None),
    status: str | None = Query(default=None),
    q: str | None = Query(default=None),
    include_deleted: bool = Query(default=False),
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """管理员账号列表。

    返回 users 表真实 username/email/status/role，同时拼接 student/teacher 档案。
    前端账号管理页应优先使用这个接口，不再逐个调用 /api/auth/info/{user_id}。
    """
    _require_admin(current_user)

    stmt = (
        select(User, Student, Teacher)
        .outerjoin(Student, Student.user_id == User.user_id)
        .outerjoin(Teacher, Teacher.user_id == User.user_id)
    )

    conditions = []
    if not include_deleted:
        conditions.append(User.status != "deleted")
    if status:
        conditions.append(User.status == status)
    if role:
        conditions.append(User.role == role)

    if conditions:
        stmt = stmt.where(*conditions)

    rows = (await db.execute(stmt.order_by(User.user_id.asc()))).all()
    accounts = []
    keyword = (q or "").strip().lower()

    for user, student, teacher in rows:
        item = await _account_dict(db, user, student, teacher)
        if role and item.get("role") != role:
            continue
        if keyword:
            haystack = " ".join(str(item.get(key) or "") for key in ("user_id", "username", "email", "role", "status", "display_name", "number"))
            if item.get("student"):
                haystack += " " + " ".join(str(v or "") for v in item["student"].values())
            if item.get("teacher"):
                haystack += " " + " ".join(str(v or "") for v in item["teacher"].values())
            if keyword not in haystack.lower():
                continue
        accounts.append(item)

    return api_success(accounts, message="Admin users fetched successfully")


@router.get("/users/{user_id}")
async def get_user_detail(user_id: int, current_user: User = Depends(get_current_user), db: AsyncSession = Depends(get_db)):
    _require_admin(current_user)
    try:
        return api_success(await _get_account_by_user_id(db, user_id), message="Admin user detail fetched successfully")
    except ValueError as exc:
        raise HTTPException(status_code=404, detail=str(exc))


@router.patch("/users/{user_id}")
async def update_admin_user(user_id: int, req: AdminUserUpdateIn, current_user: User = Depends(get_current_user), db: AsyncSession = Depends(get_db)):
    """管理员更新账号基础资料、状态、角色。"""
    _require_admin(current_user)
    try:
        if req.status is not None and req.status not in {"active", "inactive", "disabled", "deleted"}:
            raise ValueError("Invalid status")

        status = "inactive" if req.status == "disabled" else req.status
        user = await UserDAO.update_user(
            db,
            user_id,
            username=req.username,
            email=req.email,
            avatar=req.avatar,
            status=status,
        )
        if not user:
            raise ValueError("User not found")

        if req.role_name or req.role_id is not None:
            role_name = await _resolve_role_name(db, req.role_name, req.role_id)
            await RoleService(db).assign_role_to_user(user_id, role_name)
            await UserDAO.update_role(db, user_id, role_name)

        return api_success(await _get_account_by_user_id(db, user_id), message="Admin user updated successfully")
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))


@router.patch("/users/{user_id}/role")
async def update_admin_user_role(user_id: int, req: AssignRoleIn, current_user: User = Depends(get_current_user), db: AsyncSession = Depends(get_db)):
    _require_admin(current_user)
    try:
        role_name = await _resolve_role_name(db, req.role_name, req.role_id)
        await RoleService(db).assign_role_to_user(user_id, role_name)
        ok = await UserDAO.update_role(db, user_id, role_name)
        if not ok:
            raise ValueError("User not found")
        return api_success(await _get_account_by_user_id(db, user_id), message="Admin user role updated successfully")
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))


@router.patch("/users/{user_id}/status")
async def update_admin_user_status(user_id: int, req: AdminUserStatusIn, current_user: User = Depends(get_current_user), db: AsyncSession = Depends(get_db)):
    _require_admin(current_user)
    status = "inactive" if req.status == "disabled" else req.status
    if status not in {"active", "inactive", "deleted"}:
        raise HTTPException(status_code=400, detail="Invalid status")
    ok = await UserDAO.update_status(db, user_id, status)
    if not ok:
        raise HTTPException(status_code=404, detail="User not found")
    return api_success(await _get_account_by_user_id(db, user_id), message="Admin user status updated successfully")


@router.delete("/users/{user_id}")
async def delete_admin_user(user_id: int, current_user: User = Depends(get_current_user), db: AsyncSession = Depends(get_db)):
    _require_admin(current_user)
    ok = await UserDAO.update_status(db, user_id, "deleted")
    if not ok:
        raise HTTPException(status_code=404, detail="User not found")
    return api_success({"user_id": user_id, "status": "deleted"}, message="Admin user deleted successfully")


# =========================
# 角色管理
# =========================
@router.get("/roles")
async def list_roles(current_user: User = Depends(get_current_user), db: AsyncSession = Depends(get_db)):
    _require_admin(current_user)
    return api_success(await RoleService(db).list_roles(), message="Roles fetched successfully")


@router.post("/roles")
async def create_role(req: RoleIn, current_user: User = Depends(get_current_user), db: AsyncSession = Depends(get_db)):
    _require_admin(current_user)
    try:
        return api_success(await RoleService(db).create_role(req.role_name), message="Role created successfully")
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))


@router.patch("/roles/{role_id}")
async def update_role(role_id: int, req: RoleIn, current_user: User = Depends(get_current_user), db: AsyncSession = Depends(get_db)):
    _require_admin(current_user)
    try:
        return api_success(await RoleService(db).update_role(role_id, req.role_name), message="Role updated successfully")
    except ValueError as exc:
        raise HTTPException(status_code=404, detail=str(exc))


@router.delete("/roles/{role_id}")
async def delete_role(role_id: int, current_user: User = Depends(get_current_user), db: AsyncSession = Depends(get_db)):
    _require_admin(current_user)
    try:
        return api_success(await RoleService(db).delete_role(role_id), message="Role deleted successfully")
    except ValueError as exc:
        raise HTTPException(status_code=404, detail=str(exc))


@router.post("/user-roles")
async def assign_role_to_user(req: AssignRoleIn, current_user: User = Depends(get_current_user), db: AsyncSession = Depends(get_db)):
    """给用户分配角色，适配 user_roles.user_id 唯一的设计。"""
    _require_admin(current_user)
    try:
        role_name = await _resolve_role_name(db, req.role_name, req.role_id)
        data = await RoleService(db).assign_role_to_user(req.user_id, role_name)
        await UserDAO.update_role(db, req.user_id, role_name)
        return api_success({"assigned": data, "user": await _get_account_by_user_id(db, req.user_id)}, message="User role assigned successfully")
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))


# =========================
# 菜单管理
# =========================
@router.get("/menus")
async def list_menus(current_user: User = Depends(get_current_user), db: AsyncSession = Depends(get_db)):
    _require_admin(current_user)
    return api_success(await MenuService(db).list_menus(), message="Menus fetched successfully")


@router.post("/menus")
async def create_menu(req: MenuIn, current_user: User = Depends(get_current_user), db: AsyncSession = Depends(get_db)):
    _require_admin(current_user)
    return api_success(await MenuService(db).create_menu(req.menu_name, req.description), message="Menu created successfully")


@router.patch("/menus/{menu_id}")
async def update_menu(menu_id: int, req: MenuIn, current_user: User = Depends(get_current_user), db: AsyncSession = Depends(get_db)):
    _require_admin(current_user)
    try:
        return api_success(await MenuService(db).update_menu(menu_id, req.menu_name, req.description), message="Menu updated successfully")
    except ValueError as exc:
        raise HTTPException(status_code=404, detail=str(exc))


@router.delete("/menus/{menu_id}")
async def delete_menu(menu_id: int, current_user: User = Depends(get_current_user), db: AsyncSession = Depends(get_db)):
    _require_admin(current_user)
    try:
        return api_success(await MenuService(db).delete_menu(menu_id), message="Menu deleted successfully")
    except ValueError as exc:
        raise HTTPException(status_code=404, detail=str(exc))


# =========================
# 权限管理
# =========================
@router.get("/permissions")
async def list_permissions(current_user: User = Depends(get_current_user), db: AsyncSession = Depends(get_db)):
    _require_admin(current_user)
    return api_success(await PermissionService(db).list_permissions(), message="Permissions fetched successfully")


@router.post("/permissions")
async def create_permission(req: PermissionIn, current_user: User = Depends(get_current_user), db: AsyncSession = Depends(get_db)):
    _require_admin(current_user)
    try:
        return api_success(await PermissionService(db).create_permission(req.permission_name, req.permission_code, req.description), message="Permission created successfully")
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))


@router.patch("/permissions/{permission_id}")
async def update_permission(permission_id: int, req: PermissionIn, current_user: User = Depends(get_current_user), db: AsyncSession = Depends(get_db)):
    _require_admin(current_user)
    try:
        return api_success(await PermissionService(db).update_permission(permission_id, **req.model_dump(exclude_unset=True)), message="Permission updated successfully")
    except ValueError as exc:
        raise HTTPException(status_code=404, detail=str(exc))


@router.delete("/permissions/{permission_id}")
async def delete_permission(permission_id: int, current_user: User = Depends(get_current_user), db: AsyncSession = Depends(get_db)):
    _require_admin(current_user)
    try:
        return api_success(await PermissionService(db).delete_permission(permission_id), message="Permission deleted successfully")
    except ValueError as exc:
        raise HTTPException(status_code=404, detail=str(exc))


@router.post("/role-permissions")
async def assign_permission_to_role(req: RolePermissionIn, current_user: User = Depends(get_current_user), db: AsyncSession = Depends(get_db)):
    """给角色绑定权限。"""
    _require_admin(current_user)
    try:
        return api_success(await PermissionService(db).assign_permission_to_role(req.role_id, req.permission_id), message="Permission assigned to role successfully")
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))


@router.get("/roles/{role_id}/permissions")
async def get_role_permissions(role_id: int, current_user: User = Depends(get_current_user), db: AsyncSession = Depends(get_db)):
    _require_admin(current_user)
    return api_success(await PermissionService(db).get_role_permissions(role_id), message="Role permissions fetched successfully")


@router.delete("/roles/{role_id}/permissions/{permission_id}")
async def remove_permission_from_role(role_id: int, permission_id: int, current_user: User = Depends(get_current_user), db: AsyncSession = Depends(get_db)):
    _require_admin(current_user)
    return api_success(await PermissionService(db).remove_permission_from_role(role_id, permission_id), message="Role permission removed successfully")


@router.post("/permission-menus")
async def bind_permission_menu(req: PermissionMenuIn, current_user: User = Depends(get_current_user), db: AsyncSession = Depends(get_db)):
    """给权限绑定菜单。"""
    _require_admin(current_user)
    try:
        return api_success(await PermissionService(db).bind_permission_menu(req.permission_id, req.menu_id), message="Permission menu bound successfully")
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))


@router.delete("/permissions/{permission_id}/menus/{menu_id}")
async def remove_permission_menu(permission_id: int, menu_id: int, current_user: User = Depends(get_current_user), db: AsyncSession = Depends(get_db)):
    _require_admin(current_user)
    return api_success(await PermissionService(db).remove_permission_menu(permission_id, menu_id), message="Permission menu removed successfully")
