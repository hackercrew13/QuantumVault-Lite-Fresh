# Security Notes

## Trust boundaries

- Uploaded content is untrusted. Files are size-limited, signature-checked, stored under random server-generated names, and never executed.
- ZIP/DOCX containers are inspected from the central directory; archive members are not extracted.
- API file, evidence, session, and key queries are scoped to the authenticated user. Missing and non-owned object identifiers return the same not-found response.
- SQLite queries use bound parameters; user filenames are not used as storage paths.
- Session IDs are random opaque tokens stored as hashes in SQLite. Session cookies are HttpOnly, SameSite=Lax, and Secure by default. Unsafe requests require a signed double-submit CSRF token and an allowed Origin when present.
- Passwords use Argon2id. Private key material is AES-256-GCM-wrapped in the database with user/key-specific associated data; master key and session secret are provided only through environment configuration.

## Safe file analysis

- The configured upload limit defaults to 25 MiB and is enforced at both ASGI request-body and file-read layers.
- Supported signatures: PDF, UTF-8 TXT, DOCX/ZIP containers, and PE-style MZ EXE/DLL files. Additional binary extensions require explicit configuration.
- Archives are not extracted; traversal paths, encrypted entries, excessive members, total expansion, and suspicious compression ratios are rejected.
- Static checks report metadata and indicators only. High entropy is not a malware verdict. Samples are never run.
- PDF text extraction, DOCX content extraction, PE import parsing, and dynamic analysis are reported as unsupported.

## Operational cautions

- Bind to loopback for local use. A production deployment additionally needs TLS, hardened reverse-proxy limits, host-level isolation, monitored/rotated secrets, backups, and incident-response processes.
- The application audit table is mutable SQLite data. It is not tamper-proof and should not be represented as an independently protected chain of custody.
- Uploaded originals are stored in the local data directory and are not automatically encrypted at rest. The file-encryption workflow creates an encrypted output; it does not convert the storage layer into encrypted-at-rest storage.
- Private keys are wrapped with the configured `QV_MASTER_KEY`. The application includes separate command-line tools for encrypted database/storage backup and restore, and for re-encrypting stored private-key envelopes under a new master key. These tools do not provide recovery of a lost master key: if both the configured key and its separately maintained escrow copy are lost, stored private keys are unavailable. The backup/restore and rotation commands have local synthetic-data test coverage, but actual escrow retrieval and target-host recovery/rotation drills remain unvalidated. There are no recovery HTTP API endpoints.
- This prototype has no external identity provider, MFA, organization model, or multi-factor key recovery.
- Do not upload sensitive, regulated, or live malware samples to an unisolated deployment.

## Reporting issues

Do not include real uploaded samples, private keys, passwords, session cookies, or production secrets in issue reports.
