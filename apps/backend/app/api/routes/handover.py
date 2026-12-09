from datetime import date
from typing import Literal
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, ConfigDict, Field, ValidationError, model_validator
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.db import get_db
from app.models import AuditEvent, HandoverRecord, Project, User
from app.security import require_csrf, require_permission, require_project_access
from app.services.common import add_audit

router = APIRouter()
Kind = Literal["checklist", "acceptance", "warranties", "issues"]


class RecordData(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)
    item: str = Field(min_length=1, max_length=200)
    owner: str = Field(min_length=1, max_length=160)
    evidence: str = Field(default="", max_length=1000)


class ChecklistData(RecordData):
    category: Literal["Certificate", "Drawing", "Manual", "Inspection", "Training", "Other"]
    due: date
    status: Literal["Open", "Ready for review", "Completed"]
    notes: str = Field(default="", max_length=4000)


class AcceptanceData(RecordData):
    client: str = Field(min_length=1, max_length=200)
    date: date
    status: Literal["Pending", "Accepted", "Declined"]
    notes: str = Field(default="", max_length=4000)


class WarrantyData(RecordData):
    provider: str = Field(min_length=1, max_length=200)
    contact: str = Field(default="", max_length=200)
    start: date
    expiry: date
    coverage: str = Field(min_length=1, max_length=4000)

    @model_validator(mode="after")
    def validate_dates(self):
        if self.expiry < self.start:
            raise ValueError("Expiry date must be on or after the start date")
        return self


class IssueData(RecordData):
    warranty: UUID
    reported: date
    due: date
    status: Literal["Open", "In progress", "Resolved", "Closed"]
    resolution: str = Field(min_length=1, max_length=4000)


class RecordRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    data: dict
    expected_version: int | None = Field(default=None, ge=1)


RECORD_TYPES = {"checklist": ChecklistData, "acceptance": AcceptanceData, "warranties": WarrantyData, "issues": IssueData}


async def validate_data(kind: Kind, data: dict, project: Project, db: AsyncSession) -> dict:
    try:
        validated = RECORD_TYPES[kind].model_validate(data).model_dump(mode="json")
    except ValidationError as error:
        raise HTTPException(status_code=422, detail=error.errors(include_url=False, include_context=False)) from error
    if kind == "issues":
        warranty = await db.scalar(select(HandoverRecord.id).where(HandoverRecord.id == UUID(validated["warranty"]), HandoverRecord.project_id == project.id, HandoverRecord.kind == "warranties"))
        if warranty is None:
            raise HTTPException(status_code=422, detail="Choose a warranty from this project")
    return validated


def record_dto(record: HandoverRecord) -> dict:
    return {"id": str(record.id), "kind": record.kind, "data": record.data, "version": record.version}


@router.get("/api/v1/projects/{project_id}/handover/{kind}")
async def list_records(kind: Kind, project: Project = Depends(require_project_access), _: User = Depends(require_permission("handover", "read")), db: AsyncSession = Depends(get_db)) -> dict:
    latest = select(AuditEvent).where(AuditEvent.project_id == HandoverRecord.project_id, AuditEvent.entity_type == "HandoverRecord", AuditEvent.entity_id == HandoverRecord.id, AuditEvent.action == "handover_updated").order_by(AuditEvent.occurred_at.desc(), AuditEvent.id.desc()).limit(1).correlate(HandoverRecord)
    latest_id = latest.with_only_columns(AuditEvent.id).scalar_subquery()
    latest_event = AuditEvent.__table__.alias("last_handover_update")
    editor = User.__table__.alias("handover_editor")
    rows = (await db.execute(select(HandoverRecord, User.name, editor.c.name, latest_event.c.occurred_at).outerjoin(User, User.id == HandoverRecord.created_by_id).outerjoin(latest_event, latest_event.c.id == latest_id).outerjoin(editor, editor.c.id == latest_event.c.actor_id).where(HandoverRecord.project_id == project.id, HandoverRecord.kind == kind).order_by(HandoverRecord.created_at.desc(), HandoverRecord.id.desc()))).all()
    return {"items": [{**record_dto(record), "created_by": creator or "Unknown", "created_at": record.created_at.isoformat(), "updated_by": (last_editor or "System") if updated_at else None, "updated_at": updated_at.isoformat() if updated_at else None} for record, creator, last_editor, updated_at in rows]}


@router.get("/api/v1/projects/{project_id}/handover/{kind}/{record_id}/history")
async def record_history(kind: Kind, record_id: UUID, page: int = Query(1, ge=1), page_size: int = Query(5, ge=1), project: Project = Depends(require_project_access), _: User = Depends(require_permission("handover", "read")), db: AsyncSession = Depends(get_db)) -> dict:
    if page_size not in (5, 10, 20):
        raise HTTPException(status_code=422, detail="Page size must be 5, 10, or 20")
    record = await db.scalar(select(HandoverRecord.id).where(HandoverRecord.id == record_id, HandoverRecord.project_id == project.id, HandoverRecord.kind == kind))
    if record is None:
        raise HTTPException(status_code=404, detail="Handover record not found")
    filters = (AuditEvent.project_id == project.id, AuditEvent.entity_type == "HandoverRecord", AuditEvent.entity_id == record_id, AuditEvent.action.in_(("handover_created", "handover_updated")))
    total = await db.scalar(select(func.count(AuditEvent.id)).where(*filters)) or 0
    rows = (await db.execute(select(AuditEvent, User.name).outerjoin(User, User.id == AuditEvent.actor_id).where(*filters).order_by(AuditEvent.occurred_at.desc(), AuditEvent.id.desc()).offset((page - 1) * page_size).limit(page_size))).all()
    return {"items": [{"id": str(event.id), "action": event.action, "actor": actor or "System", "occurred_at": event.occurred_at.isoformat(), "details": event.details or {}} for event, actor in rows], "page": page, "page_size": page_size, "total": total}


@router.post("/api/v1/projects/{project_id}/handover/{kind}", status_code=201, dependencies=[Depends(require_csrf)])
async def create_record(kind: Kind, payload: RecordRequest, project: Project = Depends(require_project_access), user: User = Depends(require_permission("handover", "write")), db: AsyncSession = Depends(get_db)) -> dict:
    data = await validate_data(kind, payload.data, project, db)
    record = HandoverRecord(project_id=project.id, kind=kind, data=data, created_by_id=user.id)
    db.add(record)
    await db.flush()
    await add_audit(db, user, "handover_created", "HandoverRecord", record.id, {"kind": kind, "after": data}, project_id=project.id)
    await db.commit()
    return record_dto(record)


@router.put("/api/v1/projects/{project_id}/handover/{kind}/{record_id}", dependencies=[Depends(require_csrf)])
async def update_record(kind: Kind, record_id: UUID, payload: RecordRequest, project: Project = Depends(require_project_access), user: User = Depends(require_permission("handover", "write")), db: AsyncSession = Depends(get_db)) -> dict:
    record = await db.scalar(select(HandoverRecord).where(HandoverRecord.id == record_id, HandoverRecord.project_id == project.id, HandoverRecord.kind == kind).with_for_update())
    if record is None:
        raise HTTPException(status_code=404, detail="Handover record not found")
    if record.version != payload.expected_version:
        raise HTTPException(status_code=409, detail="Record changed. Close and reopen it to refresh.")
    data = await validate_data(kind, payload.data, project, db)
    before = record.data
    record.data = data
    record.version += 1
    await add_audit(db, user, "handover_updated", "HandoverRecord", record.id, {"kind": kind, "before": before, "after": data}, project_id=project.id)
    await db.commit()
    return record_dto(record)