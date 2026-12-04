import hashlib
import os

import pytest

from app.pq import (
    CryptoProviderError,
    aes_gcm_decrypt,
    aes_gcm_encrypt,
    check_provider,
    decapsulate,
    decrypt_private_key,
    encrypt_private_key,
    encapsulate,
    generate_keypair,
    hkdf_file_key,
    sign,
    verify,
)


def test_ml_kem_768_round_trip_and_aes_gcm():
    check_provider()
    public_key, encrypted_private_key = generate_keypair(
        "ML-KEM-768", "test-user", "test-key"
    )
    private_key = decrypt_private_key(
        encrypted_private_key, "test-user", "test-key"
    )
    encapsulation, sender_secret = encapsulate(public_key)
    receiver_secret = decapsulate(private_key, encapsulation)
    assert sender_secret == receiver_secret
    salt = os.urandom(16)
    key = hkdf_file_key(sender_secret, salt)
    nonce, ciphertext = aes_gcm_encrypt(key, b"test file contents")
    assert aes_gcm_decrypt(key, nonce, ciphertext) == b"test file contents"
    with pytest.raises(CryptoProviderError):
        aes_gcm_decrypt(key, nonce, ciphertext[:-1] + bytes([ciphertext[-1] ^ 1]))


def test_ml_dsa_65_signatures_detect_tampering():
    public_key, encrypted_private_key = generate_keypair(
        "ML-DSA-65", "test-user", "test-signing-key"
    )
    private_key = decrypt_private_key(
        encrypted_private_key, "test-user", "test-signing-key"
    )
    digest = hashlib.sha256(b"test file contents").digest()
    signature = sign(private_key, digest)
    assert verify(public_key, digest, signature)
    assert not verify(public_key, hashlib.sha256(b"modified").digest(), signature)


def test_private_key_envelope_is_bound_to_owner_and_key():
    private_key = b"non-production test key material"
    wrapped = encrypt_private_key(private_key, "user-a", "key-a")
    assert decrypt_private_key(wrapped, "user-a", "key-a") == private_key
    with pytest.raises(CryptoProviderError):
        decrypt_private_key(wrapped, "user-b", "key-a")
