import asyncio
from datetime import date
import os
from uuid import uuid4

import pytest

from app.api.routes.projects import ProjectArchiveChange, SiteDiaryStatusChange
from app.security import project_write_action


def test_archive_action_is_separate_from_status_permission():
    assert project_write_action("overview", "PATCH", "/api/v1/projects/id/archive") == "archive_project"
    assert project_write_action("overview", "PATCH", "/api/v1/projects/id/status") == "update_status"


@pytest.mark.parametrize("status", ["Not Started", "Pending", "Partial", "In Progress", "Completed"])
def test_diary_status_accepts_all_requested_values(status):
    assert SiteDiaryStatusChange(status=status, expected_version=1).status == status


def test_archive_requires_reason_and_version():
    from pydantic import ValidationError
    for reason in ["", "  ", "x" * 501]:
        with pytest.raises(ValidationError):
            ProjectArchiveChange(archived=True, reason=reason, expected_version=1)


@pytest.mark.parametrize(("problem", "expected"), [
    ("vendor", "Outstanding vendor payments"),
    ("client", "Outstanding client billing"),
    ("worker", "Outstanding worker payments"),
    ("claim", "Unpaid certified claim"),
    ("certification", "awaiting certification"),
    ("addendum", "awaiting approval"),
    ("stock", "Remaining inventory"),
    ("unreceived", "Unreceived ordered inventory"),
    ("approval", "Approve the projected"),
    ("stale", "out of date"),
    ("active", "Only Completed or Cancelled"),
    ("planning", "Only Completed or Cancelled"),
    ("hold", "Only Completed or Cancelled"),
    ("currency", "INR projects only"),
])
def test_readiness_reports_specific_outstanding_items(monkeypatch, problem, expected):
    from types import SimpleNamespace
    from unittest.mock import AsyncMock
    from app.api.routes import cashbook, labor, operations, procurement, projects
    project = SimpleNamespace(id=uuid4(), status={"active": "Active", "planning": "Planning", "hold": "On Hold"}.get(problem, "Cancelled"), archived_at=None, currency="USD" if problem == "currency" else "INR")
    monkeypatch.setattr(projects, "dashboard", AsyncMock(return_value={"open_commitments": "5" if problem == "vendor" else "0"}))
    monkeypatch.setattr(operations, "billing_summary", AsyncMock(return_value={"outstanding_invoices": "5" if problem == "client" else "0"}))
    monkeypatch.setattr(labor, "labor_ledger", AsyncMock(return_value={"workers": [{"payable": "5" if problem == "worker" else "0"}]}))
    claim = {"status": "Pending certification" if problem == "certification" else "Certified", "claim_number": "CL-1", "payable": "5" if problem == "claim" else "0"}
    monkeypatch.setattr(labor, "list_labor_contracts", AsyncMock(return_value={"contracts": [{"contract_number": "LC-1", "claims": [claim], "addenda": [{"status": "Pending approval" if problem == "addendum" else "Approved"}]}]}))
    stock = {"item": {"name": "Bricks", "unit_of_measure": "unit"}, "available_quantity": "5" if problem == "stock" else "0", "open_order_quantity": "5" if problem == "unreceived" else "0"}
    monkeypatch.setattr(procurement, "project_inventory", AsyncMock(return_value={"items": [stock]}))
    monkeypatch.setattr(cashbook, "overview_projection", AsyncMock(return_value={"fingerprint": "new"}))
    approval = None if problem == "approval" else SimpleNamespace(snapshot={"fingerprint": "old" if problem == "stale" else "new"})
    db = SimpleNamespace(scalar=AsyncMock(return_value=approval))
    result = asyncio.run(projects.archive_readiness(project, SimpleNamespace(), db))
    assert not result["can_archive"]
    assert any(expected in message for message in result["blockers"]), result


@pytest.mark.skipif(os.environ.get("VRIDHI_TEST_POSTGRES") != "1", reason="Transactional PostgreSQL test requires opt-in")
def test_archive_end_to_end(tmp_path, monkeypatch):
    from app.core.config import settings
    monkeypatch.setattr(settings, "upload_directory", tmp_path)
    asyncio.run(archive_scenario())


@pytest.mark.skipif(os.environ.get("VRIDHI_TEST_POSTGRES") != "1", reason="Transactional PostgreSQL test requires opt-in")
def test_diary_assignment_migration_preserves_legacy_rows():
    asyncio.run(diary_migration_scenario())


async def diary_migration_scenario():
    import importlib
    from sqlalchemy import text
    from sqlalchemy.ext.asyncio import create_async_engine
    from app.core.config import settings

    engine = create_async_engine(settings.database_url)
    try:
        async with engine.connect() as connection:
            transaction = await connection.begin()
            try:
                schema = "diary_migration_test_" + uuid4().hex
                await connection.execute(text(f'CREATE SCHEMA "{schema}"'))
                await connection.execute(text(f'SET LOCAL search_path TO "{schema}"'))
                await connection.execute(text("CREATE TABLE site_diary_entries (id integer primary key, entry_date date not null, work_completed text not null, weather varchar(120) not null, issues text not null)"))
                await connection.execute(text("INSERT INTO site_diary_entries VALUES (1, '2026-01-01', 'Original note', 'Rain', 'Delay')"))

                def migrate(sync_connection):
                    from alembic.migration import MigrationContext
                    from alembic.operations import Operations
                    migration = importlib.import_module("migrations.versions.0029_diary_assignments")
                    status_migration = importlib.import_module("migrations.versions.0030_diary_status")
                    completion_migration = importlib.import_module("migrations.versions.0031_diary_completion")
                    with Operations.context(MigrationContext.configure(sync_connection)):
                        migration.upgrade()
                        migration.upgrade()
                        status_migration.upgrade()
                        status_migration.upgrade()
                        completion_migration.upgrade()
                        completion_migration.upgrade()

                await connection.run_sync(migrate)
                row = (await connection.execute(text("SELECT work_completed, weather, issues, worker_name, target_date, version, status, completed_at FROM site_diary_entries WHERE id = 1"))).one()
                assert tuple(row) == ("Original note", "Rain", "Delay", None, None, 1, None, None)
                await connection.execute(text("INSERT INTO site_diary_entries (id, entry_date, work_completed, weather, issues) VALUES (2, '2026-01-02', 'New note', '', '')"))
                assert await connection.scalar(text("SELECT status FROM site_diary_entries WHERE id = 2")) == "Not Started"
            finally:
                await transaction.rollback()
    finally:
        await engine.dispose()


async def archive_scenario():
    import httpx
    from sqlalchemy import select, text
    from sqlalchemy.ext.asyncio import AsyncSession, create_async_engine
    from app.core.config import settings
    from app.db import get_db
    from app.main import app
    from app.models import AuditEvent, BillingEntry, CashReceipt, LaborWagePayment, LaborWorkEntry, LaborWorker, Project, ProjectMembership, SiteDiaryEntry
    from app.security import current_user, require_csrf

    engine = create_async_engine(settings.database_url)
    overrides = dict(app.dependency_overrides)
    try:
        async with engine.connect() as connection:
            transaction = await connection.begin()
            try:
                schema = "archive_test_" + uuid4().hex
                await connection.execute(text(f'CREATE SCHEMA "{schema}"'))
                await connection.execute(text(f'SET LOCAL search_path TO "{schema}"'))

                def migrate(sync_connection):
                    from alembic.config import Config
                    from alembic.migration import MigrationContext
                    from alembic.operations import Operations
                    from alembic.script import ScriptDirectory
                    with Operations.context(MigrationContext.configure(sync_connection)):
                        for revision in reversed(list(ScriptDirectory.from_config(Config("alembic.ini")).walk_revisions())):
                            revision.module.upgrade()
                await connection.run_sync(migrate)
                async with AsyncSession(bind=connection, join_transaction_mode="create_savepoint", expire_on_commit=False) as db:
                    from app.models import User
                    profile = {"access": "allow", "read": {"export_report": True}, "write": {"mode": "all", "actions": {}}}
                    actor = User(id=uuid4(), username="archive-test", name="Archive Test", password_hash="unused", global_access=True, active=True, global_permissions={module: profile for module in ["overview", "procurement", "cashflow", "inventory", "labor"]})
                    db.add(actor)
                    await db.flush()
                    projects = [Project(id=uuid4(), name=f"Archive sample {i:03}", location="Test", status="Completed", baseline_budget=0, currency="INR", start_date=date.today(), created_by_id=actor.id) for i in range(131)]
                    db.add_all(projects)
                    await db.commit()
                    project = projects[0]

                    async def database():
                        yield db

                    async def identity():
                        return actor

                    app.dependency_overrides[get_db] = database
                    app.dependency_overrides[current_user] = identity
                    app.dependency_overrides[require_csrf] = lambda: None
                    async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://test") as client:
                        base = f"/api/v1/projects/{project.id}"

                        legacy = SiteDiaryEntry(project_id=project.id, entry_date=date(2026, 11, 1), work_completed="Earlier completed work", weather="Rain", issues="Delay", recorded_by_id=actor.id)
                        db.add(legacy)
                        await db.commit()
                        legacy_id = str(legacy.id)
                        old_item = next(item for item in (await client.get(base + "/site-diary")).json()["items"] if item["id"] == legacy_id)
                        assert old_item["worker_name"] is None and old_item["target_date"] is None and old_item["weather"] == "Rain"
                        legacy_update = {"entry_date": "2026-11-01", "worker_name": "Test worker", "work_completed": "Earlier completed work", "target_date": "2026-11-03", "issues": "Delay", "expected_version": old_item["version"]}
                        assert (await client.put(base + "/site-diary/" + legacy_id, json=legacy_update)).status_code == 200
                        assert (await db.get(SiteDiaryEntry, legacy.id)).weather == "Rain"

                        diary_response = await client.post(base + "/site-diary", json={"entry_date": "2026-12-01", "worker_name": "Test worker", "work_completed": "Foundation work", "target_date": "2026-12-05", "issues": "None"})
                        assert diary_response.status_code == 201, diary_response.text
                        diary = await client.get(base + "/site-diary")
                        assert diary.status_code == 200 and diary.json()["items"][0]["work_completed"] == "Foundation work"
                        assert diary.json()["items"][0]["status"] == "Not Started"
                        diary_id = diary_response.json()["id"]
                        status_path = base + "/site-diary/" + diary_id + "/status"
                        change = await client.patch(status_path, json={"status": "Partial", "expected_version": 1})
                        assert change.status_code == 200 and change.json()["version"] == 2
                        assert (await client.patch(status_path, json={"status": "Pending", "expected_version": 1})).status_code == 409
                        assert (await client.patch(status_path, json={"status": "Invalid", "expected_version": 2})).status_code == 422
                        assert (await client.patch(f"/api/v1/projects/{projects[1].id}/site-diary/{diary_id}/status", json={"status": "Completed", "expected_version": 2})).status_code == 404
                        status_event = await db.scalar(select(AuditEvent).where(AuditEvent.action == "site_diary_status_updated", AuditEvent.entity_id == diary_id))
                        assert status_event.details == {"before": {"status": "Not Started", "completed_at": None}, "after": {"status": "Partial", "completed_at": None}}
                        completion = await client.post(base + "/site-diary", json={"entry_date": "2026-12-01", "worker_name": "Completion test", "work_completed": "Test", "target_date": "2026-12-05", "issues": ""})
                        completion_id = completion.json()["id"]
                        completion_path = base + "/site-diary/" + completion_id + "/status"
                        assert (await client.patch(completion_path, json={"status": "Completed", "expected_version": 1})).status_code == 200
                        completed_item = next(item for item in (await client.get(base + "/site-diary")).json()["items"] if item["id"] == completion_id)
                        assert completed_item["completed_at"] is not None
                        assert (await client.patch(completion_path, json={"status": "In Progress", "expected_version": 2})).status_code == 200
                        reopened_item = next(item for item in (await client.get(base + "/site-diary")).json()["items"] if item["id"] == completion_id)
                        assert reopened_item["completed_at"] is None
                        updated_diary = {"entry_date": "2026-12-01", "worker_name": "Test worker", "work_completed": "Updated work", "target_date": "2026-12-06", "issues": "", "expected_version": 2}
                        updated = await client.put(base + "/site-diary/" + diary_id, json=updated_diary)
                        assert updated.status_code == 200 and updated.json()["version"] == 3
                        assert next(item for item in (await client.get(base + "/site-diary")).json()["items"] if item["id"] == diary_id)["status"] == "Partial"
                        assert (await client.put(base + "/site-diary/" + diary_id, json=updated_diary)).status_code == 409
                        assert (await client.put(f"/api/v1/projects/{projects[1].id}/site-diary/" + diary_id, json=updated_diary)).status_code == 404
                        diary_input = {key: value for key, value in updated_diary.items() if key != "expected_version"}
                        assert (await client.post(base + "/site-diary", json={**diary_input, "target_date": "2026-11-30"})).status_code == 422
                        assert (await client.post(base + "/site-diary", json={**diary_input, "worker_name": "  "})).status_code == 422
                        event = await db.scalar(select(AuditEvent).where(AuditEvent.action == "site_diary_updated", AuditEvent.project_id == project.id, AuditEvent.entity_id == diary_response.json()["id"]))
                        assert event.details["before"]["work_completed"] == "Foundation work"
                        assert event.details["after"]["work_completed"] == "Updated work"
                        original_permissions = actor.global_permissions
                        actor.global_permissions = {**original_permissions, "overview": {"access": "allow", "read": {"export_report": True}, "write": {"mode": "partial", "actions": {}}}}
                        await db.commit()
                        assert (await client.put(base + "/site-diary/" + diary_id, json={**updated_diary, "expected_version": 2})).status_code == 403
                        assert (await client.patch(status_path, json={"status": "Completed", "expected_version": 3})).status_code == 403
                        actor.global_permissions = original_permissions
                        await db.commit()
                        diary_profile = {"access": "allow", "read": {"export_report": True}, "write": {"mode": "all", "actions": {}}}
                        blocked_profile = {"access": "block", "read": {"export_report": False}, "write": {"mode": "partial", "actions": {}}}
                        actor.global_permissions = {**original_permissions, "overview": blocked_profile, "site_diary": diary_profile}
                        await db.commit()
                        assert (await client.get(base + "/dashboard")).status_code == 403
                        assert (await client.get(base + "/site-diary")).status_code == 200
                        assert (await client.patch(status_path, json={"status": "Completed", "expected_version": 3})).status_code == 200
                        assert (await client.post(base + "/activities", json={"module": "site_diary", "activity": "export"})).status_code == 204
                        actor.global_permissions = {**original_permissions, "site_diary": blocked_profile}
                        await db.commit()
                        assert (await client.get(base + "/dashboard")).status_code == 200
                        assert (await client.get(base + "/site-diary")).status_code == 403
                        actor.global_permissions = original_permissions
                        await db.commit()
                        document = await client.post(base + "/documents/register", data={"category": "agreement", "comment": "Signed"}, files={"document": ("agreement.pdf", b"%PDF-test", "application/pdf")})
                        assert document.status_code == 201, document.text
                        documents = await client.get(base + "/documents")
                        assert documents.status_code == 200 and documents.json()["items"][0]["category"] == "agreement"
                        assert (await client.get(f"/api/v1/projects/{projects[1].id}/documents/{document.json()['id']}/file")).status_code == 404

                        async def archive(archived=True, version=None, expected=200):
                            response = await client.patch(base + "/archive", json={"archived": archived, "reason": "Reviewed for storage", "expected_version": version or project.version})
                            assert response.status_code == expected, response.text
                            return response

                        async def approve():
                            data = (await client.get("/api/v1/company-cashbook")).json()
                            row = next(p for p in data["projects"] if p["id"] == str(project.id))
                            result = await client.post("/api/v1/company-cashbook/result-approvals", json={"request_id": str(uuid4()), "project_id": str(project.id), "as_of": date.today().isoformat(), "fingerprint": row["calculated"]["fingerprint"], "note": "Reviewed projection"})
                            assert result.status_code == 201, result.text

                        # Server pagination and totals work beyond the old first-100 boundary.
                        first = (await client.get("/api/v1/me/projects", params={"scope": "current", "page_size": 100})).json()
                        second = (await client.get("/api/v1/me/projects", params={"scope": "current", "page_size": 100, "page": 2})).json()
                        assert first["total"] == 131 and len(first["items"]) == 100
                        assert len(second["items"]) == 31 and first["status_counts"]["Completed"] == 131
                        response = await archive(expected=409)
                        assert "Approve the projected" in response.text
                        await approve()

                        # Outstanding billing must block, even with unallocated receipts elsewhere.
                        bill = BillingEntry(project_id=project.id, application_number="TEST", description="Bill", submitted_date=date.today(), amount=50, status="Submitted")
                        db.add(bill)
                        await db.commit()
                        assert "Outstanding client billing" in (await archive(expected=409)).text
                        db.add(CashReceipt(project_id=project.id, billing_entry_id=bill.id, received_date=date.today(), amount=50, payment_method="Cash", recorded_by_id=actor.id))
                        await db.commit()

                        worker = LaborWorker(project_id=project.id, name="Worker", trade="Test", active=True)
                        db.add(worker)
                        await db.flush()
                        db.add(LaborWorkEntry(project_id=project.id, worker_id=worker.id, work_date=date.today(), description="Work", quantity=1, unit="day", rate=10, recorded_by_id=actor.id))
                        await db.commit()
                        assert "Outstanding worker payments" in (await archive(expected=409)).text
                        wage_payment = LaborWagePayment(project_id=project.id, worker_id=worker.id, payment_date=date.today(), amount=10, payment_mode="Cash", recorded_by_id=actor.id)
                        db.add(wage_payment)
                        await db.commit()
                        evidence_path = f"/payment-evidence/worker/{wage_payment.id}"
                        evidence = await client.post(base + evidence_path, files={"document": ("receipt.pdf", b"%PDF-test", "application/pdf")})
                        assert evidence.status_code == 201, evidence.text
                        assert len((await client.get(base + evidence_path)).json()["items"]) == 1
                        download = await client.get(base + evidence_path + "/content/" + evidence.json()["id"])
                        assert download.status_code == 200 and download.content == b"%PDF-test"
                        assert (await client.get(f"/api/v1/projects/{projects[1].id}" + evidence_path)).status_code == 404
                        restricted = {**actor.global_permissions, "labor": {"access": "allow", "read": {"export_report": False}, "write": {"mode": "partial", "actions": {}}}}
                        original_permissions = actor.global_permissions
                        actor.global_permissions = restricted
                        await db.commit()
                        assert (await client.get(base + evidence_path)).status_code == 200
                        assert (await client.post(base + evidence_path, files={"document": ("receipt.pdf", b"%PDF-test", "application/pdf")})).status_code == 403
                        actor.global_permissions = original_permissions
                        await db.commit()
                        assert "out of date" in (await archive(expected=409)).text
                        await approve()

                        for status in ["Planning", "Active", "On Hold"]:
                            project.status = status
                            await db.commit()
                            assert "Only Completed or Cancelled" in (await archive(expected=409)).text
                        project.status = "Completed"
                        await db.commit()
                        before = (await client.get("/api/v1/company-cashbook")).json()["project_totals"]
                        version = project.version
                        archived_response = (await archive()).json()
                        assert archived_response["archived_by_username"] == "archive-test"
                        assert project.archived_at is not None and project.status == "Completed"
                        assert (await client.get("/api/v1/company-cashbook")).json()["project_totals"] == before
                        assert (await client.get("/api/v1/me/projects")).json()["total"] == 130
                        archived = (await client.get("/api/v1/me/projects?scope=archived")).json()
                        assert archived["total"] == 1 and archived["items"][0]["id"] == str(project.id)
                        assert archived["items"][0]["archived_by_username"] == "archive-test"
                        assert (await client.get(base)).json()["archived_by_username"] == "archive-test"
                        assert (await client.get(base + "/dashboard")).status_code == 200

                        # Business writes blocked in every project module, but visits/report requests still work.
                        for path in ["/documents", "/documents/register", "/site-diary", evidence_path, "/cash-receipts", "/progress-billings", "/purchase-orders", "/inventory/transactions", "/labor/workers", "/labor/contracts", "/timecards"]:
                            response = await client.post(base + path, json={})
                            assert response.status_code == 409, (path, response.text)
                            assert "archived" in response.text
                        assert (await client.put(base + "/site-diary/" + diary_id, json={**updated_diary, "expected_version": 2})).status_code == 409
                        assert (await client.patch(status_path, json={"status": "Completed", "expected_version": 3})).status_code == 409
                        assert (await client.post(base + "/activities", json={"module": "overview", "activity": "export"})).status_code == 204
                        transfer = await client.post("/api/v1/company-cashbook/entries", json={"request_id": str(uuid4()), "transaction_date": date.today().isoformat(), "kind": "project_funding", "category": "Project transfer", "amount": "1", "party": "Test", "description": "Transfer", "account": "Bank", "payment_mode": "Cash", "project_id": str(project.id)})
                        assert transfer.status_code == 409, transfer.text
                        await archive(False, version=version, expected=409)
                        await archive(False)
                        assert project.archived_at is None and project.status == "Completed"

                        # One combined action, including Global profile and project override.
                        blocked = {"access": "allow", "read": {"export_report": True}, "write": {"mode": "partial", "actions": {"update_status": True}}}
                        actor.global_permissions = {"overview": blocked}
                        await db.commit()
                        await archive(expected=403)
                        grant = {**blocked, "write": {"mode": "partial", "actions": {"archive_project": True}}}
                        actor.global_permissions = {"overview": grant}
                        await db.commit()
                        await archive()
                        link = ProjectMembership(project_id=project.id, user_id=actor.id, permissions={"overview": blocked})
                        db.add(link)
                        await db.commit()
                        await archive(False, expected=403)
                        link.permissions = {"overview": grant}
                        actor.global_access = False
                        await db.commit()
                        await archive(False)
                        events = list((await db.scalars(select(AuditEvent).where(AuditEvent.project_id == project.id, AuditEvent.action.in_(["project_archived", "project_unarchived"])))).all())
                        assert len(events) == 4 and all(event.details["reason"] and "after" in event.details for event in events)
                        blocked_events = list((await db.scalars(select(AuditEvent).where(AuditEvent.project_id == project.id, AuditEvent.action == "project_archive_blocked"))).all())
                        assert blocked_events and all(event.details["reason"] and event.details["blockers"] for event in blocked_events)
                        actor.global_access = True
                        await db.commit()
                        log = (await client.get(base + "/audit-log?search=Archive%20request%20blocked")).json()
                        assert log["total"] == len(blocked_events) and log["items"][0]["activity"] == "Archive request blocked"
                        log = (await client.get(base + "/audit-log?search=UnArchived%20project")).json()
                        assert log["total"] == 2 and log["items"][0]["activity"] == "UnArchived project"
            finally:
                app.dependency_overrides.clear()
                app.dependency_overrides.update(overrides)
                await transaction.rollback()
    finally:
        await engine.dispose()
