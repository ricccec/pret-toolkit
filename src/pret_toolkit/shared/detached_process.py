"""A process we did not spawn as our child, held by its PID.

An app started through macOS LaunchServices (`open -a`) is a child of
launchd, not of us, so there is no `Popen` to hold. This offers the part of
`Popen`'s interface that stopping a process needs: `poll`, `terminate`,
`kill` and `wait`.
"""

from __future__ import annotations

import os
import signal
import subprocess
import time

POLL_INTERVAL_SECONDS = 0.05


class DetachedProcess:
    def __init__(self, pid: int) -> None:
        self.pid = pid

    def poll(self) -> int | None:
        """Return None while the process is alive, 0 once it is gone."""
        try:
            os.kill(self.pid, 0)
        except ProcessLookupError:
            return 0
        except PermissionError:
            return None
        return None

    def terminate(self) -> None:
        self._send_signal(signal.SIGTERM)

    def kill(self) -> None:
        self._send_signal(signal.SIGKILL)

    def wait(self, timeout: float | None = None) -> int:
        deadline = None if timeout is None else time.monotonic() + timeout
        while self.poll() is None:
            if deadline is not None and time.monotonic() >= deadline:
                raise subprocess.TimeoutExpired(f"pid {self.pid}", timeout or 0)
            time.sleep(POLL_INTERVAL_SECONDS)
        return 0

    def _send_signal(self, sig: signal.Signals) -> None:
        try:
            os.kill(self.pid, sig)
        except ProcessLookupError:
            pass
