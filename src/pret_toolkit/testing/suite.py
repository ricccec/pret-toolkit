"""A repo's own description of its suite, read from `[tool.pret-test]`.

Each repo defines its tests — the files under `tests/` — and the facts about
them this table holds: which fail for a reason true in every clone, which flake
in a batch, which are slow, and which commit of each game tree they were written
against. The runner holds none of that, so one runner serves every repo.

    [tool.pret-test]
    known-red = { test_name = "why it fails in every clone" }
    flaky-in-batch = ["test_name"]
    slow = ["test_name"]
    checks = ["pyflakes", "mypy"]

    [tool.pret-test.upstreams.pokecrystal]
    url = "https://github.com/pret/pokecrystal"
    commit = "<40-character SHA>"

A working copy's own reds — a live tree carrying an edit — go in `.known-red.json`
beside `pyproject.toml`, which is git-ignored: committed, a row tells every other
clone that a test it will watch pass is expected to fail. It counts only in a
`--worktree` run, since a pinned run never sees a working copy's edits.
"""

from __future__ import annotations

import json
import re
import tomllib
from dataclasses import dataclass
from pathlib import Path
from typing import Any, cast

from .checks import CHECKERS, Checker
from .upstreams import COMMIT_LENGTH, Pin

TABLE = "pret-test"
LOCAL_RED_NAME = ".known-red.json"

_COMMIT = re.compile(rf"[0-9a-f]{{{COMMIT_LENGTH}}}")


class SuiteError(ValueError):
    pass


@dataclass(frozen=True)
class Suite:
    repo: Path
    known_red: dict[str, str]
    local_red: dict[str, str]
    flaky_in_batch: frozenset[str]
    slow: frozenset[str]
    checks: tuple[Checker, ...]
    upstreams: tuple[Pin, ...]

    @property
    def tests_dir(self) -> Path:
        return self.repo / "tests"

    @property
    def expected_red(self) -> dict[str, str]:
        return {**self.known_red, **self.local_red}

    def list_test_names(self) -> set[str]:
        return {path.stem for path in self.tests_dir.glob("test_*.py")}


def find_suite_repo(start: Path) -> Path:
    """The nearest directory at or above `start` whose `pyproject.toml` has the table."""
    for candidate in [start.resolve(), *start.resolve().parents]:
        pyproject = candidate / "pyproject.toml"
        if pyproject.exists() and TABLE in _read_tool_tables(pyproject):
            return candidate
    raise SuiteError(f"no pyproject.toml with a [tool.{TABLE}] table at or above {start}")


def _read_tool_tables(pyproject: Path) -> dict[str, Any]:
    return tomllib.loads(pyproject.read_text()).get("tool", {})


def load_suite(repo: Path) -> Suite:
    table: dict[str, Any] = _read_tool_tables(repo / "pyproject.toml").get(TABLE, {})
    known_red: dict[str, str] = _read_reasons(table.get("known-red", {}), "known-red")
    local_red: dict[str, str] = _read_local_red(repo / LOCAL_RED_NAME)
    upstreams: tuple[Pin, ...] = _read_pins(table.get("upstreams", {}))
    return Suite(repo=repo, known_red=known_red, local_red=local_red,
                 flaky_in_batch=_read_names(table.get("flaky-in-batch", []), "flaky-in-batch"),
                 slow=_read_names(table.get("slow", []), "slow"),
                 checks=_read_checks(table.get("checks", [])),
                 upstreams=upstreams)


def _read_table(value: object, problem: str) -> dict[str, object]:
    """`value` as a table. TOML and JSON both allow only strings as keys."""
    if not isinstance(value, dict):
        raise SuiteError(problem)
    return cast("dict[str, object]", value)


def _read_list(value: object, problem: str) -> list[object]:
    if not isinstance(value, list):
        raise SuiteError(problem)
    return cast("list[object]", value)


def _read_reasons(value: object, where: str) -> dict[str, str]:
    problem = f"{where} must map a test name to the reason it fails"
    reasons: dict[str, object] = _read_table(value, problem)
    if not all(isinstance(reason, str) for reason in reasons.values()):
        raise SuiteError(problem)
    return cast("dict[str, str]", reasons)


def _read_names(value: object, where: str) -> frozenset[str]:
    problem = f"{where} must be a list of test names"
    names: list[object] = _read_list(value, problem)
    if not all(isinstance(name, str) for name in names):
        raise SuiteError(problem)
    return frozenset(cast("list[str]", names))


def _read_checks(value: object) -> tuple[Checker, ...]:
    problem = f"checks must be a list drawn from {', '.join(CHECKERS)}, not {value!r}"
    checkers: list[object] = _read_list(value, problem)
    if not all(checker in CHECKERS for checker in checkers):
        raise SuiteError(problem)
    return tuple(cast("list[Checker]", checkers))


def _read_local_red(path: Path) -> dict[str, str]:
    """Reds recorded for this working copy, or none if the file is absent."""
    if not path.exists():
        return {}
    try:
        rows: object = json.loads(path.read_text())
    except json.JSONDecodeError as bad:
        raise SuiteError(f"{path} is not valid JSON: {bad}") from bad
    return _read_reasons(rows, f"{path.name}, as an object of test name -> reason,")


def _read_pins(value: object) -> tuple[Pin, ...]:
    rows: dict[str, object] = _read_table(
        value, "upstreams must be a table of folder -> {url, commit}")
    pins: list[Pin] = []
    for folder in sorted(rows):
        problem = f"upstreams.{folder} must hold exactly url and commit"
        row: dict[str, object] = _read_table(rows[folder], problem)
        if set(row) != {"url", "commit"}:
            raise SuiteError(problem)
        commit = str(row["commit"])
        if not _COMMIT.fullmatch(commit):
            raise SuiteError(f"upstreams.{folder}.commit must be a full "
                             f"{COMMIT_LENGTH}-character SHA, not {row['commit']!r}")
        pins.append(Pin(folder=folder, url=str(row["url"]), commit=commit))
    return tuple(pins)


def find_names_not_in_repo(suite: Suite) -> dict[str, list[str]]:
    """Every list's names that are not a test file here, by list.

    A list naming an absent test is filtered away in silence, so a typo, a row
    about another repo's test and a correct row would be indistinguishable.
    """
    present: set[str] = suite.list_test_names()
    declared = {"known-red": set(suite.known_red), LOCAL_RED_NAME: set(suite.local_red),
                "flaky-in-batch": set(suite.flaky_in_batch), "slow": set(suite.slow)}
    return {where: sorted(names - present)
            for where, names in declared.items() if names - present}
