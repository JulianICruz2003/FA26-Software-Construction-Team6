"""Local filesystem storage for file metadata committed by the project files API."""

import os
import re
from pathlib import Path
from unicodedata import category
from uuid import uuid4


CHUNK_SIZE = 1024 * 1024
DEFAULT_MAX_BYTES = 25 * CHUNK_SIZE


class UploadTooLarge(ValueError):
    pass


def checked_filename(name):
    if (
        not name or not name.strip() or name in (".", "..") or name.endswith((".", " "))
        or any(char in '/\\:<>"|?*' or category(char) in ("Cc", "Cf", "Cs") for char in name)
        or len(name.encode("utf-8")) > 255
        or re.fullmatch(r"(?i:con|prn|aux|nul|com[1-9¹²³]|lpt[1-9¹²³])", name.split(".")[0].rstrip())
    ):
        raise ValueError("Invalid filename.")
    return name


class FileStorage:
    def __init__(self, root, max_bytes):
        self.root = root
        self.max_bytes = max_bytes

    def path(self, key):
        if not re.fullmatch(r"[0-9a-f]{32}", key):
            raise OSError("Invalid storage key")
        return self.root / key

    def save(self, source):
        self.root.mkdir(mode=0o700, parents=True, exist_ok=True)
        key = uuid4().hex
        path = self.path(key)
        size = 0
        target = path.open("xb")
        try:
            with target:
                while chunk := source.read(CHUNK_SIZE):
                    size += len(chunk)
                    if size > self.max_bytes:
                        raise UploadTooLarge
                    target.write(chunk)
                target.flush()
                os.fsync(target.fileno())
        except BaseException:
            path.unlink(missing_ok=True)
            raise
        return key, size


def project_file_storage():
    root = os.environ.get("PROJECT_FILES_STORAGE_DIR")
    path = Path(root).expanduser().resolve() if root else Path.home() / ".miner-project-hub" / "project-files"
    max_bytes = int(os.environ.get("PROJECT_FILES_MAX_BYTES", DEFAULT_MAX_BYTES))
    if max_bytes <= 0:
        raise ValueError("PROJECT_FILES_MAX_BYTES must be positive")
    return FileStorage(path, max_bytes)
