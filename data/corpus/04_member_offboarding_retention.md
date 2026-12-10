---
doc_id: 04_member_offboarding_retention
title: Member Offboarding and Account Retention Window
category: governance
version: v3.0
effective_date: 2026-01-15
---

# Member Offboarding and Account Retention Window

When a workspace administrator removes or suspends a member, Meridian initiates a deterministic two-stage lifecycle rather than immediate destructive deletion.

## Member Offboarding Retention Window
- Removed accounts enter a **30-day soft-delete retention window**. During this 30-day period, the user's private drafts, folder ownership metadata, and unassigned tasks remain recoverable by an Admin and do not consume a paid license seat.
- After day 30, personal scratch spaces are purged permanently, while shared workspace artifacts are reassigned automatically to the user's department manager (or the workspace Owner if none is set).
- Immutable audit trail entries referencing the departed member's `user_id` remain preserved for **90 days** on Pro and **7 years** on Enterprise compliance tiers.
