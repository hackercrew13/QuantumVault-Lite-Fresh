# API Reference

The FastAPI application exposes OpenAPI JSON at `/api/openapi.json` and Swagger UI at `/api/docs`.

## Authentication

- `GET /api/auth/csrf` — issue a signed CSRF token in a SameSite=Strict cookie and response.
- `POST /api/auth/register` — create an Argon2id-hashed account and secure session.
- `POST /api/auth/login` — authenticate with generic invalid-credential errors.
- `POST /api/auth/logout` — delete the current server-side session.
- `GET /api/auth/me` — return the current user, or `401`.

Unsafe methods require the `qv_csrf` cookie and matching `X-CSRF-Token` header. The API uses an HttpOnly `qv_session` cookie. Set `QV_COOKIE_SECURE=false` only for local HTTP development.

## Files and analysis

- `POST /api/files` — multipart field `upload`; validates size/signature and performs bounded static analysis.
- `GET /api/files` — user-scoped list with `search`, `status`, `date_from`, `date_to`, `page`, and `page_size`.
- `GET /api/files/{file_id}` — details and static-analysis record.
- `POST /api/files/{file_id}/verify` — re-hash stored content and create evidence.
- `GET /api/files/{file_id}/report.pdf` — individual analysis PDF.

## Cryptography

- `POST /api/crypto/keys` — JSON `{"purpose":"kem","algorithm":"ML-KEM-768"}` or `{"purpose":"signature","algorithm":"ML-DSA-65"}`; private keys are never returned.
- `GET /api/crypto/keys` — list owned public keys and key versions.
- `GET /api/crypto/operations` — list owned operation metadata.
- `POST /api/crypto/encrypt/{file_id}?key_id=...` — ML-KEM/HKDF/AES-GCM encryption.
- `GET /api/crypto/operations/{operation_id}/ciphertext` — download the authenticated encrypted envelope.
- `POST /api/crypto/operations/{operation_id}/decrypt` — decrypt and check the original digest; plaintext is returned only to the owner.
- `POST /api/crypto/sign/{file_id}` — JSON `{"key_id":"..."}`.
- `POST /api/crypto/verify/{operation_id}` — actual ML-DSA verification and evidence creation.

## Evidence, analytics, audit

- `GET /api/evidence` — user-scoped, searchable, date-filtered, paginated evidence.
- `GET /api/evidence/{evidence_id}` — evidence details.
- `GET /api/evidence/{evidence_id}/report.pdf` — evidence PDF.
- `GET /api/analytics` — date-scoped summary, upload history, analysis status, verification result, algorithm usage, risk-indicator distributions, and paginated audit events; accepts `search`, `date_from`, `date_to`, `page`, and `page_size`. Date filters apply to each metric using its record timestamp. `search` filters audit event type/details, not the aggregate cards/charts.
- `GET /api/analytics/export.csv` — exports the authenticated user's file rows; accepts `search` (filename), `date_from`, and `date_to`.
- `GET /api/analytics/export.pdf` — exports date-scoped analytics and matching recent audit events; accepts `search`, `date_from`, and `date_to`.
- `GET /api/audit` — user-scoped application audit history.
- `GET /api/health` — readiness result, only served after the configured crypto provider has passed startup checks.

The analytics dashboard summary remains date-scoped while its event search only changes the event list. CSV filename filtering and PDF event filtering have those separate scopes; the response and UI label the event search accordingly.

## Response and error behavior

- Invalid input returns `422`, missing authentication returns `401`, CSRF/origin failures return `403`, rate limiting returns `429`, upload size overflow returns `413`, and absent or non-owned records return `404`.
- Unexpected server failures return a generic `500` response. Detailed exceptions are written only to server logs; secrets and file contents are not logged.
