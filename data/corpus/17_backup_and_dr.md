---
doc_id: 17_backup_and_dr
title: Backup, Disaster Recovery, and Point-in-Time Recovery
category: reliability
version: v3.0
effective_date: 2026-01-15
---

# Backup, Disaster Recovery, and Point-in-Time Recovery

Meridian replicates relational metadata synchronously across three availability zones within each region and ships continuous write-ahead logs (WAL) to immutable cross-AZ object storage.

## Recovery Objectives
- **Recovery Point Objective (RPO)**: **15 minutes** across all paid tiers via continuous WAL archiving.
- **Recovery Time Objective (RTO)**: **2 hours** for Enterprise workspaces; **6 hours** for Starter and Pro workspaces.

## Point-in-Time Recovery (PITR) Retention
- **Starter**: 7-day daily snapshot recovery (no sub-hour PITR).
- **Pro**: **14-day** continuous point-in-time recovery.
- **Enterprise**: **35-day** continuous point-in-time recovery.
