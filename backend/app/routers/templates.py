"""周报模板管理：普通用户可查看可用模板，管理员可增删改查。"""
import json

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from ..auth import get_current_user, require_admin
from ..database import get_db
from ..models import ReportTemplate, User
from ..schemas import TemplateCreate, TemplateOut, TemplateUpdate

router = APIRouter(prefix="/api/templates", tags=["templates"])


def _out(t: ReportTemplate) -> dict:
    try:
        structure = json.loads(t.structure)
    except json.JSONDecodeError:
        structure = []
    return {
        "id": t.id,
        "name": t.name,
        "code": t.code,
        "description": t.description,
        "structure": structure,
        "is_system": t.is_system,
    }


@router.get("")
def list_templates(db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    return [_out(t) for t in db.query(ReportTemplate).order_by(ReportTemplate.id).all()]


@router.post("", response_model=TemplateOut)
def create_template(req: TemplateCreate, db: Session = Depends(get_db), admin: User = Depends(require_admin)):
    if db.query(ReportTemplate).filter(ReportTemplate.code == req.code).first():
        raise HTTPException(status_code=400, detail="模板标识已存在")
    t = ReportTemplate(
        name=req.name,
        code=req.code,
        description=req.description,
        structure=json.dumps(req.structure, ensure_ascii=False),
        is_system=False,
    )
    db.add(t)
    db.commit()
    db.refresh(t)
    return _out(t)


@router.put("/{template_id}")
def update_template(
    template_id: int,
    req: TemplateUpdate,
    db: Session = Depends(get_db),
    admin: User = Depends(require_admin),
):
    t = db.get(ReportTemplate, template_id)
    if t is None:
        raise HTTPException(status_code=404, detail="模板不存在")
    if req.name is not None:
        t.name = req.name
    if req.description is not None:
        t.description = req.description
    if req.structure is not None:
        t.structure = json.dumps(req.structure, ensure_ascii=False)
    db.commit()
    db.refresh(t)
    return _out(t)


@router.delete("/{template_id}")
def delete_template(template_id: int, db: Session = Depends(get_db), admin: User = Depends(require_admin)):
    t = db.get(ReportTemplate, template_id)
    if t is None:
        raise HTTPException(status_code=404, detail="模板不存在")
    if t.is_system:
        raise HTTPException(status_code=400, detail="系统内置模板不可删除")
    db.delete(t)
    db.commit()
    return {"ok": True}
