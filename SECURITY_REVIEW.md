# Security Review — Stage 10

**Review date:** 2026-11-16  
**Disposition:** No substantiated exploitable source-code vulnerability was identified in the read-only code review. The project is **not production-ready** because operational controls and abuse protection remain incomplete or unverified.

Severity labels below are this review's risk assessment, not CVSS scores. Confidence describes confidence in the finding, not the likelihood of an attack.

## Findings

| # | Severity | Finding | Evidence and impact | Status |
|---|---|---|---|---|
| 1 | 🟠 HIGH | Recovery and upgrade procedures remain operationally unvalidated | A versioned SQLite migration runner, encrypted backup/restore tooling, and transactional master-key rotation are implemented and covered by tests. A chained synthetic-data backup/restore/key-rotation sequence passed both locally and through the CLI subprocess test. This release has only schema migration v1, so a real schema upgrade/rollback has not been exercised; offline key escrow retrieval and the recovery sequence have not been drilled on a target host. Losing both the live and escrowed `QV_MASTER_KEY` makes stored private keys unavailable. | Partially mitigated and locally exercised; production blocker until escrow retrieval and target-host recovery/upgrade drills are independently validated. |
| 2 | 🟡 MEDIUM | Request-rate controls need target-host validation | The API now applies a shared SQLite-backed cap of 120 requests/minute per client address, plus 10 uploads/minute, 30 POST cryptographic operations/minute, and 10 report/export requests/minute. Existing registration (5/minute) and login (10/minute) limits remain. Global, upload, crypto, and report caps are tested, but have not been load-tested; address identity depends on correctly configured trusted proxy headers. | Mitigated in application code; validate thresholds, proxy identity, and resource behavior under realistic target-host load. |
| 3 | ⚪ LOW | Previously vulnerable local build tools were refreshed | The initial local audit found advisory entries in `pip==22.3.1` and `setuptools==65.5.0`. The configured workspace environment has since been updated to `pip==26.3` and `setuptools==84.2.1`; a subsequent `pip-audit --local` reported no known vulnerabilities. | Resolved in the current workspace virtual environment; repeat the tooling audit in each release/build environment. |

The code review did not substantiate a source-level exploit in authentication, authorization, file ownership, CSRF, upload validation, storage naming, archive path handling, or key ownership. That is a scoped review result, not a penetration-test guarantee.

## Controls observed

- Passwords are hashed with Argon2id. Sessions use random opaque tokens whose hashes are stored server-side; session cookies are HttpOnly, SameSite=Lax, and Secure by default.
- Unsafe requests require the signed double-submit CSRF token. Configured origins are checked, and CORS credentials are limited to configured origins.
- User/file/key/evidence operations use authenticated ownership-scoped lookups. Non-owned file and key identifiers return not-found responses.
- SQL values are parameterized. User filenames are not used as storage paths; files are assigned generated storage names. ZIP/DOCX members are inspected without extraction, and unsafe archive paths are rejected.
- Upload sizes are limited at the request and file-read layers. File type and content signatures are checked; uploaded samples are not executed.
- Private keys are AES-256-GCM encrypted with the application master key and user/key-specific associated data. Ownership/key mismatch or envelope authentication failure is rejected.
- Versioned SQLite migrations execute transactionally and reject malformed or newer unsupported schema versions. Encrypted backups use Scrypt and AES-256-GCM; restore rejects unsafe archive paths and validates SQLite integrity and foreign keys. Master-key rotation rewraps all stored private-key envelopes transactionally.
- The backup, restore, and rotation command-line entry points have a synthetic-data subprocess integration test that exercises the sequence using separate temporary environment files.
- An isolated API smoke test passes against a restored database: it checks health, login, restored file/key persistence, and successful signing with the restored private key. This is local test evidence only, not validation of offline escrow retrieval or a target-host recovery drill.
- API request limits apply globally and to upload, POST cryptographic, and report/export route groups; tests confirm 429 responses at the configured thresholds.
- Unhandled API errors are logged server-side and returned as a generic 500 response. Security response headers are applied by the API middleware.
- The SQLite audit/evidence data is application-managed and mutable; it is not an immutable or independently timestamped chain of custody.

## Dependency review

- The initial declared `cryptography==48.0.1` resolution was reported by `pip-audit` for CVE-2026-69247, CVE-2026-69248, and CVE-2026-69249. The affected certificate-verification and PKCS#7 decryption paths are not used by the current application, but the manifest's `<49` bound prevented selecting the listed fixes.
- The dependency constraint is now `cryptography>=50,<51`. The resolved version tested was 50.0.2, and `pip-audit -r backend/requirements.txt` reported no known vulnerabilities.
- After refreshing the local build tools to `pip==26.3` and `setuptools==84.2.1`, `pip-audit --local` also reported no known vulnerabilities. `pip check` reported no broken requirements.
- `npm --prefix frontend audit` reported zero known frontend vulnerabilities.
- The separate local-tooling scan described in finding 3 must not be confused with the declared application runtime dependency scan.

## Residual limitations and deployment gates

- Application request throttling uses SQLite counters keyed by the client address seen by Uvicorn. The current thresholds are intended as conservative defaults, not load-tested capacity limits. A reverse proxy must be configured so trusted forwarded addresses are handled correctly; do not trust forwarded headers from arbitrary clients. A distributed deployment would need shared, centrally managed limits.
- A development attempt using frontend host `127.0.0.1` while the API configuration used `localhost` failed strict CSRF/cookie handling. The documented `localhost` development flow passed. Keep the frontend origin, API URL, and allowed-origin configuration consistent.
- Uploaded originals remain in the data directory and are not encrypted at rest. Protect the host, filesystem, and backups.
- No MFA, account recovery, organization/role model, key revocation, or hardware-backed key storage is provided. There is no application-level recovery if both the configured master key and its offline escrow copy are lost. Rotation is implemented, but requires the current key and a coordinated operator change to the protected secret store.
- The deployment guide defines a separate offline master-key escrow and staging recovery drill. These are operator procedures, not application-enforced controls, and were not exercised in this review.
- The application checks that its configured OpenSSL CLI exposes ML-KEM-768 and ML-DSA-65. It does not validate that the provider is FIPS-certified. No independent cryptographic audit was performed.
- Static analysis is limited metadata/indicator analysis, not malware detection. PDF/DOCX content parsing, PE import parsing, and dynamic analysis are unsupported.
- The example Nginx and systemd files are templates, not a deployed or operationally validated production configuration. TLS, filesystem permissions, backup restore, future schema upgrades/rollback, key rotation, monitoring, and incident-response procedures must be validated in the target environment.

**Production readiness: NOT READY.** Complete recovery and upgrade drills, validate offline master-key escrow and rate-limit behavior under target-host load, and validate target-environment controls before handling real or sensitive data.
