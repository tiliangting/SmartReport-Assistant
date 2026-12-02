"""智能周报生成系统 - FastAPI 后端入口。

启动: uvicorn app.main:app --host 0.0.0.0 --port 8000
管理后台: http://localhost:8000/admin  （默认账号 admin / admin123）
API 文档: http://localhost:8000/docs
"""
import json
import logging

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from sqlalchemy import text

from .auth import hash_password
from .config import CONFIG_DEFAULTS
from .database import Base, SessionLocal, engine
from .models import ReportTemplate, SystemConfig, User
from .routers import admin, auth, records, reports, settings, stats, templates

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(name)s %(levelname)s %(message)s")
logger = logging.getLogger("main")

app = FastAPI(title="智能周报生成系统", version="1.0.0")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(auth.router)
app.include_router(records.router)
app.include_router(reports.router)
app.include_router(templates.router)
app.include_router(stats.router)
app.include_router(settings.router)
app.include_router(admin.router)

app.mount("/static", StaticFiles(directory="app/static"), name="static")

SYSTEM_TEMPLATES = [
    {
        "name": "互联网风格",
        "code": "internet",
        "description": "轻快直接，突出数据与成果，适合互联网公司",
        "structure": [
            {"section": "本周工作概览", "tips": "用一两句话概括本周整体产出", "keywords": "概览,总结"},
            {"section": "重点项目进展", "tips": "逐项列出重点项目的推进情况", "keywords": "项目,开发,上线,联调,方案"},
            {"section": "数据与成果", "tips": "用数据说话，列出可量化的成果", "keywords": "数据,指标,优化,提升,完成"},
            {"section": "问题与风险", "tips": "如实说明遇到的阻塞与风险", "keywords": "问题,风险,阻塞,bug,故障"},
            {"section": "下周计划", "tips": "列出下周的重点工作安排", "keywords": "计划,下周,准备"},
        ],
    },
    {
        "name": "传统企业风格",
        "code": "traditional",
        "description": "规范严谨，符合传统企业汇报习惯",
        "structure": [
            {"section": "本周工作总结", "tips": "按工作类别分条总结完成情况", "keywords": "总结,完成,工作"},
            {"section": "存在问题及改进措施", "tips": "指出不足并提出改进思路", "keywords": "问题,不足,改进,风险"},
            {"section": "下周工作计划", "tips": "明确下周工作安排与时间节点", "keywords": "计划,下周,安排"},
            {"section": "需要协调事项", "tips": "列出需要上级或同事支持的事项", "keywords": "协调,支持,资源,审批"},
        ],
    },
    {
        "name": "OKR 风格",
        "code": "okr",
        "description": "目标导向，围绕目标与关键结果展开",
        "structure": [
            {"section": "本周 OKR 完成情况", "tips": "对照季度目标说明本周推进情况", "keywords": "OKR,目标,推进"},
            {"section": "关键结果（KR）达成情况", "tips": "逐条 KR 说明达成比例与依据", "keywords": "KR,达成,数据,指标"},
            {"section": "问题与挑战", "tips": "说明影响目标达成的阻碍", "keywords": "问题,挑战,风险,阻塞"},
            {"section": "下周 OKR 计划", "tips": "明确下周要推进的目标与关键结果", "keywords": "计划,下周,目标"},
        ],
    },
]


def init_database():
    """建库建表并写入初始数据（幂等）。"""
    # 先创建数据库（不存在时）
    from .config import DB_NAME

    import pymysql
    from sqlalchemy import create_engine

    from .config import DB_HOST, DB_PASSWORD, DB_PORT, DB_USER, ADMIN_INIT_PASSWORD

    try:
        conn = pymysql.connect(host=DB_HOST, port=DB_PORT, user=DB_USER, password=DB_PASSWORD)
        with conn.cursor() as cur:
            cur.execute(
                f"CREATE DATABASE IF NOT EXISTS `{DB_NAME}` DEFAULT CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci"
            )
        conn.close()
    except Exception as e:
        logger.error("创建数据库失败，请检查 MySQL 连接配置: %s", e)
        raise

    Base.metadata.create_all(bind=engine)

    db = SessionLocal()
    try:
        # 管理员账号
        admin_user = db.query(User).filter(User.role == "admin").first()
        if admin_user is None:
            admin_user = User(
                openid="admin",
                nickname="admin",
                role="admin",
                password_hash=hash_password(ADMIN_INIT_PASSWORD),
            )
            db.add(admin_user)
            db.commit()
            logger.info("已创建默认管理员: admin（初始密码见 ADMIN_INIT_PASSWORD 配置，请尽快修改）")

        # 系统模板
        for tpl in SYSTEM_TEMPLATES:
            exists = db.query(ReportTemplate).filter(ReportTemplate.code == tpl["code"]).first()
            if exists is None:
                db.add(
                    ReportTemplate(
                        name=tpl["name"],
                        code=tpl["code"],
                        description=tpl["description"],
                        structure=json.dumps(tpl["structure"], ensure_ascii=False),
                        is_system=True,
                    )
                )
        db.commit()

        # 默认系统配置
        for key, value in CONFIG_DEFAULTS.items():
            if db.get(SystemConfig, key) is None:
                db.add(SystemConfig(key=key, value=value, description=""))
        db.commit()
        logger.info("数据库初始化完成")
    finally:
        db.close()


@app.on_event("startup")
def on_startup():
    init_database()


@app.get("/")
def root():
    return {"name": "智能周报生成系统", "docs": "/docs", "admin": "/admin"}


@app.get("/admin")
def admin_page():
    return FileResponse("app/static/admin.html")


@app.get("/api/health")
def health():
    try:
        with engine.connect() as conn:
            conn.execute(text("SELECT 1"))
        return {"status": "ok", "database": "ok"}
    except Exception:
        return {"status": "ok", "database": "error"}
