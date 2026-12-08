"""Run a `make` target and stream it — the build plumbing every tree shares.

Nothing here is any one hack's. `rgbds` and `make` are the toolchain of the whole
pokecrystal family, so "run `make -j<n> <target>` and show the lines that matter"
reads the same whether the target is `prism` or `pokecrystal.gbc`. The caller
decides *which* target and what a built ROM then means; the running of it lives
here, once, so no caller carries its own copy of a subprocess loop.

Raises nothing of any caller's, since this layer sits below everything that
uses it: a caller that wants a target validated or a job count checked does that
itself, and here a build that fails is just ``False``.
"""

from __future__ import annotations

import os
import re
import subprocess
from collections.abc import Callable, Mapping
from pathlib import Path

#: A line of `make` output worth stopping on when a build is run *quiet*. The
#: pipe a person reaches for by hand —
#: `make ... 2>&1 | grep -E ': (error|fatal):|^make: \*\*\*'` — kept here, out of
#: any view, so it can be tested without a compiler.
#:
#: The reason quiet exists at all: a full build is a few thousand lines of
#: `rgbasm`/`rgblink` chatter, and streaming every one of them into a Textual
#: `RichLog` — a widget write, marshalled across a thread boundary, per line — is
#: itself minutes of work the compiler never asked for. The lines that carry the
#: *answer*, though, are a handful: the errors, and the `make: ***` that follows
#: them. Keep those, drop the rest, and the log stays the thing you read when it
#: breaks without being the thing that makes it slow.
_PROBLEM = re.compile(r": (error|fatal|warning):|^make(\[\d+\])?: \*\*\*")

#: rgbds prints its own diagnostics differently: the severity starts the line
#: and the detail follows on lines indented by exactly four spaces. Measured on
#: rgbasm 0.7.0 (`error: file(line):` then `    message`) and 1.0.4
#: (`error: message` then `    at file(line)`). Four and no more, because
#: make's own `        DEP     x.d` chatter is indented by eight.
_RGBDS_DIAGNOSTIC = re.compile(r"^(error|warning|FATAL): |^ {4}\S")

#: make before 4.3 has no grouped targets: it reads the `&` of `a b &: c` as a
#: target of its own, so each grouped rule after the first warns that it
#: redefines `&`. make 3.81 on macOS printed 532 of these lines just for the
#: picture rule. The warning says either `recipe` or `commands`. The same
#: warning about any other target is a real problem.
_GROUPED_TARGET_NOISE = re.compile(
    r": warning: (overriding|ignoring old) (commands|recipe) for target [`']&'$")


def is_build_problem(line: str) -> bool:
    """Whether this line of build output is one a quiet build still shows."""
    # Skip grouped warnings noise
    if _GROUPED_TARGET_NOISE.search(line):
        return False
    return (_PROBLEM.search(line) is not None
            or _RGBDS_DIAGNOSTIC.match(line) is not None)


def run_make(root: Path, target: str, log: Callable[[str], None], *,
             jobs: int, env: Mapping[str, str] | None = None) -> bool:
    """`make -j<jobs> <target>` in `root`, streamed a line at a time through
    `log`. True if `make` exited 0.

    Streamed rather than captured because it takes minutes, and a progress bar
    that cannot fail is worse than the compiler's own output: when the map you
    just added doesn't link, the reason is in these lines, and it names your map.

    `jobs` is trusted to be at least one — the adapter that calls this validates
    it against the seam's vocabulary before we get here, because "fewer than one
    job" is a refusal to explain, not a thing to clamp silently.

    `env` is a handful of environment overrides laid over the inherited ones for
    this build. It exists because `make` and `rgbds` are the *family's* toolchain,
    not one version of it: two trees in the family can want two different `rgbds`,
    and the shell that launched the studio has exported one of them. An adapter
    that needs a different one says so here — this layer stays ignorant of which
    variable or which version, and only lays the mapping over `os.environ`.
    """
    cmd = ["make", f"-j{jobs}", target]
    log(f"$ {' '.join(cmd)}")
    proc = subprocess.Popen(
        cmd, cwd=root,
        env={**os.environ, **env} if env else None,
        stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
        text=True, bufsize=1,
    )
    assert proc.stdout is not None
    with proc.stdout:
        for line in proc.stdout:
            log(line.rstrip("\n"))
    return proc.wait() == 0
