"""Secure file storage for evidence and attachments."""
import os
import secrets
from pathlib import Path

from flask import current_app, request
from werkzeug.utils import secure_filename

from app.common.exceptions.errors import ValidationError
from app.common.utilities.security import sha256_bytes

# Extensions that are never stored, even though they may pass the allow-list.
BLOCKED_EXTENSIONS = {
    "exe", "dll", "bat", "cmd", "sh", "ps1", "js", "mjs", "jar", "msi",
    "php", "py", "rb", "pl", "html", "htm", "svg", "zip", "rar", "7z",
}


def _upload_root() -> Path:
    root = Path(current_app.config["UPLOAD_DIR"])
    root.mkdir(parents=True, exist_ok=True)
    return root


def save_upload(file_storage, subdir: str) -> dict:
    if file_storage is None or not file_storage.filename:
        raise ValidationError("No file supplied")
    original = secure_filename(file_storage.filename)
    if not original:
        raise ValidationError("Invalid file name")
    ext = original.rsplit(".", 1)[-1].lower() if "." in original else ""
    if ext in BLOCKED_EXTENSIONS or ext not in current_app.config["ALLOWED_UPLOAD_EXTENSIONS"]:
        raise ValidationError("File type is not allowed", {"file": [f"Allowed: {', '.join(sorted(current_app.config['ALLOWED_UPLOAD_EXTENSIONS']))}"]})

    data = file_storage.read()
    max_bytes = current_app.config["MAX_CONTENT_LENGTH"]
    if not data:
        raise ValidationError("File is empty")
    if len(data) > max_bytes:
        raise ValidationError("File is too large", {"file": [f"Maximum size is {max_bytes} bytes."]})

    digest = sha256_bytes(data)
    folder = _upload_root() / subdir
    folder.mkdir(parents=True, exist_ok=True)
    stored_name = f"{secrets.token_hex(16)}.{ext}"
    path = folder / stored_name
    with open(path, "wb") as fh:
        fh.write(data)

    # A real malware scan belongs here (ClamAV/e.g. S3 scanning). We record the
    # hash and refuse executable content, but do not claim a malware scan ran.
    return {
        "original_name": original,
        "file_path": str(path.relative_to(_upload_root().parent)),
        "content_type": file_storage.mimetype or "application/octet-stream",
        "size_bytes": len(data),
        "sha256": digest,
        "stored_name": stored_name,
    }


def upload_root_path(relative_path: str) -> Path:
    """Resolve a stored path without allowing traversal outside the upload root."""
    base = _upload_root().resolve()
    candidate = (base.parent / relative_path).resolve()
    if base not in candidate.parents and candidate != base:
        raise ValidationError("Invalid file path")
    return candidate


def client_ip() -> str:
    return request.remote_addr or ""
