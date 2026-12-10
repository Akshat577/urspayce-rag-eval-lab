---
doc_id: 16_data_residency_gdpr
title: Data Residency Regions and Cross-Region Migration
category: compliance
version: v3.0
effective_date: 2026-01-15
---

# Data Residency Regions and Cross-Region Migration

Meridian hosts primary workspace databases, attachment object stores, and search indexes in two isolated regions:
- **US-East (`us-east-1`)**: Virginia, USA.
- **EU-Central (`eu-central-1`)**: Frankfurt, Germany (GDPR-pinned storage and EU-only inference routing).

## Cross-Region Migration Constraints
Workspaces cannot migrate live between `us-east-1` and `eu-central-1`. Migration requires opening an Enterprise support request and scheduling a **minimum 4-hour maintenance window** during which the workspace is placed in read-only mode. All active outbound webhooks and SCIM sync jobs must be paused prior to cutover.
