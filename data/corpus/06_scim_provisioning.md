---
doc_id: 06_scim_provisioning
title: SCIM 2.0 Directory Provisioning
category: auth
version: v3.0
effective_date: 2026-01-15
---

# SCIM 2.0 Directory Provisioning

Meridian exposes SCIM 2.0 (`/scim/v2/Users` and `/scim/v2/Groups`) for automated lifecycle sync on Enterprise plans.

## Sync Limits and Precedence
- Bulk SCIM `/Bulk` operations are capped at **100 operations per request**; larger payloads return HTTP `413`.
- When a user belongs to multiple IdP groups mapped to different Meridian roles, Meridian applies **highest-privilege precedence** (`Owner` > `Admin` > `Editor` > `Viewer`), except `BillingManager`, which is assigned independently and never inferred from Editor/Viewer groups.
- Deactivating a user via SCIM `active=false` immediately revokes active JWT refresh families within 10 seconds and starts the 30-day offboarding retention timer.
