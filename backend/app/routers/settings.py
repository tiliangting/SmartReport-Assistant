"""个人中心：资料修改、风格设置（风格学习的配置入口）。"""
import json

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from ..auth import get_current_user
from ..database import get_db
from ..models import User
from ..schemas import ProfileUpdate, StyleSettings, UserOut

router = APIRouter(prefix="/api/users", tags=["users"])


def _read_style(user: User) -> dict:
    try:
        return json.loads(user.style_settings or "{}")
    except json.JSONDecodeError:
        return {}


@router.get("/me", response_model=UserOut)
def get_profile(db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    return user


@router.put("/me", response_model=UserOut)
def update_profile(
    req: ProfileUpdate,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    if req.nickname is not None:
        user.nickname = req.nickname.strip()[:32]
    if req.avatar is not None:
        user.avatar = req.avatar
    db.commit()
    db.refresh(user)
    return user


@router.get("/me/style")
def get_style(user: User = Depends(get_current_user)):
    return _read_style(user)


@router.put("/me/style")
def update_style(
    req: StyleSettings,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    style = _read_style(user)
    style["detail_level"] = req.detail_level
    style["tone"] = req.tone
    style["custom_terms"] = req.custom_terms.strip()
    user.style_settings = json.dumps(style, ensure_ascii=False)
    db.commit()
    return style
