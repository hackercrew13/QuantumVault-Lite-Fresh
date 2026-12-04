# QuantumVault Lite — Submission Readiness Checklist

**Submission deadline:** 17 November 2026 (provided by the project owner)
**Project posture:** Academic research prototype; **not production-ready**.

## Repository and submission packaging

- [ ] Confirm the required submission format, size limit, naming rules, and whether source control history is required.
- [ ] Resolve the current Git state before submission: `git ls-files` reported **0 tracked files**, and the project files appeared as untracked. Confirm this is intentional; include the intended project files in the submission package or repository. Do not rely on an empty tracked-file list as a complete handover.
- [ ] Review `git status --short` before packaging. Do not blindly stage the whole workspace.
- [ ] Exclude local/generated artifacts: `backend/.venv/`, `frontend/node_modules/`, `frontend/dist/`, Python bytecode/cache directories, and local logs.
- [ ] Keep local `.env` files, runtime databases, backups, private keys, and certificates out of the submission. No local `.env`, SQLite database, recovery archive, or key/certificate file was found in this inventory.
- [ ] Keep only placeholder values in `.env.example` and `deploy/quantumvault.env.example`. Replace placeholders only in local ignored environment files; never include usable secrets.
- [ ] Check the final archive or upload contents before sending. Root `.gitignore` and `frontend/.gitignore` cover the main environment/dependency/build artifacts, but inspect the actual package rather than assuming ignore rules prove the package is clean.

## Structure and documentation

- [x] Frontend source is in `frontend/src/`; backend application code is in `backend/app/`.
- [x] Backend tests are in `backend/tests/`; Linux deployment examples are in `deploy/`; API details are in `docs/API.md`.
- [x] Project setup, security, cryptographic design, deployment, testing, progress, completion, recovery validation, and handover documents are present.
- [ ] Reconcile or exclude `PROJECT_AUDIT.md` as a current status report. It records **13** backend tests and says key rotation/recovery are not implemented; newer implementation/test reports and source inspection document **27** passing tests and local CLI backup/restore/rotation. Do not silently present the older report as current.
- [ ] Replace or clearly label `frontend/README.md`, which is still the generic React/Vite template rather than project-specific frontend documentation.
- [ ] Confirm whether the course requires a license, citations, acknowledgments, or an institution-specific cover page. No root license or academic citation document appeared in the inspected repository listing; do not choose a license without the owner/course's direction.
- [ ] `frontend/src/ModulePages.tsx` retains generic “not configured” module scaffolding. `AppRouter.tsx` routes workspace features to `WorkspaceModules.tsx` and uses `ModulePages.tsx` for authentication/toasts; do not use the unused generic `ModulePage` stub as evidence that the routed workspace is unimplemented.

## Setup and run commands

The root README documents a local macOS development path. Prerequisites: Python 3.11+, Node.js 20.19+ or 22.12+, npm, and an OpenSSL provider exposing ML-KEM-768 and ML-DSA-65.

From the repository root, initialize the environment once:

```sh
cp .env.example .env
# Replace both secret placeholders with fresh values; keep .env out of submission.
python3 -m venv backend/.venv
backend/.venv/bin/python -m pip install -r backend/requirements.txt
npm --prefix frontend ci
openssl list -kem-algorithms
openssl list -signature-algorithms
```

Set `QV_SESSION_SECRET` to at least 32 bytes of fresh random data and `QV_MASTER_KEY` to base64 encoding of exactly 32 random bytes. For local HTTP, set `QV_COOKIE_SECURE=false`. The API refuses to start if required settings or algorithms are unavailable.

Run the backend and frontend in separate terminals:

```sh
backend/.venv/bin/uvicorn --app-dir backend app.main:app --env-file .env --host 127.0.0.1 --port 8000
```

```sh
npm --prefix frontend run dev -- --host localhost
```

Open `http://localhost:5173`; API health is `http://localhost:8000/api/health`.

The frontend API client defaults to `http://localhost:8000/api`. Vite's environment is build-time; if overriding `VITE_API_BASE_URL`, confirm it is supplied in the environment Vite actually reads. Do not put backend secrets in frontend environment variables.

## Tests and checks

- [x] Backend test suite after the demo fix: `cd backend && .venv/bin/python -m pytest -q tests` — **28 passed, 0 failed, 1 warning in 2.50s**. The warning is Starlette's deprecation warning for its `httpx`-backed `TestClient` integration.
- [x] Frontend lint: `npm --prefix frontend run lint` — **passed**.
- [x] Frontend build/type check: `npm --prefix frontend run build` — **passed** (`tsc -b` and Vite). Vite warns that the lazy `QuantumScene` bundle is **918.93 kB minified**.
- [ ] If any project files change after these checks, rerun the relevant commands and replace the recorded results with actual output.
- [ ] Do not describe the test suite as a production recovery drill: recovery tests use synthetic data and temporary directories.

The live browser demo exposed a SQLite thread-affinity error on API requests. `backend/app/db.py` now permits the request-scoped connection to be used/closed by FastAPI worker threads, and `backend/tests/test_db.py` has a regression test. The complete backend suite passed after this non-cryptographic change; no cryptographic algorithm was changed.

## Implemented functionality and limitations

- Authentication includes registration/login/logout, server-side sessions, Argon2id password hashing, CSRF/origin checks, and user-scoped data.
- Upload/analysis is bounded and non-executing; supports SHA-256, metadata/entropy checks, limited text indicators, and safe archive metadata inspection. It is not malware detection. PDF/DOCX content parsing, PE import parsing, and dynamic analysis are unsupported.
- Cryptographic workflows use ML-KEM-768 for key establishment, HKDF-SHA-256 and AES-256-GCM for file encryption, and ML-DSA-65 signatures over SHA-256 digest bytes. The application does not implement all listed OpenSSL variants.
- Local command-line tools exist for encrypted database/storage backup/restore and master-key envelope rotation. There are no recovery HTTP endpoints. Actual offline escrow retrieval and target-host restore/rotation have not been validated.
- Only SQLite migration v1 exists. Failed migration transactions roll back; there are no down-migrations or rollback of a completed schema upgrade. A real version-to-version upgrade is not testable until a later migration exists.
- Uploaded originals are not encrypted at rest; SQLite evidence/audit records are mutable. No MFA, account recovery, organization/role model, key revocation, hardware-backed keys, or independent chain of custody is provided.
- OpenSSL algorithm availability and upstream test vectors are not FIPS certification, NIST CAVP validation, or an independent cryptographic audit.
- API limits have isolated 429 tests, not target-host proxy, spoof-resistance, capacity, or load validation.

## Security status and external validation

- **HIGH — Recovery/escrow/upgrade:** actual offline escrow retrieval and target-host backup/restore, key operation, rotation, and recovery/rollback remain **OPEN**. Schema upgrade/rollback remains **BLOCKED** until a later migration exists.
- **MEDIUM — Rate limits/proxy/load:** production threshold suitability, trusted forwarded-client identity/spoof resistance, concurrency, and SQLite resource behavior remain **OPEN**.
- TLS/reverse proxy, systemd/Nginx operation, host/filesystem permissions, production secrets-manager integration, monitoring/alerting, and incident-response procedures are not validated on a target host.
- Follow `RECOVERY_VALIDATION_RUNBOOK.md` and `EXTERNAL_VALIDATION_TRACKER.md` for required approvals and evidence. Do not imply external validation based on local tests.

## Screenshots to capture

The screenshots below were captured from the running local app using a disposable account and a harmless synthetic text file. `frontend/src/assets/hero.png` remains a product asset, not a UI screenshot.

- [x] Landing page (`/`) — [01-landing.png](./screenshots/submission/01-landing.png).
- [x] Login page with empty credential fields — [02-login.png](./screenshots/submission/02-login.png).
- [x] Registration page with empty credential fields — [03-registration.png](./screenshots/submission/03-registration.png).
- [ ] Authenticated dashboard populated with synthetic activity.
- [x] File upload result showing the observed SHA-256 and bounded analysis — [04-upload-analysis.png](./screenshots/submission/04-upload-analysis.png). The page shows the explicitly limited “not assessed” status.
- [ ] Cryptography page showing ML-KEM-768 and ML-DSA-65 workflows. Never show private-key material.
- [ ] Encryption/decryption success and original digest verification.
- [ ] Signature verification result and resulting evidence.
- [ ] Evidence list/detail and an individual report view.
- [ ] Analytics dashboard with synthetic activity.
- [ ] CSV/PDF export result or a sanitized report preview.
- [ ] Optional API health/OpenAPI view, if useful for the technical presentation.

The captured upload page shows only a synthetic `example.invalid` account identifier. No password, token, secret, or private key appears in these four saved screenshots. Before sharing screenshots, hide credentials, emails not intended for disclosure, cookies, tokens, local secret paths, private keys, and unrelated desktop/browser data. Label screenshots with the actual environment and do not stage or imply a production environment.

## Submission sign-off

- [ ] Source/document package reviewed; generated artifacts and secrets excluded.
- [ ] Current report and test output agree; stale `PROJECT_AUDIT.md` is corrected, replaced, or explicitly marked historical.
- [ ] Screenshots captured from the actual local demo, not fabricated.
- [ ] Known limitations and open external validation findings disclosed in the presentation.
- [ ] Final submission contains the intended files and opens/runs from the submitted package.
- [ ] Production readiness is stated as **NOT READY**.
