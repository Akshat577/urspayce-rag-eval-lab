---
doc_id: 03_session_tokens_jwt
title: Session Lifecycle, JWTs, and Refresh Token Rotation
category: auth
version: v3.0
effective_date: 2026-01-15
---

# Session Lifecycle, JWTs, and Refresh Token Rotation

Meridian issues short-lived EdDSA (Ed25519) signed JWT access tokens paired with opaque refresh tokens.

## Token Lifetimes
- **Access Token TTL**: 15 minutes (`900` seconds).
- **Refresh Token TTL**: 30 days sliding window, capped at a hard maximum session age of 90 days.
- **Service Account PATs**: Personal Access Tokens expire after at most 365 days and must carry scoped permissions.

## Refresh Token Reuse Detection
Every refresh request rotates the refresh token and invalidates the previous token immediately. If a previously rotated refresh token is presented again, Meridian treats it as token theft, returns HTTP `409` with error code `ERR_AUTH_4092`, and immediately revokes the entire token family for that session.
