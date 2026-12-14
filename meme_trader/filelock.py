"""Exclusive advisory file locks that work on Linux, macOS and Windows.

POSIX uses fcntl.flock on the whole file. Windows has no flock: msvcrt.locking locks a byte range, and that lock
is mandatory (it blocks reads of the range, even through the holder's own other handles). So we lock one byte far
past the end of any real file, which no reader ever touches; locking past the end of a file is allowed. Both kinds of lock are
released when the file is closed or the process exits.
"""
from __future__ import annotations

import os
import time
from typing import IO

if os.name == "nt":
    import msvcrt

    _RETRY_S = 0.05
    _LOCK_OFFSET = 1 << 62                       # far past any real data: readers never hit the lock

    def _region(f: IO) -> int:
        f.flush()
        f.seek(_LOCK_OFFSET)
        return f.fileno()

    def lock_exclusive(f: IO, blocking: bool = True) -> None:
        """Take the lock; with blocking=False raise OSError at once if another process holds it."""
        while True:
            fd = _region(f)
            try:
                msvcrt.locking(fd, msvcrt.LK_NBLCK, 1)
                return
            except OSError:
                if not blocking:
                    raise
                time.sleep(_RETRY_S)

    def unlock(f: IO) -> None:
        fd = _region(f)
        msvcrt.locking(fd, msvcrt.LK_UNLCK, 1)

else:
    import fcntl

    def lock_exclusive(f: IO, blocking: bool = True) -> None:
        """Take the lock; with blocking=False raise OSError at once if another process holds it."""
        fcntl.flock(f, fcntl.LOCK_EX | (0 if blocking else fcntl.LOCK_NB))

    def unlock(f: IO) -> None:
        fcntl.flock(f, fcntl.LOCK_UN)
