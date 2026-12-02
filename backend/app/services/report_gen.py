"""周报生成服务：模板引擎 + LLM 生成 + 风格学习。

生成流程：
1. 取出用户指定周的所有工作记录，按日期与任务类型组织；
2. 根据所选模板的章节结构构造 Prompt（系统提示词含模板规范）；
3. 注入风格学习上下文：用户详略偏好、常用术语 + 历史定稿周报样例（few-shot）；
4. 调用 LLM 生成；未配置 API Key 或调用失败时，用本地规则引擎兜底生成。
"""
import json
import logging
from collections import defaultdict
from datetime import date, timedelta

from sqlalchemy.orm import Session

from ..models import WeeklyReport, WorkRecord, User
from .llm import LLMError, chat_completion

logger = logging.getLogger("report_gen")

WEEKDAY_CN = ["周一", "周二", "周三", "周四", "周五", "周六", "周日"]

DETAIL_LEVELS = {
    "brief": "简洁概括即可，每条记录一句话带过，不要展开细节",
    "standard": "详略得当，重点工作展开说明，次要工作一笔带过",
    "detailed": "尽可能详细，说明背景、过程与结果",
}

TONES = {
    "professional": "语言正式、专业、客观",
    "casual": "语言轻松自然，可用第一人称口语化表达",
}


def get_style_context(db: Session, user: User) -> str:
    """读取用户风格设置与历史定稿周报，构造风格学习上下文。"""
    parts = []
    style = {}
    try:
        style = json.loads(user.style_settings or "{}")
    except json.JSONDecodeError:
        pass

    if style.get("detail_level") in DETAIL_LEVELS:
        parts.append(f"- 详略偏好：{DETAIL_LEVELS[style['detail_level']]}")
    if style.get("tone") in TONES:
        parts.append(f"- 语言风格：{TONES[style['tone']]}")
    if style.get("custom_terms"):
        parts.append(f"- 常用术语：{style['custom_terms']}（生成时优先使用这些术语）")

    # 历史定稿周报作为风格学习样本（最多取最近 2 篇，控制 prompt 长度）
    finals = (
        db.query(WeeklyReport)
        .filter(WeeklyReport.user_id == user.id, WeeklyReport.status == "final")
        .order_by(WeeklyReport.updated_at.desc())
        .limit(2)
        .all()
    )
    if finals:
        samples = "\n\n---\n\n".join(f"【用户历史周报样例】\n{r.content[:1200]}" for r in finals)
        parts.append(f"以下是用户亲自定稿的历史周报样例，请模仿其行文风格与结构习惯：\n{samples}")
    return "\n".join(parts)


def get_week_range(week_start: date) -> tuple:
    """给定周一日期，返回 (week_start, week_end)。"""
    if week_start.weekday() != 0:
        week_start = week_start - timedelta(days=week_start.weekday())
    return week_start, week_start + timedelta(days=6)


def group_records(records: list[WorkRecord]) -> dict:
    """按日期分组记录，用于 Prompt 与兜底生成。"""
    grouped = defaultdict(list)
    for r in records:
        grouped[r.record_date].append(r)
    return dict(sorted(grouped.items()))


def format_records_for_prompt(grouped: dict) -> str:
    lines = []
    for d, recs in grouped.items():
        lines.append(f"{d}（{WEEKDAY_CN[d.weekday()]}）：")
        for i, r in enumerate(recs, 1):
            lines.append(f"  {i}. [{r.task_type}] {r.content}")
    return "\n".join(lines) if lines else "本周暂无工作记录。"


def build_prompt(template_structure: list, style_context: str, records_text: str, title_hint: str) -> tuple:
    """构造 (system_prompt, user_prompt)。"""
    section_lines = "\n".join(
        f"{i}. {s.get('section', '')} —— {s.get('tips', '')}"
        for i, s in enumerate(template_structure, 1)
    )
    system_prompt = f"""你是一位专业的职场周报撰写助手。请根据用户提供的一周工作记录，生成一份结构清晰、语言流畅的周报。

【周报章节结构（严格遵守，按顺序输出）】
{section_lines}

【写作要求】
{style_context if style_context else '- 语言专业流畅，重点突出，不夸大不遗漏'}
- 用 Markdown 格式输出，章节标题用 ## 开头，条目用列表
- 不要编造记录中不存在的工作内容
- 不要输出任何解释、前言或后缀，直接输出周报正文"""
    user_prompt = f"""标题建议：{title_hint}

【本周工作记录（按日期）】
{records_text}

请生成本周周报。"""
    return system_prompt, user_prompt


def fallback_generate(template_structure: list, grouped: dict, week_start: date, week_end: date) -> str:
    """本地规则引擎兜底生成：按模板章节归类记录，套用规范句式。

    设计目标：LLM 不可用时仍输出一份可读的周报。
    - 空章节整段省略，不再输出「本周无相关内容」；
    - 每条记录只归入匹配度最高的一个章节，避免同一条记录被多章节重复引用；
    - 未命中任何关键词的记录统一归入首章节，保证每条记录至少出现一次。
    """
    records = [(d, r) for d, recs in grouped.items() for r in recs]
    if not records:
        return "## 本周工作总结\n- 本周暂无工作记录，待补充后重新生成。"

    def keywords_of(sec):
        raw = (sec.get("keywords") or "").replace("，", ",")
        return [k.strip() for k in raw.split(",") if k.strip()]

    buckets = [[] for _ in template_structure]
    for d, r in records:
        content = (r.content or "").lower()
        best_i, best_score = 0, 0
        for i, sec in enumerate(template_structure):
            score = sum(1 for k in keywords_of(sec) if k.lower() in content)
            if score > best_score:
                best_i, best_score = i, score
        buckets[best_i].append((d, r))

    out = []
    for i, sec in enumerate(template_structure):
        matched = buckets[i]
        if not matched:
            continue  # 空章节直接省略
        out.append(f"## {sec.get('section', '')}")
        for d, r in matched:
            out.append(f"- {d}（{WEEKDAY_CN[d.weekday()]}）：{r.content}")

    out.append("## 本周总结")
    out.append(f"- 本周共记录 {len(records)} 项工作事项，整体按计划推进。")
    return "\n".join(out)


def generate_weekly_report(
    db: Session,
    user: User,
    week_start: date,
    template_code: str,
) -> str:
    """生成周报正文。LLM 优先，失败降级为规则生成。"""
    from ..models import ReportTemplate

    week_start, week_end = get_week_range(week_start)
    template = (
        db.query(ReportTemplate).filter(ReportTemplate.code == template_code).first()
    )
    if template is None:
        template = db.query(ReportTemplate).filter(ReportTemplate.code == "internet").first()
    try:
        structure = json.loads(template.structure)
    except json.JSONDecodeError:
        structure = [{"section": "本周工作总结", "tips": "按事项列出本周完成的工作"}]

    records = (
        db.query(WorkRecord)
        .filter(
            WorkRecord.user_id == user.id,
            WorkRecord.record_date >= week_start,
            WorkRecord.record_date <= week_end,
        )
        .order_by(WorkRecord.record_date, WorkRecord.created_at)
        .all()
    )
    grouped = group_records(records)
    records_text = format_records_for_prompt(grouped)

    style_context = get_style_context(db, user)
    title_hint = f"{week_start.year}年第{week_start.isocalendar()[1]}周工作周报"
    system_prompt, user_prompt = build_prompt(structure, style_context, records_text, title_hint)

    try:
        content = chat_completion(db, system_prompt, user_prompt)
        logger.info("LLM 生成周报成功, user=%s, template=%s", user.id, template_code)
        return content, None
    except LLMError as e:
        logger.warning("LLM 生成失败，降级为本地模板生成: %s (%s)", e.reason, e.code)
        return fallback_generate(structure, grouped, week_start, week_end), e.to_dict()
    except Exception as e:
        logger.warning("LLM 生成异常，降级为本地模板生成: %s", e)
        return fallback_generate(structure, grouped, week_start, week_end), {
            "code": "unknown",
            "reason": "大模型调用异常",
            "suggestion": "查看后端日志定位",
        }
