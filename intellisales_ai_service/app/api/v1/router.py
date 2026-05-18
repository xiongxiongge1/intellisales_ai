from fastapi import APIRouter

from app.api.v1 import (
    ai_entry,
    assistant,
    crm_contact_workflow,
    crm_customer_write,
    crm_followup_workflow,
    crm_lead_assignment_workflow,
    crm_lead_transition_workflow,
    crm_lead_workflow,
    crm_query,
    crm_workflow,
    health,
    java_crm_auth,
    java_crm_leads,
    java_crm_metadata,
)

api_router = APIRouter()
api_router.include_router(health.router, tags=["health"])
api_router.include_router(ai_entry.router, prefix="/ai-entry", tags=["ai-entry"])
api_router.include_router(assistant.router, prefix="/assistant", tags=["assistant"])
api_router.include_router(crm_query.router, prefix="/assistant", tags=["assistant-query"])
api_router.include_router(crm_workflow.router, prefix="/assistant", tags=["assistant-workflow"])
api_router.include_router(
    crm_customer_write.router,
    prefix="/assistant",
    tags=["assistant-workflow"],
)
api_router.include_router(
    crm_contact_workflow.router,
    prefix="/assistant",
    tags=["assistant-workflow"],
)
api_router.include_router(
    crm_lead_workflow.router,
    prefix="/assistant",
    tags=["assistant-workflow"],
)
api_router.include_router(
    crm_lead_assignment_workflow.router,
    prefix="/assistant",
    tags=["assistant-workflow"],
)
api_router.include_router(
    crm_lead_transition_workflow.router,
    prefix="/assistant",
    tags=["assistant-workflow"],
)
api_router.include_router(
    crm_followup_workflow.router,
    prefix="/assistant",
    tags=["assistant-workflow"],
)
api_router.include_router(
    java_crm_auth.router,
    prefix="/java-crm",
    tags=["java-crm-auth"],
)
api_router.include_router(
    java_crm_leads.router,
    prefix="/java-crm",
    tags=["java-crm-leads"],
)
api_router.include_router(
    java_crm_metadata.router,
    prefix="/java-crm",
    tags=["java-crm-metadata"],
)
