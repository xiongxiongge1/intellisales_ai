from app.agent.playbook_loader import load_playbook


def test_load_create_lead_pool_playbook() -> None:
    playbook = load_playbook("create_lead_pool")

    assert playbook.operation == "create_lead_pool"
    assert playbook.crm_endpoint.method == "POST"
    assert playbook.crm_endpoint.path == "/admin/crmleadspool"
    assert playbook.write_requires_confirmation is True

    metadata_by_field = {item.field: item for item in playbook.metadata_dependencies}
    assert metadata_by_field["type"].tool == "list_lead_types"
    assert metadata_by_field["source"].args == {"paramId": "thread_origin"}
    assert metadata_by_field["level"].args == {"paramId": "crm_leads_level"}
    assert metadata_by_field["busiType"].args == {"paramId": "crm_leads_busi_type"}
    assert metadata_by_field["busiLine"].args == {"paramId": "crm_leads_busi_line"}
    assert metadata_by_field["theirPool"].tool == "list_lead_pools"
    assert metadata_by_field["leadsTheirGroup"].tool == "list_org_departments"

    required_fields = {field.name for field in playbook.required_fields}
    assert {
        "name",
        "company",
        "type",
        "source",
        "level",
        "busiType",
        "busiLine",
        "theirPool",
        "leadsTheirGroup",
        "leadsOrg",
    }.issubset(required_fields)

    step_names = [step.name for step in playbook.steps]
    assert step_names[-2:] == ["wait_user_confirm", "submit_to_crm"]
    assert playbook.field_mapping["metadataVersion"] == "__metadata_version__"


def test_load_create_followup_record_playbook() -> None:
    playbook = load_playbook("create_followup_record")

    assert playbook.operation == "create_followup_record"
    assert playbook.crm_endpoint.method == "POST"
    assert playbook.crm_endpoint.path == "/admin/ui/button/handler"
    assert playbook.write_requires_confirmation is True

    metadata_by_field = {item.field: item for item in playbook.metadata_dependencies}
    assert metadata_by_field["state"].tool == "search_common_api"
    assert metadata_by_field["state"].args == {
        "busiUnitId": "7b11c17da3903709bfe83e10e161ca77"
    }
    assert metadata_by_field["relationType"].args == {"paramId": "crm_relation_type"}
    assert metadata_by_field["businessType"].args == {"paramId": "crm_business_type"}

    required_fields = {field.name for field in playbook.required_fields}
    assert {
        "customerId",
        "customerName",
        "followupContent",
        "followupTime",
        "relationType",
        "businessType",
        "state",
        "ownerId",
        "ownerName",
    }.issubset(required_fields)

    step_names = [step.name for step in playbook.steps]
    assert step_names[-2:] == ["wait_user_confirm", "submit_to_crm"]
    assert playbook.field_mapping["metadataVersion"] == "__metadata_version__"


def test_load_transition_lead_playbook() -> None:
    playbook = load_playbook("transition_lead")

    assert playbook.operation == "transition_lead"
    assert playbook.display_name == "线索转客户联系人"
    assert playbook.crm_endpoint.method == "POST"
    assert playbook.crm_endpoint.path == "/assistant/workflow/lead/transition/confirm"
    assert playbook.write_requires_confirmation is True
    assert playbook.metadata_dependencies == []
    assert playbook.conditional_required_fields == []

    required_fields = {field.name for field in playbook.required_fields}
    assert {
        "leadId",
        "company",
        "contactsName",
        "phone",
        "contactsType",
    }.issubset(required_fields)

    step_names = [step.name for step in playbook.steps]
    assert step_names == [
        "understand_context",
        "resolve_lead",
        "load_lead_detail",
        "check_conversion_status",
        "apply_customer_contact_defaults",
        "validate_customer_contact_fields",
        "check_similar_entities",
        "build_preview",
        "wait_user_confirm",
        "submit_to_crm",
    ]

    assert playbook.field_mapping["leadId"] == "leadId"
    assert playbook.field_mapping["conversionTarget"] == "conversionTarget"
    assert playbook.field_mapping["contactsName"] == "contactsName"
    assert playbook.field_mapping["phone"] == "phone"
    assert playbook.field_mapping["contactsType"] == "contactsType"
    assert playbook.field_mapping["metadataVersion"] == "__metadata_version__"
    assert "Agent 不自动领取线索。" in playbook.safety_rules
