"""周报：生成、预览、编辑、历史检索、Word 导出、删除。"""
import logging
from datetime import date, timedelta
from urllib.parse import quote

from fastapi import APIRouter, Depends, HTTPException, Query
from fastapi.responses import StreamingResponse
from sqlalchemy import or_
from sqlalchemy.orm import Session

from ..auth import get_current_user
from ..database import get_db
from ..models import User, WeeklyReport
from ..schemas import ReportGenerateRequest, ReportOut, ReportUpdate
from ..services.report_gen import generate_weekly_report, get_week_range
from ..services.word_export import markdown_to_docx

router = APIRouter(prefix="/api/reports", tags=["reports"])
logger = logging.getLogger("reports")


@router.post("/generate")
def generate_report(
    req: ReportGenerateRequest,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    week_start, week_end = get_week_range(req.week_start)
    # 同一周同一模板已有周报时直接更新，避免重复数据
    existing = (
        db.query(WeeklyReport)
        .filter(
            WeeklyReport.user_id == user.id,
            WeeklyReport.week_start == week_start,
            WeeklyReport.template_code == req.template_code,
        )
        .first()
    )
    content, llm_error = generate_weekly_report(db, user, week_start, req.template_code)
    title = f"{week_start.year}年第{week_start.isocalendar()[1]}周工作周报"
    if existing:
        existing.content = content
        existing.status = "draft"
        db.commit()
        db.refresh(existing)
        saved = existing
    else:
        saved = WeeklyReport(
            user_id=user.id,
            week_start=week_start,
            week_end=week_end,
            title=title,
            content=content,
            template_code=req.template_code,
            status="draft",
        )
        db.add(saved)
        db.commit()
        db.refresh(saved)
    # 附带降级信息，便于小程序端提示用户「AI 服务异常，已用本地模板」
    data = ReportOut.model_validate(saved).model_dump(mode="json")
    data["llm_error"] = llm_error
    return data


@router.get("")
def list_reports(
    keyword: str = Query(None),
    page: int = Query(1, ge=1),
    page_size: int = Query(10, ge=1, le=50),
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    q = db.query(WeeklyReport).filter(WeeklyReport.user_id == user.id)
    if keyword:
        q = q.filter(or_(WeeklyReport.title.like(f"%{keyword}%"), WeeklyReport.content.like(f"%{keyword}%")))
    total = q.count()
    items = (
        q.order_by(WeeklyReport.week_start.desc(), WeeklyReport.created_at.desc())
        .offset((page - 1) * page_size)
        .limit(page_size)
        .all()
    )
    return {"items": items, "total": total}


@router.get("/check/{week_start_date}")
def check_week(week_start_date: date, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    """查询某周是否已有周报、有哪些记录。"""
    week_start, week_end = get_week_range(week_start_date)
    reports = (
        db.query(WeeklyReport)
        .filter(WeeklyReport.user_id == user.id, WeeklyReport.week_start == week_start)
        .all()
    )
    from ..models import WorkRecord

    record_count = (
        db.query(WorkRecord)
        .filter(
            WorkRecord.user_id == user.id,
            WorkRecord.record_date >= week_start,
            WorkRecord.record_date <= week_end,
        )
        .count()
    )
    return {
        "week_start": str(week_start),
        "week_end": str(week_end),
        "record_count": record_count,
        "reports": [ReportOut.model_validate(r).model_dump(mode="json") for r in reports],
    }


@router.get("/{report_id}", response_model=ReportOut)
def get_report(report_id: int, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    report = db.get(WeeklyReport, report_id)
    if report is None or report.user_id != user.id:
        raise HTTPException(status_code=404, detail="周报不存在")
    return report


@router.put("/{report_id}", response_model=ReportOut)
def update_report(
    report_id: int,
    req: ReportUpdate,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    """手动编辑保存。定稿（final）的周报会作为风格学习的反馈数据。"""
    report = db.get(WeeklyReport, report_id)
    if report is None or report.user_id != user.id:
        raise HTTPException(status_code=404, detail="周报不存在")
    if req.title is not None:
        report.title = req.title.strip()
    if req.content is not None:
        report.content = req.content
    if req.status is not None and req.status in ("draft", "final"):
        report.status = req.status
    db.commit()
    db.refresh(report)
    return report


@router.delete("/{report_id}")
def delete_report(report_id: int, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    report = db.get(WeeklyReport, report_id)
    if report is None or report.user_id != user.id:
        raise HTTPException(status_code=404, detail="周报不存在")
    db.delete(report)
    db.commit()
    return {"ok": True}


@router.get("/{report_id}/export")
def export_word(report_id: int, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    report = db.get(WeeklyReport, report_id)
    if report is None or report.user_id != user.id:
        raise HTTPException(status_code=404, detail="周报不存在")
    buf = markdown_to_docx(report.title, report.content)
    filename = quote(f"{report.title}.docx")
    return StreamingResponse(
        buf,
        media_type="application/vnd.openxmlformats-officedocument.wordprocessingml.document",
        headers={"Content-Disposition": f"attachment; filename*=UTF-8''{filename}"},
    )
