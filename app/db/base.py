"""
数据库基类
继承了这个基类的模型类将自动获得 SQLAlchemy 的功能，例如映射到数据库表、执行查询等。
"""

from sqlalchemy.orm import DeclarativeBase

class Base(DeclarativeBase):
    pass