from typing import Optional, List, Dict, Any
from datetime import date, datetime

from pydantic import BaseModel, Field


# ---------- 登录 ----------
class LoginRequest(BaseModel):
    code: str
    nickname: Optional[str] = None
    avatar: Optional[str] = None


class AdminLoginRequest(BaseModel):
    username: str
    password: str


class TokenResponse(BaseModel):
    token: str
    user: "UserOut"


# ---------- 用户 ----------
import json as _json

from pydantic import field_validator


class UserOut(BaseModel):
    id: int
    nickname: str
    avatar: str
    role: str
    style_settings: Dict[str, Any] = {}
    created_at: datetime

    class Config:
        from_attributes = True

    @field_validator("style_settings", mode="before")
    @classmethod
    def _parse_style(cls, v):
        if isinstance(v, str):
            try:
                return _json.loads(v)
            except ValueError:
                return {}
        return v


class StyleSettings(BaseModel):
    detail_level: str = "standard"  # brief / standard / detailed
    tone: str = "professional"  # professional / casual
    custom_terms: str = ""  # 常用术语，逗号分隔


class ProfileUpdate(BaseModel):
    nickname: Optional[str] = None
    avatar: Optional[str] = None


# ---------- 工作记录 ----------
class RecordCreate(BaseModel):
    record_date: date
    content: str = Field(min_length=1, max_length=2000)
    task_type: str = "其他"
    source: str = "text"


class RecordUpdate(BaseModel):
    content: Optional[str] = None
    task_type: Optional[str] = None
    record_date: Optional[date] = None


class RecordOut(BaseModel):
    id: int
    record_date: date
    content: str
    task_type: str
    source: str
    created_at: datetime

    class Config:
        from_attributes = True


# ---------- 周报 ----------
class ReportGenerateRequest(BaseModel):
    week_start: date  # 周一
    template_code: str = "internet"


class ReportUpdate(BaseModel):
    title: Optional[str] = None
    content: Optional[str] = None
    status: Optional[str] = None


class ReportOut(BaseModel):
    id: int
    week_start: date
    week_end: date
    title: str
    content: str
    template_code: str
    status: str
    created_at: datetime
    updated_at: datetime

    class Config:
        from_attributes = True


# ---------- 模板 ----------
class TemplateCreate(BaseModel):
    name: str
    code: str
    description: str = ""
    structure: List[Dict[str, str]]


class TemplateUpdate(BaseModel):
    name: Optional[str] = None
    description: Optional[str] = None
    structure: Optional[List[Dict[str, str]]] = None


class TemplateOut(BaseModel):
    id: int
    name: str
    code: str
    description: str
    structure: List[Dict[str, str]]
    is_system: bool

    class Config:
        from_attributes = True


# ---------- 系统配置 ----------
class ConfigItem(BaseModel):
    key: str
    value: str
    description: str = ""


class ConfigUpdate(BaseModel):
    value: str
