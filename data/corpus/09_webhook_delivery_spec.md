---
doc_id: 09_webhook_delivery_spec
title: Outbound Webhook Delivery and Idempotency Specification
category: api
version: v3.0
effective_date: 2026-01-15
---

# Outbound Webhook Delivery and Idempotency Specification

Meridian dispatches asynchronous webhooks for workspace document, comment, permission, and billing events.

## Timeouts and Acknowledgment
- Subscriber endpoints must return an HTTP `2xx` status code within **5 seconds**. Responses slower than 5 seconds or `3xx`/`4xx`/`5xx` codes are counted as failed deliveries.
- Do not perform heavy downstream work inline; acknowledge immediately and process asynchronously.

## Idempotency and Circuit Breaker
- Every webhook event carries a unique `X-Meridian-Idempotency-Key` UUID header. Keys remain stable across retries and are guaranteed unique for at least **24 hours**.
- If a subscriber endpoint accumulates **50 consecutive failures** across deliveries, Meridian trips the circuit breaker, pauses dispatch to that endpoint, and notifies Workspace Admins via email and Slack integration.
