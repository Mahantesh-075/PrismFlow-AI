"""Private metadata via Supabase REST or development SQLite."""

import json
import sqlite3
from typing import Any

import httpx
from fastapi import HTTPException
from starlette.concurrency import run_in_threadpool

from .config import settings as s
from .security import decrypt_api_key, encrypt_api_key


def db():
    c = sqlite3.connect(s.data_dir / "studio.db")
    c.execute(
        "CREATE TABLE IF NOT EXISTS records(owner TEXT,kind TEXT,name TEXT,payload TEXT,PRIMARY KEY(owner,kind,name))"
    )
    return c


def local(method, owner, kind, name, payload):
    c = db()
    try:
        with c:
            if method == "POST":
                c.execute(
                    "INSERT OR REPLACE INTO records VALUES(?,?,?,?)",
                    (owner, kind, name, json.dumps(payload)),
                )
            if method == "DELETE":
                c.execute(
                    "DELETE FROM records WHERE owner=? AND kind=? AND name=?",
                    (owner, kind, name),
                )
            if method == "GET":
                rows = c.execute(
                    "SELECT name,payload FROM records WHERE owner=? AND kind=? AND (?='' OR name=?) ORDER BY rowid DESC LIMIT 100",
                    (owner, kind, name, name),
                )
                return {k: json.loads(v) for k, v in rows}
            return {}
    finally:
        c.close()


async def records(method, owner, kind, name="", payload=None) -> dict[str, Any]:
    if s.auth_mode == "local":
        return await run_in_threadpool(local, method, owner, kind, name, payload)
    params = {
        "owner": "eq." + owner,
        "kind": "eq." + kind,
        "order": "created_at.desc",
        "limit": "100",
    }
    if name:
        params["name"] = "eq." + name
    body = None
    if method == "POST":
        params = {}
        body = {"owner": owner, "kind": kind, "name": name, "payload": payload}
    token = s.supabase_service_role_key
    async with httpx.AsyncClient(timeout=10) as c:
        r = await c.request(
            method,
            s.supabase_url + "/rest/v1/prism_records",
            params=params,
            json=body,
            headers={
                "apikey": token,
                "Authorization": "Bearer " + token,
                "Prefer": "resolution=merge-duplicates",
            },
        )
        if not r.is_success:
            raise HTTPException(503, "Metadata service unavailable")
        return (
            {row["name"]: row["payload"] for row in r.json()} if method == "GET" else {}
        )


async def save_key(user, provider, key):
    await records(
        "POST", user, "key", provider, encrypt_api_key(key, user + ":" + provider)
    )


async def keys(user):
    entries = await records("GET", user, "key")
    return {p: decrypt_api_key(v, user + ":" + p) for p, v in entries.items()}


def bucket() -> Any:
    import boto3

    return boto3.client(
        "s3",
        region_name="auto",
        endpoint_url=f"https://{s.r2_account_id}.r2.cloudflarestorage.com",
        aws_access_key_id=s.r2_access_key_id,
        aws_secret_access_key=s.r2_secret_access_key,
    )


def put(name: str, data: bytes) -> str:
    if s.r2_public_url:
        bucket().put_object(
            Bucket=s.r2_bucket_name, Key=name, Body=data, ContentType="image/webp"
        )
        return s.r2_public_url.rstrip("/") + "/" + name
    (s.data_dir / "images" / name).write_bytes(data)
    return "/api/v1/images/" + name


def fetch(name: str) -> bytes:
    if s.r2_public_url:
        return bucket().get_object(Bucket=s.r2_bucket_name, Key=name)["Body"].read()
    return (s.data_dir / "images" / name).read_bytes()


def remove(name: str) -> None:
    if s.r2_public_url:
        bucket().delete_object(Bucket=s.r2_bucket_name, Key=name)
        return
    (s.data_dir / "images" / name).unlink(missing_ok=True)
