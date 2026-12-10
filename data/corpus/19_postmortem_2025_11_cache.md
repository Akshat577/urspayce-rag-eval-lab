---
doc_id: 19_postmortem_2025_11_cache
title: Incident Postmortem INC-2025-114 — Stale RBAC Cache Split-Brain
category: postmortem
version: v2.1
effective_date: 2025-11-18
---

# Incident Postmortem INC-2025-114 — Stale RBAC Cache Split-Brain

**Date**: November 14, 2025  
**Duration**: 38 minutes (14:12–14:50 UTC)  
**Severity**: SEV-1

## Summary and Root Cause
During an Availability Zone network brownout in `us-east-1`, the Redis permissions cache experienced a split-brain election. Because `cluster-node-timeout` was misconfigured to **2000ms** instead of the recommended **5000ms**, two minority shards continued serving stale role-permission entries for **38 minutes**, delaying role downgrades from taking effect immediately.

## Corrective Actions
1. Raised `cluster-node-timeout` to `5000ms` and enabled `min-replicas-to-write 2`.
2. Added a fail-closed check on `Owner` and `Admin` role revocations that bypasses Redis cache and reads primary Postgres directly.
