"""OpenAI 兼容格式的大模型调用服务。

支持 DeepSeek / 通义千问 / Kimi / OpenAI 等所有提供
`POST {base_url}/chat/completions` 接口的服务，通过管理后台
"系统配置"切换 base_url、api_key、model 即可。

错误会被细分为具体原因（密钥无效 / 余额不足 / 频率超限 / 网络异常等），
并持久化到 system_configs 表的 llm_health 项，供管理后台告警展示。
未配置 API Key 或调用失败时抛出异常，由上层降级处理。
"""
import json
import logging
from datetime import datetime

import httpx
from sqlalchemy.orm import Session

from ..config import LLM_DEFAULTS
from ..database import SessionLocal
from ..models import SystemConfig

logger = logging.getLogger("llm")

HEALTH_KEY = "llm_health"


class LLMError(RuntimeError):
    """携带可展示给管理员的具体原因与修复建议。"""

    def __init__(self, code: str, reason: str, suggestion: str, raw: str = ""):
        self.code = code
        self.reason = reason
        self.suggestion = suggestion
        # 原始响应截断，避免把密钥等敏感信息写进库
        self.raw = (raw or "")[:300]
        super().__init__(f"{reason}：{suggestion}")

    def to_dict(self) -> dict:
        return {
            "code": self.code,
            "reason": self.reason,
            "suggestion": self.suggestion,
            "raw": self.raw,
        }


def classify_http_error(status: int, body: str, model: str = "") -> LLMError:
    """按 HTTP 状态码 + 响应文本细分失败原因。"""
    text = (body or "").lower()
    if status == 401:
        return LLMError(
            "invalid_key",
            "API Key 无效或已过期",
            "到服务商控制台重新生成密钥，并在管理后台「系统配置」中替换 llm_api_key",
            body,
        )
    if status == 403:
        return LLMError(
            "forbidden",
            "API Key 无访问权限",
            "检查密钥是否被禁用，或是否缺少当前模型的调用权限",
            body,
        )
    if status == 402 or "balance" in text or "余额" in text or "insufficient" in text:
        return LLMError(
            "insufficient_balance",
            "账户余额不足",
            "到服务商控制台充值或领取免费额度后重试",
            body,
        )
    if status == 429:
        if "rate" in text or "frequency" in text or "频率" in text or "too many" in text:
            return LLMError(
                "rate_limited",
                "调用频率超出限制",
                "稍后重试；若持续触发，需升级套餐或降低并发量",
                body,
            )
        return LLMError(
            "quota_exceeded",
            "调用额度已用尽",
            "检查服务商控制台的免费额度 / 日限额，必要时充值",
            body,
        )
    if status == 400:
        if "model" in text:
            return LLMError(
                "model_not_found",
                "模型名称不正确",
                f"检查 llm_model 是否受支持（当前：{model or '未配置'}）",
                body,
            )
        return LLMError(
            "bad_request",
            "请求参数被服务商拒绝",
            "检查 llm_base_url / llm_model / llm_max_tokens 配置",
            body,
        )
    if status == 404:
        return LLMError(
            "bad_endpoint",
            "接口地址不正确",
            "llm_base_url 需为 OpenAI 兼容格式，例如 https://api.deepseek.com/v1",
            body,
        )
    if status >= 500:
        return LLMError(
            "provider_error",
            "大模型服务商临时故障",
            "服务商暂时不可用，请稍后重试或查看服务商状态公告",
            body,
        )
    return LLMError(
        "http_error",
        f"服务商返回异常状态（HTTP {status}）",
        "查看后端日志或服务商控制台定位",
        body,
    )


def record_llm_health(ok: bool, error: LLMError | None = None) -> None:
    """把调用结果写入 llm_health，供管理后台展示。失败不影响主流程。"""
    try:
        db = SessionLocal()
        try:
            row = db.get(SystemConfig, HEALTH_KEY)
            if ok:
                value = {
                    "status": "ok",
                    "last_success_at": datetime.now().isoformat(timespec="seconds"),
                    "fail_count": 0,
                    "error": None,
                }
            else:
                prev = {}
                if row and row.value:
                    try:
                        prev = json.loads(row.value)
                    except json.JSONDecodeError:
                        prev = {}
                value = {
                    "status": "error",
                    "last_error_at": datetime.now().isoformat(timespec="seconds"),
                    "fail_count": int(prev.get("fail_count") or 0) + 1,
                    "error": error.to_dict() if error else {"reason": "未知错误"},
                }
            payload = json.dumps(value, ensure_ascii=False)
            if row is None:
                db.add(SystemConfig(key=HEALTH_KEY, value=payload, description="LLM 服务健康状态（自动生成）"))
            else:
                row.value = payload
            db.commit()
        finally:
            db.close()
    except Exception as e:
        logger.warning("写入 LLM 健康状态失败: %s", e)


def get_llm_config(db: Session) -> dict:
    """从 system_configs 表读取 LLM 配置，缺省用环境变量默认值。"""
    stored = {c.key: c.value for c in db.query(SystemConfig).all()}
    cfg = {}
    for key, default in LLM_DEFAULTS.items():
        cfg[key] = stored.get(key) or default
    return cfg


def chat_completion(db: Session, system_prompt: str, user_prompt: str) -> str:
    """调用 OpenAI 兼容接口生成文本。失败时抛 LLMError，由上层降级处理。"""
    cfg = get_llm_config(db)
    if not cfg["llm_api_key"]:
        err = LLMError(
            "not_configured",
            "未配置 API Key",
            "在管理后台「系统配置」填写 llm_api_key，留空时系统会自动降级为本地模板生成",
        )
        record_llm_health(False, err)
        raise err

    base_url = cfg["llm_base_url"].rstrip("/")
    url = f"{base_url}/chat/completions"
    model = cfg["llm_model"]
    headers = {
        "Authorization": f"Bearer {cfg['llm_api_key']}",
        "Content-Type": "application/json",
    }
    payload = {
        "model": model,
        "messages": [
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": user_prompt},
        ],
        "temperature": float(cfg["llm_temperature"] or 0.7),
        "max_tokens": int(cfg["llm_max_tokens"] or 2048),
        "stream": False,
    }
    try:
        resp = httpx.post(url, headers=headers, json=payload, timeout=120.0)
        resp.raise_for_status()
        data = resp.json()
        content = data["choices"][0]["message"]["content"].strip()
        if not content:
            raise LLMError("empty_response", "大模型返回内容为空", "稍后重试，或检查 max_tokens 配置是否过小")
        record_llm_health(True)
        return content
    except LLMError as e:
        record_llm_health(False, e)
        raise
    except httpx.HTTPStatusError as e:
        err = classify_http_error(e.response.status_code, e.response.text, model)
        logger.error("LLM HTTP error: %s %s", e.response.status_code, e.response.text[:300])
        record_llm_health(False, err)
        raise err from e
    except (KeyError, IndexError, json.JSONDecodeError) as e:
        err = LLMError(
            "bad_response",
            "大模型返回内容解析失败",
            "检查接口是否为 OpenAI 兼容格式，或稍后重试",
            str(e),
        )
        logger.error("LLM response parse error: %s", e)
        record_llm_health(False, err)
        raise err from e
    except httpx.TimeoutException as e:
        err = LLMError(
            "timeout",
            "大模型响应超时",
            "网络较慢或模型负载高，请稍后重试",
            str(e),
        )
        logger.error("LLM timeout: %s", e)
        record_llm_health(False, err)
        raise err from e
    except httpx.RequestError as e:
        err = LLMError(
            "network_error",
            "无法连接大模型服务",
            "检查服务器网络、接口地址 llm_base_url 是否正确",
            str(e),
        )
        logger.error("LLM request error: %s", e)
        record_llm_health(False, err)
        raise err from e
