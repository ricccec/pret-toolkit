# `pret-test`: a test runner for tools built on pret trees

Building a tool for hacking a pret-style disassembly? `pret-test` is a test
environment that runs your repository's tests and static checks against **real
disassemblies pinned to fixed commits**.

Fixtures can tell you that your code agrees with your fixtures, but `pret-test`
tells you that it agrees with an actual pokecrystal, and the pinned commit keeps
that answer from drifting when the upstream moves.

`pret-test` comes with pret-toolkit, so it is on your `$PATH` once pret-toolkit
is installed.

## Setting up your repository

`pret-test` reads everything it needs from your `pyproject.toml`. The
`[tool.pret-test]` table is how it finds your repository's root, so it must be
there, even empty.

### Pinning the trees

Pin each tree your tests read to a commit:

```toml
[tool.pret-test.upstreams.pokecrystal]
url = "https://github.com/pret/pokecrystal"
commit = "<40-character SHA>"
```

The name after `upstreams.` is the folder name your tests ask for (see
[Writing a test](#writing-a-test)). Pin everything your tests read: a test that
reads a tree you didn't pin finds nothing. The commit must be the full SHA; a
short one is refused.

### Describing the suite

These keys go in the `[tool.pret-test]` table itself:

```toml
[tool.pret-test]
checks = ["pyflakes", "mypy"]
slow = ["test_big_render"]
flaky-in-batch = ["test_tui"]
known-red = { test_old_format = "why it fails in every clone" }
```

Every key is optional:

| Key | What it does |
|---|---|
| `checks` | The static checks to run before the tests: `pyflakes`, `mypy`, both or neither. They read the code without running it, so they find an undefined name or a wrong type even in code no test reaches. pyflakes reads `src/`, `tests/` and `scripts/`; mypy reads the files your `[tool.mypy]` names. |
| `slow` | Tests that `--fast` leaves out. |
| `flaky-in-batch` | Tests that sometimes fail alongside the others and pass alone. When one fails in the batch, `pret-test` runs it again by itself after the rest have finished, and reports the second result. Both are printed. |
| `known-red` | Tests expected to fail in every clone, each with the reason why. See [How results are counted](#how-results-are-counted). |

The static checks need their tools installed in the environment the tests run
in, otherwise the checks fail. The usual way is an optional dependency:

```toml
[project.optional-dependencies]
checks = ["pyflakes", "mypy"]
```

## Writing a test

A test is a plain Python script named `tests/test_*.py`, not a pytest test. It
prints a line per case (`ok …` or `FAIL …`) and exits non-zero if any case
failed. `pret-test` runs every such file in parallel, each in its own process.

To read a pinned tree, ask for it by its folder name:

```python
from pret_toolkit.shared import paths

root = paths.find_checkout("pokecrystal")
if not (root / "main.asm").exists():
    print(f"skip: {paths.explain_missing_checkout('pokecrystal')}")
```

`find_checkout` finds the pinned copy during a `pret-test` run, and your own
checkout otherwise (`$POKECRYSTAL_TREE`, or a conventional place such as
`~/code/pokecrystal`). When a tree is missing, skip and say where you looked:
`explain_missing_checkout` writes that line for you.

## Running it

Run it from anywhere inside the repository:

```bash
pret-test               # the static checks, then the tests, against the pinned trees
pret-test --checks      # only the static checks: no tests, no trees
pret-test -k map        # only the checks and tests whose name contains "map"
pret-test --fast        # leave out the tests listed as slow
pret-test --worktree    # read your own checkouts, edits and all, instead of the pins
pret-test --fetch       # fetch the pinned trees, print where they are, run nothing
pret-test --strict      # fail the run if any test case was skipped
```

`pret-test --help` lists the rest (`-j`, `-v`, `--timeout`, `--repo`).

## How the pinned trees work

For each pin, `pret-test` makes a clean copy of that commit under
`~/.cache/pret-toolkit/` (`$PRETKIT_CACHE` moves it). If there's a local clone
on your disk, `pret-test` makes the copy from it. If there is no local clone, or
it doesn't have the pinned commit, `pret-test` fetches from the pin's URL
instead. The copies are shared by every repository that pins the same commit:
neither your edits nor your current branch affect them.

The copies hold no build output, so a test case that needs a built ROM skips
until you run `make` in the copy yourself (`pret-test --fetch` prints where
the copy is).

Moving a pin is a deliberate change: a test that goes red afterwards needs
checking against the new tree before the new commit is accepted.

## How results are counted

- **A skip is not a pass.** Skipped test cases are counted and reported by file.
  `--strict` makes any skip fail the run.
- **A known red is checked in both directions.** A test listed under `known-red`
  is expected to fail. If it passes, the run fails, so the entry is deleted the
  day the bug is fixed instead of outliving it.
- **`known-red` is for failures true in every clone.** A failure caused by an
  edit in *your* checkout belongs in `.known-red.json`, beside `pyproject.toml`.
  Keep it git-ignored. It uses the same format, `{"test_name": "why"}`, and
  counts only in `--worktree` runs, since a pinned run never sees your edits.
- **The bytecode cache is cleared before every run**, because a stale `.pyc` can
  fake a passing result.
