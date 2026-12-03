import asyncio
from io import BytesIO
from decimal import Decimal
from unittest.mock import AsyncMock, MagicMock, patch
from uuid import uuid4

import pytest
from fastapi import HTTPException
from starlette.datastructures import FormData, Headers, UploadFile

from app.api.routes.projects import create_project, download_project_document, read_plan_document, upload_project_document, upload_register_document
from app.models import Contract, Project, ProjectDocument, ProjectValueHistory, User


@pytest.mark.parametrize(("filename", "content_type", "content"), [
    ("plan.png", "image/png", b"\x89PNG\r\n\x1a\nexample"),
    ("plan.jpg", "image/jpeg", b"\xff\xd8\xffexample"),
    ("plan.gif", "image/gif", b"GIF89aexample"),
    ("plan.webp", "image/webp", b"RIFFexampleWEBP"),
    ("plan.heic", "image/heic", b"heic example"),
    ("plan.svg", "image/svg+xml", b"<svg xmlns='http://www.w3.org/2000/svg'></svg>"),
    ("plan.pdf", "application/pdf", b"%PDF-test"),
    ("plan.docx", "application/vnd.openxmlformats-officedocument.wordprocessingml.document", b"PK\x03\x04example"),
])
def test_plan_document_accepts_images_and_existing_formats(filename, content_type, content):
    document = UploadFile(BytesIO(content), filename=filename, headers=Headers({"content-type": content_type}))
    saved_name, _, saved_type, saved_content = asyncio.run(read_plan_document(document))
    assert (saved_name, saved_type, saved_content) == (filename, content_type, content)


@pytest.mark.parametrize(("filename", "content_type", "content"), [
    ("plan.exe", "image/png", b"not an image"),
    ("plan.png", "image/png", b"not a PNG"),
    ("plan.pdf", "image/gif", b"GIF89aexample"),
    ("plan.gif", "image/gif", b""),
])
def test_plan_document_rejects_invalid_files(filename, content_type, content):
    document = UploadFile(BytesIO(content), filename=filename, headers=Headers({"content-type": content_type}))
    with pytest.raises(HTTPException):
        asyncio.run(read_plan_document(document))


@pytest.mark.parametrize(("filename", "content_type", "content"), [
    ("plan.gif", "image/gif", b"GIF89aexample"),
    ("plan.webp", "image/webp", b"RIFFexampleWEBP"),
])
def test_revised_plan_upload_stores_other_image_formats(tmp_path, filename, content_type, content):
    request = MagicMock()
    request.form = AsyncMock(return_value=FormData({"plan_document": UploadFile(BytesIO(content), filename=filename, headers=Headers({"content-type": content_type})), "current_value": "0", "new_estimate": "0"}))
    db = MagicMock()
    db.flush = AsyncMock()
    db.commit = AsyncMock()
    db.rollback = AsyncMock()
    db.scalars = AsyncMock(return_value=MagicMock(all=MagicMock(return_value=[])))
    with patch("app.api.routes.projects.settings") as settings, patch("app.api.routes.projects.add_audit", new_callable=AsyncMock):
        settings.upload_directory = tmp_path
        settings.upload_max_bytes = 10 * 1024 * 1024
        result = asyncio.run(upload_project_document(request, Project(id=uuid4(), status="Active"), User(id=uuid4()), db))
    assert result["filename"] == filename
    stored = [call.args[0] for call in db.add.call_args_list if isinstance(call.args[0], ProjectDocument)]
    assert len(stored) == 1 and stored[0].content_type == content_type
    assert next(tmp_path.iterdir()).read_bytes() == content


def test_initial_plan_upload_stores_webp(tmp_path):
    form = {"name": "New site", "location": "Test", "baseline_budget": "100", "contract_value": "200", "start_date": "2026-01-01", "plan_document": UploadFile(BytesIO(b"RIFFexampleWEBP"), filename="plan.webp", headers=Headers({"content-type": "image/webp"}))}
    request = MagicMock(form=AsyncMock(return_value=form))
    db = MagicMock()
    async def flush():
        db.add.call_args_list[0].args[0].id = uuid4()
    db.flush = AsyncMock(side_effect=flush)
    db.commit = AsyncMock()
    db.rollback = AsyncMock()
    db.refresh = AsyncMock()
    with patch("app.api.routes.projects.settings") as settings, patch("app.api.routes.projects.add_audit", new_callable=AsyncMock), patch("app.api.routes.projects.project_dto", return_value={}):
        settings.upload_directory = tmp_path
        settings.upload_max_bytes = 10 * 1024 * 1024
        result = asyncio.run(create_project(request, User(id=uuid4(), global_access=True), db))
    assert result["initial_document_uploaded"]
    stored = [call.args[0] for call in db.add.call_args_list if isinstance(call.args[0], ProjectDocument)]
    assert len(stored) == 1 and stored[0].content_type == "image/webp"
    assert next(tmp_path.iterdir()).read_bytes() == b"RIFFexampleWEBP"


def test_image_plan_download_is_an_attachment_without_sniffing(tmp_path):
    (tmp_path / "stored.svg").write_bytes(b"<svg></svg>")
    document = ProjectDocument(storage_name="stored.svg", filename="plan.svg", content_type="image/svg+xml")
    db = MagicMock(scalar=AsyncMock(return_value=document))
    with patch("app.api.routes.projects.settings") as settings:
        settings.upload_directory = tmp_path
        response = asyncio.run(download_project_document(uuid4(), Project(id=uuid4()), User(id=uuid4()), db))
    assert response.media_type == "application/octet-stream"
    assert response.headers["content-disposition"].startswith("attachment;")
    assert response.headers["x-content-type-options"] == "nosniff"


@pytest.mark.parametrize("status", ["Planning", "Active", "On Hold", "Completed", "Cancelled"])
def test_plan_upload_status_and_storage(tmp_path, status):
    request = MagicMock()
    request.form = AsyncMock(return_value=FormData({"plan_document": UploadFile(BytesIO(b"%PDF-test"), filename="plan.pdf", headers=Headers({"content-type": "application/pdf"})), "plan_comment": "Revised plan", "current_value": "0", "new_estimate": "100"}))
    db = MagicMock()
    db.flush = AsyncMock()
    db.commit = AsyncMock()
    db.rollback = AsyncMock()
    db.scalars = AsyncMock(return_value=MagicMock(all=MagicMock(return_value=[])))
    with patch("app.api.routes.projects.settings") as settings, patch("app.api.routes.projects.add_audit", new_callable=AsyncMock):
        settings.upload_directory = tmp_path
        settings.upload_max_bytes = 10 * 1024 * 1024
        if status in {"Completed", "Cancelled"}:
            with pytest.raises(HTTPException) as error:
                asyncio.run(upload_project_document(request, Project(id=uuid4(), status=status), User(id=uuid4()), db))
            assert error.value.status_code == 409
            db.add.assert_not_called()
        else:
            result = asyncio.run(upload_project_document(request, Project(id=uuid4(), status=status), User(id=uuid4()), db))
            assert result["filename"] == "plan.pdf"
            assert result["comment"] == "Revised plan"
            history = [call.args[0] for call in db.add.call_args_list if isinstance(call.args[0], ProjectValueHistory)]
            assert len(history) == 1
            assert history[0].previous_value == Decimal("0")
            assert history[0].new_value == Decimal("100")
            assert next(tmp_path.iterdir()).read_bytes() == b"%PDF-test"
            db.commit.assert_awaited_once()


def test_failed_plan_upload_removes_file(tmp_path):
    request = MagicMock()
    request.form = AsyncMock(return_value=FormData({"plan_document": UploadFile(BytesIO(b"%PDF-test"), filename="plan.pdf"), "current_value": "0", "new_estimate": "100"}))
    db = MagicMock()
    db.flush = AsyncMock(side_effect=RuntimeError("Database failure"))
    db.rollback = AsyncMock()
    db.scalars = AsyncMock(return_value=MagicMock(all=MagicMock(return_value=[])))
    with patch("app.api.routes.projects.settings") as settings:
        settings.upload_directory = tmp_path
        settings.upload_max_bytes = 10 * 1024 * 1024
        with pytest.raises(RuntimeError):
            asyncio.run(upload_project_document(request, Project(id=uuid4(), status="Active"), User(id=uuid4()), db))
        assert not list(tmp_path.iterdir())
        db.rollback.assert_awaited_once()


def test_register_upload_does_not_change_contract(tmp_path):
    request = MagicMock()
    request.form = AsyncMock(return_value=FormData({"document": UploadFile(BytesIO(b"%PDF-test"), filename="agreement.pdf"), "category": "agreement", "comment": "Signed"}))
    db = MagicMock()
    db.flush = AsyncMock()
    db.commit = AsyncMock()
    db.rollback = AsyncMock()
    with patch("app.api.routes.projects.settings") as settings, patch("app.api.routes.projects.add_audit", new_callable=AsyncMock):
        settings.upload_directory = tmp_path
        settings.upload_max_bytes = 10 * 1024 * 1024
        result = asyncio.run(upload_register_document(request, Project(id=uuid4(), status="Active"), User(id=uuid4()), db))
    assert result["category"] == "agreement"
    assert isinstance(db.add.call_args.args[0], ProjectDocument)
    assert db.add.call_count == 1
    assert next(tmp_path.iterdir()).read_bytes() == b"%PDF-test"
    db.commit.assert_awaited_once()


def test_register_upload_requires_comment():
    request = MagicMock()
    request.form = AsyncMock(return_value=FormData({"document": UploadFile(BytesIO(b"%PDF-test"), filename="agreement.pdf"), "category": "agreement", "comment": "  "}))
    db = MagicMock()
    with pytest.raises(HTTPException) as error:
        asyncio.run(upload_register_document(request, Project(id=uuid4(), status="Active"), User(id=uuid4()), db))
    assert error.value.status_code == 422
    db.add.assert_not_called()


@pytest.mark.parametrize("estimate", ["", "-1", "NaN", "Infinity", "10.001"])
def test_invalid_estimate_rejected_before_storage(tmp_path, estimate):
    request = MagicMock()
    request.form = AsyncMock(return_value=FormData({"current_value": "0", "new_estimate": estimate}))
    db = MagicMock()
    with pytest.raises(HTTPException) as error:
        asyncio.run(upload_project_document(request, Project(id=uuid4(), status="Active"), User(id=uuid4()), db))
    assert error.value.status_code == 422
    db.add.assert_not_called()
    assert not list(tmp_path.iterdir())


@pytest.mark.parametrize("expected,estimate", [("100", "125"), ("100", "100"), ("90", "125")])
def test_existing_project_estimate_and_stale_value(tmp_path, expected, estimate):
    request = MagicMock()
    request.form = AsyncMock(return_value=FormData({"plan_document": UploadFile(BytesIO(b"%PDF-test"), filename="plan.pdf"), "current_value": expected, "new_estimate": estimate}))
    contract = Contract(original_value=Decimal("100"), version=1)
    db = MagicMock()
    db.scalars = AsyncMock(return_value=MagicMock(all=MagicMock(return_value=[contract])))
    db.flush = AsyncMock()
    db.commit = AsyncMock()
    db.rollback = AsyncMock()
    with patch("app.api.routes.projects.settings") as settings, patch("app.api.routes.projects.add_audit", new_callable=AsyncMock):
        settings.upload_directory = tmp_path
        settings.upload_max_bytes = 10 * 1024 * 1024
        if expected != "100":
            with pytest.raises(HTTPException) as error:
                asyncio.run(upload_project_document(request, Project(id=uuid4(), status="Active"), User(id=uuid4()), db))
            assert error.value.status_code == 409
            assert contract.original_value == Decimal("100")
            assert not list(tmp_path.iterdir())
        else:
            asyncio.run(upload_project_document(request, Project(id=uuid4(), status="Active"), User(id=uuid4()), db))
            assert contract.original_value == Decimal(estimate)
            history = [call.args[0] for call in db.add.call_args_list if isinstance(call.args[0], ProjectValueHistory)]
            assert len(history) == 1
            assert history[0].previous_value == Decimal(expected)
            assert history[0].new_value == Decimal(estimate)
            db.commit.assert_awaited_once()