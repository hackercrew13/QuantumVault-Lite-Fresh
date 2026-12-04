# Final Test Report — Stage 10

**Run date:** 2026-11-16  
**Result:** Validation passed for the scenarios listed below. This is not a production certification.

## Test environment

- macOS ARM64; Python 3.11.2.
- Application OpenSSL CLI: 4.0.3, default provider.
- Cryptography package after hardening: `cryptography==50.0.2`.
- OpenSSL vector harness: upstream OpenSSL 4.0.3 source, commit `af1775b60dfa141a4ad762585052cabeb9f37e9e`, built locally for the test run.
- Browser checks used the local development frontend and API with disposable accounts and synthetic text data.
- The browser workflow was completed before the dependency-range update; the backend suite was rerun after the update with `cryptography==50.0.2`.

## Results

| Area | Validation performed | Result |
|---|---|---|
| Backend | `PYTHONPATH=backend backend/.venv/bin/python -m pytest -q backend/tests` | **27 passed**, 0 failed (2.51s). One Starlette deprecation warning: its `httpx`-backed `TestClient` integration is deprecated. Re-run during the recovery consistency audit using synthetic temporary test data; no real escrow or target-host systems were accessed. |
| Frontend | `npm --prefix frontend run lint` | **Passed.** |
| Frontend production build | `npm --prefix frontend run build` | **Passed.** Vite warns that the lazy 3D scene bundle is 918.93 kB minified. |
| Registration, login, logout | Registered a disposable browser account, signed out, logged in again, and observed the protected dashboard. Automated API tests also cover registration, login, logout, CSRF rejection, and unauthenticated API access. | **Passed.** |
| Protected frontend routes | Navigated to `/dashboard` after sign-out. The app redirected to `/login`; unauthenticated API calls returned 401. | **Passed.** |
| File upload and SHA-256 | Uploaded a synthetic TXT file in the browser. Its displayed SHA-256 matched independent `openssl dgst -sha256`: `f26a8ab37bc7813c812be569f13dd522b79c76a095a69b40993b3f48e8c40c38`. API tests also compare upload hashes with Python's SHA-256 result. | **Passed.** |
| ML-KEM-768 | Browser generated a key and completed encapsulation-backed file encryption and decryption. Backend tests verify shared-secret equality and reject modified encapsulations. | **Passed.** |
| AES-256-GCM and HKDF-SHA-256 | Browser decryption authenticated and recovered the original synthetic file. Backend tests cover round-trip and modified-tag rejection. OpenSSL AES vector fixtures were also run (details below). | **Passed.** |
| ML-DSA-65 | Browser generated a signing key and successfully signed and verified the file digest. Backend tests reject modified messages and invalid signatures. | **Passed.** |
| Tampering detection | API tests verify invalid KEM ciphertext and modified AEAD ciphertext are rejected with 422, invalid signatures are reported as invalid, and modified stored file content produces `Modified` evidence. | **Passed.** |
| Evidence persistence and reports | The browser displayed the persisted verified evidence record. API tests fetch its PDF report and check the response status, content type, and `%PDF` signature. | **Passed.** |
| Analytics and exports | Browser rendered account-scoped analytics. CSV returned HTTP 200 with the expected header; PDF returned HTTP 200 with a `%PDF-` signature. API tests also cover date filters, analytics results, and export response formats. | **Passed.** |
| Migrations, encrypted recovery, and key rotation | Tests cover fresh/idempotent migration, existing data preservation, malformed/future schema rejection, failed-migration rollback, encrypted database/storage backup and restore, private-key recovery using a supplied synthetic test master key, wrong-key rejection, wrong-passphrase/tamper rejection, unsafe archive and existing-destination rejection, successful key re-encryption, wrong-old-key rejection, and atomic rollback on an invalid key envelope. | **Passed** in isolated temporary directories; no target-host operations were performed. |
| Local recovery sequence | Ran an additional single synthetic-data flow chaining encrypted backup, restore to a new directory, storage and private-key verification with a supplied synthetic test key, then key rotation and verification that the old key no longer decrypts the envelope. | **Passed** locally. This did not exercise retrieval from the actual offline escrow, a target-host staging API, or a production host. |
| Recovery CLI subprocess integration | Invoked the actual backup, restore, and key-rotation modules as subprocesses using a temporary environment file and synthetic data; verified command output, restored storage/key access, and new-key-only decryption after rotation. | **Passed**. The test key was supplied to the isolated test process; actual escrow retrieval and target-host procedures remain untested. |
| Restored-database API smoke test | Created a synthetic account, uploaded file, and ML-DSA-65 key through the API; backed up and restored the data; started a fresh `TestClient` app lifespan against the restored directory; verified health, login, file/hash and key persistence; then signed and verified the restored file using the restored private key. | **1 passed, 0 failed** in the focused pytest run (one Starlette `TestClient` deprecation warning), using isolated temporary directories and a synthetic master key. This does not validate offline escrow retrieval or target-host operations. |
| Recovery HTTP API endpoints | Inspected the FastAPI route declarations in `backend/app/main.py`. Backup/restore and master-key rotation are separate command-line tools; `test_recovery_api.py` is a `TestClient` smoke test of normal application APIs against a locally restored test database, not a recovery endpoint test. | **Not implemented.** No recovery HTTP endpoints are declared. |
| API rate limits | Tested the global API, upload, crypto POST, and report/export caps by lowering thresholds in isolated API tests; requests above each cap returned HTTP 429. | **Passed**. Realistic concurrent/load behavior, production thresholds, and reverse-proxy client identity were not validated. |

### OpenSSL algorithm availability

`openssl list -kem-algorithms` and `openssl list -signature-algorithms` showed the following in the active default provider:

- ML-KEM-512, ML-KEM-768, and ML-KEM-1024.
- ML-DSA-44, ML-DSA-65, and ML-DSA-87.

The application currently uses only ML-KEM-768 and ML-DSA-65. Listing an algorithm in this local provider does not mean the application implements or tests every variant.

### Upstream known-answer and verification vectors

The OpenSSL 4.0.3 `test/evp_test` harness was built from source and run against upstream fixtures:

- `evppkey_ml_kem_768_encap.txt` (BoringSSL ML-KEM-768 encapsulation vectors): 263 tests, 0 errors, 0 skipped.
- `evppkey_ml_kem_768_decap.txt` (BoringSSL ML-KEM-768 decapsulation vectors): 305 tests, 0 errors, 0 skipped.
- `evppkey_ml_dsa_65_wycheproof_sign.txt`: 67 tests, 0 errors, 0 skipped.
- `evppkey_ml_dsa_65_wycheproof_verify.txt`: 83 tests, 0 errors, 0 skipped.
- `evpciph_aes_common.txt` (includes AES-GCM vectors, including NIST GCM material): 313 tests, 0 errors, 1 skipped. The skipped case requires an OpenSSL FIPS provider, which was not available in this local build.

These are upstream algorithm test fixtures executed by OpenSSL's harness. They are **not** evidence that this application, its deployment, or its OpenSSL module is FIPS validated; a full NIST CAVP certification process was not performed.

## Security and dependency checks

- `pip-audit -r backend/requirements.txt`: no known vulnerabilities after moving the declared cryptography range to `cryptography>=50,<51`; the resolved test environment used 50.0.2.
- `npm --prefix frontend audit`: no known frontend dependency vulnerabilities.
- `backend/.venv/bin/python -m pip check`: no broken requirements.
- After refreshing workspace tooling, `pip-audit --local` reported no known vulnerabilities; current `pip==26.3` and `setuptools==84.2.1`.

## Not validated

- There is no automated browser-test suite; the browser flows above were manual checks with disposable local data.
- Production TLS, reverse-proxy behavior, host isolation, secrets-management integration, systemd/Nginx operation, concurrent load, denial-of-service resistance, and monitoring/alerting were not exercised in a production-like environment. API rate-limit tests validate 429 behavior but do not establish safe production thresholds, trusted-proxy identity, or load capacity.
- Migration and recovery logic were tested locally using synthetic data and a supplied synthetic master key. The restored-database API smoke test uses `TestClient` with a fresh app lifespan in the test process; it is not a separately deployed staging service. No actual offline escrow retrieval or target-host backup/restore, rotation, or disaster-recovery drill was performed.
- Only migration v1 exists. There is no later migration to exercise as an actual version-to-version upgrade or target-host upgrade/rollback. The local failed-migration test covers transaction rollback for an intentionally failing migration, not rollback of a completed production upgrade. Migration support is not a down-migration or completed-upgrade rollback facility.
- Backup/restore and key rotation are CLI operations; no recovery HTTP API endpoints are implemented.
- No full NIST CAVP validation, FIPS certification, independent cryptographic audit, or all-variant application test was performed.

## Unresolved validation gates — NOT RESOLVED

The local tests below do not close either the HIGH recovery finding or the MEDIUM rate-limit finding. No HIGH or MEDIUM issue is considered resolved without the specified environment evidence.

### HIGH — Offline escrow, recovery, key rotation, and upgrade/rollback

- **Current evidence:** Local unit/integration tests and the synthetic restored-database API smoke test passed using temporary directories, temporary environment configuration, synthetic data, and a supplied synthetic test master key. These tests establish application behavior under those conditions only.
- **Required access:** The authorized secrets/escrow custodian must provide access to the actual approved offline escrow retrieval process in a non-production drill. A release/deployment operator also needs an isolated target-equivalent staging host with the intended service account, filesystem, secrets configuration, SQLite data path, OpenSSL provider, and service/proxy configuration. Do not copy secret values into reports or logs.
- **Validation still pending:** Retrieve the backup passphrase and matching `QV_MASTER_KEY` through their approved, separate procedures; create and identify a backup; restore into a new service-owned directory; start the isolated staging API with the matching key and staging session secret; verify database integrity/foreign keys, schema version, permissions, health, login, restored file/hash, and a private-key signing/verification operation. Exercise key rotation with the documented pre-rotation backup and protected new-key staging/activation process, verify operations after rotation, and demonstrate the documented recovery/rollback path. Record that actual escrow retrieval occurred. For schema upgrade/rollback, first implement a later migration: only v1 currently exists, so an actual version-to-version target-host upgrade cannot yet be run.
- **Evidence required to close:** Sanitized drill record identifying backup ID and key-version references (never key values), escrow retrieval confirmation from the custodian, timestamps and elapsed recovery time, archive/database integrity and foreign-key results, schema version, ownership/permission checks, health/login/file-hash results, successful private-key operation using restored data, rotation outcome, and documented rollback/recovery evidence. For an upgrade finding, include the actual migration version, pre/post schema and data checks, and staging upgrade plus recovery/rollback results.
- **Responsible party:** Designated security/secrets custodian for escrow retrieval; release/deployment owner and database operator for staging restore, rotation, and migration drill. No individual owner was identified in the inspected files.
- **Status:** OPEN. Local tests are not escrow or target-host evidence.

### MEDIUM — Rate-limit thresholds, proxy identity, and load behavior

- **Current evidence:** Isolated API tests cover global, upload, cryptographic POST, and report/export 429 responses. They do not establish safe production thresholds, behavior under concurrent load, resistance to client-address spoofing, or SQLite capacity on the target host.
- **Required access:** A representative non-production target host/staging environment using the actual reverse-proxy and Uvicorn trusted-forwarded-address configuration, plus approved traffic-generation access and visibility into application/proxy logs and host resource metrics.
- **Validation still pending:** Verify forwarded client addresses are accepted only from configured trusted proxies and cannot be spoofed directly; exercise independent clients and bursts/concurrent sustained traffic across global, upload, crypto, and report limits; check that each configured limit is enforced per intended identity and window; observe legitimate requests, 429 behavior, SQLite lock/error rates, latency, CPU, memory, and disk; then review/tune thresholds against approved traffic and capacity objectives.
- **Evidence required to close:** Dated staging load-test plan and results, tested proxy/Uvicorn configuration, sanitized request/outcome records showing per-client enforcement and spoofing checks, latency/error/429 and SQLite/resource metrics, and an approved threshold decision by the service owner.
- **Responsible party:** Platform/SRE or deployment operator for proxy and host instrumentation, with the backend/API owner for rate-limit interpretation and threshold changes. No individual owner was identified in the inspected files.
- **Status:** OPEN. Local 429 tests do not constitute target-host load validation.

### Other deployment validations still pending

Target-environment validation also remains outstanding for TLS and reverse-proxy configuration, service-manager/systemd and Nginx operation, filesystem/service-account isolation and permissions, production secrets-manager integration, monitoring/alerting, and operational denial-of-service/incident-response procedures. These require the release/deployment owner and platform/security operators on the intended staging host; retain sanitized configuration review, test outputs, permission checks, monitoring/alert evidence, and incident/recovery exercise records. Dependency locking with hashes, automated browser E2E coverage, and a future migration's unit/fixture tests can be prepared locally, but do not replace the target-environment gates above.

### Work possible without escrow or target-host access

- **Dependency lock:** Release engineering can add a hash-locked production dependency set and verify a clean reproducible install plus dependency audit. Evidence: lockfile and captured install/audit results.
- **Browser E2E:** QA/frontend owners can automate the currently manual browser flows locally. Evidence: automated run output covering the listed auth, upload, crypto, evidence, analytics, and export flows.
- **Future migration tests:** The backend owner can add a later migration and v1-to-later fixture/rollback tests when a schema change is actually introduced. Evidence: migration-specific test output; this still does not replace target-host upgrade/recovery evidence.

**Production readiness: NOT READY.**

See [DEPLOYMENT_GUIDE.md](./DEPLOYMENT_GUIDE.md) for deployment prerequisites and [PROJECT_COMPLETION_REPORT.md](./PROJECT_COMPLETION_REPORT.md) for the overall readiness decision.
