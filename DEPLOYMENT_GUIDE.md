# Deployment Guide

QuantumVault Lite is an academic research prototype. The files under [`deploy/`](./deploy) are example templates for a Linux host using systemd and Nginx; they have not been tested on a production host. Do not expose the application publicly until the open gates in [SECURITY_REVIEW.md](./SECURITY_REVIEW.md) are addressed.

## Deployment shape

- Build the frontend as static assets and serve `frontend/dist` from Nginx.
- Run one API process under a dedicated unprivileged service account, bound to loopback only.
- Terminate HTTPS at Nginx and proxy `/api/` to the loopback API.
- Keep the SQLite database, uploaded files, and environment secrets outside the repository and outside the web root.

The supplied templates are:

- [`deploy/quantumvault.service`](./deploy/quantumvault.service) — example systemd unit.
- [`deploy/nginx-quantumvault.conf`](./deploy/nginx-quantumvault.conf) — example Nginx site.
- [`deploy/quantumvault.env.example`](./deploy/quantumvault.env.example) — runtime environment template without usable secrets.

Replace the example hostname and paths. Review the unit's systemd hardening options and Nginx TLS configuration for the target operating system before enabling either file.

## Runtime environment

Create a root-owned environment file such as `/etc/quantumvault-lite/quantumvault.env`. Set permissions so only root and the service account can read it; never put real values in the repository.

| Variable | Required | Production guidance |
|---|---:|---|
| `QV_SESSION_SECRET` | Yes | At least 32 bytes of unpredictable secret data. Generate a fresh value for each environment. |
| `QV_MASTER_KEY` | Yes | Base64 encoding of exactly 32 random bytes. Keep it in an independently managed offline escrow; losing both the configured key and escrow copy makes stored private keys unavailable. |
| `QV_DATA_DIR` | No | Persistent writable state directory, e.g. `/var/lib/quantumvault-lite`. Contains `quantumvault.sqlite3` and `storage/`. |
| `QV_OPENSSL_BINARY` | No | Absolute path to the OpenSSL CLI exposing ML-KEM-768 and ML-DSA-65 from its active provider. |
| `QV_COOKIE_SECURE` | No | Set `true` for HTTPS. The application defaults to secure cookies if unset. |
| `QV_ALLOWED_ORIGINS` | No | Exact browser origin(s), e.g. `https://vault.example.com`; no trailing path. |
| `QV_MAX_UPLOAD_BYTES` | No | Defaults to 25 MiB. Keep the reverse proxy limit slightly above the app's limit for multipart overhead. |
| `QV_ALLOWED_BINARY_EXTENSIONS` | No | Leave unset unless there is a specific need to accept additional binary extensions. |
| `QV_LOG_LEVEL` | No | Defaults to `INFO`; use a supported logging level and protect logs as operational data. |
| `VITE_API_BASE_URL` | Build time | Set before the frontend build, e.g. `https://vault.example.com/api`. It is compiled into frontend assets, not read by the API at runtime. |

Generate secret values on a trusted host:

```sh
openssl rand -hex 32
openssl rand -base64 32
```

Use the first output for `QV_SESSION_SECRET` and the second for `QV_MASTER_KEY`. Do not reuse example or development secrets. A production secrets manager is preferable to a plaintext environment file.

Check the exact OpenSSL executable the service will use:

```sh
/usr/bin/openssl version
/usr/bin/openssl list -kem-algorithms
/usr/bin/openssl list -signature-algorithms
```

The active provider must advertise ML-KEM-768 and ML-DSA-65. Algorithm availability is not FIPS validation.

## Build and install

1. Prepare a supported Linux host and a dedicated `quantumvault` user/group. Install compatible Python, Node.js/npm, OpenSSL, Nginx, and systemd packages from trusted sources.
2. Deploy a reviewed source release under `/opt/quantumvault-lite`. Do not serve the source tree or the backend data directory from Nginx.
3. Create `/var/lib/quantumvault-lite` owned by the service account with restrictive permissions (for example, mode `0700`).
4. Create the runtime environment file from the example, populate fresh secrets, set the exact public origin, set `QV_COOKIE_SECURE=true`, and restrict file permissions.
5. Create a Python virtual environment and install backend dependencies using a reviewed, locked dependency set. The repository currently uses version ranges in `backend/requirements.txt` and does not provide a production lockfile; generate and review a lock with hashes before a reproducible production release.
6. Confirm the selected OpenSSL provider exposes the required algorithms, then run the backend test suite and dependency audit in the release build environment.
7. Build the frontend with its production API URL:

   ```sh
   VITE_API_BASE_URL=https://vault.example.com/api npm --prefix frontend run build
   ```

8. Copy only `frontend/dist` to the configured Nginx web root. Install and review the systemd and Nginx templates from `deploy/`; replace example hostnames, file paths, and certificate paths.
9. Run `nginx -t`, inspect the rendered systemd unit with `systemd-analyze verify`, then enable Nginx and the API service only after the target host's permissions and network policy have been reviewed.
10. Verify HTTPS, `/api/health`, registration/login, an upload, a complete crypto round trip, verification, and exports in a staging environment using synthetic data.

Do not bind Uvicorn to a public interface. The example unit binds it to `127.0.0.1` and trusts forwarded headers only from loopback; keep Nginx as the only network entry point and verify that proxy behavior in staging.

## Database initialization and migration

On startup, a versioned SQLite migration runner applies numbered migrations transactionally. Version 1 creates the current schema; databases already marked version 1 are left intact. The runner rejects malformed or newer unsupported schema versions rather than attempting a downgrade. Future schema changes must append a migration; there are no later schema migrations in this release, so a real version-to-version upgrade has not yet been exercised.

Before any code or schema upgrade:

1. Stop the API service and create an encrypted backup using the procedure below.
2. Review schema changes in the new release and test them against a restored copy of the database.
3. Keep the prior application release and the matching database, storage, and secrets together as a rollback point.
4. The runner rolls back a failed individual migration transaction; it has no automatic down-migrations. Restore the pre-upgrade backup to a separate directory to roll back a completed upgrade.
5. Do not resume production traffic until the upgraded instance passes staging checks.

Migration tests cover fresh initialization, idempotent initialization/data preservation, malformed and future schema versions, and rollback of a failed migration. They do not prove a future production schema upgrade or target-host rollback.

## Backup and recovery

The recovery CLI creates an encrypted archive of the SQLite online backup and regular files in `QV_DATA_DIR/storage/`. It uses a passphrase-derived Scrypt key and AES-256-GCM authentication; it rejects unsafe archive paths, verifies SQLite integrity and foreign keys, and restores only to a new destination directory. The backup does **not** contain `QV_MASTER_KEY` or `QV_SESSION_SECRET`. Keep the matching secrets in an independently managed offline secrets escrow, separate from both the application host and backup storage. Record which key version matches each backup without recording the key value alongside it. Losing both the live `QV_MASTER_KEY` and its escrow copy makes the stored private keys unrecoverable.

Stop the API before backup or restore. Run the CLI from the release root with the release virtual environment and a protected environment file:

```sh
sudo install -d -o quantumvault -g quantumvault -m 0700 /var/backups/quantumvault-lite
sudo -u quantumvault env PYTHONPATH=/opt/quantumvault-lite/backend \
  /opt/quantumvault-lite/backend/.venv/bin/python -m app.recovery \
  --env-file /etc/quantumvault-lite/quantumvault.env \
  backup /var/backups/quantumvault-lite/pre-upgrade.qvb
```

The command prompts twice for a passphrase of at least 16 characters. Choose a unique output filename; existing backups are never overwritten. Store the passphrase separately from the backup. Keep backups off-host, restrict access, and periodically test restore. Never place backup files in the frontend web root or source repository.

To restore, create a new service-owned parent directory and restore to a destination that does not already exist:

```sh
sudo install -d -o quantumvault -g quantumvault -m 0700 /var/lib/quantumvault-recovery
sudo -u quantumvault env PYTHONPATH=/opt/quantumvault-lite/backend \
  /opt/quantumvault-lite/backend/.venv/bin/python -m app.recovery \
  --env-file /etc/quantumvault-lite/quantumvault.env \
  restore /var/backups/quantumvault-lite/pre-upgrade.qvb \
  /var/lib/quantumvault-recovery/restored
```

The command prompts for the backup passphrase. Test the restored copy in an isolated staging instance, configure that instance to use the restored directory and the matching `QV_MASTER_KEY`, and verify login, file access, and private-key decryption before returning it to service. Unit tests cover database/storage round-trip, wrong passphrase and tamper rejection, existing destinations, and unsafe archive paths. A subprocess integration test runs the backup, restore, and rotation CLIs against synthetic data and confirms private-key access before and after rotation. A production-host restore drill, retention policy, and recovery objectives have not been validated.

### Staging recovery drill

Before release, and periodically thereafter, perform a drill with synthetic or approved test data in an isolated staging environment:

1. Create an encrypted backup and confirm that the backup passphrase and the corresponding `QV_MASTER_KEY` are separately retrievable through their approved processes.
2. Restore to a new, service-owned data directory; do not overwrite the live data directory.
3. Start an isolated staging API configured with that restored `QV_DATA_DIR`, the matching escrowed `QV_MASTER_KEY`, a staging session secret, and the intended OpenSSL provider.
4. Verify health, login, restored file access and SHA-256, and a private-key operation using a key that existed at backup time. Check logs, file ownership/permissions, and the schema version.
5. Record the backup identifier, key-version reference, elapsed recovery time, checks, and any corrective action. Keep the staging instance isolated from production traffic.

After master-key rotation, escrow the new key and associate it with backups created after rotation. Keep the old key available for backups created before rotation for the full retention period. The code tests verify that a restored encrypted key opens with the matching external master key and rejects a different key; the operational escrow and staging procedure itself has **not** been executed or validated on a target host.

### Master-key rotation

Rotation re-encrypts all stored private-key envelopes in one SQLite transaction. It cannot recover a lost key. Stop the API, make and verify a pre-rotation encrypted backup, and preserve the old key with that backup. Generate and securely stage the new 32-byte base64 key in the secrets manager **before** running the command; you will enter it twice at the prompts. Ensure the command reads the current key from the environment file (or an identical `QV_MASTER_KEY` already in the process environment):

```sh
sudo systemctl stop quantumvault
sudo -u quantumvault env PYTHONPATH=/opt/quantumvault-lite/backend \
  /opt/quantumvault-lite/backend/.venv/bin/python -m app.rotate_master_key \
  --env-file /etc/quantumvault-lite/quantumvault.env
```

After a successful command, update the protected environment/secrets configuration to the staged new value **before** restarting the API. Then verify key-backed operations. Keep the pre-rotation backup and old key together until the new deployment is validated; rollback requires restoring that backup and restoring its matching old key. Rotation is unit-tested for successful re-encryption, rejection with a wrong old key, and transaction rollback when an envelope cannot be authenticated. The operator procedure has not been exercised on a production host.

## Logging and operations

The API writes application logs to standard error; systemd can collect these in the journal. Configure rotation, access controls, retention, alerting, and an incident-response process at the host level. Avoid logging secrets, request bodies, uploaded contents, private keys, or session tokens. Audit events stored in SQLite are useful application records but are mutable and are not independent forensic evidence.

The API rate-limits each client address to 120 requests per minute overall, with additional route-group caps of 10 uploads/minute, 30 POST cryptographic requests/minute, and 10 report/export requests/minute. Registration and login also retain their stricter caps of 5/minute and 10/minute, respectively. These SQLite-backed counters apply across application processes sharing the same database, but have not been load-tested. Because limits depend on the client address as seen by Uvicorn, configure and verify trusted proxy forwarding; never trust forwarded headers from arbitrary clients. Review the defaults against expected usage, then validate rate behavior and SQLite resource contention under realistic staging load. Apply an edge proxy/WAF limit as an additional layer. Monitor disk space, SQLite availability, OpenSSL provider startup failures, 4xx/5xx rates, and backup completion.

## Current readiness

The deployment templates and procedures are preparation examples, not proof of a production deployment. Production readiness remains **NOT READY** pending at least: a real schema-upgrade and rollback drill, production-host backup/restore and key-rotation validation, validation of independent offline master-key escrow (a lost key cannot be recovered without its escrow copy), rate-limit and SQLite behavior under target-host load, locked dependencies, target-host TLS/proxy/permission validation, and operational monitoring.
