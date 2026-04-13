"""MD5 file hashing utility for cache invalidation."""

from __future__ import annotations

import hashlib
from pathlib import Path


def md5_file(file_path: str) -> str:
    """Compute the MD5 hex digest of a file's raw bytes.

    Reads the file in 64 KB chunks so large files don't exhaust memory.

    Args:
        file_path: Absolute or relative path to the file.

    Returns:
        Lowercase MD5 hex string (32 characters).

    Raises:
        OSError: If the file cannot be read.
    """
    hasher = hashlib.md5()
    chunk_size = 65_536  # 64 KB

    with open(file_path, "rb") as fh:
        for chunk in iter(lambda: fh.read(chunk_size), b""):
            hasher.update(chunk)

    return hasher.hexdigest()


def hash_file_list(file_paths: list[str]) -> dict[str, str]:
    """Compute MD5 hashes for a list of files.

    Files that cannot be read are silently skipped (the caller handles
    missing files as "new" by noticing the key is absent).

    Args:
        file_paths: List of file paths to hash.

    Returns:
        Mapping of file_path → md5_hex_string for successfully hashed files.
    """
    hashes: dict[str, str] = {}
    for path in file_paths:
        try:
            hashes[path] = md5_file(path)
        except OSError:
            pass
    return hashes
