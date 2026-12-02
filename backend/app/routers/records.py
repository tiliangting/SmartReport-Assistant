"""每日工作记录 CRUD（文字输入 / 语音转文字输入）。"""
import asyncio
from datetime import date

from fastapi import APIRouter, Depends, File, HTTPException, Query, UploadFile
from sqlalchemy.orm import Session

from ..auth import get_current_user
from ..config import IFLYTEK_DEFAULTS
from ..database import get_db
from ..models import SystemConfig, User, WorkRecord
from ..schemas import RecordCreate, RecordOut, RecordUpdate
from ..services.asr import ASRError, mp3_to_pcm16k, transcribe

router = APIRouter(prefix="/api/records", tags=["records"])

TASK_TYPES = ["开发", "会议", "文档", "沟通", "测试", "学习", "其他"]

MAX_AUDIO_SIZE = 10 * 1024 * 1024  # 10MB


def _cfg_value(db: Session, key: str) -> str:
    row = db.get(SystemConfig, key)
    return row.value if row is not None else IFLYTEK_DEFAULTS.get(key, "")


@router.get("/task-types")
def list_task_types():
    return TASK_TYPES


@router.post("/recognize")
async def recognize_voice(
    file: UploadFile = File(...),
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    """小程序语音输入：上传 mp3 录音，讯飞转写为文字返回。"""
    appid = _cfg_value(db, "iflytek_appid")
    api_key = _cfg_value(db, "iflytek_api_key")
    api_secret = _cfg_value(db, "iflytek_api_secret")
    if not (appid and api_key and api_secret):
        raise HTTPException(
            status_code=400,
            detail="未配置讯飞语音识别参数，请在管理后台「系统配置」填写 AppID / APIKey / APISecret",
        )

    data = await file.read()
    if not data:
        raise HTTPException(status_code=400, detail="录音文件为空")
    if len(data) > MAX_AUDIO_SIZE:
        raise HTTPException(status_code=400, detail="录音文件超过 10MB")

    try:
        pcm = await asyncio.to_thread(mp3_to_pcm16k, data)
    except Exception:
        raise HTTPException(status_code=400, detail="录音文件解析失败，请重试")
    if len(pcm) < 3200:  # 16kHz/16bit 下约 0.1 秒
        raise HTTPException(status_code=400, detail="录音太短，未识别到内容")

    try:
        text = await transcribe(pcm, appid, api_key, api_secret)
    except ASRError as e:
        raise HTTPException(status_code=502, detail=f"语音识别失败：{e}")

    text = text.strip()
    if not text:
        raise HTTPException(status_code=400, detail="未识别到内容，请重试")
    return {"text": text}


@router.post("", response_model=RecordOut)
def create_record(req: RecordCreate, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    if req.task_type not in TASK_TYPES:
        req.task_type = "其他"
    record = WorkRecord(
        user_id=user.id,
        record_date=req.record_date,
        content=req.content.strip(),
        task_type=req.task_type,
        source=req.source if req.source in ("text", "voice") else "text",
    )
    db.add(record)
    db.commit()
    db.refresh(record)
    return record


@router.get("", response_model=list[RecordOut])
def list_records(
    start: date = Query(None),
    end: date = Query(None),
    record_date: date = Query(None),
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    q = db.query(WorkRecord).filter(WorkRecord.user_id == user.id)
    if record_date:
        q = q.filter(WorkRecord.record_date == record_date)
    else:
        if start:
            q = q.filter(WorkRecord.record_date >= start)
        if end:
            q = q.filter(WorkRecord.record_date <= end)
    return q.order_by(WorkRecord.record_date.desc(), WorkRecord.created_at.desc()).all()


@router.get("/{record_id}", response_model=RecordOut)
def get_record(record_id: int, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    record = db.get(WorkRecord, record_id)
    if record is None or record.user_id != user.id:
        raise HTTPException(status_code=404, detail="记录不存在")
    return record


@router.put("/{record_id}", response_model=RecordOut)
def update_record(
    record_id: int,
    req: RecordUpdate,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    record = db.get(WorkRecord, record_id)
    if record is None or record.user_id != user.id:
        raise HTTPException(status_code=404, detail="记录不存在")
    if req.content is not None:
        record.content = req.content.strip()
    if req.task_type is not None:
        record.task_type = req.task_type if req.task_type in TASK_TYPES else "其他"
    if req.record_date is not None:
        record.record_date = req.record_date
    db.commit()
    db.refresh(record)
    return record


@router.delete("/{record_id}")
def delete_record(record_id: int, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    record = db.get(WorkRecord, record_id)
    if record is None or record.user_id != user.id:
        raise HTTPException(status_code=404, detail="记录不存在")
    db.delete(record)
    db.commit()
    return {"ok": True}
