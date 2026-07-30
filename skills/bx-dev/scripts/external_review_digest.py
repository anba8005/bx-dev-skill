#!/usr/bin/env python3
"""Deterministic path-state digests for the external-review commit handshake."""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import stat
import subprocess
import sys
from pathlib import Path, PurePosixPath


class DigestError(Exception):
    """A path set cannot be represented safely."""


def _git(root: Path, *args: str, input_bytes: bytes | None = None) -> bytes:
    completed = subprocess.run(
        ("git", *args),
        cwd=root,
        input=input_bytes,
        capture_output=True,
        check=False,
    )
    if completed.returncode:
        message = completed.stderr.decode("utf-8", "replace").strip()
        raise DigestError(message or f"git {' '.join(args)} failed")
    return completed.stdout


def normalize_paths(paths: list[str]) -> list[str]:
    if not paths:
        raise DigestError("at least one --path is required")
    normalized: list[str] = []
    for value in paths:
        candidate = PurePosixPath(value)
        if (
            not value
            or "\0" in value
            or candidate.is_absolute()
            or value != candidate.as_posix()
            or any(part in ("", ".", "..") for part in candidate.parts)
        ):
            raise DigestError(f"unsafe path: {value!r}")
        normalized.append(value)
    if len(set(normalized)) != len(normalized):
        raise DigestError("duplicate paths are not allowed")
    return sorted(normalized, key=os.fsencode)


def _tracked_in_head(root: Path, path: str) -> bool:
    completed = subprocess.run(
        ("git", "cat-file", "-e", f"HEAD:{path}"),
        cwd=root,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
        check=False,
    )
    return completed.returncode == 0


def _worktree_entry(root: Path, path: str) -> tuple[str, bytes]:
    absolute = root / path
    try:
        metadata = absolute.lstat()
    except FileNotFoundError:
        if _tracked_in_head(root, path):
            return "000000", b""
        raise DigestError(f"path is neither present nor tracked at HEAD: {path}")

    if stat.S_ISLNK(metadata.st_mode):
        target = os.readlink(os.fsencode(absolute))
        return "120000", target
    if not stat.S_ISREG(metadata.st_mode):
        raise DigestError(f"path is not a regular file or symlink: {path}")
    mode = "100755" if metadata.st_mode & 0o111 else "100644"
    return mode, absolute.read_bytes()


def _index_entries(root: Path, paths: list[str]) -> dict[str, tuple[str, bytes]]:
    output = _git(root, "ls-files", "--stage", "-z", "--", *paths)
    entries: dict[str, tuple[str, bytes]] = {}
    for record in output.split(b"\0"):
        if not record:
            continue
        metadata, raw_path = record.split(b"\t", 1)
        mode, object_id, stage = metadata.decode("ascii").split()
        if stage != "0":
            raise DigestError("unmerged index entries are not supported")
        path = os.fsdecode(raw_path)
        if path in entries:
            raise DigestError(f"duplicate index entry: {path}")
        entries[path] = (mode, _git(root, "cat-file", "blob", object_id))
    return entries


def paths_digest(root: Path, paths: list[str], source: str) -> str:
    root = Path(
        _git(root.resolve(), "rev-parse", "--show-toplevel")
        .decode("utf-8")
        .strip()
    )
    paths = normalize_paths(paths)
    if source not in {"worktree", "index"}:
        raise DigestError(f"unsupported source: {source}")

    index = _index_entries(root, paths) if source == "index" else {}
    digest = hashlib.sha256()
    digest.update(b"bx-dev-external-review-paths-v1\0")
    for path in paths:
        if source == "worktree":
            mode, content = _worktree_entry(root, path)
        elif path in index:
            mode, content = index[path]
        elif _tracked_in_head(root, path):
            mode, content = "000000", b""
        else:
            raise DigestError(f"path is absent from the index and HEAD: {path}")
        raw_path = os.fsencode(path)
        digest.update(len(raw_path).to_bytes(8, "big"))
        digest.update(raw_path)
        digest.update(mode.encode("ascii"))
        digest.update(len(content).to_bytes(8, "big"))
        digest.update(content)
    return digest.hexdigest()


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--source", choices=("worktree", "index"), required=True)
    parser.add_argument("--path", action="append", dest="paths", required=True)
    parser.add_argument("--repo", type=Path, default=Path.cwd())
    arguments = parser.parse_args(argv)
    try:
        digest = paths_digest(arguments.repo, arguments.paths, arguments.source)
    except DigestError as error:
        print(json.dumps({"status": "error", "error": str(error)}))
        return 2
    print(
        json.dumps(
            {
                "status": "ok",
                "source": arguments.source,
                "paths": normalize_paths(arguments.paths),
                "digest": digest,
            },
            separators=(",", ":"),
        )
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
