"""Launch SameBoy so the caller holds a handle to the emulator's own process.

The handle is the point: replacing last time's window means killing a real
PID, and a launcher utility that has already exited leaves the emulator
running with nothing holding it.

Resolution order for the binary:
  1. `$SAMEBOY_BIN` env var (absolute path to the binary)
  2. `which sameboy` / `which SameBoy` (CLI symlink, e.g. via Homebrew)
  3. macOS only: `mdfind` Spotlight lookup for SameBoy.app, then
     `Contents/MacOS/SameBoy` inside it
  4. macOS only: `open -a SameBoy <rom>`, untracked: SameBoy launches, but
     nothing can stop it next time.

A binary inside an app bundle on macOS is started through LaunchServices
(`open -n -a <bundle>`), and its PID is found afterwards. Executed directly,
SameBoy.app opens a white window on macOS 27: measured December 2026, on both
the installed copy and a clean copy with no extended attributes, while
`open -a` on the same ROM boots normally.
"""

from __future__ import annotations

import os
import shutil
import subprocess
import sys
import time
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path

from .detached_process import DetachedProcess

BUNDLE_BINARY_PARTS = ("Contents", "MacOS", "SameBoy")
PID_LOOKUP_TIMEOUT_SECONDS = 5.0
PID_LOOKUP_INTERVAL_SECONDS = 0.1

SameBoyProcess = subprocess.Popen[bytes] | DetachedProcess


@dataclass(frozen=True)
class LaunchPlan:
    cmd: list[str]
    #: Set when `cmd` hands SameBoy to LaunchServices and exits: SameBoy's own
    #: process is the new one running this binary.
    bundle_binary: Path | None
    #: False when nothing will be able to stop the instance this plan starts.
    trackable: bool


def plan_launch(rom_path: Path) -> LaunchPlan | None:
    """Return how to start SameBoy on `rom_path`, or None if it isn't installed."""
    bin_path = _resolve_bin()
    if bin_path is None:
        if sys.platform == "darwin":
            return LaunchPlan(["open", "-a", "SameBoy", str(rom_path)], None, trackable=False)
        return None
    bundle = _enclosing_app_bundle(bin_path)
    if sys.platform == "darwin" and bundle is not None:
        open_new_instance: list[str] = ["open", "-n", "-a", str(bundle), str(rom_path)]
        return LaunchPlan(open_new_instance, bin_path.resolve(), trackable=True)
    return LaunchPlan([str(bin_path), str(rom_path)], None, trackable=True)


def start_sameboy(plan: LaunchPlan) -> SameBoyProcess | None:
    """Run `plan` and return SameBoy's process, or None if its PID can't be found.

    Raises OSError when the command itself cannot be run.
    """
    if plan.bundle_binary is None:
        return subprocess.Popen(plan.cmd)
    pids_before = _pids_running(plan.bundle_binary)
    subprocess.run(plan.cmd, check=True, capture_output=True)
    pid = _wait_for_new_pid(plan.bundle_binary, pids_before)
    return None if pid is None else DetachedProcess(pid)


def _wait_for_new_pid(binary: Path, pids_before: set[int]) -> int | None:
    deadline = time.monotonic() + PID_LOOKUP_TIMEOUT_SECONDS
    while time.monotonic() < deadline:
        new_pids = _pids_running(binary) - pids_before
        if new_pids:
            return max(new_pids)
        time.sleep(PID_LOOKUP_INTERVAL_SECONDS)
    return None


def _pids_running(binary: Path) -> set[int]:
    out = subprocess.run(
        ["ps", "-axo", "pid=,comm="],
        capture_output=True, text=True, check=True,
    )
    pids: set[int] = set()
    for line in out.stdout.splitlines():
        pid_text, _, command = line.strip().partition(" ")
        if Path(command.strip()) == binary:
            pids.add(int(pid_text))
    return pids


def _enclosing_app_bundle(bin_path: Path) -> Path | None:
    resolved = bin_path.resolve()
    if resolved.parts[-3:] != BUNDLE_BINARY_PARTS:
        return None
    return resolved.parents[2]


def _resolve_bin() -> Path | None:
    env = os.environ.get("SAMEBOY_BIN")
    if env:
        p = Path(env).expanduser()
        if p.exists():
            return p

    # Homebrew formulas tend to lowercase; hand-installed binaries often keep
    # the app-style "SameBoy".
    for name in ("sameboy", "SameBoy"):
        path = shutil.which(name)
        if path:
            return Path(path)

    if sys.platform == "darwin":
        app = _spotlight_find_sameboy_app()
        if app is not None:
            return app.joinpath(*BUNDLE_BINARY_PARTS)
    return None


def focus_after_launch() -> None:
    """Bring SameBoy to the foreground on macOS. Best-effort; never raises.

    A directly executed binary doesn't take focus the way `open -a` does, so
    the terminal stays on top unless AppleScript activates the app.
    """
    if sys.platform != "darwin":
        return
    try:
        subprocess.run(
            ["osascript", "-e", 'tell application "SameBoy" to activate'],
            capture_output=True, timeout=2, check=False,
        )
    except (subprocess.SubprocessError, FileNotFoundError):
        pass


@lru_cache(maxsize=1)
def _spotlight_find_sameboy_app() -> Path | None:
    """Locate SameBoy.app via `mdfind`. Cached for the process lifetime."""
    for query in (
        "kMDItemCFBundleIdentifier == 'com.github.liji32.sameboy'",
        "kMDItemFSName == 'SameBoy.app'",
    ):
        try:
            out = subprocess.run(
                ["mdfind", query],
                capture_output=True, text=True, timeout=2,
            )
        except (subprocess.SubprocessError, FileNotFoundError):
            continue
        for line in out.stdout.splitlines():
            line = line.strip()
            if not line:
                continue
            app = Path(line)
            if app.joinpath(*BUNDLE_BINARY_PARTS).exists():
                return app
    return None
