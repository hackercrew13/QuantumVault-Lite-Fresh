import re
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator


class RegisterRequest(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)

    name: str = Field(min_length=1, max_length=100)
    email: str = Field(min_length=3, max_length=254)
    password: str = Field(min_length=12, max_length=256)

    @field_validator("email")
    @classmethod
    def normalize_email(cls, value: str) -> str:
        normalized = value.lower()
        if not re.fullmatch(r"[^@\s]+@[^@\s]+\.[^@\s]+", normalized):
            raise ValueError("A valid email address is required.")
        return normalized


class LoginRequest(BaseModel):
    email: str = Field(min_length=3, max_length=254)
    password: str = Field(min_length=1, max_length=256)

    @field_validator("email")
    @classmethod
    def normalize_email(cls, value: str) -> str:
        return value.strip().lower()


class CreateKeyRequest(BaseModel):
    purpose: Literal["kem", "signature"]
    algorithm: Literal["ML-KEM-768", "ML-DSA-65"]

    @field_validator("algorithm")
    @classmethod
    def purpose_algorithm_match(cls, algorithm: str, info):
        purpose = info.data.get("purpose")
        expected = "ML-KEM-768" if purpose == "kem" else "ML-DSA-65"
        if algorithm != expected:
            raise ValueError(f"{purpose} keys must use {expected}.")
        return algorithm


class SignRequest(BaseModel):
    key_id: str = Field(min_length=1, max_length=64)
