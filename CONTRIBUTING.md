# Contributing to pret-toolkit

This page is for working on pret-toolkit's own source. To build a tool *on*
pret-toolkit, see [docs/library.md](docs/library.md) instead.

## Setting up

Clone the repository and install it in editable mode, with the static-check tools enabled:

```bash
git clone https://github.com/ricccec/pret-toolkit
cd pret-toolkit
python3 -m venv .venv && . .venv/bin/activate
pip install -e '.[checks]'
```

Python 3.11 or newer. The library itself has no dependencies outside the
standard library; `checks` adds pyflakes and mypy.

## Running the tests

The suite runs on [`pret-test`](docs/pret-test.md), which this repository ships:

```bash
pret-test               # pyflakes and mypy, then the tests, against the pinned trees
pret-test --checks      # only the static checks
pret-test --worktree    # the tests against your own checkouts, edits and all
```

The tests are plain scripts in `tests/`, not pytest. [docs/pret-test.md](docs/pret-test.md)
explains how they find their trees, and how skips and known failures are counted.

This repository pins these trees, in `pyproject.toml` under
`[tool.pret-test.upstreams]`:

| Repository | Pinned commit |
|---|---|
| [pret/pokecrystal](https://github.com/pret/pokecrystal) | `31880ea` |
| [Rangi42/polishedcrystal](https://github.com/Rangi42/polishedcrystal) | `a79dd2a` |

Test cases that need a built ROM skip until you run `make` in the pinned copy;
`pret-test --fetch` prints where it is.

## Before you open a pull request

- `pret-test` passes, with no new skips you can't explain.
- A change to the library's behaviour is checked downstream too:
  [crystal-studio-api](https://github.com/ricccec/crystal-studio-api),
  [crystal-studio](https://github.com/ricccec/crystal-studio) and
  [pokeprism-devtools](https://github.com/ricccec/pokeprism-devtools) all build on it.
