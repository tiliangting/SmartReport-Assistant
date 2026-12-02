"""管理端 API：用户管理、系统配置（API Key / 模型参数 / 微信凭据）。"""
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from ..auth import hash_password, require_admin
from ..config import CONFIG_DEFAULTS
from ..database import get_db
from ..models import SystemConfig, User
from ..schemas import ConfigItem, ConfigUpdate
from ..services.llm import HEALTH_KEY, LLMError, chat_completion, get_llm_config

router = APIRouter(prefix="/api/admin", tags=["admin"])

# 系统配置项定义：key -> 描述
CONFIG_META = {
    "llm_api_key": "LLM API Key（留空则周报生成自动降级为本地模板生成）",
    "llm_base_url": "LLM 接口地址（OpenAI 兼容格式）",
    "llm_model": "模型名称",
    "llm_temperature": "生成温度（0-2，越高越有创造性）",
    "llm_max_tokens": "最大生成 Token 数",
    "wechat_appid": "微信小程序 AppID（留空则使用开发模式模拟登录）",
    "wechat_secret": "微信小程序 AppSecret",
    "iflytek_appid": "讯飞语音 AppID（语音输入转文字，个人开发者可注册）",
    "iflytek_api_key": "讯飞语音 APIKey",
    "iflytek_api_secret": "讯飞语音 APISecret",
}


def _config_value(db: Session, key: str) -> str:
    row = db.get(SystemConfig, key)
    if row is None:
        return CONFIG_DEFAULTS.get(key, "")
    return row.value


# ---------- 用户管理 ----------
@router.get("/users")
def list_users(page: int = 1, page_size: int = 20, db: Session = Depends(get_db), admin=Depends(require_admin)):
    q = db.query(User).order_by(User.created_at.desc())
    total = q.count()
    items = q.offset((page - 1) * page_size).limit(page_size).all()
    return {
        "total": total,
        "items": [
            {
                "id": u.id,
                "openid": u.openid,
                "nickname": u.nickname,
                "avatar": u.avatar,
                "role": u.role,
                "is_active": u.is_active,
                "created_at": str(u.created_at),
            }
            for u in items
        ],
    }


@router.put("/users/{user_id}/status")
def toggle_user(user_id: int, is_active: bool, db: Session = Depends(get_db), admin=Depends(require_admin)):
    u = db.get(User, user_id)
    if u is None:
        raise HTTPException(status_code=404, detail="用户不存在")
    if u.id == admin.id:
        raise HTTPException(status_code=400, detail="不能操作自己的账号")
    u.is_active = is_active
    db.commit()
    return {"ok": True}


@router.put("/users/{user_id}/role")
def set_role(user_id: int, role: str, db: Session = Depends(get_db), admin=Depends(require_admin)):
    if role not in ("user", "admin"):
        raise HTTPException(status_code=400, detail="非法角色")
    u = db.get(User, user_id)
    if u is None:
        raise HTTPException(status_code=404, detail="用户不存在")
    u.role = role
    db.commit()
    return {"ok": True}


@router.put("/users/{user_id}/password")
def set_password(user_id: int, password: str, db: Session = Depends(get_db), admin=Depends(require_admin)):
    if len(password) < 6:
        raise HTTPException(status_code=400, detail="密码至少 6 位")
    u = db.get(User, user_id)
    if u is None:
        raise HTTPException(status_code=404, detail="用户不存在")
    u.password_hash = hash_password(password)
    db.commit()
    return {"ok": True}


@router.delete("/users/{user_id}")
def delete_user(user_id: int, db: Session = Depends(get_db), admin=Depends(require_admin)):
    u = db.get(User, user_id)
    if u is None:
        raise HTTPException(status_code=404, detail="用户不存在")
    if u.id == admin.id:
        raise HTTPException(status_code=400, detail="不能删除自己的账号")
    db.delete(u)
    db.commit()
    return {"ok": True}


# ---------- 系统配置 ----------
@router.get("/configs")
def list_configs(db: Session = Depends(get_db), admin=Depends(require_admin)):
    return [
        ConfigItem(key=k, value=_config_value(db, k), description=v).model_dump()
        for k, v in CONFIG_META.items()
    ]


@router.put("/configs/{key}")
def update_config(key: str, req: ConfigUpdate, db: Session = Depends(get_db), admin=Depends(require_admin)):
    if key not in CONFIG_META:
        raise HTTPException(status_code=404, detail="未知配置项")
    row = db.get(SystemConfig, key)
    if row is None:
        row = SystemConfig(key=key, value=req.value, description=CONFIG_META[key])
        db.add(row)
    else:
        row.value = req.value
    db.commit()
    return {"ok": True}


# ---------- LLM 服务健康状态 ----------
@router.get("/llm-health")
def llm_health(db: Session = Depends(get_db), admin=Depends(require_admin)):
    """返回最近一次大模型调用结果，供管理后台展示故障原因。"""
    row = db.get(SystemConfig, HEALTH_KEY)
    import json

    state = {}
    if row and row.value:
        try:
            state = json.loads(row.value)
        except json.JSONDecodeError:
            state = {}
    if not state:
        return {"status": "unknown", "error": None, "fail_count": 0, "config": _llm_config_summary(db)}
    state["config"] = _llm_config_summary(db)
    return state


def _llm_config_summary(db: Session) -> dict:
    """配置摘要：密钥只回显尾号，避免明文泄露。"""
    cfg = get_llm_config(db)
    key = cfg.get("llm_api_key") or ""
    return {
        "key_configured": bool(key),
        "key_tail": f"****{key[-4:]}" if key else "",
        "base_url": cfg.get("llm_base_url"),
        "model": cfg.get("llm_model"),
    }


@router.post("/llm-health/test")
def test_llm_connection(db: Session = Depends(get_db), admin=Depends(require_admin)):
    """用当前配置发一次最小请求，立即返回成功或具体失败原因。"""
    try:
        reply = chat_completion(db, "你是助手。", "只回复两个字：收到")
        return {"ok": True, "status": "ok", "reply": reply[:50], "reason": "连接正常"}
    except LLMError as e:
        return {"ok": False, "status": "error", **e.to_dict()}
    except Exception as e:
        return {"ok": False, "status": "error", "code": "unknown", "reason": "测试调用异常", "suggestion": str(e)[:200]}
