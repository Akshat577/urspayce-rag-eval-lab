---
doc_id: 14_billing_overages
title: Storage and API Usage Overage Policy
category: billing
version: v3.0
effective_date: 2026-01-15
---

# Storage and API Usage Overage Policy

When a workspace exceeds the base storage or daily API call quotas defined in its pricing tier, Meridian applies predictable overage rules rather than immediate hard cutoffs.

## Storage Overages
- Storage beyond a plan's base allocation is billed at **$0.18 per GB/month**, metered in **10 GB blocks** (rounded up to the next 10 GB block at invoice close).
- Example: A workspace using 25 GB over its base storage allocation is billed for 30 GB (3 blocks × 10 GB × $0.18 = $5.40/month).

## API Call Overages and EU Shield
- Exceeding daily API call limits triggers a **48-hour soft-cap grace alert** sent to Owners and BillingManagers before strict `429` daily throttling activates.
- **Enterprise EU Tenant Shield**: Enterprise workspaces hosted in `eu-central-1` automatically receive an **overage shield up to 15% above base storage and API quotas for 7 days** before overage charges or throttling apply.
