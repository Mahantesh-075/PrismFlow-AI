import base64
import hashlib
import os
import secrets
from functools import lru_cache

import httpx
from cryptography.hazmat.primitives.ciphers.aead import AESGCM
from fastapi import Header, HTTPException

from .config import settings as s


@lru_cache
def master_key() -> bytes:
    if s.byok_encryption_master_key:
        key = base64.b64decode(s.byok_encryption_master_key, validate=True)
    else:
        if s.auth_mode != "local":
            raise RuntimeError("Set BYOK_ENCRYPTION_MASTER_KEY")
        s.data_dir.mkdir(mode=0o700, parents=True, exist_ok=True)
        file = s.data_dir / "master.key"
        try:
            with os.fdopen(
                os.open(file, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600), "wb"
            ) as f:
                f.write(secrets.token_bytes(32))
        except FileExistsError:
            pass
        key = file.read_bytes()
    if len(key) != 32:
        raise RuntimeError("AES-256 requires 32 bytes")
    return key


def encrypt_api_key(value: str, context: str = "") -> str:
    nonce = secrets.token_bytes(12)
    return base64.b64encode(
        nonce + AESGCM(master_key()).encrypt(nonce, value.encode(), context.encode())
    ).decode()


def decrypt_api_key(value: str, context: str = "") -> str:
    data = base64.b64decode(value, validate=True)
    return AESGCM(master_key()).decrypt(data[:12], data[12:], context.encode()).decode()


async def identity(authorization: str = Header(default="")) -> str:
    token = authorization.removeprefix("Bearer ")
    if token != authorization and 32 <= len(token) <= 8192:
        if s.auth_mode == "local":
            return hashlib.sha256(token.encode()).hexdigest()
        async with httpx.AsyncClient(timeout=8) as c:
            res = await c.get(
                s.supabase_url + "/auth/v1/user",
                headers={"apikey": s.supabase_anon_key, "Authorization": authorization},
            )
            if res.is_success:
                return res.json()["id"]
    raise HTTPException(401, "Sign in to continue")
