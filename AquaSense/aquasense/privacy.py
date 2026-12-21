"""Private SQLite stores. Only the server creates visitor identities."""
from contextvars import ContextVar
import os
from pathlib import Path
import re
import secrets
import sqlite3
import time

store = ContextVar("aquasense_store", default=None)
TTL = 24 * 60 * 60


def directory():
    root = Path(os.environ.get("AQUASENSE_DATA_DIR") or Path(__file__).resolve().parents[1] / ".private")
    root.mkdir(mode=0o700, parents=True, exist_ok=True)
    return root


def expire(root, now):
    for file in root.glob("visitor-*.sqlite3"):
        if not re.fullmatch(r"visitor-[a-f0-9]{64}\.sqlite3", file.name) or file.is_symlink():
            continue
        try:
            if file.stat().st_mtime < now - TTL:
                file.unlink()
        except (FileNotFoundError, PermissionError):
            continue


def bind_session(state):
    root = directory()
    now = time.time()
    if now - state.get("_last_cleanup", 0) >= 3600:
        expire(root, now)
        state["_last_cleanup"] = now
    if "_private_store" in state and not state["_private_store"].exists():
        state.clear()
    if "_private_store" not in state:
        path = root / ("visitor-" + secrets.token_hex(32) + ".sqlite3")
        path.touch(mode=0o600, exist_ok=False)
        state["_private_store"] = path
    path = state["_private_store"]
    path.touch(exist_ok=True)
    store.set(path)


def backup(source, destination):
    """Make an exclusive, consistent offline archive before a legacy cutover."""
    source, destination = Path(source), Path(destination)
    src = sqlite3.connect(source.resolve(strict=True).as_uri() + "?mode=ro", uri=True)
    try:
        destination.touch(mode=0o600, exist_ok=False)
        dst = sqlite3.connect(destination)
        try:
            src.backup(dst)
            if dst.execute("PRAGMA integrity_check").fetchone() != ("ok",):
                raise ValueError("Archive integrity check failed")
        finally:
            dst.close()
    finally:
        src.close()
