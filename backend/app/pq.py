import base64
import hashlib
import os
import subprocess
import tempfile
from pathlib import Path

from cryptography.exceptions import InvalidTag
from cryptography.hazmat.primitives.ciphers.aead import AESGCM

from .config import get_settings


class CryptoProviderError(RuntimeError):
    pass


def check_provider() -> None:
    settings = get_settings()
    for option, required in (
        ("-kem-algorithms", b"ML-KEM-768"),
        ("-signature-algorithms", b"ML-DSA-65"),
    ):
        try:
            result = subprocess.run(
                [settings.openssl_binary, "list", option],
                capture_output=True,
                timeout=10,
                check=False,
            )
        except (OSError, subprocess.TimeoutExpired) as exc:
            raise CryptoProviderError("Unable to query the configured OpenSSL provider.") from exc
        if result.returncode != 0 or required not in result.stdout:
            raise CryptoProviderError(
                f"Configured OpenSSL provider does not advertise required algorithm {required.decode()}."
            )


def _run(args: list[str], timeout: int = 30) -> None:
    try:
        result = subprocess.run(
            [get_settings().openssl_binary, *args],
            stdin=subprocess.DEVNULL,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            timeout=timeout,
            check=False,
        )
    except (OSError, subprocess.TimeoutExpired) as exc:
        raise CryptoProviderError("OpenSSL operation failed or exceeded its time limit.") from exc
    if result.returncode != 0:
        raise CryptoProviderError("OpenSSL rejected the requested cryptographic operation.")


def _write_private(directory: Path, name: str, value: bytes) -> Path:
    path = directory / name
    path.write_bytes(value)
    os.chmod(path, 0o600)
    return path


def encrypt_private_key(
    private_key: bytes,
    user_id: str,
    key_id: str,
    *,
    master_key: bytes | None = None,
) -> bytes:
    nonce = os.urandom(12)
    aad = f"QuantumVault-Lite:key:v1:{user_id}:{key_id}".encode()
    key = master_key if master_key is not None else get_settings().master_key
    ciphertext = AESGCM(key).encrypt(nonce, private_key, aad)
    return b"\x01" + nonce + ciphertext


def decrypt_private_key(
    ciphertext: bytes,
    user_id: str,
    key_id: str,
    *,
    master_key: bytes | None = None,
) -> bytes:
    if len(ciphertext) < 30 or ciphertext[0] != 1:
        raise CryptoProviderError("Stored private key envelope is invalid.")
    aad = f"QuantumVault-Lite:key:v1:{user_id}:{key_id}".encode()
    key = master_key if master_key is not None else get_settings().master_key
    try:
        return AESGCM(key).decrypt(
            ciphertext[1:13], ciphertext[13:], aad
        )
    except InvalidTag as exc:
        raise CryptoProviderError("Stored private key could not be authenticated.") from exc


def generate_keypair(algorithm: str, user_id: str, key_id: str) -> tuple[bytes, bytes]:
    if algorithm not in {"ML-KEM-768", "ML-DSA-65"}:
        raise CryptoProviderError("Unsupported post-quantum algorithm.")
    with tempfile.TemporaryDirectory(prefix="qv-key-") as directory_name:
        directory = Path(directory_name)
        private_path = directory / "private.pem"
        public_path = directory / "public.pem"
        _run(
            [
                "genpkey",
                "-algorithm",
                algorithm,
                "-out",
                str(private_path),
                "-outpubkey",
                str(public_path),
            ],
            timeout=60,
        )
        os.chmod(private_path, 0o600)
        return public_path.read_bytes(), encrypt_private_key(
            private_path.read_bytes(), user_id, key_id
        )


def encapsulate(public_key: bytes) -> tuple[bytes, bytes]:
    with tempfile.TemporaryDirectory(prefix="qv-kem-") as directory_name:
        directory = Path(directory_name)
        public_path = _write_private(directory, "public.pem", public_key)
        ciphertext_path = directory / "encapsulation.bin"
        secret_path = directory / "shared-secret.bin"
        _run(
            [
                "pkeyutl",
                "-encap",
                "-pubin",
                "-inkey",
                str(public_path),
                "-out",
                str(ciphertext_path),
                "-secret",
                str(secret_path),
            ]
        )
        return ciphertext_path.read_bytes(), secret_path.read_bytes()


def decapsulate(private_key: bytes, encapsulation: bytes) -> bytes:
    with tempfile.TemporaryDirectory(prefix="qv-kem-") as directory_name:
        directory = Path(directory_name)
        private_path = _write_private(directory, "private.pem", private_key)
        encapsulation_path = _write_private(directory, "encapsulation.bin", encapsulation)
        secret_path = directory / "shared-secret.bin"
        _run(
            [
                "pkeyutl",
                "-decap",
                "-inkey",
                str(private_path),
                "-in",
                str(encapsulation_path),
                "-secret",
                str(secret_path),
            ]
        )
        return secret_path.read_bytes()


def sign(private_key: bytes, message: bytes) -> bytes:
    with tempfile.TemporaryDirectory(prefix="qv-sign-") as directory_name:
        directory = Path(directory_name)
        private_path = _write_private(directory, "private.pem", private_key)
        message_path = _write_private(directory, "message.bin", message)
        signature_path = directory / "signature.bin"
        _run(
            [
                "pkeyutl",
                "-sign",
                "-rawin",
                "-inkey",
                str(private_path),
                "-in",
                str(message_path),
                "-out",
                str(signature_path),
            ]
        )
        return signature_path.read_bytes()


def verify(public_key: bytes, message: bytes, signature: bytes) -> bool:
    with tempfile.TemporaryDirectory(prefix="qv-verify-") as directory_name:
        directory = Path(directory_name)
        public_path = _write_private(directory, "public.pem", public_key)
        message_path = _write_private(directory, "message.bin", message)
        signature_path = _write_private(directory, "signature.bin", signature)
        try:
            _run(
                [
                    "pkeyutl",
                    "-verify",
                    "-rawin",
                    "-pubin",
                    "-inkey",
                    str(public_path),
                    "-in",
                    str(message_path),
                    "-sigfile",
                    str(signature_path),
                ]
            )
        except CryptoProviderError as exc:
            if "rejected" in str(exc):
                return False
            raise
        return True


def sha256(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def hkdf_file_key(shared_secret: bytes, salt: bytes) -> bytes:
    from cryptography.hazmat.primitives import hashes
    from cryptography.hazmat.primitives.kdf.hkdf import HKDF

    return HKDF(
        algorithm=hashes.SHA256(),
        length=32,
        salt=salt,
        info=b"QuantumVault-Lite file encryption v1",
    ).derive(shared_secret)


def aes_gcm_encrypt(key: bytes, plaintext: bytes) -> tuple[bytes, bytes]:
    nonce = os.urandom(12)
    return nonce, AESGCM(key).encrypt(nonce, plaintext, b"QuantumVault-Lite:file:v1")


def aes_gcm_decrypt(key: bytes, nonce: bytes, ciphertext: bytes) -> bytes:
    try:
        return AESGCM(key).decrypt(nonce, ciphertext, b"QuantumVault-Lite:file:v1")
    except InvalidTag as exc:
        raise CryptoProviderError("Authenticated decryption failed.") from exc


def b64(value: bytes) -> str:
    return base64.b64encode(value).decode("ascii")


def unb64(value: bytes | str) -> bytes:
    try:
        return base64.b64decode(value, validate=True)
    except ValueError as exc:
        raise CryptoProviderError("Stored cryptographic data is invalid.") from exc
