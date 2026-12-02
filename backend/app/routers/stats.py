"""数据统计：本周记录条数、生成周报次数、任务类型分布、活跃度趋势。"""
from collections import defaultdict
from datetime import date, timedelta

from fastapi import APIRouter, Depends, Query
from sqlalchemy import func
from sqlalchemy.orm import Session

from ..auth import get_current_user
from ..database import get_db
from ..models import User, WeeklyReport, WorkRecord

router = APIRouter(prefix="/api/stats", tags=["stats"])


@router.get("/dashboard")
def dashboard(
    week_start: date = Query(None),
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    """统计看板：默认统计本周（周一至周日）。"""
    today = date.today()
    if week_start is None:
        monday = today - timedelta(days=today.weekday())
    else:
        monday = week_start - timedelta(days=week_start.weekday())
    sunday = monday + timedelta(days=6)

    # 本周记录条数
    week_records = (
        db.query(WorkRecord)
        .filter(
            WorkRecord.user_id == user.id,
            WorkRecord.record_date >= monday,
            WorkRecord.record_date <= sunday,
        )
        .all()
    )
    record_count = len(week_records)

    # 本周生成周报次数
    report_count = (
        db.query(WeeklyReport)
        .filter(
            WeeklyReport.user_id == user.id,
            WeeklyReport.week_start == monday,
        )
        .count()
    )

    # 任务类型分布
    type_dist = defaultdict(int)
    for r in week_records:
        type_dist[r.task_type or "其他"] += 1
    type_distribution = [
        {"task_type": k, "count": v} for k, v in sorted(type_dist.items(), key=lambda x: -x[1])
    ]

    # 活跃度趋势：近 7 天每日记录条数
    days = []
    for i in range(6, -1, -1):
        d = today - timedelta(days=i)
        cnt = (
            db.query(func.count(WorkRecord.id))
            .filter(WorkRecord.user_id == user.id, WorkRecord.record_date == d)
            .scalar()
        )
        days.append({"date": str(d), "count": cnt})

    # 近 8 周周报生成趋势
    weeks = []
    for i in range(7, -1, -1):
        ws = monday - timedelta(weeks=i)
        cnt = (
            db.query(func.count(WeeklyReport.id))
            .filter(WeeklyReport.user_id == user.id, WeeklyReport.week_start == ws)
            .scalar()
        )
        weeks.append({"week_start": str(ws), "count": cnt})

    # 累计数据
    total_records = db.query(func.count(WorkRecord.id)).filter(WorkRecord.user_id == user.id).scalar()
    total_reports = db.query(func.count(WeeklyReport.id)).filter(WeeklyReport.user_id == user.id).scalar()

    return {
        "week_start": str(monday),
        "week_end": str(sunday),
        "record_count": record_count,
        "report_count": report_count,
        "task_type_distribution": type_distribution,
        "daily_trend": days,
        "weekly_trend": weeks,
        "total_records": total_records,
        "total_reports": total_reports,
    }


@router.get("/admin/overview")
def admin_overview(db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    """管理端全站统计（需管理员）。"""
    if user.role != "admin":
        from fastapi import HTTPException

        raise HTTPException(status_code=403, detail="需要管理员权限")
    user_count = db.query(func.count(User.id)).scalar()
    record_count = db.query(func.count(WorkRecord.id)).scalar()
    report_count = db.query(func.count(WeeklyReport.id)).scalar()

    # 近 14 天全站活跃度
    today = date.today()
    days = []
    for i in range(13, -1, -1):
        d = today - timedelta(days=i)
        cnt = db.query(func.count(WorkRecord.id)).filter(WorkRecord.record_date == d).scalar()
        days.append({"date": str(d), "count": cnt})

    # 周报生成量趋势（近 8 周）
    monday = today - timedelta(days=today.weekday())
    weeks = []
    for i in range(7, -1, -1):
        ws = monday - timedelta(weeks=i)
        cnt = db.query(func.count(WeeklyReport.id)).filter(WeeklyReport.week_start == ws).scalar()
        weeks.append({"week_start": str(ws), "count": cnt})

    # 任务类型分布
    rows = (
        db.query(WorkRecord.task_type, func.count(WorkRecord.id))
        .group_by(WorkRecord.task_type)
        .all()
    )
    type_distribution = [{"task_type": k or "其他", "count": v} for k, v in rows]

    # 模板使用分布
    trows = (
        db.query(WeeklyReport.template_code, func.count(WeeklyReport.id))
        .group_by(WeeklyReport.template_code)
        .all()
    )
    template_distribution = [{"template_code": k, "count": v} for k, v in trows]

    return {
        "user_count": user_count,
        "record_count": record_count,
        "report_count": report_count,
        "daily_trend": days,
        "weekly_trend": weeks,
        "task_type_distribution": type_distribution,
        "template_distribution": template_distribution,
    }
