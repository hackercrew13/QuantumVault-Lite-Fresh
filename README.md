# QuantumVault Lite

QuantumVault Lite is an academic research prototype for file intake, explainable static metadata analysis, post-quantum key establishment, authenticated file encryption, signatures, evidence, and analytics. It does not execute uploaded samples and it does not make malware verdicts.

## Architecture

- **Frontend:** React 19, TypeScript, Vite, Tailwind CSS, React Router, Framer Motion, and a lazy-loaded React Three Fiber scene.
- **Backend:** FastAPI REST API with SQLite persistence.
- **Password hashing:** Argon2id (`argon2-cffi`).
- **File analysis:** Bounded, non-executing Python pipeline; upload size/type/signature checks; SHA-256; entropy; limited text IoC extraction; ZIP metadata inspection without extraction.
- **Cryptography:** OpenSSL provider for ML-KEM-768 and ML-DSA-65; `cryptography` for HKDF-SHA-256 and AES-256-GCM. Private keys are encrypted at rest with an application master key.

## Requirements

- Python 3.11+, Node.js 20.19+ (or 22.12+), and npm (macOS, Linux, or Windows).
- OpenSSL 3.5+ / 4.x with the FIPS 203 `ML-KEM-768` and FIPS 204 `ML-DSA-65` algorithms available. The API checks provider support at startup and fails explicitly if either algorithm is missing.
- The frontend and API are run as separate local processes.

## Setup

From the repository root:

1. Create a local environment file and replace both secret placeholders with fresh random values. Do not commit `.env`.

   ```sh
   cp .env.example .env
   ```

   Generate the values with:

   ```sh
   openssl rand -hex 32
   openssl rand -base64 32
   ```

   Use the first output for `QV_SESSION_SECRET` (at least 32 bytes). Use the second output for `QV_MASTER_KEY` (base64 for exactly 32 bytes). For HTTPS deployment, set `QV_COOKIE_SECURE=true`; local HTTP development uses `false`.

2. Install backend dependencies:

   **macOS / Linux:**
   ```sh
   python3 -m venv backend/.venv
   backend/.venv/bin/python -m pip install -r backend/requirements.txt
   ```

   **Windows (PowerShell):**
   ```powershell
   python -m venv backend\.venv
   backend\.venv\Scripts\python -m pip install -r backend\requirements.txt
   ```

3. Install frontend dependencies:

   ```sh
   npm --prefix frontend ci
   ```

4. Confirm the selected OpenSSL provider exposes both post-quantum algorithms:

   ```sh
   openssl list -kem-algorithms
   openssl list -signature-algorithms
   ```

   Set `QV_OPENSSL_BINARY` in `.env` to the compatible executable if `openssl` on `PATH` is not the desired provider.

## Run locally

Start the API from the repository root:

```sh
backend/.venv/bin/uvicorn --app-dir backend app.main:app --env-file .env --host 127.0.0.1 --port 8001
```
*(On Windows, use `backend\.venv\Scripts\uvicorn`.)*

In another terminal:

```sh
npm --prefix frontend run dev -- --host localhost
```

Open `http://localhost:5174`. API health is at `http://localhost:8001/api/health`; interactive API documentation is at `http://localhost:8001/api/docs`.

## Tests and checks

```sh
cd backend
./.venv/bin/python -m pytest -q
cd ..
npm --prefix frontend run lint
npm --prefix frontend run build
```

The cryptographic tests use generated test keys and synthetic test strings only. They do not use or execute malware.

## Security and research limitations

- Keep the API bound to loopback for local research. Do not expose this prototype directly to the public internet.
- Use TLS, a hardened reverse proxy, backups, access monitoring, and a managed secrets/key-rotation process before any shared deployment.
- The SQLite audit table is an application log, not tamper-proof or independently protected storage.
- Uploaded originals are stored in the local data directory and are not automatically encrypted at rest; use the explicit cryptography workflow to produce encrypted copies. Protect the host, filesystem, and backups.
- See [DEPLOYMENT_GUIDE.md](./DEPLOYMENT_GUIDE.md) for example systemd/Nginx templates and the migration, backup, and recovery limitations. These templates are not production-validated.
- Static analysis is limited and explainable. Entropy is not a malware verdict; PDF/DOCX content parsing, import-table inspection, and dynamic analysis are explicitly unsupported.
- ZIP members are not extracted. Unsafe paths, encrypted entries, excessive entry counts, expansion sizes, and compression ratios are rejected.
- ML-KEM is used only to establish shared key material; HKDF derives an AES-256-GCM file key. ML-DSA signs the SHA-256 digest bytes. See [CRYPTOGRAPHY_DESIGN.md](./CRYPTOGRAPHY_DESIGN.md).
- See [SECURITY.md](./SECURITY.md) for security boundaries and [docs/API.md](./docs/API.md) for API details.

## Progress

The delivered and pending stage status is tracked in [DEVELOPMENT_PROGRESS.md](./DEVELOPMENT_PROGRESS.md). This remains a research prototype and should not be treated as a finished production security product.
