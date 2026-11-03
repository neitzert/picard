"""An exclusive lock on an index file, held for the life of the process.

An encrypted index lives in memory and is written back whole on every change, so two processes
sharing one would overwrite each other's work (last writer wins, nothing says so). The first
process to open it takes this lock; a second gets a clear error instead of silently losing data.
A plain on-disk index is a normal SQLite database and needs no such lock.

The lock is per process: opening the same file again in the same process (tests do, libraries
may) just counts references.
"""

from __future__ import annotations

import os
import sys
import threading
from pathlib import Path


class IndexInUseError(RuntimeError):
    """Another process has this (encrypted) index open."""


_held: dict[str, tuple[int, object]] = {}
_guard = threading.Lock()


def _key(path: str | os.PathLike) -> str:
    return os.path.normcase(os.path.abspath(str(path)))


def _try_lock(fd: int) -> bool:
    if sys.platform == "win32":
        import msvcrt
        try:
            os.lseek(fd, 0, os.SEEK_SET)
            msvcrt.locking(fd, msvcrt.LK_NBLCK, 1)
            return True
        except OSError:
            return False
    import fcntl
    try:
        fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
        return True
    except OSError:
        return False


def _unlock(fd: int) -> None:
    try:
        if sys.platform == "win32":
            import msvcrt
            os.lseek(fd, 0, os.SEEK_SET)
            msvcrt.locking(fd, msvcrt.LK_UNLCK, 1)
        else:
            import fcntl
            fcntl.flock(fd, fcntl.LOCK_UN)
    except OSError:
        pass


def acquire(index_path: str | os.PathLike) -> None:
    """Take (or re-enter) the lock for *index_path*; raises IndexInUseError if another process has it."""
    key = _key(index_path)
    lock_path = Path(str(index_path) + ".lock")
    with _guard:
        if key in _held:
            count, fd = _held[key]
            _held[key] = (count + 1, fd)
            return
        fd = os.open(str(lock_path), os.O_RDWR | os.O_CREAT, 0o600)
        if not _try_lock(fd):
            try:
                owner = os.pread(fd, 32, 0).decode("ascii", "ignore").strip() if hasattr(os, "pread") else ""
            except OSError:
                owner = ""
            os.close(fd)
            who = f" (process {owner})" if owner.isdigit() else ""
            raise IndexInUseError(
                f"the encrypted index {index_path} is open in another process{who}. An encrypted "
                f"index can only be used by one process at a time; stop the other one (for example "
                f"the dashboard) or use a plain index."
            )
        try:
            os.ftruncate(fd, 0)
            os.write(fd, str(os.getpid()).encode("ascii"))
        except OSError:
            pass
        _held[key] = (1, fd)


def release(index_path: str | os.PathLike) -> None:
    key = _key(index_path)
    with _guard:
        entry = _held.get(key)
        if entry is None:
            return
        count, fd = entry
        if count > 1:
            _held[key] = (count - 1, fd)
            return
        del _held[key]
        _unlock(fd)
        os.close(fd)
