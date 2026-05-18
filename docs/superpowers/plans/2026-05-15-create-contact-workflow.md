# Create Contact Workflow Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Add a voice-driven create-contact workflow that resolves a CRM customer, prepares a confirmation card with backend metadata options, and submits the confirmed contact to the Java CRM contact API.

**Architecture:** Keep the existing prepare/confirm pattern. `CrmWorkflowService` prepares the contact draft and customer resolution; a new contact workflow service validates the confirmed card, enforces backend option IDs, builds the Java CRM payload, and calls `JavaCrmClient.create_contact`. Frontend support mirrors existing customer/lead/followup confirmation handling.

**Tech Stack:** FastAPI, Pydantic, Redis metadata cache, Java CRM HTTP adapter, pytest, uni-app Vue.

---

## Tasks

- [ ] Add backend schemas and service tests for contact confirmation validation and Java payload mapping.
- [ ] Add Java CRM adapter methods and metadata groups for contact type, title, organization role, and region.
- [ ] Add `/assistant/workflow/contact/create/confirm` API route and route registration.
- [ ] Extend workflow preview so `create_contact` includes required fields, metadata options, customer context, owner, department, and organization defaults.
- [ ] Extend assistant frontend API/client and confirmation flow for `create_contact`.
- [ ] Run focused tests, then broader backend tests that cover the touched workflow.

## Acceptance Criteria

- [ ] “给正西智能新增联系人陈总，手机号 138...” produces a `create_contact` confirmation payload after customer resolution.
- [ ] “给第一条客户新增联系人...” can use existing query context when available.
- [ ] Confirm requires customer, contact type, name, mobile phone, organization role, owner, department, and organization.
- [ ] Confirm calls Java CRM `POST /admin/crmcustomercontacts`.
- [ ] Dropdown/reference values are sourced or validated through backend metadata/current-user defaults, not accepted blindly from LLM labels.
