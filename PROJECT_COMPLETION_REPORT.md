# Project Completion Report — QuantumVault Lite

**Report date:** 2026-11-16  
**Project state:** Stages 3–9 are implemented as a research prototype. Stage 10 validation and documentation are complete for the checks recorded in [FINAL_TEST_REPORT.md](./FINAL_TEST_REPORT.md). This does **not** mean the project is production-ready.

## Delivered capabilities

- Responsive landing page and routed workspace for registration/login, file upload, cryptography, verification, evidence, analytics, and settings.
- FastAPI and SQLite persistence with Argon2id password hashing, server-side sessions, CSRF validation, and user-scoped file/key/evidence operations.
- Bounded non-executing file intake and limited static metadata analysis, SHA-256 hashing, and evidence/report generation.
- ML-KEM-768 key encapsulation with HKDF-SHA-256 and AES-256-GCM file encryption/decryption.
- ML-DSA-65 signatures over SHA-256 digest bytes and verification results.
- Persisted evidence, analytics, CSV export, and PDF reports.
- Transactional schema migration v1, encrypted offline database/storage backup and restore, and a tested offline master-key rotation command.
- SQLite-backed per-client request limits for the API, with tighter caps for upload, cryptographic POST, and report/export operations.
- Example systemd/Nginx deployment templates and operational guidance; they are not validated on a target production host.

## Verified outcomes

- Backend: 27 passed, 0 failed, including auth/CSRF, API rate limits, file ownership, upload validation, analysis, crypto round trips and tampering, evidence, analytics, report exports, migration behavior, encrypted backup/restore, and key rotation. One Starlette `TestClient` deprecation warning was emitted.
- A synthetic-data subprocess integration test passed through backup, restore, private-key verification using a supplied synthetic test master key, rotation, and rejection of the old key. This did not retrieve a key from the actual offline escrow or validate a target production host.
- An isolated restored-database API smoke test passed health and login checks, confirmed restored file/hash and key persistence, then signed and verified a file using the restored private key. It uses `TestClient` and a fresh app lifespan in the test process, not a separately deployed staging service; it does not substitute for an escrow or target-host recovery drill.
- Backup/restore and master-key rotation are command-line tools. No recovery HTTP API endpoints are implemented; the restored-database API smoke test exercises ordinary application endpoints after a local test restore.
- Frontend: lint and production build passed. The build retains a Vite warning for the 918.93 kB minified lazy 3D scene chunk.
- Browser: disposable-account registration, login, logout, protected-route redirect, synthetic file upload/hash, cryptographic workflow, evidence persistence, analytics view, and exports were exercised.
- OpenSSL: the local 4.0.3 default provider listed all three ML-KEM and ML-DSA variants. Upstream OpenSSL harness runs passed 263 encapsulation cases, 305 decapsulation cases, 67 ML-DSA sign cases, and 83 ML-DSA verify cases. AES common vectors ran 313 tests with one FIPS-provider-only test skipped.
- Dependency scans after updating `cryptography` to `>=50,<51` and refreshing local `pip`/`setuptools`: no known vulnerabilities in declared Python runtime requirements, the local environment, or frontend dependencies.

These results are limited to the exact checks and environment in the final test report. There is no complete automated browser suite or production-scale/load test.

## Outstanding limitations

- The migration runner currently contains only the initial v1 schema; no later version exists to exercise as a true version-to-version upgrade or target-host rollback. It rolls back a failing migration transaction; it has no down-migrations or completed-upgrade rollback facility. The failed-migration test is not evidence of rollback after a completed production upgrade. Backup/restore and key rotation have local test coverage only; actual offline escrow retrieval and target-host recovery drills are not validated.
- API rate limits have isolated 429 tests only. They have not been stress-tested or tuned against target-host traffic; forwarded client identity, spoof resistance, concurrency, and SQLite resource behavior remain unvalidated.
- No MFA, account recovery, multi-organization roles, hardware-backed keys, or key revocation is provided. Rotation requires the current master key; losing both the configured key and its offline escrow copy makes stored private keys unrecoverable.
- Uploaded originals are not encrypted at rest; the evidence database is mutable and is not an independent chain of custody.
- File analysis is bounded metadata/indicator analysis, not malware detection; several content and dynamic-analysis capabilities are unsupported.
- Algorithm test fixtures and provider availability are not FIPS certification or an independent cryptographic audit.
- Nginx/systemd templates, TLS, filesystem permissions, proxy behavior, monitoring, backup recovery, and deployment steps have not been validated on the target host.
- Production dependency versions are range-constrained but not locked with hashes.

## Unresolved validation gates — NOT RESOLVED

No HIGH or MEDIUM finding is closed by the local test results. The validation requirements are the same as those recorded in [FINAL_TEST_REPORT.md](./FINAL_TEST_REPORT.md) and [DEVELOPMENT_PROGRESS.md](./DEVELOPMENT_PROGRESS.md).

**HIGH — Offline escrow, recovery, key rotation, and upgrade/rollback (OPEN).** Local unit/integration tests used synthetic data, temporary directories/configuration, and a supplied synthetic test master key. The restored-database API smoke test uses `TestClient` with a fresh app lifespan in-process; it is not a deployed staging server. Required access: authorized secrets/escrow custodian and an isolated target-equivalent staging host with intended service account, filesystem, secrets configuration, SQLite data path, OpenSSL provider, and service/proxy setup. Pending: retrieve the backup passphrase and matching `QV_MASTER_KEY` via approved separate procedures; backup and restore to a new service-owned directory; check integrity/foreign keys, schema, permissions, health/login, restored file/hash, and private-key sign/verify; run rotation with the documented backup/new-key/rollback sequence. Only v1 exists, so implement a later migration before testing a real schema upgrade/rollback. Closure evidence: sanitized backup/key-version references, custodian confirmation of escrow retrieval, timestamps and recovery time, integrity/schema/permission checks, API/file/key-operation outcomes, rotation/rollback results, and migration pre/post checks. Responsible parties: secrets custodian, release/deployment owner, and database operator; no individuals are named in the inspected records.

**MEDIUM — Rate-limit thresholds, trusted proxy identity, and load (OPEN).** Local tests only demonstrate 429 responses in isolated API tests. Required access: representative non-production target host with actual reverse-proxy and Uvicorn trusted-forwarded-address configuration, approved load generation, and host/proxy/application telemetry. Pending: check that only configured proxies can set forwarded addresses; test direct and spoofed headers and multiple clients; run burst and sustained concurrent traffic against global, upload, crypto POST, and report/export groups; inspect per-client/window enforcement, legitimate requests, 429/error rates, SQLite locks, latency, CPU, memory, and disk; approve target thresholds. Closure evidence: dated plan/results, sanitized requests and outcomes, effective proxy configuration, spoofing checks, resource/error metrics, and service-owner approval. Responsible parties: platform/SRE or deployment operator and backend/API owner; no individuals are named.

**Other target-environment checks (OPEN):** TLS/reverse-proxy and service-manager/Nginx operation; filesystem/service-account isolation and permissions; production secrets-manager integration; monitoring/alerting; denial-of-service and incident-response procedures. These require the intended staging host and deployment configuration. Retain sanitized configuration reviews, executed check results, permission evidence, monitoring/alert tests, and an incident/recovery exercise record. Responsible parties: release/deployment owner with platform/security operators.

**Locally addressable work (does not close external gates):** Release engineering can add a hash-locked dependency set and retain clean-install/audit output; QA/frontend owners can automate the currently manual browser flows and retain test output; the backend owner can add a later migration and migration-specific fixture/rollback tests if a schema change is introduced. These local tasks do not substitute for escrow retrieval or target-host validation.

## Readiness decision

**Production readiness: NOT READY.**

Use only as a local or controlled research prototype with synthetic or otherwise approved data. Before shared or production use, validate a real schema upgrade/rollback, drill backup/restore and key rotation on the target host, establish independent master-key protection/recovery, lock dependencies, load-test API rate limits, and validate TLS/proxy settings, host isolation, permissions, monitoring, and incident response. See [SECURITY_REVIEW.md](./SECURITY_REVIEW.md) and [DEPLOYMENT_GUIDE.md](./DEPLOYMENT_GUIDE.md).
