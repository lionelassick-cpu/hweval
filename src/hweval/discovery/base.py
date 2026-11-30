"""Shared types of the discovery collectors (kept separate to avoid import cycles)."""

from __future__ import annotations

from typing import Any

from ..models import Availability

Section = dict[str, Any]


def section(status: Availability, data: Any = None, note: str = "") -> Section:
    return {"status": status.value, "data": data, "note": note}
