# Cryptography Design

## Algorithms and implementation

- **Key establishment:** OpenSSL provider ML-KEM-768, standardized by FIPS 203. It is not used as a file cipher.
- **File encryption:** ML-KEM encapsulation creates a shared secret; HKDF-SHA-256 derives a 256-bit key; AES-256-GCM encrypts the file with a fresh 96-bit nonce and fixed, versioned associated data.
- **Integrity:** SHA-256 is recorded for the uploaded source and checked again before signing/decryption reporting.
- **Signatures:** OpenSSL provider ML-DSA-65, standardized by FIPS 204, signs the 32-byte SHA-256 digest of the file. Verification checks the current digest against both the recorded digest and signature.
- The API checks the configured OpenSSL provider for the exact ML-KEM-768 and ML-DSA-65 names on startup and refuses to start if either is unavailable. OpenSSL command-line failures are surfaced as operation errors; algorithms are not emulated.

## Key lifecycle

- User key pairs are generated with OpenSSL using its secure random source.
- Public keys are returned to the owning user. Private keys are never returned by API endpoints.
- Private key PEM data is immediately encrypted with AES-256-GCM using the configured 32-byte `QV_MASTER_KEY`, a random nonce, and associated data binding the envelope to its user ID and key ID. The encrypted blob is stored in SQLite.
- Decrypted PEM exists only in process memory and a mode-0600 file in a mode-0700 temporary directory while OpenSSL performs an operation. Temporary directories are removed when the operation completes.
- Keys carry an identifier and key version. The application provides a command-line master-key rotation tool that re-encrypts stored private-key envelopes, plus separate encrypted backup/restore tooling. These commands have local synthetic-data test coverage; they do not recover a lost master key, and actual offline escrow retrieval and target-host rotation/recovery have not been validated. Keep the master key in a separately managed offline escrow. The application does not expose recovery HTTP API endpoints.

## Encryption workflow

1. Select the recipient's ML-KEM-768 public key.
2. Encapsulate to produce an encapsulation and shared secret.
3. Derive a 32-byte AES key with HKDF-SHA-256 and a fresh random salt.
4. Encrypt with AES-256-GCM and a fresh nonce. Store nonce followed by authenticated ciphertext; persist the encapsulation and salt alongside the operation metadata.
5. To decrypt, decapsulate with the matching private key, derive the same AES key, authenticate/decrypt, and compare the resulting SHA-256 with the original file digest.

## Signature workflow

1. Compute the current file's SHA-256 digest.
2. Refuse signing if it differs from the digest recorded at upload.
3. Sign the digest bytes with ML-DSA-65.
4. Verify the signature against the current digest and ML-DSA public key. If the file digest changed, report `Modified` without reporting a successful signature check.

## Assumptions and limitations

- OpenSSL and `cryptography` are maintained implementations; host crypto-provider configuration and update policy remain deployment responsibilities.
- The prototype supports ML-KEM-768 and ML-DSA-65 only. It does not define custom primitives or alternate algorithm variants.
- AES-GCM keys are one-use per encryption operation; nonce reuse under one key is avoided by generating a new encapsulated shared secret and nonce.
- Private key protection depends on the secrecy, backup, and rotation of `QV_MASTER_KEY`.
- Crypto operations are synchronous and intended for small research samples under the configured upload cap.
- Signatures cover the SHA-256 digest bytes (not arbitrary metadata). This is an explicit protocol choice; reports identify it.
- The SQLite operation/audit records are not an independent timestamp authority or tamper-proof evidence store.
