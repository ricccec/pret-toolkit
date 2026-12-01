"""Static repo checks using pyflakes or mypy.

Since Python looks a name up only when its line runs, a misspelt name passes
every test that never reaches that line. These checks read the code without
running it. If a check's tool is not installed, the check fails rather than
skips, because a run that checked nothing would otherwise look clean.
"""

from __future__ import annotations

import os
import subprocess
import time
from pathlib import Path
from typing import Literal, get_args

from .results import FAIL, OK, Result

_SOURCE_FOLDERS = ("src", "tests", "scripts")

Checker = Literal["pyflakes", "mypy"]
CHECKERS: tuple[Checker, ...] = get_args(Checker)


def select_checkers(checkers: tuple[Checker, ...], pattern: str | None) -> list[Checker]:
    return [checker for checker in checkers if not pattern or pattern in checker]


def run_check(checker: Checker, repo: Path, interpreter: Path, timeout: int) -> Result:
    started = time.monotonic()
    command: list[str] = [str(interpreter), "-m", checker,
                          *_list_check_arguments(checker, repo)]
    try:
        done = subprocess.run(command, cwd=repo, timeout=timeout,
                              env={**os.environ, "PYTHONDONTWRITEBYTECODE": "1"},
                              capture_output=True, text=True)
    except subprocess.TimeoutExpired:
        return Result(checker, FAIL, time.monotonic() - started, "",
                      f"no result after {timeout}s")
    output: str = done.stdout + done.stderr
    if f"No module named {checker}" in output:
        output = (f"{checker} is not installed for {interpreter}. Install it with:\n"
                  f"  {interpreter} -m pip install {checker}\n")
    status: str = FAIL if done.returncode else OK
    return Result(checker, status, time.monotonic() - started, output)


def _list_check_arguments(checker: Checker, repo: Path) -> list[str]:
    """What follows `python -m <checker>`. mypy reads the files to check from the
    repo's `[tool.mypy]`, and keeps no cache, so nothing is left in the repo."""
    if checker == "mypy":
        return ["--cache-dir", os.devnull]
    return [folder for folder in _SOURCE_FOLDERS if (repo / folder).is_dir()]
