---
doc_id: 23_security_encryption_kms
title: Encryption Standards and Enterprise BYOK KMS
category: security
version: v3.0
effective_date: 2026-01-15
---

# Encryption Standards and Enterprise BYOK KMS

All Meridian customer data is encrypted in transit using **TLS 1.3** (with TLS 1.2 disabled on v3 endpoints) and at rest using **AES-256-GCM**.

## Bring Your Own Key (BYOK)
Enterprise workspaces can bind an external **AWS KMS Key ARN** so that workspace Data Encryption Keys (DEKs) are wrapped by the customer's Key Encryption Key (KEK).
- **Revocation SLA**: If a customer revokes Meridian's IAM grant on their KMS ARN, active cached DEKs are purged across all compute nodes within **5 minutes**, rendering workspace content unreadable until access is restored.
- Starter and Pro workspaces use Meridian-managed regional KMS keys and do not support BYOK.
