---
doc_id: 21_runbook_key_rotation
title: Runbook — Signing Key Rotation with Dual-Key Overlap
category: runbook
version: v3.0
effective_date: 2026-01-15
---

# Runbook — Signing Key Rotation with Dual-Key Overlap

Meridian rotates webhook HMAC secrets and JWT Ed25519 signing keys quarterly using a zero-downtime dual-key overlap window.

## Procedure
1. Initiate rotation using `meridian-cli keys rotate --overlap 72h`, which publishes the new public key (`kid_next`) to the JWKS endpoint while keeping the previous key (`kid_curr`) active.
2. During the **72-hour overlap window**, newly issued tokens are signed with `kid_next`, while verification accepts both `kid_curr` and `kid_next`.
3. Confirm via the `auth.jwks.key_usage` metric that traffic using `kid_curr` has dropped to zero before running `meridian-cli keys retire --kid kid_curr`.
