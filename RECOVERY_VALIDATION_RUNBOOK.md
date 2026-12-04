# QuantumVault Lite Recovery Validation Runbook

Status: PENDING — no external escrow or target-host recovery validation has been executed.

Scope: This document defines the external recovery-validation procedure for offline escrow recovery, backup restore, key rotation, and target-host verification only. It does not authorize any operational recovery action, does not access real escrow systems, and does not modify production data, secrets, or service state.

Production readiness remains: NOT READY.

## Purpose and source basis

This runbook is derived from the project’s operational, security, and validation guidance in:

- [SECURITY.md](./SECURITY.md)
- [CRYPTOGRAPHY_DESIGN.md](./CRYPTOGRAPHY_DESIGN.md)
- [README.md](./README.md)
- [FINAL_TEST_REPORT.md](./FINAL_TEST_REPORT.md)
- [DEVELOPMENT_PROGRESS.md](./DEVELOPMENT_PROGRESS.md)
- [PROJECT_COMPLETION_REPORT.md](./PROJECT_COMPLETION_REPORT.md)
- [backend/tests/test_recovery_api.py](./backend/tests/test_recovery_api.py)

The reviewed materials consistently state that local synthetic-data validation passed, but that actual escrow retrieval, target-host restore, key rotation, and production-like recovery testing remain unvalidated. This runbook preserves that limitation and uses placeholder values only where real approvals, secrets, or evidence must exist in a future authorized drill.

## Rules for use

- Do not execute recovery operations as part of this document.
- Do not access or modify real escrow systems, master keys, backup passphrases, session material, passwords, or live production data.
- Do not invent results, approvals, personnel, timestamps, evidence, or credentials.
- Every validation record in Section 3 is a template to be filled only during an approved, isolated, non-production drill.
- Any untested procedure remains PENDING.
- Any archive, host, backup, provider, vault, key, or approval identifier included here must be a placeholder or sanitized reference only.

## Local automated tests vs external recovery validation

The project’s local automated tests are useful for application logic validation, but they are not external recovery evidence.

Local automated tests documented in the project and referenced by this runbook:

- Synthetic backup/restore tests in [backend/tests/test_recovery_api.py](./backend/tests/test_recovery_api.py)
- Local migration and crypto tests in the backend test suite
- Local API tests for rate limits and backup/restore behavior
- Local synthetic-data validation in [FINAL_TEST_REPORT.md](./FINAL_TEST_REPORT.md)

These do not substitute for the following external validation activities:

- Retrieval of the actual offline escrow backup and matching key context
- Restore against a target-equivalent staging host or isolated recovery environment
- Verification of production-like host permissions, proxy trust, and TLS/service configuration
- Real key rotation and recovery/rollback steps on a target or target-equivalent host
- Independent external review of the evidence and approvals

External validation remains PENDING until an authorized non-production drill is completed.

## 1) Escrow environment validation

### 1.1 Purpose

Validate the controlled recovery path for encrypted backups and key material without touching live production escrow or data. This validation covers the separate offline escrow process, approved backup retrieval, matching backup metadata, and the readiness to restore into a staging or isolated target environment.

### 1.2 Prerequisites and authorized personnel

Required before any actual recovery drill:

- Authorized escrow custodian or designated recovery approver.
- Authorized release/deployment owner for the target application version and backup set.
- Database owner or application operator responsible for the data directory and schema version context.
- Security or platform operator responsible for environment separation and approval tracking.
- Pre-approved, isolated recovery workspace not connected to production systems and not containing live customer data.
- Access to approved backup metadata only in sanitized or non-production form.
- A documented recovery plan approved by the responsible authority.

Required roles:

- Escrow custodian: authorizes and verifies the retrieval of the approved backup and supporting metadata.
- Release/deployment owner: confirms the intended backup version and service context.
- Security reviewer: confirms the drill will not expose secrets or credentials in logs, screenshots, tickets, or reports.
- Recovery operator: performs the drill in the approved non-production environment.
- Reviewer/approver: confirms the evidence and marks the validation result.

No individual names, passphrases, or credential values are to be written into this runbook without explicit approval.

### 1.3 Required access and approvals

This checklist must be completed before any escrow validation is performed.

- [ ] Written recovery plan approved by the designated recovery authority.
- [ ] Written approval to access the escrow process or archive metadata in a non-production environment.
- [ ] Separate approval for access to any backup passphrase, backup identifier, or master-key reference.
- [ ] Explicit confirmation that no live production or customer data will be accessed, copied, or retained.
- [ ] Isolated non-production directory and environment variables ready for the recovery workspace.
- [ ] Secret-handling controls in place: no secrets are pasted into tickets, chat logs, screenshots, browser pages, or runbook records.
- [ ] Recovery workflow recorded with backup ID, backup reference, and intended service version only in sanitized form.

Required access items (placeholders only):

- Escrow storage reference: PENDING
- Recovery backup ID: PENDING
- Backup passphrase reference or controlled retrieval record: PENDING
- Recovery environment path: PENDING
- Service account identity for the isolated recovery host: PENDING

### 1.4 External validation procedure

This procedure is a template only and must not be executed on a production host or real escrow system.

1. Confirm the target backup ID and application version against the approved recovery record.
2. Retrieve the backup passphrase and/or escrow metadata through the designated, separate approval workflow only.
3. Confirm the retrieved archive matches the intended recovery point and service version.
4. Open the archive in a dedicated, isolated recovery workspace and validate the archive format without exposing secret values.
5. Verify that the archive is encrypted and that the passphrase or secret-handling workflow matches the approved metadata without logging secret material.
6. Restore the backup to a fresh service-owned directory that is not the live deployment path.
7. Record timestamps, elapsed time, archive reference, and recovery outcome using sanitized references only.
8. Stop before any production write, deletion, or live environment change.

Status: PENDING — no actual escrow validation has been performed.

### 1.5 Objective pass/fail criteria

Pass criteria for escrow validation:

- The correct backup is identified and matches the approved recovery record.
- Escrow retrieval is confirmed by the authorized custodian and recorded in a sanitized approval record.
- The archive is opened successfully in a non-production workspace with the correct controlled secret-handling workflow.
- The restore target is a fresh, isolated service-owned directory and not a live deployment path.
- No production data or secrets are exposed, altered, or retained in logs or records.
- The evidence package is sanitized and reviewed by the designated approver.

Fail criteria:

- Backup mismatch with the approved recovery record.
- Unauthorized or incomplete escrow access.
- Secret material or passphrase leaked into logs, screenshots, tickets, or runbook text.
- Restore performed in a live or production path.
- Any evidence that cannot be tied to an approved recovery ticket or reviewer record.

Status: PENDING — not executed.

### 1.6 Evidence requirements

Collect only sanitized or non-sensitive evidence.

- Escrow retrieval approval record or ticket identifier.
- Backup ID/reference and backup version metadata.
- Recovery start/end timestamps and total elapsed time.
- Archive reference or hash identifier (sanitized, no secret values).
- Recovery operator record confirming the approved passphrase workflow was followed without disclosure.
- Restored data directory path and permissions check references.
- Health or login verification output after restore, sanitized to remove secret material.
- Screenshots or logs showing recovery succeeded without exposing secrets.
- Custodian confirmation that the approved backup and retrieval process were followed.

## 2) Target-host validation

### 2.1 Purpose

Validate that a target or target-equivalent host can restore the application data, recover generated keys, restore service availability, verify integrity, and resume expected operations without altering the production service state. This is a staging-only investigation path.

### 2.2 Environment prerequisites

Before any target-host validation, confirm all of the following in an isolated non-production host or equivalent staging environment:

- A dedicated service account separate from production service identities.
- A restored data directory dedicated to staging and not connected to live deployment paths.
- OpenSSL provider configured to provide the application-required ML-KEM-768 and ML-DSA-65 algorithms, or the environment is intentionally set to reject unsupported provider output.
- Environment variables and secrets sourced from a controlled non-production secret store only.
- Reverse-proxy and service configuration representative of the production deployment, but isolated from production traffic.
- TLS, systemd/Nginx settings, permissions, and firewall policy explicitly reviewed and confirmed as non-production.
- A documented restore plan approved by the release/deployment owner and reviewer.

Status: PENDING — actual target-host validation has not been performed.

### 2.3 External validation procedure

This procedure is a template only and must not be executed on the production host or with real production secrets.

1. Create a clean, isolated target-equivalent host or staging directory.
2. Confirm the service account and file-system ownership required for application data, logs, and backups.
3. Restore the approved encrypted backup into a new service-owned staging directory.
4. Set the environment variables for the staging application using the correct non-production versions of the master key, session secret, and data directory references only in the isolated environment.
5. Start the application in the staging configuration and verify startup logs and health endpoints.
6. Validate the SQLite schema, key material, and file records are present and readable in the restored data directory.
7. Confirm that a representative private-key operation succeeds for a restored or synthetic file-signing path using the restored application state.
8. Verify login, protected API access, evidence retrieval, and analytics for the restored data using synthetic or approved non-production test data only.
9. Record any abnormal exceptions, permission errors, schema mismatches, or startup failures.

Do not perform this on a production host. Do not use real secret values in logs or runbook records.

### 2.4 Integrity and availability checks

The following checks must be performed after restore and before final approval:

- Database integrity: schema version, table existence, and key-environment references
- File/hash integrity: verify restored hash values match expected metadata
- Private-key integrity: confirm that restored key material can decrypt or sign in the isolated environment using the approved non-production material
- API health: confirm `/api/health` responds as expected
- Login and authorization: confirm the restored account or staging account can sign in with CSRF and session flow intact
- Evidence and report outputs: confirm the restored evidence dataset is readable and report generation succeeds
- Availability: confirm the service remains accessible and handles representative operations without startup or permission errors
- Rate-limit behavior: verify proxy-facing client identity and request limits within the target environment only

Status: PENDING — not executed.

### 2.5 Objective pass/fail criteria

Pass criteria for target-host validation:

- The backup is restored into a dedicated staging directory and not into the live deployment path.
- Application startup succeeds with the restored configuration and non-production environment values.
- Database integrity checks pass for schema version and core tables.
- Login and protected API access succeed using the restored or synthetic staging account.
- File hash and cryptographic operations succeed using the restored private-key material.
- Evidence/report retrieval succeeds after restore.
- No production data or secrets are exposed or modified.
- Reviewer sign-off is recorded after the evidence has been reviewed.

Fail criteria:

- Restore fails or modifies the live data path.
- Health or login checks fail after restore.
- File or key integrity checks fail.
- Service does not start or cannot recover properly.
- Secret values appear in logs, screenshots, tickets, or runbook records.
- Evidence cannot be tied to an approved, sanitized validation record.

Status: PENDING — not executed.

### 2.6 Evidence requirements

Evidence to collect for the target-host validation:

- Host and environment description, including version and topology references.
- Service account and directory permission checks.
- Restore start/end timestamps and elapsed duration.
- Startup logs and health endpoint output with secrets removed.
- Schema/database integrity check results.
- Successful login and protected API checks after restore.
- File hash and cryptographic operation results for restored material.
- Evidence/report queries or export outputs from the restored data set.
- Reverse-proxy and TLS review findings, including any changes required to the staging configuration.
- Final reviewer sign-off confirming the target-host validation was performed and reviewed.

## 3) Validation record

This section is required for each validation event and must be completed only after an approved, isolated, non-production drill.

### 3.1 Record template

- Test date: PENDING
- Environment: PENDING
- Host or staging environment identifier: PENDING
- Person performing the test: PENDING
- Responsible role(s): PENDING
- Approving reviewer: PENDING
- Procedure followed: PENDING
- Local automated test or external recovery test: PENDING
- Actual outcome: PENDING
- Evidence references: PENDING
- Issues and corrective actions: PENDING
- Reviewer approval status: PENDING

### 3.2 Required fields

Each validation record must include:

- Date and time with timezone.
- Environment description (staging, isolated lab, or equivalent) and whether it is target-equivalent.
- Operator name and role.
- Recovery workflow or test procedure used, including any backup ID or reference only in sanitized form.
- Test type: local automated test or external validation test.
- Actual result: success, partial success, failure, or PENDING.
- Evidence references: document IDs, file names, ticket references, storage references, screenshots, or logs without revealing secrets.
- Issue summary if the actual result differed from expected behavior.
- Corrective action and follow-up owner.
- Reviewer approval and sign-off with a distinct date/time from the operator’s run.

### 3.3 Approval and sign-off requirement

No validation record is considered complete until the reviewer confirms all of the following:

- The run was performed in an approved non-production environment.
- No real production data, secrets, passphrases, or live keys were touched.
- Evidence is sufficient to support the actual result.
- Deviations are documented and assigned to an owner.
- The production readiness decision remains NOT READY if the external validation remains incomplete.

## 4) Unresolved HIGH and MEDIUM findings and required external validation

The following findings are carried forward from the project’s validation documentation and remain unresolved. They must remain PENDING until an authorized external validation is performed.

### 4.1 HIGH — Offline escrow, recovery, key rotation, and upgrade/rollback

Source references:

- [FINAL_TEST_REPORT.md](./FINAL_TEST_REPORT.md)
- [PROJECT_COMPLETION_REPORT.md](./PROJECT_COMPLETION_REPORT.md)
- [DEVELOPMENT_PROGRESS.md](./DEVELOPMENT_PROGRESS.md)
- [SECURITY.md](./SECURITY.md)
- [CRYPTOGRAPHY_DESIGN.md](./CRYPTOGRAPHY_DESIGN.md)

Finding summary:

Local unit and synthetic-data tests do not constitute actual escrow retrieval or target-host recovery evidence. The project states that actual offline escrow retrieval, backup restore, key rotation, and upgrade/rollback remain unvalidated.

Required external validation:

- Retrieve the approved backup and passphrase path via the authorized escrow process in a non-production drill.
- Restore the encrypted backup into a fresh service-owned directory in an isolated environment.
- Verify schema version, database integrity, file/hash integrity, permission checks, health endpoint, login, and restored private-key sign/verify operation.
- Execute the documented key-rotation workflow and the documented rollback/recovery path in the target-equivalent environment.
- Before real upgrade/rollback testing, implement a later migration, because only migration v1 currently exists.

Responsible roles and approvals:

- Escrow custodian: approves and confirms recovery of the correct backup and secret-handling access.
- Release/deployment owner: confirms the target version, service context, and staging environment.
- Database owner/application operator: verifies schema and data integrity after restore.
- Security reviewer: validates evidence handling and confirms no secrets are exposed.
- Approver/reviewer: signs off after the evidence review.

Objective pass criteria:

- Backup retrieval matches the approved recovery record and is confirmed by the authorized custodian.
- The service restores successfully in an isolated staging environment and is not connected to the live deployment path.
- Database integrity and schema checks pass.
- Private-key operations succeed using the restored environment and approved non-production secret material.
- Rotation and rollback are executed without data loss or invalid key state.
- Evidence is sanitized and reviewed by the designated approver.

Status: PENDING — no external escrow or target-host validation has been completed.

### 4.2 MEDIUM — Rate-limit thresholds, trusted proxy identity, and load behavior

Source references:

- [FINAL_TEST_REPORT.md](./FINAL_TEST_REPORT.md)
- [PROJECT_COMPLETION_REPORT.md](./PROJECT_COMPLETION_REPORT.md)
- [DEVELOPMENT_PROGRESS.md](./DEVELOPMENT_PROGRESS.md)
- [SECURITY.md](./SECURITY.md)

Finding summary:

Local tests only demonstrate isolated 429 responses and do not establish safe production thresholds, correct reverse-proxy trust rules, or behavior under real load.

Required external validation:

- Validate the application behind the real reverse proxy and intended trusted-forwarded-address configuration.
- Confirm only configured trusted proxies can set or influence forwarded client identity.
- Run burst and sustained concurrent traffic against the global API, upload, crypto POST, and report/export request paths.
- Measure legitimate traffic, 429 responses, SQLite lock/error behavior, latency, CPU, memory, and storage pressure.
- Review threshold suitability with the backend/API owner and platform/SRE operators.

Responsible roles and approvals:

- Platform/SRE or deployment operator: validates proxy and host configuration.
- Backend/API owner: validates route-specific thresholds and identifies expected service behavior.
- Security reviewer: validates direct and spoofed header checks.
- Approver/reviewer: signs off after the evidence review.

Objective pass criteria:

- Only explicitly trusted proxies are accepted as sources of forwarded client identity.
- Direct spoofing attempts are rejected.
- Legitimate traffic is not materially impacted by the configured rate limits.
- Rate-limit enforcement remains stable under concurrent load and preserves service availability.
- Sanitized metrics and test evidence are reviewed and approved.

Status: PENDING — local 429 tests are not equivalent to target-host load validation.

## 5) Evidence requirements by validation category

### 5.1 Escrow validation evidence requirements

Required evidence:

- Recovery ticket or approval reference
- Backup ID or retrieval record in sanitized form
- Archive metadata and version reference only
- Recovery time window and elapsed duration
- Archive decrypt/restore outcome with secret values removed
- Service-owned staging directory path and permission records
- Startup, health, and login checks after restore
- Reviewer sign-off and correction log if any issues were found

### 5.2 Target-host validation evidence requirements

Required evidence:

- Host identifier and version information only
- Service account and permission checks
- Restore start/end timestamps and duration
- Database integrity checks and schema version validation
- File/hash integrity and private-key verification results
- Login, protected API, and report/evidence check outputs
- Proxy/TLS configuration review and any required changes
- Final reviewer approval after evidence review

### 5.3 Rate-limit and proxy validation evidence requirements

Required evidence:

- Proxy trust configuration review and list of permitted forwarded addresses
- Spoofing test plan and outcomes
- Load-test plan and metrics for the route-specific thresholds
- Response counts, latency, and resource usage
- Approved threshold decision and reviewer sign-off

## 6) Operational constraints and restrictions

- The project is not production-ready, and this runbook does not claim otherwise.
- No real recovery operation is authorized by this document.
- No real escrow systems, key material, passphrases, session values, passwords, or live production data may be used or recorded here.
- Any validation record remains PENDING until the authorized external drill has occurred and has been reviewed by the designated approver.
- This runbook does not remove the open recovery and rate-limit risks documented in the project materials.

## 7) Completion statement

This runbook is intentionally written as a PENDING external-validation plan. It formalizes the required recovery and environment checks without claiming that any real recovery, escrow retrieval, or target-host validation has occurred.

Production readiness remains NOT READY until the external recovery and target-host tests described in this document are completed under the required approvals and evidence controls.
