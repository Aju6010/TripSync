"""Fail-closed optional ClamAV INSTREAM adapter for uploaded documents."""
from __future__ import annotations

import os
import socket
import struct

from fastapi import HTTPException


def scan_document(content: bytes) -> dict:
    host = os.getenv("CLAMD_HOST", "").strip()
    if not host:
        if os.getenv("APP_ENV", "development") == "production":
            raise RuntimeError("CLAMD_HOST is required in production.")
        return {"scanned": False, "engine": None, "status": "not_configured"}
    try:
        port = int(os.getenv("CLAMD_PORT", "3310"))
        with socket.create_connection((host, port), timeout=4) as client:
            client.settimeout(8)
            client.sendall(b"zINSTREAM\0")
            for offset in range(0, len(content), 64 * 1024):
                chunk = content[offset:offset + 64 * 1024]
                client.sendall(struct.pack(">I", len(chunk)))
                client.sendall(chunk)
            client.sendall(struct.pack(">I", 0))
            response = bytearray()
            while len(response) < 4096:
                part = client.recv(1024)
                if not part:
                    break
                response.extend(part)
                if b"\0" in part or b"\n" in part:
                    break
    except (OSError, ValueError, OverflowError) as exc:
        raise HTTPException(503, "Document malware scanning is temporarily unavailable; upload was not accepted.") from exc

    result = bytes(response).decode("utf-8", "replace").strip("\0\r\n ")
    if result.endswith(" FOUND"):
        raise HTTPException(422, "The document scanner rejected this file.")
    if not result.endswith(" OK"):
        raise HTTPException(503, "The document scanner returned an unknown response; upload was not accepted.")
    return {"scanned": True, "engine": "ClamAV", "status": "clean"}
