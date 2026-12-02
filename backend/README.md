# 智能周报生成系统 - 后端

基于 FastAPI + MySQL + LLM（OpenAI 兼容格式）的智能周报生成系统后端。

## 技术栈

- **Web 框架**: FastAPI
- **数据库**: MySQL 8.0（SQLAlchemy ORM + PyMySQL）
- **鉴权**: JWT（微信小程序登录 + 管理员账号登录）
- **大模型**: OpenAI 兼容格式接口（默认 DeepSeek，可切换通义千问/Kimi/OpenAI 等）
- **Word 导出**: python-docx

## 快速开始

### 1. 安装依赖

```bash
pip install -r requirements.txt
```

### 2. 配置数据库

默认连接本机 MySQL（root / 123456），可通过环境变量覆盖：

```bash
export DB_HOST=127.0.0.1 DB_PORT=3306 DB_USER=root DB_PASSWORD=你的密码 DB_NAME=weekly_report
```

首次启动会自动创建数据库、数据表，并写入初始数据：
- 管理员账号：`admin / admin123`
- 三套系统模板：互联网风格 / 传统企业风格 / OKR 风格

### 3. 启动服务

```bash
python -m uvicorn app.main:app --host 0.0.0.0 --port 8000
```

### 4. 访问入口

| 地址 | 说明 |
|---|---|
| http://localhost:8000/docs | Swagger API 文档（可在线调试接口） |
| http://localhost:8000/admin | Web 管理后台（用户管理/模板管理/统计/系统配置） |
| http://localhost:8000/api/health | 健康检查 |

## 配置 LLM（在管理后台"系统配置"中修改）

| 配置项 | 默认值 | 说明 |
|---|---|---|
| llm_api_key | 空 | API Key。**留空时周报生成自动降级为本地模板生成**，无需联网也能演示 |
| llm_base_url | https://api.deepseek.com/v1 | OpenAI 兼容接口地址 |
| llm_model | deepseek-chat | 模型名称 |
| llm_temperature | 0.7 | 生成温度 |
| llm_max_tokens | 2048 | 最大生成 Token 数 |

常用服务的 OpenAI 兼容地址：

- DeepSeek：`https://api.deepseek.com/v1`，模型 `deepseek-chat`
- 通义千问：`https://dashscope.aliyuncs.com/compatible-mode/v1`，模型 `qwen-plus`
- Kimi：`https://api.moonshot.cn/v1`，模型 `moonshot-v1-8k`
- OpenAI：`https://api.openai.com/v1`，模型 `gpt-4o-mini`

## 配置微信登录（可选）

在小程序后台（mp.weixin.qq.com）获取 AppID 与 AppSecret，填入管理后台"系统配置"。
**不配置时后端自动使用开发模式模拟登录**，小程序端可以正常联调全部功能。

## 核心接口一览

| 方法 | 路径 | 说明 |
|---|---|---|
| POST | /api/auth/login | 微信小程序登录（code 换 token） |
| POST | /api/auth/admin/login | 管理员登录 |
| GET/POST | /api/records | 工作记录查询/创建 |
| PUT/DELETE | /api/records/{id} | 记录修改/删除 |
| GET | /api/records/task-types | 任务类型枚举 |
| POST | /api/reports/generate | 一键生成周报（模板+LLM+风格学习） |
| GET | /api/reports | 历史周报列表（支持关键词搜索） |
| GET | /api/reports/check/{week_start} | 查询某周记录数与已有周报 |
| PUT/DELETE | /api/reports/{id} | 编辑定稿/删除 |
| GET | /api/reports/{id}/export | 导出 Word |
| GET | /api/templates | 模板列表 |
| GET | /api/stats/dashboard | 用户统计看板 |
| GET | /api/stats/admin/overview | 管理端全站统计 |
| GET/PUT | /api/users/me/style | 个人风格设置（风格学习配置） |
| GET/PUT | /api/admin/configs | 系统配置管理 |

## 目录结构

```
backend/
├── app/
│   ├── main.py            # 入口：路由注册、启动初始化、初始数据
│   ├── config.py          # 环境变量配置
│   ├── database.py        # SQLAlchemy 连接
│   ├── models.py          # ORM 模型（用户/记录/周报/模板/配置）
│   ├── schemas.py         # Pydantic 请求/响应模型
│   ├── auth.py            # JWT 签发校验、密码哈希、鉴权依赖
│   ├── routers/           # REST API 路由
│   │   ├── auth.py        #   登录鉴权
│   │   ├── records.py     #   工作记录
│   │   ├── reports.py     #   周报生成/管理/导出
│   │   ├── templates.py   #   模板管理
│   │   ├── stats.py       #   统计
│   │   ├── settings.py    #   个人资料/风格设置
│   │   └── admin.py       #   管理端（用户/系统配置）
│   ├── services/
│   │   ├── llm.py         #   OpenAI 兼容 LLM 调用
│   │   ├── report_gen.py  #   周报生成（模板引擎+风格学习+兜底生成）
│   │   └── word_export.py #   Word 导出
│   └── static/admin.html  # Web 管理后台
├── init_db.sql            # 数据库手动初始化脚本（可选）
├── test_api.py            # 端到端接口测试
└── requirements.txt
```

## 周报生成流程说明

1. 取用户所选周（周一~周日）的全部工作记录，按日期、任务类型组织；
2. 按所选模板（互联网/传统企业/OKR）的章节结构构造系统提示词；
3. 注入风格学习上下文：用户详略偏好、语气、常用术语 + 最近 2 篇定稿周报样例（few-shot）；
4. 调用 LLM 生成周报正文；
5. LLM 不可用时（未配置 Key/网络故障），自动降级为本地模板规则生成，保证功能可用；
6. 用户手动编辑并定稿后，该周报成为风格学习样本，持续优化生成效果。

## 接口测试

```bash
python test_api.py
```

覆盖：登录、记录增删查、周报生成（多模板）、编辑定稿、搜索、统计看板、Word 导出、风格设置、管理端接口。
