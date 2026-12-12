"""Document storage adapter: encrypted SQL blobs locally, optional S3-compatible storage."""
from __future__ import annotations

import os
from typing import Protocol
from urllib.parse import urlsplit

MAX_ENCRYPTED_BYTES = 15 * 1024 * 1024


class StorageClient(Protocol):
    def put_object(self, **kwargs): ...
    def get_object(self, **kwargs): ...
    def delete_object(self, **kwargs): ...


class DocumentStorage:
    def __init__(
        self,
        *,
        backend: str | None = None,
        bucket: str | None = None,
        endpoint_url: str | None = None,
        client: StorageClient | None = None,
        kms_key_id: str | None = None,
    ) -> None:
        self.backend = (backend if backend is not None else os.getenv("UPLOAD_STORAGE_BACKEND", "database")).strip().lower()
        self.bucket = (bucket if bucket is not None else os.getenv("OBJECT_STORAGE_BUCKET", "")).strip()
        self.endpoint_url = (endpoint_url if endpoint_url is not None else os.getenv("OBJECT_STORAGE_ENDPOINT_URL", "")).strip() or None
        self.kms_key_id = (kms_key_id if kms_key_id is not None else os.getenv("OBJECT_STORAGE_KMS_KEY_ID", "")).strip()
        self._client = client
        if self.backend not in {"database", "s3"}:
            raise ValueError("UPLOAD_STORAGE_BACKEND must be 'database' or 's3'.")
        if self.backend == "s3" and not self.bucket:
            raise ValueError("OBJECT_STORAGE_BUCKET is required when UPLOAD_STORAGE_BACKEND=s3.")
        if self.backend == "s3" and self.endpoint_url and os.getenv("APP_ENV") == "production" and urlsplit(self.endpoint_url).scheme != "https":
            raise ValueError("Production object storage endpoints must use HTTPS.")
        if self.backend == "s3" and self._client is None:
            import boto3
            from botocore.config import Config

            self._client = boto3.client("s3", endpoint_url=self.endpoint_url, config=Config(
                connect_timeout=4, read_timeout=8, retries={"total_max_attempts": 3, "mode": "standard"},
            ))

    @property
    def is_remote(self) -> bool:
        return self.backend == "s3"

    def put(self, key: str, content: bytes) -> None:
        if not self.is_remote:
            raise RuntimeError("Local database storage does not accept external object writes.")
        args = {
            "Bucket": self.bucket,
            "Key": key,
            "Body": content,
            "ContentType": "application/octet-stream",
            "ServerSideEncryption": "aws:kms" if self.kms_key_id else "AES256",
        }
        if self.kms_key_id:
            args["SSEKMSKeyId"] = self.kms_key_id
        self._client.put_object(**args)

    def get(self, key: str) -> bytes:
        if not self.is_remote:
            raise RuntimeError("Local database storage does not accept external object reads.")
        response = self._client.get_object(Bucket=self.bucket, Key=key)
        body = response["Body"]
        try:
            data = body.read(MAX_ENCRYPTED_BYTES + 1)
            if len(data) > MAX_ENCRYPTED_BYTES:
                raise ValueError("Encrypted document exceeds storage limit.")
            return data
        finally:
            body.close()

    def delete(self, key: str) -> None:
        if not self.is_remote:
            raise RuntimeError("Local database storage does not accept external object deletes.")
        self._client.delete_object(Bucket=self.bucket, Key=key)


document_storage = DocumentStorage()
