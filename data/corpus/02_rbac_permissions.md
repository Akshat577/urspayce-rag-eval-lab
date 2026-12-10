---
doc_id: 02_rbac_permissions
title: Role-Based Access Control (RBAC) Matrix
category: auth
version: v3.0
effective_date: 2026-01-15
---

# Role-Based Access Control (RBAC) Matrix

Meridian enforces five workspace-level roles: `Owner`, `Admin`, `Editor`, `Viewer`, and `BillingManager`.

## Standard Capabilities
- **Owner**: Full administrative control, billing transfer, workspace deletion, KMS key binding, and security overrides.
- **Admin**: User provisioning, project creation, webhook management, and audit log viewing. Cannot delete the workspace or change the primary Owner.
- **Editor**: Create, edit, and comment on documents, boards, and shared sheets. Cannot invite external domains unless allowed by Admin policy.
- **Viewer**: Read-only access to assigned spaces; can export PDF snapshots of individual pages.
- **BillingManager**: Access to invoices, seat counts, payment methods, and usage dashboards only; no content access.

## External Guest Collaborators and Export Rule
External Guest Collaborators are scoped to single folders and inherit Viewer-level permissions by default. Guests cannot run bulk CSV or JSON workspace exports.
However, as an explicit security exception, External Guest Collaborators *can* export folder-level CSV reports if an Owner enables the workspace flag `workspace.export_guest_override` in Security Settings (available on Enterprise only).
