---
doc_id: 22_runbook_tenant_export
title: Runbook — Full Workspace GDPR Export Workflow
category: runbook
version: v3.0
effective_date: 2026-01-15
---

# Runbook — Full Workspace GDPR Export Workflow

Workspace Owners can trigger an encrypted full-tenant export via the Admin Console or `POST /v3/exports`.

## Execution Limits and Artifact Handling
- Each workspace is limited to **3 concurrent export jobs**; submitting a fourth returns HTTP `429` with `ERR_WS_4291`.
- Exports are packaged as AES-256 encrypted ZIP archives wrapped with a KMS envelope key and include Markdown documents, JSON task metadata, and audit logs.
- Generated pre-signed download links expire strictly after **48 hours** and require an active Owner session to fetch.
