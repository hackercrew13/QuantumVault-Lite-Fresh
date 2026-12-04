# QuantumVault Lite External Validation Tracker

**Tracker status:** External validations remain OPEN or BLOCKED as indicated below. No validation in this tracker is complete or approved.

**Production readiness: NOT READY.**

This tracker covers the unresolved HIGH and MEDIUM findings and their required external validations. It records no real escrow, target-host, evidence, or approval details. Unfilled fields require authorized input; do not infer or fabricate them.

## Status definitions

Use only these current status values:

- `OPEN` — external validation remains outstanding; no closure evidence and approval are recorded.
- `BLOCKED` — a prerequisite prevents the validation from being performed.

Local automated test results do not change the status of an external validation. Keep validations OPEN or BLOCKED until externally obtained evidence and reviewer approval justify a separately authorized status update.

## Source references and validation boundary

This tracker is based on:

- [RECOVERY_VALIDATION_RUNBOOK.md](./RECOVERY_VALIDATION_RUNBOOK.md)
- [FINAL_TEST_REPORT.md](./FINAL_TEST_REPORT.md)
- [DEVELOPMENT_PROGRESS.md](./DEVELOPMENT_PROGRESS.md)
- [PROJECT_COMPLETION_REPORT.md](./PROJECT_COMPLETION_REPORT.md)
- [SECURITY_REVIEW.md](./SECURITY_REVIEW.md)

The local test reports document synthetic-data backup/restore, key-rotation, and restored-database API checks, plus isolated rate-limit 429 tests. They explicitly do not establish actual escrow retrieval, target-host recovery, trusted-proxy behavior, or realistic target-host load capacity. No procedure in this tracker has been run.

## HIGH finding — offline escrow, recovery, key rotation, and upgrade/rollback

### HV-01 — Offline escrow retrieval and backup identification

| Field | Tracking information |
|---|---|
| Finding ID and severity | `HV-01` — HIGH; part of the unresolved offline escrow, recovery, key rotation, and upgrade/rollback finding |
| Validation procedure reference | [Runbook §1, Escrow environment validation](./RECOVERY_VALIDATION_RUNBOOK.md); see also [Final Test Report](./FINAL_TEST_REPORT.md) and [Development Progress](./DEVELOPMENT_PROGRESS.md) |
| Required environment | Approved, isolated non-production recovery workspace; no live production data or production system access. Backup reference and application/version context must be available in sanitized form. |
| Required authorization | Written recovery-plan approval; authorized escrow-custodian approval for the approved retrieval workflow; separate approvals/access controls for the backup passphrase and matching `QV_MASTER_KEY`; release/deployment-owner approval; security review of secret handling. Retrieve the passphrase and master key through their approved separate procedures; never store or disclose either value in this tracker. |
| Responsible role | Escrow/secrets custodian leads retrieval confirmation; release/deployment owner confirms backup and service context; recovery operator performs the approved non-production validation; reviewer evaluates evidence. Named individuals are not provided in the source materials. |
| Required evidence | Sanitized approval/ticket reference; sanitized backup identifier and version; custodian confirmation that the approved retrieval path was used; separate confirmation that the matching backup passphrase and `QV_MASTER_KEY` were obtained through their respective approved controls (record references only, never values); start/end time and duration; archive metadata or hash reference; evidence that no secret values were logged or retained. |
| Objective pass criteria | Custodian confirms the retrieved backup matches the approved record; the backup passphrase and matching `QV_MASTER_KEY` are obtained through their separate approved procedures; the retrieval workflow is completed under required approvals; backup metadata is consistent with the intended service/version; no secret values or live data are exposed; reviewer approves sanitized evidence. Any mismatch, unauthorized access, secret exposure, or missing approval is FAIL. |
| Current status | **OPEN** |
| Blockers | No escrow access path, backup reference, authorization, custodian identity, or actual retrieval evidence is supplied in the inspected documents. The separately approved retrieval procedures for the backup passphrase and matching `QV_MASTER_KEY` must be identified by the authorized owner; do not enter secret values here. |
| Reviewer approval | Not supplied; no approval is claimed. |

### HV-02 — Encrypted backup restore and target-host integrity/availability

| Field | Tracking information |
|---|---|
| Finding ID and severity | `HV-02` — HIGH; part of the unresolved offline escrow, recovery, key rotation, and upgrade/rollback finding |
| Validation procedure reference | [Runbook §2, Target-host validation](./RECOVERY_VALIDATION_RUNBOOK.md), including integrity and availability checks; [backend/tests/test_recovery_api.py](./backend/tests/test_recovery_api.py) is local automated coverage only. |
| Required environment | Isolated target-equivalent staging host or recovery environment, with a dedicated service account and fresh service-owned data directory; intended application version, SQLite path/schema, OpenSSL provider, environment configuration, filesystem permissions, service/proxy setup, and network isolation documented. |
| Required authorization | Approved recovery plan; release/deployment-owner approval; database/application-owner approval; security approval of the isolated environment and evidence handling; authorized approval for use of approved non-production secret material. |
| Responsible role | Release/deployment owner coordinates environment; database owner/application operator verifies data and schema; recovery operator performs restore; platform/security operator checks host isolation and permissions; reviewer signs off. Names are not supplied in the source materials. |
| Required evidence | Sanitized environment/version description; restore start/end time and duration; service-account and directory permission checks; SQLite integrity, schema and foreign-key results; health and login outcomes; restored file hash comparison; private-key sign/verify result; evidence/report access results; sanitized logs; reviewer approval. |
| Objective pass criteria | Restore completes to a new isolated directory, never the live deployment path; SQLite integrity and foreign-key checks report no errors; schema version and expected records are present; `/api/health` returns the expected healthy response; authorized staging login succeeds; restored file digest matches its expected recorded digest; a restored private key signs and verifies a test/restored file as expected; evidence/report checks succeed; no secrets are exposed. A failed check, wrong hash, unavailable service, or live-path change is FAIL. |
| Current status | **OPEN** |
| Blockers | No target-equivalent host/environment, approved backup, authorized staging secret material, exact expected record inventory, or recovery time objective is provided. Define these before the test; do not assume production values. |
| Reviewer approval | Not supplied; no approval is claimed. |

### HV-03 — Key rotation and recovery/rollback

| Field | Tracking information |
|---|---|
| Finding ID and severity | `HV-03` — HIGH; part of the unresolved offline escrow, recovery, key rotation, and upgrade/rollback finding |
| Validation procedure reference | [Runbook §4.1, HIGH finding required external validation](./RECOVERY_VALIDATION_RUNBOOK.md); [FINAL_TEST_REPORT.md](./FINAL_TEST_REPORT.md) documents local synthetic rotation tests, not external validation. |
| Required environment | Isolated target-equivalent staging environment with a restored test backup, controlled non-production old/new key material, protected pre-rotation backup, and the intended service/configuration version. Never use live production keys or data for this validation. |
| Required authorization | Approved key-rotation and rollback plan; secrets custodian approval for non-production key handling; release/deployment and database-owner approval; security approval for secret separation and evidence handling. |
| Responsible role | Secrets custodian controls approved non-production key access; release/deployment owner coordinates procedure; database/application operator verifies persisted envelopes and data; recovery operator runs the approved test; reviewer assesses results. |
| Required evidence | Sanitized key-version references (never key values); pre-rotation backup reference; operator and timestamps; post-rotation operation result; evidence that the new key works and the old key no longer decrypts the rotated envelope where expected; rollback/recovery result; data-integrity comparison; sanitized logs and reviewer decision. |
| Objective pass criteria | Rotation completes according to an approved procedure; post-rotation private-key operation succeeds with the new key; the old key does not decrypt the rotated envelope where the documented design expects the new key only; rollback/recovery returns the service to the approved recoverable state without data loss or invalid key envelopes; integrity checks pass and no secret values are exposed. Any mismatch, unrecoverable key state, data loss, or undocumented procedure is FAIL. |
| Current status | **OPEN** |
| Blockers | The source documents report local rotation tests only. A target-equivalent environment, approved rotation/rollback procedure, key-version references, secret custodian, and recovery acceptance criteria are not supplied. |
| Reviewer approval | Not supplied; no approval is claimed. |

### HV-04 — Schema upgrade and rollback validation

| Field | Tracking information |
|---|---|
| Finding ID and severity | `HV-04` — HIGH; upgrade/rollback component of the unresolved offline escrow, recovery, key rotation, and upgrade/rollback finding |
| Validation procedure reference | [Runbook §4.1, HIGH finding required external validation](./RECOVERY_VALIDATION_RUNBOOK.md); migration limitations are documented in [FINAL_TEST_REPORT.md](./FINAL_TEST_REPORT.md) and [PROJECT_COMPLETION_REPORT.md](./PROJECT_COMPLETION_REPORT.md). |
| Required environment | Isolated target-equivalent staging environment with a supported source schema and a later migration implemented and tested. The project documentation states only migration v1 exists; an actual version-to-version test is not currently possible. |
| Required authorization | Release/deployment-owner approval for the migration and rollback plan; database-owner approval; security/reviewer approval of staging isolation and evidence. |
| Responsible role | Backend/database owner implements and verifies a later migration; release/deployment owner coordinates staging upgrade/rollback; database operator checks data; reviewer approves evidence. |
| Required evidence | Migration/version identifiers; source and destination schema checks; pre/post data-integrity results; migration and rollback logs; service health and application/API checks; backup reference; data comparison; corrective-action record if needed; reviewer approval. |
| Objective pass criteria | **Blocked prerequisite:** a later migration must exist before the external version-to-version test. After that prerequisite is met, upgrade and documented rollback must complete in staging; schema versions must match the intended before/after state; integrity and expected data checks must pass before and after; service checks must pass; no data loss or live-system change occurs; evidence is reviewed and approved. Until a later migration exists, no result can be PASS. |
| Current status | **BLOCKED** |
| Blockers | Only migration v1 exists in the inspected project documentation. A later migration and migration-specific local tests are prerequisites; no actual upgrade/rollback validation has been performed. |
| Reviewer approval | Not supplied; no approval is claimed. |

## MEDIUM finding — rate-limit thresholds, trusted proxy identity, and load behavior

### MV-01 — Trusted proxy identity and forwarded-header handling

| Field | Tracking information |
|---|---|
| Finding ID and severity | `MV-01` — MEDIUM; part of the unresolved rate-limit thresholds, trusted proxy identity, and load behavior finding |
| Validation procedure reference | [Runbook §4.2, MEDIUM finding required external validation](./RECOVERY_VALIDATION_RUNBOOK.md); proxy-related unvalidated conditions are also listed in [FINAL_TEST_REPORT.md](./FINAL_TEST_REPORT.md) and [DEVELOPMENT_PROGRESS.md](./DEVELOPMENT_PROGRESS.md). |
| Required environment | Isolated non-production host with the intended reverse proxy and Uvicorn trusted-forwarded-address configuration, representative network topology, application/proxy logs, and host telemetry. |
| Required authorization | Platform/SRE or deployment-owner approval for test configuration; backend/API-owner approval; security approval for spoofing checks and traffic plan. |
| Responsible role | Platform/SRE or deployment operator validates proxy trust and host configuration; backend/API owner validates client identity/rate-limit interpretation; security reviewer validates spoofing test and evidence; reviewer signs off. |
| Required evidence | Sanitized effective proxy/Uvicorn configuration; list/reference of trusted proxy ranges without sensitive details; approved test plan; outcomes for direct, trusted-proxy, untrusted-proxy, and spoofed-forwarded-header cases; per-client identity and rate-limit results; relevant logs and reviewer approval. |
| Objective pass criteria | Forwarded client identity is accepted only from explicitly configured trusted proxies; direct/untrusted sources cannot override identity using forwarded headers; independent clients are distinguished as intended; identity/rate-limit outcomes match the approved design. Any spoofed identity accepted from an untrusted source is FAIL. |
| Current status | **OPEN** |
| Blockers | Actual staging proxy and Uvicorn trust configuration, approved test plan, and environment-specific trust policy are not provided. |
| Reviewer approval | Not supplied; no approval is claimed. |

### MV-02 — Rate-limit thresholds and concurrent load/capacity

| Field | Tracking information |
|---|---|
| Finding ID and severity | `MV-02` — MEDIUM; part of the unresolved rate-limit thresholds, trusted proxy identity, and load behavior finding |
| Validation procedure reference | [Runbook §4.2, MEDIUM finding required external validation](./RECOVERY_VALIDATION_RUNBOOK.md); isolated local 429 testing is documented in [FINAL_TEST_REPORT.md](./FINAL_TEST_REPORT.md). |
| Required environment | Representative isolated non-production target host behind the intended reverse proxy; approved traffic generator; application/proxy logs and CPU, memory, disk, latency, error, and SQLite-lock telemetry. No production traffic or load test. |
| Required authorization | Written load-test plan approved by platform/SRE or deployment owner, backend/API owner, and security reviewer; authorization for the staging time window and telemetry collection. |
| Responsible role | Platform/SRE or deployment operator provides host/proxy monitoring; backend/API owner defines expected route behavior and reviews thresholds; authorized test operator runs the approved plan; reviewer evaluates results. |
| Required evidence | Approved traffic plan and time window; configured threshold references; sanitized request counts/outcomes by route group and client; 429 and non-429 response counts; latency/error metrics; SQLite lock/error counts; CPU, memory, and disk metrics; legitimate-traffic acceptance criteria; threshold decision and reviewer approval. |
| Objective pass criteria | For each route group—global API, uploads, crypto POSTs, and report/exports—observed enforcement matches the approved configured per-client/window threshold, including expected 429 behavior above that threshold. Legitimate-traffic, availability, latency, resource, and SQLite acceptance limits must be set and approved before the run; all measured values must meet those limits. No threshold or load target is specified by the source documents for external production-like acceptance, so none is assumed here. Failure to meet any pre-approved limit, unexplained 5xx/SQLite errors, or service unavailability is FAIL. |
| Current status | **OPEN** |
| Blockers | Target-host thresholds and workload profile are not approved or provided; no SLO/latency, resource, error-rate, concurrency, or duration acceptance limits are specified in the inspected documents. Local tests lowered thresholds and only establish isolated 429 responses. |
| Reviewer approval | Not supplied; no approval is claimed. |

## Additional outstanding target-environment checks

Project reports also list TLS/reverse-proxy operation, systemd/Nginx operation, host isolation and filesystem permissions, production secrets-manager integration, monitoring/alerting, denial-of-service handling, and incident-response procedures as unvalidated. The inspected documents do not assign these checks an explicit HIGH or MEDIUM severity, so this tracker does not assign one. They remain outstanding with external validation status **OPEN** until owners, procedures, acceptance criteria, and evidence requirements are defined. See [DEVELOPMENT_PROGRESS.md](./DEVELOPMENT_PROGRESS.md) and [PROJECT_COMPLETION_REPORT.md](./PROJECT_COMPLETION_REPORT.md).

## Overall disposition

- HIGH finding validations: `OPEN` or `BLOCKED` as recorded above.
- MEDIUM finding validations: `OPEN` as recorded above.
- No validation is marked complete or approved.
- Local automated results remain separate from external validation status.
- **Production readiness: NOT READY.**

Do not access real escrow or target-host systems, or execute recovery operations, under this tracker. Update statuses only when an authorized external validation has actually occurred and its evidence has been reviewed. Never store credentials, master keys, passphrases, session values, private keys, or other secret material in this document.
