"""Test registry: built-in modules plus third-party entry points."""

from __future__ import annotations

import importlib
from importlib.metadata import entry_points

from .testing import TestModule

BUILTIN_MODULES = (
    "hweval.tests_catalog.system_tests",
    "hweval.tests_catalog.compute",
    "hweval.tests_catalog.science",
    "hweval.tests_catalog.storage",
    "hweval.tests_catalog.audio",
    "hweval.tests_catalog.gpu",
    "hweval.tests_catalog.network",
    "hweval.tests_catalog.guided",
)
ENTRY_POINT_GROUP = "hweval.tests"


class Registry:
    def __init__(self) -> None:
        self.tests: dict[str, type[TestModule]] = {}
        self.origins: dict[str, str] = {}
        self.load_errors: dict[str, str] = {}

    def register(self, cls: type[TestModule]) -> None:
        test_id = cls.meta.id
        if test_id in self.tests and self.tests[test_id] is not cls:
            raise ValueError(f"duplicate test id: {test_id}")
        self.tests[test_id] = cls
        self.origins[test_id] = cls.__module__

    def load_module(self, name: str) -> None:
        """A module offers tests through a ``TESTS`` list."""
        for cls in importlib.import_module(name).TESTS:
            self.register(cls)

    def get(self, test_id: str) -> type[TestModule]:
        try:
            return self.tests[test_id]
        except KeyError:
            raise KeyError(f"unknown test id: {test_id}") from None


def load_registry(extra_modules: tuple[str, ...] = ()) -> Registry:
    registry = Registry()
    for name in BUILTIN_MODULES + extra_modules:
        registry.load_module(name)
    for entry in entry_points(group=ENTRY_POINT_GROUP):
        try:  # a broken plugin must not take the framework down
            for cls in entry.load():
                registry.register(cls)
        except Exception as exc:
            registry.load_errors[entry.name] = f"{type(exc).__name__}: {exc}"
    return registry
