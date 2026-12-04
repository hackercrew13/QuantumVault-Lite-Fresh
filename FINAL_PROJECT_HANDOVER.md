# QuantumVault Lite — Final Project Handover

## Executive summary

QuantumVault Lite is an academic research prototype for file intake, bounded static metadata analysis, post-quantum cryptographic workflows, evidence records, and analytics. Local feature tests, manual browser checks, OpenSSL algorithm-vector tests, frontend lint/build, and dependency checks are documented as passed. These results do not establish production safety.

The full backend suite was run during the recovery consistency audit using synthetic fixtures and temporary test directories: **27 passed, 0 failed**, with one Starlette `TestClient` deprecation warning. The focused restored-database API smoke test was previously recorded as **1 passed, 0 failed**, with the same warning; it is included in the full suite. No real escrow or target-host recovery was performed.

Production/target-host recovery, actual offline escrow retrieval, migration upgrade/rollback, target-host rate-limit/load/proxy validation, and deployment controls remain unvalidated. **Production readiness: NOT READY.**

## Architecture overview

- **Frontend:** React single-page application with TypeScript, Vite, Tailwind CSS, React Router, Framer Motion, and a lazy React Three Fiber scene. Workspace routes call the API.
- **Backend:** FastAPI REST API with SQLite persistence for accounts, sessions, files, analyses, cryptographic operations, evidence, analytics, and rate-limit counters.
- **File storage and analysis:** Files are stored under generated names in the application data directory. Intake is size-bounded, signature-checked, non-executing, and limited to supported metadata/indicator analysis.
- **Cryptographic provider:** OpenSSL command-line/provider support for ML-KEM-768 and ML-DSA-65; `cryptography` supplies HKDF-SHA-256 and AES-256-GCM.
- **Operations:** Example Linux systemd/Nginx templates; environment secrets; SQLite migrations; encrypted backup/restore and key-rotation CLI described in operational documents. The templates and external operational procedures have not been validated on a target host.

## Implemented functionality

- Registration, login/logout, server-side sessions, Argon2id password hashing, CSRF protections, and ownership-scoped API access.
- File upload with size/type/signature checks, SHA-256, bounded entropy and metadata analysis, limited TXT indicator extraction, and safe ZIP/DOCX metadata inspection without extraction or execution.
- ML-KEM-768 key encapsulation with HKDF-SHA-256 and AES-256-GCM file encryption/decryption.
- ML-DSA-65 signatures over SHA-256 digest bytes and verification/tampering outcomes.
- Persisted application evidence, activity records, account-scoped analytics, CSV export, and PDF reports.
- SQLite migration v1, encrypted backup/restore tooling, transactional private-key envelope rotation, and SQLite-backed rate limiting, with local test coverage as detailed in the reports. Backup/restore and rotation are command-line operations; no recovery HTTP API endpoints are implemented. The migration runner rolls back a failing migration transaction but has no down-migrations or completed-upgrade rollback; only v1 exists.

## Technology stack

| Area | Technologies documented |
|---|---|
| Frontend | React 19, TypeScript, Vite, Tailwind CSS, React Router, Framer Motion, React Three Fiber |
| API | Python 3.11+, FastAPI |
| Persistence | SQLite |
| Password/session security | Argon2id, opaque server-side sessions, HttpOnly/SameSite cookies, CSRF validation |
| Cryptography | OpenSSL ML-KEM-768 (FIPS 203), ML-DSA-65 (FIPS 204); HKDF-SHA-256; AES-256-GCM; SHA-256 |
| Deployment examples | Linux, systemd, Nginx; target configuration is not production-validated |

## Testing results

The full backend suite was run during this consistency audit. It uses temporary directories and synthetic test data for recovery-related cases; no real escrow or target-host systems were accessed.

- **Backend:** 27 passed, 0 failed (2.51s). One Starlette deprecation warning reports that its `httpx`-backed `TestClient` integration is deprecated.
- **Restored-database API smoke test:** 1 passed, 0 failed, with one Starlette `TestClient` deprecation warning. It used synthetic data and a supplied synthetic master key in temporary directories, using `TestClient` with a fresh app lifespan in-process. It is not a separately deployed staging API or an actual escrow test.
- **Frontend:** `npm --prefix frontend run lint` and `npm --prefix frontend run build` are recorded as passed. The build reports a 918.93 kB minified lazy 3D scene chunk.
- **Browser:** Disposable-account and synthetic-file workflows were manually exercised. There is no automated browser E2E suite.
- **OpenSSL upstream fixtures:** ML-KEM-768 encapsulation 263/263, decapsulation 305/305; ML-DSA-65 signing 67/67 and verification 83/83; AES common vectors 313 tests, 0 errors, 1 FIPS-provider-only case skipped.
- **Dependencies:** The reports record no known vulnerabilities in the declared Python requirements, refreshed local Python tools, or frontend dependencies at the time audited. Application dependencies are not locked with hashes.

The recorded test counts are consistent between [FINAL_TEST_REPORT.md](./FINAL_TEST_REPORT.md), [DEVELOPMENT_PROGRESS.md](./DEVELOPMENT_PROGRESS.md), and [PROJECT_COMPLETION_REPORT.md](./PROJECT_COMPLETION_REPORT.md). They should not be read as evidence of external operational validation.

## Security assessment

[SECURITY_REVIEW.md](./SECURITY_REVIEW.md) reports no substantiated exploitable source-code vulnerability in its scoped review. This is not a penetration-test or independent cryptographic-audit result.

### Cryptographic algorithms and key management

- ML-KEM-768 is used for key establishment, not as a file cipher. HKDF-SHA-256 derives a 256-bit file key; AES-256-GCM authenticates and encrypts file content.
- ML-DSA-65 signs the 32-byte SHA-256 digest of file content. The provider availability check and application workflows concern ML-KEM-768 and ML-DSA-65 only.
- Local OpenSSL 4.0.3 default-provider listings included ML-KEM-512/768/1024 and ML-DSA-44/65/87; listing those variants is not evidence that the application supports or tests them.
- Private key PEM data is documented as AES-256-GCM-wrapped under the 32-byte `QV_MASTER_KEY`, with user/key-specific associated data. Key recovery depends on retaining the matching master key and its separately managed escrow copy. Losing both makes stored private keys unavailable.
- The upstream vector runs are not FIPS certification, NIST CAVP validation, or an independent cryptographic audit. Host OpenSSL/provider configuration and updates remain deployment responsibilities.
- SQLite evidence/audit records are mutable and are not an independent timestamp authority or tamper-proof chain of custody.

### Security findings

- **HIGH — Recovery, escrow, key rotation, and upgrade/rollback:** External escrow retrieval and target-host drills are not documented as completed. Only migration v1 exists; a real later-version upgrade/rollback cannot yet be tested.
- **MEDIUM — Rate-limit thresholds, trusted proxy identity, and load:** Local API tests exercise isolated 429 responses, but target proxy identity/spoof resistance, realistic concurrent load, SQLite resource behavior, and threshold suitability remain unvalidated.
- The review also records a **LOW** local build-tool advisory finding as resolved in the current workspace environment; each release/build environment still requires its own audit.
- Additional deployment controls remain unvalidated: TLS/reverse proxy, systemd/Nginx operation, filesystem/service-account isolation, production secrets integration, monitoring/alerting, and incident-response procedures.

### Documentation consistency correction

[SECURITY.md](./SECURITY.md) and [CRYPTOGRAPHY_DESIGN.md](./CRYPTOGRAPHY_DESIGN.md) previously stated that master-key rotation and backup/recovery workflows were not implemented. Source inspection confirms local backup/restore and key-rotation CLI tools exist, and their synthetic-data tests are documented. Those statements have been corrected to distinguish local implementation from external validation.

No recovery HTTP API endpoints exist. The migration runner currently contains only v1: it provides transaction rollback for a failing migration, not down-migrations or rollback of a completed upgrade. These local implementation facts do not prove external escrow retrieval or target-host operation.

## Known limitations

- Uploaded originals are not encrypted at rest. Protect the host, filesystem, and backups.
- Static analysis is limited metadata/indicator analysis, not malware detection. PDF/DOCX content parsing, PE import parsing, and dynamic analysis are unsupported; samples are not executed.
- No MFA, external identity provider, organization/role model, account recovery, key revocation, hardware-backed key storage, or multi-factor key recovery is documented.
- The database is a single SQLite instance; rate-limit capacity and multi-host behavior have not been validated. A distributed deployment would need shared, centrally managed limits.
- No later migration exists; no real upgrade/rollback has been exercised.
- No production dependency lockfile with hashes, automated browser E2E suite, full NIST CAVP validation, FIPS certification, or independent cryptographic audit is documented.
- Frontend build has a documented large lazy 3D scene chunk warning.

## Outstanding HIGH and MEDIUM findings

| Severity | Finding | Current evidence | Status |
|---|---|---|---|
| HIGH | Offline escrow retrieval; target-host backup restore, key operation, rotation, and recovery/rollback; schema upgrade/rollback | Local synthetic-data tests only; no actual escrow or target-host evidence. Schema upgrade is blocked because only v1 exists. | **OPEN**; schema upgrade sub-check **BLOCKED** |
| MEDIUM | Rate-limit threshold suitability, trusted forwarded-client identity/spoof resistance, concurrent load, and SQLite/resource behavior | Isolated local 429 tests only; no target-host load/proxy evidence. | **OPEN** |

See [EXTERNAL_VALIDATION_TRACKER.md](./EXTERNAL_VALIDATION_TRACKER.md) for role-based responsibilities, required access, detailed procedures, pass criteria, evidence, approvals, and blockers. See [RECOVERY_VALIDATION_RUNBOOK.md](./RECOVERY_VALIDATION_RUNBOOK.md) for the authorized non-production recovery validation plan. Neither document records completed external validation.

## External validation checklist

All items below remain **OPEN** unless explicitly marked **BLOCKED**. No validation is marked complete or approved.

- [ ] Obtain documented approval and access to the authorized, separate offline escrow processes for the backup passphrase and matching `QV_MASTER_KEY`; retain sanitized retrieval evidence, not secret values.
- [ ] In isolated non-production staging, restore an approved encrypted backup to a new service-owned directory; record database integrity/foreign-key, schema, permission, health/login, file/hash, evidence/report, and restored private-key operation results.
- [ ] In isolated staging, exercise key rotation and the documented recovery/rollback using a pre-rotation backup; retain sanitized key-version references and operation/integrity results.
- [ ] Implement a later migration before attempting a genuine version-to-version schema upgrade/rollback. This sub-check remains **BLOCKED** until such a migration exists; then test on isolated staging with pre/post schema/data and rollback evidence.
- [ ] Validate actual reverse-proxy and Uvicorn trusted-forwarded-address configuration, including direct and spoofed header cases.
- [ ] Run an approved staging load test for global, upload, crypto POST, and report/export limits; collect 429, latency, error, SQLite-lock, CPU, memory, and disk results, then approve thresholds.
- [ ] Validate target staging TLS/proxy, systemd/Nginx, service-account/filesystem permissions, secrets-manager integration, monitoring/alerting, and incident/recovery procedures.
- [ ] Obtain designated reviewer approval for each validation based on its required evidence. No approval is currently recorded.

Do not run these procedures using this handover as authorization. Follow the runbook’s approval and environment-separation requirements.

## Deployment prerequisites and restrictions

- Treat this as a local or controlled research prototype. Do not expose it directly to the public internet or use it for sensitive/regulated data.
- For local use, follow [README.md](./README.md); keep the API on loopback and use synthetic or otherwise approved data.
- The deployment guide describes a Linux systemd/Nginx shape: serve only built frontend assets; run one API process under a dedicated unprivileged account bound to loopback; terminate HTTPS at Nginx; keep database, file storage, and secrets outside the repository and web root.
- Use fresh environment-specific `QV_SESSION_SECRET` and base64-encoded 32-byte `QV_MASTER_KEY`; protect the latter in an independently managed offline escrow. Keep cookies secure over HTTPS and configure exact allowed origins.
- Confirm the service’s OpenSSL provider exposes ML-KEM-768 and ML-DSA-65. Algorithm availability does not imply FIPS validation.
- Use a reviewed, hash-locked dependency set before a reproducible release. Version ranges are currently documented; no production lockfile is provided.
- Review systemd/Nginx hardening, TLS, trusted proxy forwarding, upload limits, filesystem ownership/permissions, logging, backups, monitoring, and incident response in staging before any shared use.
- Backups omit `QV_MASTER_KEY` and `QV_SESSION_SECRET`. Keep secrets separately escrowed; restore only to a new isolated destination and verify with the matching key. Do not overwrite live data.
- Do not deploy publicly or claim production readiness until the HIGH and MEDIUM gates and required target-environment controls have been independently validated and approved.

## Final readiness decision

**PRODUCTION READINESS: NOT READY.**

The local functional and cryptographic checks documented by the project do not close the open HIGH and MEDIUM operational findings. Actual escrow retrieval, target-host restore/rotation/recovery, a real later-version migration upgrade/rollback, and rate-limit/proxy/load validation remain outstanding. Deployment templates are examples, not evidence of a validated production deployment.
