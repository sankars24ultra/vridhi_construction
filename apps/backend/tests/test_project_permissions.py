from types import SimpleNamespace

from app.security import project_permission_profiles, project_write_action


def test_write_action_mapping_covers_requested_module_actions():
    assert project_write_action("overview", "PATCH", "/api/v1/projects/id/status") == "update_status"
    assert project_write_action("overview", "POST", "/api/v1/projects/id/documents") == "upload_plan_document"
    assert project_write_action("overview", "POST", "/api/v1/projects/id/documents/register") == "upload_plan_document"
    assert project_write_action("overview", "POST", "/api/v1/projects/id/site-diary") == "add_site_diary"
    assert project_write_action("overview", "PUT", "/api/v1/projects/id/site-diary/entry") == "add_site_diary"
    assert project_write_action("overview", "PATCH", "/api/v1/projects/id/site-diary/entry/status") == "add_site_diary"
    assert project_write_action("procurement", "POST", "/api/v1/projects/id/payment-evidence/vendor/id") == "attach_payment_evidence"
    assert project_write_action("labor", "POST", "/api/v1/projects/id/payment-evidence/worker/id") == "attach_payment_evidence"
    assert project_write_action("procurement", "POST", "/api/v1/projects/id/purchase-orders") == "new_purchase_order"
    assert project_write_action("procurement", "PATCH", "/api/v1/projects/id/purchase-orders/po") == "new_purchase_order"
    assert project_write_action("procurement", "POST", "/api/v1/projects/id/purchase-orders/po/payments") == "add_payment"
    assert project_write_action("inventory", "POST", "/api/v1/projects/id/inventory/transactions", {"transaction_type": "receipt"}) == "receive_stock"
    assert project_write_action("inventory", "POST", "/api/v1/projects/id/inventory/transactions", {"transaction_type": "issue"}) == "use_stock"
    assert project_write_action("cashflow", "POST", "/api/v1/projects/id/cash-receipts") == "record_receipt"
    assert project_write_action("labor", "POST", "/api/v1/projects/id/labor/workers") == "add_worker"
    assert project_write_action("labor", "PUT", "/api/v1/projects/id/labor/workers/worker") == "edit_worker"
    assert project_write_action("users", "POST", "/api/v1/users") == "add_user"


def test_write_action_mapping_fails_closed_for_unlisted_action():
    assert project_write_action("overview", "POST", "/api/v1/projects/id/unlisted-action") is None
    assert project_write_action("handover", "POST", "/api/v1/projects/id/handover/checklist") == "manage_handover"
    assert project_write_action("handover", "DELETE", "/api/v1/projects/id/handover/checklist/id") is None


def test_handover_global_permission_respects_project_overrides():
    allow = {"access": "allow", "write": {"mode": "all"}}
    block = {"access": "block", "write": {"mode": "partial"}}
    user = SimpleNamespace(global_access=True, global_permissions={"handover": allow})
    assert project_permission_profiles(user, SimpleNamespace(permissions={"handover": None}))["handover"] == allow
    assert project_permission_profiles(user, SimpleNamespace(permissions={"handover": block}))["handover"] == block
    assert "handover" not in project_permission_profiles(SimpleNamespace(global_access=False, global_permissions={}), None)


def test_diary_permission_inherits_legacy_overview_and_respects_explicit_block():
    allow = {"access": "allow", "read": {"export_report": True}, "write": {"mode": "all", "actions": {}}}
    block = {"access": "block", "read": {"export_report": False}, "write": {"mode": "partial", "actions": {}}}
    legacy = SimpleNamespace(global_access=True, global_permissions={"overview": allow})
    assert project_permission_profiles(legacy, None)["site_diary"] == allow
    restricted = SimpleNamespace(global_access=True, global_permissions={"overview": allow, "site_diary": block})
    assert project_permission_profiles(restricted, SimpleNamespace(permissions={"overview": allow, "site_diary": None}))["site_diary"] == block
    assert project_permission_profiles(legacy, SimpleNamespace(permissions={"site_diary": block}))["site_diary"] == block