from sqlalchemy import Column, Integer, ForeignKey, UniqueConstraint

from app.db.database import Base


class PermissionMenu(Base):
    """
    权限菜单关联表模型类，表示权限和菜单之间的多对多关系。
    每条记录表示一个权限可以访问的菜单。
    """

    __tablename__ = "permission_menus"

    id = Column(Integer, primary_key=True, index=True)
    permission_id = Column(Integer, ForeignKey("permissions.permission_id"), nullable=False, index=True)
    menu_id = Column(Integer, ForeignKey("menus.menu_id"), nullable=False, index=True)

    __table_args__ = (
        UniqueConstraint("permission_id", "menu_id", name="uq_permission_menu"),
    )
