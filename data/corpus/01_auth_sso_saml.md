---
doc_id: 01_auth_sso_saml
title: SAML 2.0 Single Sign-On Configuration
category: auth
version: v3.0
effective_date: 2026-01-15
---

# SAML 2.0 Single Sign-On Configuration

Meridian Workspace supports SAML 2.0 Identity Providers (Okta, Microsoft Entra ID, Google Workspace, and PingOne) on Pro and Enterprise plans.

## Assertion Requirements
- NameID format must be `urn:oasis:names:tc:SAML:1.1:nameid-format:emailAddress`.
- Assertions must be signed with SHA-256; SHA-1 signatures are rejected starting in v3.0.
- Clock skew tolerance between the IdP and Meridian servers is strictly **120 seconds**. Assertions outside this window fail with `ERR_AUTH_4018`.

## Fallback Admin Access
To prevent IdP lockouts, each workspace retains exactly one emergency **Break-Glass Owner** account that bypasses SAML enforcement using MFA + hardware security key. Break-glass logins emit a high-severity `auth.breakglass.used` audit event to all configured SIEM sinks.
