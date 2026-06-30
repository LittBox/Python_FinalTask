from sqlalchemy import Column, Integer, ForeignKey, UniqueConstraint

from app.db.database import Base


class RolePermission(Base):
    """
    角色权限关联表模型类，表示角色和权限之间的多对多关系。
    每条记录表示一个角色拥有的权限。
    """
    __tablename__ = "role_permissions"

    id = Column(Integer, primary_key=True, index=True)
    role_id = Column(Integer, ForeignKey("roles.role_id"), nullable=False, index=True)
    permission_id = Column(Integer, ForeignKey("permissions.permission_id"), nullable=False, index=True)

    __table_args__ = (
        UniqueConstraint("role_id", "permission_id", name="uq_role_permission"),
    )
