import asyncio
import importlib
from datetime import date, datetime, timezone
from unittest.mock import AsyncMock, MagicMock
from uuid import uuid4

import pytest
from fastapi import FastAPI, HTTPException
from fastapi.testclient import TestClient
from starlette.requests import Request
from pydantic import ValidationError
from sqlalchemy import JSON, Boolean, Column, MetaData, String, Table, Uuid, create_engine, insert, select

from app.api.routes.handover import IssueData, RecordRequest, WarrantyData, list_records, record_history, router, update_record, validate_data
from app.db import get_db
from app.models import AuditEvent, HandoverRecord, Project, User
from app.security import require_permission, require_project_access


def test_warranty_dates_must_be_ordered():
    with pytest.raises(ValidationError):
        WarrantyData(item="Roof", owner="Manager", provider="Contractor", start=date(2027, 1, 1), expiry=date(2026, 1, 1), coverage="Workmanship")


def test_issue_rejects_unavailable_warranty():
    db = MagicMock()
    db.scalar = AsyncMock(return_value=None)
    data = {"item": "Leak", "owner": "Manager", "warranty": str(uuid4()), "reported": "2026-01-01", "due": "2026-01-05", "status": "Open", "resolution": "Inspect leak"}
    with pytest.raises(HTTPException) as error:
        asyncio.run(validate_data("issues", data, Project(id=uuid4()), db))
    assert error.value.status_code == 422


@pytest.mark.parametrize("resolution", [None, "", "   "])
def test_issue_requires_action_or_resolution(resolution):
    data = {"item": "Leak", "owner": "Manager", "warranty": str(uuid4()), "reported": "2026-01-01", "due": "2026-01-05", "status": "Open"}
    if resolution is not None:
        data["resolution"] = resolution
    with pytest.raises(ValidationError):
        IssueData.model_validate(data)
    assert IssueData.model_validate({**data, "resolution": " Inspect leak "}).resolution == "Inspect leak"


def test_stale_record_cannot_be_overwritten():
    record = HandoverRecord(id=uuid4(), project_id=uuid4(), kind="checklist", data={}, version=2)
    db = MagicMock()
    db.scalar = AsyncMock(return_value=record)
    db.commit = AsyncMock()
    with pytest.raises(HTTPException) as error:
        asyncio.run(update_record("checklist", record.id, RecordRequest(data={}, expected_version=1), Project(id=record.project_id), User(id=uuid4()), db))
    assert error.value.status_code == 409
    db.commit.assert_not_awaited()


def test_list_includes_creator_and_latest_update():
    timestamp = datetime(2026, 12, 8, tzinfo=timezone.utc)
    record = HandoverRecord(id=uuid4(), project_id=uuid4(), kind="checklist", data={}, version=2, created_at=timestamp)
    db = MagicMock()
    db.execute = AsyncMock(return_value=MagicMock(all=MagicMock(return_value=[(record, "Creator", "Editor", timestamp), (record, "Creator", None, None)])))
    result = asyncio.run(list_records("checklist", Project(id=record.project_id), User(id=uuid4()), db))
    assert result["items"][0]["created_by"] == "Creator"
    assert result["items"][0]["updated_by"] == "Editor"
    assert result["items"][0]["updated_at"] == timestamp.isoformat()
    assert result["items"][1]["updated_by"] is None
    assert result["items"][1]["updated_at"] is None


def test_history_returns_scoped_audit_changes():
    project_id, record_id = uuid4(), uuid4()
    event = AuditEvent(id=uuid4(), action="handover_updated", occurred_at=datetime(2026, 12, 8, tzinfo=timezone.utc), details={"before": {"status": "Open"}, "after": {"status": "Completed"}})
    db = MagicMock()
    db.scalar = AsyncMock(side_effect=[record_id, 1])
    db.execute = AsyncMock(return_value=MagicMock(all=MagicMock(return_value=[(event, "Editor")])))
    result = asyncio.run(record_history("checklist", record_id, 1, 5, Project(id=project_id), User(id=uuid4()), db))
    assert result["total"] == 1
    assert result["items"][0]["actor"] == "Editor"
    assert result["items"][0]["details"]["after"]["status"] == "Completed"
    query = str(db.execute.call_args.args[0])
    assert "audit_events.project_id" in query and "audit_events.entity_id" in query


def test_history_rejects_missing_or_other_project_record():
    db = MagicMock()
    db.scalar = AsyncMock(return_value=None)
    with pytest.raises(HTTPException) as error:
        asyncio.run(record_history("checklist", uuid4(), 1, 5, Project(id=uuid4()), User(id=uuid4()), db))
    assert error.value.status_code == 404
    db.execute.assert_not_called()


def test_history_rejects_unsupported_page_size():
    db = MagicMock()
    with pytest.raises(HTTPException) as error:
        asyncio.run(record_history("checklist", uuid4(), 1, 50, Project(id=uuid4()), User(id=uuid4()), db))
    assert error.value.status_code == 422
    db.scalar.assert_not_called()


@pytest.mark.parametrize("page_size,expected", [(5, 200), (10, 200), (20, 200), (50, 422)])
def test_history_accepts_supported_http_query_sizes(page_size, expected):
    project_id, record_id = uuid4(), uuid4()
    db = MagicMock()
    db.scalar = AsyncMock(side_effect=[record_id, 0])
    db.execute = AsyncMock(return_value=MagicMock(all=MagicMock(return_value=[])))
    app = FastAPI()
    app.include_router(router)
    app.dependency_overrides[require_project_access] = lambda: Project(id=project_id)
    app.dependency_overrides[get_db] = lambda: db
    route = next(route for route in router.routes if getattr(route, "path", "").endswith("/{record_id}/history"))
    for dependency in route.dependant.dependencies:
        if getattr(dependency.call, "__name__", "") == "permission_dependency":
            app.dependency_overrides[dependency.call] = lambda: User(id=uuid4())
    response = TestClient(app).get(f"/api/v1/projects/{project_id}/handover/checklist/{record_id}/history", params={"page": 1, "page_size": page_size})
    assert response.status_code == expected
    if expected == 200:
        assert response.json()["page_size"] == page_size


def test_handover_write_permission_and_archived_project_are_enforced():
    project_id = str(uuid4())
    request = Request({"type": "http", "method": "POST", "path": f"/api/v1/projects/{project_id}/handover/checklist", "query_string": b"", "headers": [], "path_params": {"project_id": project_id}})
    allow = {"access": "allow", "write": {"mode": "partial", "actions": {"manage_handover": True}}}
    deny = {"access": "allow", "write": {"mode": "partial", "actions": {}}}
    user = User(id=uuid4(), global_access=True, global_permissions={"handover": deny})
    db = MagicMock()
    db.scalar = AsyncMock(return_value=None)
    with pytest.raises(HTTPException) as error:
        asyncio.run(require_permission("handover", "write")(request, user, db))
    assert error.value.status_code == 403
    user.global_permissions = {"handover": allow}
    db.scalar = AsyncMock(side_effect=[None, Project(id=uuid4(), archived_at="archived")])
    with pytest.raises(HTTPException) as error:
        asyncio.run(require_permission("handover", "write")(request, user, db))
    assert error.value.status_code == 409


def test_migration_grants_only_legacy_global_administrator(monkeypatch):
    engine = create_engine("sqlite://")
    metadata = MetaData()
    users = Table("users", metadata, Column("id", Uuid, primary_key=True), Column("username", String), Column("global_access", Boolean), Column("global_permissions", JSON))
    metadata.create_all(engine)
    administrator_id, other_id = uuid4(), uuid4()
    migration = importlib.import_module("migrations.versions.0032_handover_records")
    with engine.begin() as connection:
        connection.execute(insert(users), [{"id": administrator_id, "username": "administrator", "global_access": True, "global_permissions": {}}, {"id": other_id, "username": "other", "global_access": True, "global_permissions": {}}])
        monkeypatch.setattr(migration.op, "get_bind", lambda: connection)
        migration.upgrade()
        profiles = dict(connection.execute(select(users.c.username, users.c.global_permissions)).all())
        assert profiles["administrator"]["handover"]["access"] == "allow"
        assert "handover" not in profiles["other"]