from app.agent.playbook_loader import load_playbook


def test_load_claim_lead_playbook() -> None:
    playbook = load_playbook("claim_lead")

    assert playbook.operation == "claim_lead"
    assert playbook.display_name == "领取线索"
    assert playbook.crm_endpoint.method == "POST"
    assert playbook.crm_endpoint.path == "/assistant/workflow/lead/claim/confirm"
    assert playbook.write_requires_confirmation is True
    assert playbook.metadata_dependencies == []
    assert playbook.conditional_required_fields == []

    required_fields = {field.name for field in playbook.required_fields}
    assert required_fields == {"leadIds"}

    step_names = [step.name for step in playbook.steps]
    assert step_names == [
        "understand_context",
        "resolve_lead",
        "prepare_claim",
        "build_preview",
        "wait_user_confirm",
        "submit_to_crm",
    ]
    assert playbook.field_mapping["leadIds"] == "leadIds"
    assert "领取请求体必须保持前端形态：线索 ID 数组。" in playbook.safety_rules


def test_load_assign_lead_playbook() -> None:
    playbook = load_playbook("assign_lead")

    assert playbook.operation == "assign_lead"
    assert playbook.display_name == "分配线索"
    assert playbook.crm_endpoint.method == "POST"
    assert playbook.crm_endpoint.path == "/assistant/workflow/lead/assign/confirm"
    assert playbook.write_requires_confirmation is True

    metadata_by_field = {item.field: item for item in playbook.metadata_dependencies}
    assert metadata_by_field["userId"].tool == "list_lead_group_users"
    assert metadata_by_field["userId"].args == {"groupId": "__their_pool__"}
    assert metadata_by_field["userId"].required is True

    required_fields = {field.name for field in playbook.required_fields}
    assert required_fields == {"leadIds", "userId"}

    optional_fields = {field.name for field in playbook.optional_fields}
    assert optional_fields == {"userName"}

    step_names = [step.name for step in playbook.steps]
    assert step_names == [
        "understand_context",
        "resolve_lead",
        "resolve_owner",
        "prepare_assign",
        "build_preview",
        "wait_user_confirm",
        "submit_to_crm",
    ]
    assert playbook.field_mapping["leadIds"] == "leadIds"
    assert playbook.field_mapping["userId"] == "userId"
    assert "分配请求体必须保持前端形态：ids + userId，userName 仅用于展示或兼容。" in playbook.safety_rules
