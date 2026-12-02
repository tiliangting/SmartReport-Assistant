from datetime import datetime, date

from sqlalchemy import (
    Column, Integer, String, Text, Date, DateTime, Boolean, ForeignKey, JSON,
)
from sqlalchemy.orm import relationship

from .database import Base


class User(Base):
    __tablename__ = "users"

    id = Column(Integer, primary_key=True, autoincrement=True)
    openid = Column(String(128), unique=True, index=True, nullable=False)
    nickname = Column(String(64), default="微信用户")
    avatar = Column(String(512), default="")
    role = Column(String(16), default="user")  # user / admin
    password_hash = Column(String(256), nullable=True)  # 管理员密码（PBKDF2）
    style_settings = Column(Text, default="{}")  # JSON: 详略偏好/常用术语/语气
    is_active = Column(Boolean, default=True)
    created_at = Column(DateTime, default=datetime.now)
    updated_at = Column(DateTime, default=datetime.now, onupdate=datetime.now)

    records = relationship("WorkRecord", back_populates="user", cascade="all, delete-orphan")
    reports = relationship("WeeklyReport", back_populates="user", cascade="all, delete-orphan")


class WorkRecord(Base):
    __tablename__ = "work_records"

    id = Column(Integer, primary_key=True, autoincrement=True)
    user_id = Column(Integer, ForeignKey("users.id", ondelete="CASCADE"), index=True, nullable=False)
    record_date = Column(Date, default=date.today, index=True, nullable=False)
    content = Column(Text, nullable=False)
    task_type = Column(String(32), default="其他")  # 开发/会议/文档/沟通/测试/学习/其他
    source = Column(String(16), default="text")  # text / voice
    created_at = Column(DateTime, default=datetime.now)

    user = relationship("User", back_populates="records")


class WeeklyReport(Base):
    __tablename__ = "weekly_reports"

    id = Column(Integer, primary_key=True, autoincrement=True)
    user_id = Column(Integer, ForeignKey("users.id", ondelete="CASCADE"), index=True, nullable=False)
    week_start = Column(Date, index=True, nullable=False)  # 周一
    week_end = Column(Date, index=True, nullable=False)  # 周日
    title = Column(String(128), default="")
    content = Column(Text, nullable=False)
    template_code = Column(String(32), default="internet")  # internet/traditional/okr
    status = Column(String(16), default="draft")  # draft / final
    created_at = Column(DateTime, default=datetime.now)
    updated_at = Column(DateTime, default=datetime.now, onupdate=datetime.now)

    user = relationship("User", back_populates="reports")


class ReportTemplate(Base):
    __tablename__ = "templates"

    id = Column(Integer, primary_key=True, autoincrement=True)
    name = Column(String(64), nullable=False)
    code = Column(String(32), unique=True, nullable=False)
    description = Column(String(256), default="")
    structure = Column(Text, nullable=False)  # JSON: [{section, tips}]
    is_system = Column(Boolean, default=False)
    created_at = Column(DateTime, default=datetime.now)


class SystemConfig(Base):
    __tablename__ = "system_configs"

    key = Column(String(64), primary_key=True)
    value = Column(Text, default="")
    description = Column(String(256), default="")
