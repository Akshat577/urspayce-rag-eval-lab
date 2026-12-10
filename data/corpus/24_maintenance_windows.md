---
doc_id: 24_maintenance_windows
title: Scheduled Maintenance Windows and Emergency Patching Policy
category: reliability
version: v3.0
effective_date: 2026-01-15
---

# Scheduled Maintenance Windows and Emergency Patching Policy

Meridian performs routine database schema migrations and infrastructure upgrades with zero downtime whenever possible.

## Windows and Notice Periods
- **Standard Maintenance Window**: Sundays **02:00–04:00 UTC**, announced at least **7 days** in advance on `status.meridian.example` and via status webhooks.
- **Emergency Security Patching**: Critical CVE patches requiring service restarts carry a minimum **2-hour advance notice** before rolling node drains begin.
- Planned maintenance within announced windows does not count toward monthly SLA downtime credit calculations.
