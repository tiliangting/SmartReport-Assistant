import os
from pathlib import Path


def _load_dotenv():
    """加载 backend/.env 到环境变量（仅标准库，不覆盖已存在的环境变量）。"""
    path = Path(__file__).resolve().parent.parent / ".env"
    if not path.exists():
        return
    for line in path.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, value = line.split("=", 1)
        key, value = key.strip(), value.strip().strip('"').strip("'")
        if key and key not in os.environ:
            os.environ[key] = value


_load_dotenv()

# 数据库配置：无硬编码密码，必须来自 .env 或环境变量
DB_HOST = os.getenv("DB_HOST", "127.0.0.1")
DB_PORT = int(os.getenv("DB_PORT", "3306"))
DB_USER = os.getenv("DB_USER", "root")
DB_PASSWORD = os.getenv("DB_PASSWORD", "")
DB_NAME = os.getenv("DB_NAME", "weekly_report")

DATABASE_URL = (
    f"mysql+pymysql://{DB_USER}:{DB_PASSWORD}@{DB_HOST}:{DB_PORT}/{DB_NAME}"
    "?charset=utf8mb4"
)

# JWT 配置：无硬编码密钥。缺失时随机生成（服务重启后旧 token 失效，但不会伪造）
SECRET_KEY = os.getenv("SECRET_KEY", "") or os.urandom(32).hex()
ALGORITHM = "HS256"
TOKEN_EXPIRE_DAYS = 30

# 首次启动创建的管理员初始密码（可在 .env 覆盖）
ADMIN_INIT_PASSWORD = os.getenv("ADMIN_INIT_PASSWORD", "admin123")

# 微信小程序配置（留空则走开发模式模拟登录，方便本地联调）
WECHAT_APPID = os.getenv("WECHAT_APPID", "")
WECHAT_SECRET = os.getenv("WECHAT_SECRET", "")

# LLM 默认配置（OpenAI 兼容格式，实际值在管理后台系统配置中维护，存于数据库）
LLM_DEFAULTS = {
    "llm_api_key": os.getenv("LLM_API_KEY", ""),
    "llm_base_url": os.getenv("LLM_BASE_URL", "https://api.deepseek.com/v1"),
    "llm_model": os.getenv("LLM_MODEL", "deepseek-chat"),
    "llm_temperature": os.getenv("LLM_TEMPERATURE", "0.7"),
    "llm_max_tokens": os.getenv("LLM_MAX_TOKENS", "2048"),
}

# 讯飞语音听写（IAT）配置（实际值在管理后台系统配置中维护，存于数据库）
IFLYTEK_DEFAULTS = {
    "iflytek_appid": os.getenv("IFLYTEK_APPID", ""),
    "iflytek_api_key": os.getenv("IFLYTEK_API_KEY", ""),
    "iflytek_api_secret": os.getenv("IFLYTEK_API_SECRET", ""),
}

# 所有可在管理后台修改的系统配置默认值
CONFIG_DEFAULTS = {**LLM_DEFAULTS, **IFLYTEK_DEFAULTS}
