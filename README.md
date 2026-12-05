# pret-toolkit

**A Python toolkit for building development tools for Pokémon Gen-2 disassemblies.**

Streamline the development of tools for [pokecrystal](https://github.com/pret/pokecrystal) and its derivatives, without reinventing the foundations.

This page is for building on pret-toolkit. To work on pret-toolkit's own source, see [CONTRIBUTING.md](CONTRIBUTING.md).

## What can you build with it?

| If you're building… | pret-toolkit gives you |
|---|---|
| **A map viewer** | The tree's map listing, and each map's blocks and connections read from the built ROM |
| **A map or event editor** | Edits that keep several asm files consistent, such as adding a map or deleting a warp, each previewable as a diff |
| **A linter or build check** | Parsed `.sym` and `.map` files, assembly enums, and per-bank usage |
| **A playtest launcher** | Builds with `make`, SameBoy launching, and save files patched to boot on any map |
| **The tests for any of the above** | `pret-test`, a runner that tests your tool against real disassemblies pinned to fixed commits |

The repository also includes three command-line tools:

- **`pret-usage`** — ROM and RAM usage analysis.
- **`pret-sym`** — Assembly label and address lookup.
- **`pret-test`** — The test runner for your own tool's repository.

## Supported projects

Works with the original [pokecrystal](https://github.com/pret/pokecrystal), an open-source disassembly of *Pokémon Crystal* maintained by the [pret](https://github.com/pret) group, and its derivatives, including:

- [polishedcrystal](https://github.com/Rangi42/polishedcrystal)
- [pokeprism](https://github.com/ricccec/pokeprism)

## AI disclosure

pret-toolkit was developed with substantial assistance from AI coding agents, with humans leading the ideas, architecture, design decisions, testing, and debugging.

We say this openly because AI assistance fundamentally shaped how the project was built. If you're not comfortable using AI-developed software, pret-toolkit might not be for you.

## Installation

```bash
pip install git+https://github.com/ricccec/pret-toolkit.git
```

**Requirements:** Python 3.11 or newer. No dependencies outside the standard library.

The package is not yet published on PyPI.

## Command-line tools

Both commands can be run from anywhere inside a pret-style repository. You only need to build the ROM first with `make`.

```bash
pret-usage                   # ROM and RAM usage at a glance
pret-usage free              # the banks with the most free space
pret-sym TryLoadSaveFile     # 05:4ea5 TryLoadSaveFile
pret-sym --addr 05:4ea5      # which label belongs to this address
```

See [docs/commands.md](docs/commands.md) for the full reference of `pret-usage` and `pret-sym`.

## Python library

Want to create a map viewer, a custom linter or editor for game objects and NPCs? `pret-toolkit`'s Python library provides the foundations for reading and editing files in a pret-style Gen-2 repository, so you can focus on building your own tools instead of reinventing common functionality.

Its main modules are:

- **[`shared`](src/pret_toolkit/shared)** — Repository discovery, ROM and symbol table parsing, assembly enums, and utilities for running `make` and SameBoy.
- **[`asmedit`](src/pret_toolkit/asmedit)** — Structured source editing. Operations that affect multiple files (such as adding a map or deleting a warp) produce `Edit` objects that can be inspected as diffs before being applied.
- **[`shared.overworld`](src/pret_toolkit/shared/overworld)** — Save-file manipulation, including patching a `.sav` to make the game boot on a chosen map.

See [docs/library.md](docs/library.md) for the full library reference, including the custom extensions required to support your own hack.

> **API stability:** The API is not stable before 1.0. Pin a specific commit when depending on pret-toolkit.

## Built with pret-toolkit

Two larger projects already use the library:

- **[Crystal Studio](https://github.com/ricccec/crystal-studio)** — A terminal IDE for pret-style disassemblies.
- **[pokeprism-devtools](https://github.com/ricccec/pokeprism-devtools)** — Adds Pokémon Prism support to Crystal Studio, along with Prism's own command-line tools.

Both can serve as reference implementations when building your own tools.

## Testing your tool

`pret-test` runs your repository's tests and static checks against clean copies of real disassemblies, each pinned to a commit in your `pyproject.toml`. A test that reads a real pokecrystal catches what a fixture can't, and the pin keeps the answer from drifting when the upstream moves.

```bash
pret-test               # the static checks, then the tests, against the pinned trees
pret-test --worktree    # the same, against your own checkouts and edits
```

See [docs/pret-test.md](docs/pret-test.md) to set up your repository and write tests for it.

## Disclaimer

This project is not affiliated with or endorsed by Nintendo, Game Freak, Creatures, or The Pokémon Company. Pokémon is a trademark of Nintendo.

## License

MIT. See [LICENSE](LICENSE).
