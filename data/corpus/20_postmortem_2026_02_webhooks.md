---
doc_id: 20_postmortem_2026_02_webhooks
title: Incident Postmortem INC-2026-019 — Webhook Worker Pool Saturation
category: postmortem
version: v3.0
effective_date: 2026-02-09
---

# Incident Postmortem INC-2026-019 — Webhook Worker Pool Saturation

**Date**: February 6, 2026  
**Duration**: 22 minutes (09:05–09:27 UTC)  
**Severity**: SEV-2

## Summary and Root Cause
A burst of 400,000 document-edit events coincided with three customer webhook receivers holding TCP connections open past the 5-second timeout without sending headers, exhausting the shared Go worker pool and delaying healthy tenants' webhook deliveries by up to 11 minutes.

## Corrective Actions
1. Enforced a strict 1.5-second TCP/TLS handshake deadline separate from the 5-second total response timeout.
2. Introduced automatic tenant isolation: endpoints averaging >2.5s latency over 20 requests are routed to a dedicated `tier-slow` worker queue so healthy subscribers remain unaffected.
