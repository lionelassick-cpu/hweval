"""Declarative test profiles (TOML)."""

from __future__ import annotations

import tomllib
from importlib.resources import files
from pathlib import Path
from typing import Any

from pydantic import Field

from .models import Strict


class Profile(Strict):
    name: str
    description: str
    tests: list[str]
    parameters: dict[str, dict[str, Any]] = Field(default_factory=dict)


def parse_profile(text: str) -> Profile:
    return Profile.model_validate(tomllib.loads(text))


def builtin_profiles() -> dict[str, Profile]:
    folder = files("hweval") / "data" / "profiles"
    out = {}
    for entry in sorted(folder.iterdir(), key=lambda e: e.name):
        if entry.name.endswith(".toml"):
            profile = parse_profile(entry.read_text())
            out[profile.name] = profile
    return out


def load_profile(name_or_path: str) -> Profile:
    builtin = builtin_profiles()
    if name_or_path in builtin:
        return builtin[name_or_path]
    path = Path(name_or_path)
    if path.suffix == ".toml" and path.is_file():
        return parse_profile(path.read_text())
    raise KeyError(f"unknown profile: {name_or_path} (built in: {', '.join(builtin)})")
