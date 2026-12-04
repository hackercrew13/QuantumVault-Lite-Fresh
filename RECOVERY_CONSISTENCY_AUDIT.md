# QuantumVault Lite — Recovery Implementation and Documentation Consistency Audit

## Scope and method

This audit inspected the recovery and database implementation under `backend/app/`, the relevant tests under `backend/tests/`, and the security, cryptography, deployment, validation, runbook, tracker, and handover documents listed in the request.

The backend test suite was run using only its isolated temporary directories and synthetic fixtures. No real escrow system, production data, or target host was accessed. No production recovery operation was performed.

## Executive findings

- Encrypted backup creation, restoration, and master-key envelope rotation are implemented as local command-line/library functionality and have synthetic-data tests.
- Restore code authenticates the encrypted payload and checks archive structure, SQLite integrity, schema version, and foreign keys. The integrity paths are not all covered by dedicated negative tests.
- Master-key parsing and private-key envelope encryption are implemented. The envelope behavior has tests; the environment parser and external escrow process do not have equivalent end-to-end coverage.
- There are **no recovery HTTP API endpoints**. `test_recovery_api.py` is an application `TestClient` smoke test that uses ordinary API routes before and after a local test restore.
- The migration runner contains only schema migration v1. A failing migration transaction rolls back; there are no down-migrations or rollback support for a completed upgrade.
- Actual offline escrow retrieval, target-host recovery/rotation, real schema upgrade/rollback, and target-host rate-limit/proxy/load checks remain externally unvalidated. HIGH and MEDIUM findings remain open; schema upgrade validation remains blocked until a later migration exists.

## Feature-by-feature implementation findings

### 1. Encrypted backup creation

**Classification: IMPLEMENTED AND LOCALLY TESTED**

- **Implementation:** [`create_backup`](./backend/app/recovery.py#L47) in `backend/app/recovery.py`. It takes an SQLite online backup, archives the database and regular files in `storage/`, derives a 32-byte encryption key from a minimum-16-character passphrase with Scrypt, and encrypts the archive using AES-256-GCM. The backup header is authenticated as additional data. The backup destination must be outside the application data directory and must not already exist. The archive excludes environment secrets such as `QV_MASTER_KEY` and `QV_SESSION_SECRET`.
- **Automated tests:** [`test_encrypted_backup_restores_database_and_storage`](./backend/tests/test_recovery.py#L50), [`test_backup_restore_and_rotation_clis`](./backend/tests/test_recovery_cli.py#L71), and [`test_restored_database_passes_api_and_key_operation_smoke_test`](./backend/tests/test_recovery_api.py#L18).
- **What tests establish:** Synthetic database/storage content can be backed up; test data is not present as plaintext in the backup; the CLI emits its success message. These are local temporary-data results.
- **Limitations:** No live or target-host backup was made. Passphrase retrieval and offline key escrow are external operator responsibilities. The implementation rejects symlink/non-regular storage entries; the tests do not establish production file permissions, backup retention, or off-host durability.

### 2. Backup restoration

**Classification: IMPLEMENTED AND LOCALLY TESTED**

- **Implementation:** [`restore_backup`](./backend/app/recovery.py#L228), with decryption in [`_decrypt_backup`](./backend/app/recovery.py#L115) and archive processing in [`_extract_archive`](./backend/app/recovery.py#L172). Restore stages files in a temporary directory, validates the extracted content, and renames into a destination that must not already exist.
- **Automated tests:** [`test_encrypted_backup_restores_database_and_storage`](./backend/tests/test_recovery.py#L50), [`test_restore_rejects_existing_destination_and_unsafe_archive_entry`](./backend/tests/test_recovery.py#L116), [`test_backup_restore_and_rotation_clis`](./backend/tests/test_recovery_cli.py#L71), and [`test_restored_database_passes_api_and_key_operation_smoke_test`](./backend/tests/test_recovery_api.py#L18).
- **What tests establish:** Synthetic database and storage content is restored to a new temporary directory; expected test records and a private-key envelope remain readable with the matching supplied synthetic master key; an existing destination and unsafe archive entry are rejected; wrong passphrases/tampering do not create the restore destination.
- **Limitations:** Tests do not retrieve secrets from escrow, use a service-owned production-like host, validate service-account permissions there, or establish recovery objectives/time. The API smoke test runs through in-process `TestClient` and app lifespan; it is not a separately deployed staging API.

### 3. Backup integrity verification

**Classification: IMPLEMENTED BUT NOT FULLY TESTED**

- **Implementation:** [`_decrypt_backup`](./backend/app/recovery.py#L115) authenticates AES-GCM before accepting the payload. [`_safe_storage_name`](./backend/app/recovery.py#L156) and [`_extract_archive`](./backend/app/recovery.py#L172) validate permitted archive paths and entries. The extraction path runs SQLite `PRAGMA integrity_check`, checks the stored schema version is supported, and runs `PRAGMA foreign_key_check`.
- **Automated tests:** [`test_backup_authentication_failure_does_not_create_restore_target`](./backend/tests/test_recovery.py#L95) checks wrong-passphrase and modified-backup rejection; [`test_restore_rejects_existing_destination_and_unsafe_archive_entry`](./backend/tests/test_recovery.py#L116) checks unsafe archive handling; the successful restore test exercises the normal integrity-check path.
- **What tests establish:** AES-GCM authentication rejects the exercised tamper/wrong-passphrase inputs; path traversal and disallowed destination cases are rejected; a valid synthetic database passes the restore checks.
- **Limitations:** The inspected tests do not deliberately construct a correctly authenticated backup containing an invalid SQLite database, unsupported schema version, or foreign-key violation to prove each database-check rejection branch. These safeguards are implemented but those specific negative paths are not directly evidenced by the inspected recovery tests.

### 4. Master-key handling

**Classification: IMPLEMENTED BUT NOT FULLY TESTED**

- **Implementation:** [`get_settings`](./backend/app/config.py#L20) requires `QV_MASTER_KEY` to be valid base64 decoding to exactly 32 bytes. [`encrypt_private_key`](./backend/app/pq.py#L62) and [`decrypt_private_key`](./backend/app/pq.py#L76) use AES-256-GCM with a random nonce and user/key-specific associated data.
- **Automated tests:** [`test_private_key_envelope_is_bound_to_owner_and_key`](./backend/tests/test_crypto.py#L54) checks encryption/decryption and owner/key binding. Recovery tests check access with the matching supplied synthetic master key and rejection with a different one; see [`test_encrypted_backup_restores_database_and_storage`](./backend/tests/test_recovery.py#L50).
- **What tests establish:** Locally encrypted private-key envelopes can be opened with the matching test key and are bound to the intended user/key context; a wrong key/identity is rejected in the tested scenarios.
- **Limitations:** No inspected test exercises the actual offline escrow retrieval workflow or demonstrates recovery after loss of the configured key. The configuration parser's malformed/missing key cases are not directly covered by the cited tests. Losing both the configured key and the separately escrowed matching copy makes stored private keys unavailable.
- **External classification:** **EXTERNAL VALIDATION PENDING** for retrieval and custody of the actual separately managed escrow key. This is not an application feature or local test result.

### 5. Master-key rotation

**Classification: IMPLEMENTED AND LOCALLY TESTED**

- **Implementation:** [`rotate_master_key`](./backend/app/rotate_master_key.py#L15) re-encrypts stored private-key envelopes in one `BEGIN IMMEDIATE` SQLite transaction. Its CLI [`main`](./backend/app/rotate_master_key.py#L76) reads current settings, prompts for a new key twice, and reports that `QV_MASTER_KEY` must be updated before restarting the API.
- **Automated tests:** [`test_master_key_rotation_reencrypts_private_keys`](./backend/tests/test_recovery.py#L144), [`test_master_key_rotation_is_atomic_on_invalid_envelope`](./backend/tests/test_recovery.py#L195), and the CLI integration [`test_backup_restore_and_rotation_clis`](./backend/tests/test_recovery_cli.py#L71).
- **What tests establish:** With synthetic database/key data, a successful rotation preserves the test private key under the new key and rejects the old key; wrong old key or invalid envelope errors roll back the database transaction; the subprocess CLI sequence completes with test configuration.
- **Limitations:** Operators must coordinate the protected secret-store/environment update and service restart. Tests do not validate that procedure on a target host, actual escrow of old/new key versions, operational rollback, or recovery after a lost key.
- **External classification:** **EXTERNAL VALIDATION PENDING** for target-host rotation and recovery/rollback using the authorized operational secret process.

### 6. Recovery API endpoints

**Classification: NOT IMPLEMENTED**

- **Implementation inspection:** FastAPI route declarations in [`backend/app/main.py`](./backend/app/main.py#L283) include health, auth, files, cryptography, evidence, analytics, and audit routes. No backup, restore, or master-key-rotation HTTP endpoint is declared.
- **Related test:** [`test_restored_database_passes_api_and_key_operation_smoke_test`](./backend/tests/test_recovery_api.py#L18) registers/uploads through the ordinary API, calls `create_backup` and `restore_backup` directly, then verifies ordinary API health/login/file/key/signature operations against the restored directory.
- **What the test establishes:** The in-process API works for those tested application operations after local restoration.
- **Limitation:** The test name does not indicate a recovery HTTP API. The CLI/direct Python functions are the recovery interface; there are no recovery API endpoints to test.

### 7. Database migration and rollback support

**Classification: IMPLEMENTED BUT NOT FULLY TESTED**

- **Implementation:** [`MIGRATIONS`](./backend/app/db.py#L101) contains exactly one migration, the initial schema. [`initialize_database`](./backend/app/db.py#L114) applies migrations transactionally, records the version, rejects malformed/negative and unsupported future schema versions, and rolls back a failing migration transaction.
- **Automated tests:** [`test_initial_migration_is_idempotent_and_preserves_data`](./backend/tests/test_db.py#L9), [`test_newer_schema_version_is_rejected`](./backend/tests/test_db.py#L41), [`test_malformed_schema_version_is_rejected`](./backend/tests/test_db.py#L58), and [`test_failed_migration_rolls_back_ddl_and_version`](./backend/tests/test_db.py#L72).
- **What tests establish:** Fresh v1 initialization and repeat initialization preserve tested data; malformed and newer schema versions are rejected; DDL and version insertion from an intentionally failing migration are rolled back.
- **Limitations:** There is no v2 migration to test a real version-to-version upgrade. There are no down-migrations and no automatic rollback of a completed upgrade; deployment guidance relies on restoring the pre-upgrade backup to a separate directory. A failed-migration transaction test is not evidence of target-host or completed-upgrade rollback.
- **External classification:** **EXTERNAL VALIDATION PENDING** for any later migration upgrade/rollback on target-equivalent staging; that validation is currently **BLOCKED** until a later migration exists.

## Test results verified for this audit

Command run:

```text
PYTHONPATH=backend backend/.venv/bin/python -m pytest -q backend/tests
```

Observed result: **27 passed, 0 failed, 1 warning in 2.51s**. The warning is Starlette's deprecation warning for the `httpx`-backed `TestClient` integration. These tests use synthetic data and temporary test directories, including backup/restore and key-rotation tests; they did not access actual escrow or target-host systems.

The focused smoke test had previously been recorded as **1 passed, 0 failed**, with the same warning. The full suite includes that test. No production recovery operation was performed.

## Documentation corrections made

- `SECURITY.md`: replaced the inaccurate claim that backup/recovery and rotation are not implemented with the source-supported description of local CLI tools, local test scope, external validation gaps, lost-master-key consequence, and absence of recovery HTTP endpoints.
- `CRYPTOGRAPHY_DESIGN.md`: clarified that local command-line rotation and encrypted backup/restore tooling exist, while lost-key recovery and external escrow/target-host validation do not.
- `FINAL_TEST_REPORT.md`: recorded this audit's observed backend result, clarified recovery API absence and the in-process scope of the API smoke test, and distinguished failing-migration transaction rollback from completed-upgrade rollback.
- `DEVELOPMENT_PROGRESS.md`: documented CLI-only recovery, lack of recovery HTTP endpoints, and the migration rollback boundary.
- `PROJECT_COMPLETION_REPORT.md`: added the CLI/API distinction and clarified no down-migrations or completed-upgrade rollback.
- `FINAL_PROJECT_HANDOVER.md`: updated the test-run description, implementation scope, and corrected the earlier documentation discrepancy.

No application code, recovery behavior, or cryptographic algorithm was changed. The `SECURITY_REVIEW.md`, `RECOVERY_VALIDATION_RUNBOOK.md`, and `EXTERNAL_VALIDATION_TRACKER.md` were inspected and remain consistent with the distinction between local tests and unperformed external validation; they were not edited.

## Remaining limitations

- Backup/restore commands exclude `QV_MASTER_KEY` and `QV_SESSION_SECRET`; actual escrow custody/retrieval is external and unvalidated.
- Local test master keys and synthetic data do not establish operational secrecy, backup durability, permissions, retention, recovery time, or target-host service behavior.
- The restored-database test is in-process `TestClient`, not a deployed staging instance.
- Database checking includes integrity, schema-version, and foreign-key validation, but dedicated invalid-database negative tests were not found in the inspected recovery tests.
- Only migration v1 exists; failed transaction rollback is tested, but there is no down-migration or completed-upgrade rollback implementation.
- No recovery HTTP endpoints exist.
- Uploaded originals are not encrypted at rest; SQLite evidence is mutable; no MFA, account recovery, key revocation, hardware-backed keys, or independent cryptographic audit is documented.
- Rate-limit thresholds, forwarded-client identity, concurrent load, SQLite resource behavior, TLS/proxy configuration, filesystem permissions, production secrets integration, monitoring/alerting, and incident response remain unvalidated on target infrastructure.

## External validation requirements

All external validation remains open; schema upgrade validation remains blocked until a later migration exists. No external evidence or reviewer approval was generated by this audit.

1. **Escrow:** An authorized custodian must validate the approved, separate retrieval procedures for the backup passphrase and matching `QV_MASTER_KEY` in an approved non-production drill. Record sanitized retrieval confirmation and key-version/backup references only; never record secret values.
2. **Target-host restore:** On isolated, target-equivalent staging, restore to a new service-owned directory and verify archive/database integrity, foreign keys/schema, permissions, health/login, file/hash, evidence/report access, and a private-key operation using restored state.
3. **Target-host rotation and recovery:** Exercise the documented pre-rotation backup, protected new-key activation, key-backed operation, and recovery/rollback procedure using authorized non-production material. Record sanitized key-version references and results.
4. **Schema upgrade/rollback:** Implement and locally test a later migration first. Then run version-to-version upgrade and documented backup-based recovery/rollback in isolated staging with pre/post schema and data checks. This item is **BLOCKED** currently.
5. **Rate limiting/proxy:** Verify only explicitly trusted proxies affect forwarded identity; test direct/spoofed headers and multiple clients; run approved burst/concurrent staging traffic across route groups and review 429s, legitimate traffic, latency, errors, SQLite locks, CPU, memory, and disk; obtain service-owner threshold approval.
6. **Other deployment gates:** Validate TLS/reverse proxy, systemd/Nginx operation, service account and filesystem isolation, production secrets manager, monitoring/alerting, and incident/recovery procedures.
7. **Approval and evidence:** Follow [RECOVERY_VALIDATION_RUNBOOK.md](./RECOVERY_VALIDATION_RUNBOOK.md) and track every result in [EXTERNAL_VALIDATION_TRACKER.md](./EXTERNAL_VALIDATION_TRACKER.md). Each gate stays OPEN or BLOCKED until its environment-specific evidence is reviewed by the designated approver.

## Final readiness decision

**PRODUCTION READINESS: NOT READY.**

Local implementation and synthetic test results do not close the HIGH recovery/escrow finding or the MEDIUM rate-limit/proxy/load finding. External escrow retrieval and target-host validation remain outstanding; schema upgrade/rollback validation remains blocked until a later migration exists.
