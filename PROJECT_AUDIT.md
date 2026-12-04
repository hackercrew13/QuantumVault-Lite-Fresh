# QuantumVault Lite — Project Audit

## Current architecture

- **Frontend:** React 19, TypeScript, Vite 8, Tailwind CSS 4, React Router, Framer Motion, Recharts, and a lazily loaded React Three Fiber scene.
- **Backend:** FastAPI with SQLite persistence, Argon2id password hashing, cookie sessions, CSRF/origin validation, and user-owned resources.
- **File processing:** Size-limited upload, filename/signature validation, SHA-256 integrity hashes, bounded static metadata checks, and safe ZIP/DOCX metadata inspection without extraction or execution.
- **Cryptography:** OpenSSL-provider ML-KEM-768 and ML-DSA-65; HKDF-SHA-256 and AES-256-GCM; AES-GCM-wrapped private keys in SQLite.
- **Documentation/tests:** Setup, API, security, and cryptographic-design docs; focused backend API/crypto tests; frontend lint and production build.

The backend directory and dashboard were initially only scaffolds. Stages 3–9 have since been implemented; the current dashboard uses persisted API data rather than the original sample metrics/activity.

## Implemented modules

- Public landing page at `/`, with reduced-motion behavior, WebGL fallback, and a deferred 3D scene.
- Public `/login` and `/register`; protected `/dashboard`, `/upload`, `/cryptography`, `/verification`, `/evidence`, `/analytics`, and `/settings`.
- Argon2id registration/login, opaque hashed sessions, HttpOnly/SameSite cookies, signed double-submit CSRF, origin checking, rate limiting, logout, and account-scoped API access.
- Supported file signature checks, upload limits, SHA-256, entropy and limited text IoC extraction, ZIP/DOCX metadata checks, file history, and individual PDF analysis reports.
- ML-KEM-768 key establishment, HKDF-derived AES-256-GCM encryption, ML-DSA-65 signatures over SHA-256 digest bytes, authenticated decryption, ciphertext downloads, and operation history.
- Verification/evidence records, file integrity checks, audit history, evidence PDF reports, real database analytics, date/search filters, pagination, and filtered CSV/PDF exports.

## Verification

- Backend: `PYTHONPATH=backend backend/.venv/bin/pytest -q backend/tests` — 13 tests pass after the latest test additions.
- Frontend: `npm --prefix frontend run lint` and `npm --prefix frontend run build` pass.
- Browser: Local registration and rendering of the protected dashboard and analytics page were exercised against a disposable local API/data directory.
- The backend test run currently emits a Starlette deprecation warning about the `httpx`-backed `TestClient`.
- Vite reports the lazy 3D scene chunk above its 500 kB minified advisory threshold; this chunk is not in the initial route bundle.

## Security and research limitations

- This is a local academic prototype, not a production security product. It has not had an independent security or cryptographic review.
- Uploaded originals are stored in the local data directory and are not automatically encrypted at rest. The crypto workflow creates separate encrypted outputs.
- Static analysis is limited and never executes samples or issues malware verdicts. PDF/DOCX content parsing, PE import parsing, and dynamic analysis are unsupported.
- SQLite audit/evidence records are mutable application data, not an independent or tamper-proof chain of custody.
- MFA, external identity, organizations/roles, account recovery, key rotation/revocation/recovery, managed key storage, retention controls, external monitoring, and cross-instance analytics are not implemented.
- Startup requires an OpenSSL provider exposing ML-KEM-768 and ML-DSA-65; no silent algorithm fallback is performed.

## Before any shared or production deployment

Use TLS and a hardened reverse proxy; isolate the service and file storage; establish managed secrets/key rotation and recovery; add independent audit retention and monitoring; define data retention and backup policies; assess privacy/regulatory requirements; add MFA and account/key recovery; complete threat modeling and independent security/cryptographic review; and automate end-to-end browser tests. Keep the current service bound to loopback for local research.

See [DEVELOPMENT_PROGRESS.md](./DEVELOPMENT_PROGRESS.md) for stage-level details, [README.md](./README.md) for setup, [SECURITY.md](./SECURITY.md) for boundaries, [CRYPTOGRAPHY_DESIGN.md](./CRYPTOGRAPHY_DESIGN.md) for crypto workflows, and [docs/API.md](./docs/API.md) for API behavior.
