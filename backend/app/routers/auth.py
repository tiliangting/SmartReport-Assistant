"""登录鉴权：微信小程序登录（开发模式兼容）+ 管理员账号登录。"""
import logging

import httpx
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from ..auth import create_access_token, verify_password
from ..config import WECHAT_APPID, WECHAT_SECRET
from ..database import get_db
from ..models import SystemConfig, User
from ..schemas import AdminLoginRequest, LoginRequest, TokenResponse, UserOut

router = APIRouter(prefix="/api/auth", tags=["auth"])
logger = logging.getLogger("auth")

# 开发模式固定账号：wx.login 每次返回的 code 都不同，若按 code 生成 openid，
# 会导致每次登录都变成新用户、历史记录“消失”。本地联调统一使用此固定 openid。
DEV_OPENID = "dev_local_user"


def _wechat_session(appid: str, secret: str, code: str) -> str:
    """调用微信 jscode2session 换取 openid。"""
    url = "https://api.weixin.qq.com/sns/jscode2session"
    params = {
        "appid": appid,
        "secret": secret,
        "js_code": code,
        "grant_type": "authorization_code",
    }
    resp = httpx.get(url, params=params, timeout=10.0)
    data = resp.json()
    if "openid" not in data:
        logger.error("jscode2session 失败: %s", data)
        raise HTTPException(status_code=400, detail=f"微信登录失败: {data.get('errmsg', '未知错误')}")
    return data["openid"]


def _get_wechat_config(db: Session) -> tuple:
    stored = {c.key: c.value for c in db.query(SystemConfig).all()}
    return stored.get("wechat_appid") or WECHAT_APPID, stored.get("wechat_secret") or WECHAT_SECRET


@router.post("/login", response_model=TokenResponse)
def wx_login(req: LoginRequest, db: Session = Depends(get_db)):
    """微信小程序登录。配置了 appid/secret 时走真实微信登录，否则开发模式用 code 模拟。"""
    appid, secret = _get_wechat_config(db)
    if appid and secret:
        openid = _wechat_session(appid, secret, req.code)
    else:
        # 开发模式：固定 openid，保证同一设备反复登录仍是同一账号、数据不丢失
        openid = DEV_OPENID

    user = db.query(User).filter(User.openid == openid).first()
    if user is None:
        user = User(openid=openid, nickname=req.nickname or "微信用户", avatar=req.avatar or "")
        db.add(user)
        db.commit()
        db.refresh(user)
    elif req.nickname:
        user.nickname = req.nickname
        if req.avatar:
            user.avatar = req.avatar
        db.commit()
        db.refresh(user)
    if not user.is_active:
        raise HTTPException(status_code=403, detail="账号已被禁用")

    token = create_access_token(user.id, user.role)
    return TokenResponse(token=token, user=UserOut.model_validate(user))


@router.post("/admin/login", response_model=TokenResponse)
def admin_login(req: AdminLoginRequest, db: Session = Depends(get_db)):
    """管理员登录（账号为用户名或 openid 前缀匹配的昵称，需 role=admin 且设置过密码）。"""
    user = db.query(User).filter(User.nickname == req.username).first()
    if user is None:
        raise HTTPException(status_code=401, detail="用户名或密码错误")
    if user.role != "admin" or not user.password_hash:
        raise HTTPException(status_code=401, detail="非管理员账号")
    if not verify_password(req.password, user.password_hash):
        raise HTTPException(status_code=401, detail="用户名或密码错误")
    token = create_access_token(user.id, user.role)
    return TokenResponse(token=token, user=UserOut.model_validate(user))
