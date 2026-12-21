from __future__ import annotations

import os
import re
import uuid
from pathlib import Path, PurePosixPath
from typing import Any

import boto3
from botocore.client import BaseClient

from .models import Photo

MAX_UPLOAD_BYTES = 10 * 1024 * 1024
ALLOWED_MIME_TYPES = {"image/jpeg", "image/png", "image/webp"}
S3_KEYS = ("YC_S3_BUCKET", "YC_S3_ACCESS_KEY", "YC_S3_SECRET_KEY")
BACKEND_DIR = Path(__file__).resolve().parents[1]
UPLOAD_DIR = Path(
    os.environ.get("AUTOCRAFT_UPLOAD_DIR", str(BACKEND_DIR / "uploads"))
).resolve()


def detect_image_mime(data: bytes) -> str | None:
    if data.startswith(b"\xff\xd8\xff"):
        return "image/jpeg"
    if data.startswith(b"\x89PNG\r\n\x1a\n"):
        return "image/png"
    if len(data) >= 12 and data[:4] == b"RIFF" and data[8:12] == b"WEBP":
        return "image/webp"
    return None


def safe_filename(filename: str | None) -> str:
    raw = PurePosixPath((filename or "photo").replace("\\", "/")).name
    clean = re.sub(r"[^A-Za-z0-9._-]+", "-", raw).strip(".-")
    return (clean or "photo")[:180]


def s3_client() -> tuple[BaseClient | None, str | None]:
    configured = [bool(os.environ.get(key)) for key in S3_KEYS]
    if any(configured) and not all(configured):
        raise RuntimeError(
            "YC_S3_BUCKET, YC_S3_ACCESS_KEY and YC_S3_SECRET_KEY must be configured together."
        )
    if not all(configured):
        return None, None
    client = boto3.client(
        "s3",
        endpoint_url=os.environ.get("YC_S3_ENDPOINT", "https://storage.yandexcloud.net"),
        region_name=os.environ.get("YC_S3_REGION", "ru-central1"),
        aws_access_key_id=os.environ["YC_S3_ACCESS_KEY"],
        aws_secret_access_key=os.environ["YC_S3_SECRET_KEY"],
    )
    return client, os.environ["YC_S3_BUCKET"]


def store_bytes(filename: str, content_type: str, data: bytes) -> tuple[str, str, str]:
    detected = detect_image_mime(data)
    if detected not in ALLOWED_MIME_TYPES or detected != content_type:
        raise ValueError("Разрешены только корректные файлы JPG, PNG и WebP.")
    if not data or len(data) > MAX_UPLOAD_BYTES:
        raise ValueError("Размер фотографии должен быть от 1 байта до 10 МБ.")

    safe_name = safe_filename(filename)
    extension = {"image/jpeg": ".jpg", "image/png": ".png", "image/webp": ".webp"}[detected]
    key = f"autocraft55/photos/{uuid.uuid4().hex}{extension}"
    client, bucket = s3_client()
    if client and bucket:
        client.put_object(Bucket=bucket, Key=key, Body=data, ContentType=detected)
        return "s3", key, safe_name

    target = (UPLOAD_DIR / key).resolve()
    if UPLOAD_DIR not in target.parents:
        raise ValueError("Invalid photo storage path.")
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_bytes(data)
    return "local", key, safe_name


def read_bytes(photo: Photo) -> bytes:
    if photo.storage_type == "s3":
        client, bucket = s3_client()
        if not client or not bucket:
            raise RuntimeError("The configured S3 credentials are required to read this photo.")
        response: dict[str, Any] = client.get_object(Bucket=bucket, Key=photo.storage_key)
        data = response["Body"].read(MAX_UPLOAD_BYTES + 1)
        if len(data) > MAX_UPLOAD_BYTES:
            raise ValueError("Stored photo exceeds the configured size limit.")
        return data
    if photo.storage_type != "local":
        raise ValueError("Unknown photo storage type.")
    target = (UPLOAD_DIR / photo.storage_key).resolve()
    if UPLOAD_DIR not in target.parents:
        raise ValueError("Invalid photo storage path.")
    data = target.read_bytes()
    if len(data) > MAX_UPLOAD_BYTES:
        raise ValueError("Stored photo exceeds the configured size limit.")
    return data
