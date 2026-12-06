# ---------------------------------------------------------------------
# Gufo Labs: CI test
# ---------------------------------------------------------------------
# Copyright (C) 2022-26, Gufo Labs
# See LICENSE.md for details
# ---------------------------------------------------------------------

# Python modules
import inspect
import sys
from collections.abc import Iterable
from dataclasses import dataclass
from pathlib import Path

# Third-party modules
import pytest
import yaml


def _get_root() -> Path:
    mod_path = inspect.getfile(sys.modules[__name__])
    return Path(mod_path).resolve().parent.parent


VERSIONS = [
    "actions/cache@v6",
    "actions/checkout@v7",
    "actions/setup-python@v7",
    "actions/download-artifact@v8",
    "actions/upload-artifact@v7",
    "pypa/gh-action-pypi-publish@release/v1",
]


@dataclass
class Action:
    path: str
    job: str
    step: str
    action: str
    version: str
    expected: str


def action_label(action: Action) -> str:
    return f"{action.path}: {action.job}/{action.step}: {action.action}"


def _iter_actions() -> Iterable[Action]:
    versions = {a.split("@")[0]: a.split("@")[1] for a in VERSIONS}
    root = _get_root() / ".github" / "workflows"
    for path in sorted(root.iterdir()):
        fn = path.name
        if fn.startswith(".") or not fn.endswith(".yml"):
            continue
        data = yaml.safe_load(path.read_text())
        for job in data["jobs"]:
            for step in data["jobs"][job]["steps"]:
                if "uses" in step:
                    uses = step["uses"]
                    for v, expected in versions.items():
                        if uses.startswith(f"{v}@"):
                            yield Action(
                                path=fn,
                                job=job,
                                step=step["name"],
                                action=v,
                                version=uses.split("@")[1],
                                expected=expected,
                            )
                            break


@pytest.mark.parametrize("action", list(_iter_actions()), ids=action_label)
def test_actions(action: Action) -> None:
    loc = f"{action.path}: {action.job}/{action.step}"
    v_exp = f"{action.action}@{action.expected}"
    msg = f"{loc}: {v_exp} required (@{action.version} used)"
    assert action.version == action.expected, msg
