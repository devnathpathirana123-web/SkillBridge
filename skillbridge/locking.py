"""Serialize access across CLI processes using the local OS lock manager."""

import os
from contextlib import contextmanager


@contextmanager
def exclusive_lock(path):
    with path.open("a+b") as handle:
        if os.name == "nt":
            import msvcrt

            # Lock the same byte in every process, even before the file has data.
            handle.seek(0)
            try:
                msvcrt.locking(handle.fileno(), msvcrt.LK_LOCK, 1)
            except OSError as exc:
                raise OSError(
                    f"Could not lock {path}. Check for another SkillBridge process."
                ) from exc
            try:
                yield
            finally:
                handle.seek(0)
                msvcrt.locking(handle.fileno(), msvcrt.LK_UNLCK, 1)
        else:
            import fcntl

            fcntl.flock(handle, fcntl.LOCK_EX)
            yield
