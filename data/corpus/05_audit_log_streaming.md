---
doc_id: 05_audit_log_streaming
title: Real-Time Audit Log Streaming to SIEM
category: security
version: v3.0
effective_date: 2026-01-15
---

# Real-Time Audit Log Streaming to SIEM

Enterprise workspaces can stream structured JSON audit events in real time to Splunk, Datadog, Panther, or custom HTTPS SIEM endpoints.

## Signature Verification
Every outbound audit batch includes an `X-Meridian-Signature-256` header containing an HMAC-SHA256 digest of `timestamp + "." + raw_body`. Consumers should reject payloads whose timestamp differs from current UTC time by more than 300 seconds to prevent replay attacks.

## Delivery Guarantees and Retries
Audit log delivery uses at-least-once semantics. Failed HTTP deliveries (non-2xx or >5s timeout) are retried with exponential backoff + jitter for up to **6 attempts over 4 hours**. Events still undelivered after 4 hours are written to the workspace's encrypted S3 fallback buffer for 7 days.
