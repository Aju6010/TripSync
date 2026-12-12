import struct
from io import BytesIO

import pytest
from fastapi import HTTPException

from app import document_security
from app.document_storage import DocumentStorage
from conftest import sign_in


class FakeS3:
    def __init__(self):
        self.objects = {}
        self.last_put = {}

    def put_object(self, **kwargs):
        self.last_put = kwargs
        self.objects[(kwargs["Bucket"], kwargs["Key"])] = kwargs["Body"]

    def get_object(self, **kwargs):
        return {"Body": BytesIO(self.objects[(kwargs["Bucket"], kwargs["Key"])])}

    def delete_object(self, **kwargs):
        self.objects.pop((kwargs["Bucket"], kwargs["Key"]), None)


class FakeClam:
    def __init__(self, response):
        self.response = response
        self.sent = bytearray()

    def __enter__(self):
        return self

    def __exit__(self, *_):
        return False

    def settimeout(self, _timeout):
        pass

    def sendall(self, data):
        self.sent.extend(data)

    def recv(self, _limit):
        response, self.response = self.response, b""
        return response


def test_s3_storage_adapter_encrypts_server_side_and_round_trips():
    client = FakeS3()
    store = DocumentStorage(backend="s3", bucket="trip-docs", client=client)
    store.put("documents/random-key", b"app-encrypted-content")
    assert client.last_put["ServerSideEncryption"] == "AES256"
    assert store.get("documents/random-key") == b"app-encrypted-content"
    store.delete("documents/random-key")
    assert not client.objects


def test_s3_storage_supports_configured_kms_key():
    client = FakeS3()
    store = DocumentStorage(backend="s3", bucket="trip-docs", client=client, kms_key_id="alias/tripsync")
    store.put("documents/key", b"ciphertext")
    assert client.last_put["ServerSideEncryption"] == "aws:kms"
    assert client.last_put["SSEKMSKeyId"] == "alias/tripsync"


def test_clamav_adapter_streams_file_and_reports_clean_or_infected(monkeypatch):
    monkeypatch.setenv("CLAMD_HOST", "scanner")
    clean = FakeClam(b"stream: OK\0")
    monkeypatch.setattr(document_security.socket, "create_connection", lambda *_args, **_kwargs: clean)
    assert document_security.scan_document(b"sample")["status"] == "clean"
    assert clean.sent.startswith(b"zINSTREAM\0")
    assert struct.unpack(">I", clean.sent[len(b"zINSTREAM\0"):len(b"zINSTREAM\0")+4])[0] == 6

    infected = FakeClam(b"stream: Eicar-Test-Signature FOUND\0")
    monkeypatch.setattr(document_security.socket, "create_connection", lambda *_args, **_kwargs: infected)
    with pytest.raises(HTTPException) as error:
        document_security.scan_document(b"test")
    assert error.value.status_code == 422


def test_configured_but_unavailable_malware_scanner_fails_upload_closed(monkeypatch):
    monkeypatch.setenv("CLAMD_HOST", "scanner")
    monkeypatch.setattr(
        document_security.socket,
        "create_connection",
        lambda *_args, **_kwargs: (_ for _ in ()).throw(OSError("offline")),
    )
    with pytest.raises(HTTPException) as error:
        document_security.scan_document(b"sample")
    assert error.value.status_code == 503


def test_document_endpoints_use_optional_s3_storage_without_changing_local_api(client, db, monkeypatch):
    from app import main
    from app.models import Document

    fake_s3 = FakeS3()
    monkeypatch.setattr(main, "document_storage", DocumentStorage(backend="s3", bucket="trip-docs", client=fake_s3))
    user = sign_in(client)
    original = b"%PDF-1.4\nremote test"
    response = client.post(
        "/api/v1/documents",
        headers=user,
        files={"file": ("remote.pdf", original, "application/pdf")},
    )
    assert response.status_code == 201, response.text
    assert response.json()["storage_backend"] == "s3"
    row = db.get(Document, response.json()["id"])
    assert row.storage_key and row.content == b""
    assert fake_s3.objects[("trip-docs", row.storage_key)].startswith(b"TRIPSYNC-ENC-1:")
    download = client.get(f"/api/v1/documents/{row.id}/download", headers=user)
    assert download.status_code == 200 and download.content == original
    assert download.headers["cache-control"] == "private, no-store"
    assert "storage_key" not in response.json()
    assert client.delete(f"/api/v1/documents/{row.id}", headers=user).status_code == 200
    assert not fake_s3.objects


def test_document_key_rotation_accepts_previous_key_until_rewrapped(monkeypatch):
    from cryptography.fernet import Fernet, InvalidToken
    from app import main

    current, old = Fernet(Fernet.generate_key()), Fernet(Fernet.generate_key())
    monkeypatch.setattr(main, "DOCUMENT_CIPHER", current)
    monkeypatch.setattr(main, "DOCUMENT_CIPHERS", (current, old))
    prefix = main.DOCUMENT_ENCRYPTION_PREFIX
    original = prefix + old.encrypt(b"example file")
    assert main.decrypt_document(original) == b"example file"
    rotated = main.rotate_document_encryption(original)
    assert rotated != original
    assert current.decrypt(rotated[len(prefix):]) == b"example file"
    assert main.rotate_document_encryption(rotated) == rotated
    with pytest.raises(InvalidToken):
        old.decrypt(rotated[len(prefix):])
