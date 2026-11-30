"""Plain-file persistence. JSON is the format of record; no database required.

Layout below ``<workspace>/reports/private``::

    devices.json
    <device-slug>/system-inventory.json
    <device-slug>/raw-data/<evaluation-id>/evaluation.json
    <device-slug>/measurements/<evaluation-id>/<test-id>.csv
    <device-slug>/logs/
"""

from __future__ import annotations

import json
import os
import re
import tempfile
import uuid
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from .models import Evaluation


def write_atomic(path: Path, text: str, mode: int = 0o600) -> None:
    """Write via a temporary file and rename. Private by default (owner read/write only)."""
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp = tempfile.mkstemp(dir=path.parent, prefix=".tmp-")
    try:
        with os.fdopen(fd, "w") as handle:
            handle.write(text)
            handle.flush()
            os.fsync(handle.fileno())
        os.chmod(tmp, mode)
        os.replace(tmp, path)
    finally:
        if os.path.exists(tmp):
            os.unlink(tmp)


def write_json(path: Path, value: Any, public: bool = False) -> None:
    write_atomic(path, json.dumps(value, indent=2, ensure_ascii=False) + "\n", 0o644 if public else 0o600)


def slugify(text: str) -> str:
    tokens = re.findall(r"[a-z0-9]+", text.lower())
    unique = list(dict.fromkeys(tokens))  # DMI strings often repeat the model code
    return "-".join(unique)[:64].strip("-") or "unknown-device"


def default_device_name(inventory: dict[str, Any]) -> str:
    board = (inventory.get("sections", {}).get("system") or {}).get("data") or {}
    product = str(board.get("product") or "Unknown device")
    head, _, tail = product.rpartition("_")
    if head and tail in head:
        product = head
    vendor = str(board.get("vendor") or "").split()
    if vendor and not product.lower().startswith(vendor[0].lower()[:4]):
        product = f"{vendor[0]} {product}"
    return product


class Workspace:
    def __init__(self, root: Path) -> None:
        self.root = root.resolve()
        self.private = self.root / "reports" / "private"
        self.public = self.root / "reports" / "public"
        self.portfolio = self.root / "portfolio"

    def device_dir(self, slug: str) -> Path:
        if not re.fullmatch(r"[a-z0-9][a-z0-9-]*", slug):
            raise ValueError(f"invalid device slug: {slug!r}")
        return self.private / slug

    def devices(self) -> dict[str, dict[str, str]]:
        path = self.private / "devices.json"
        return json.loads(path.read_text()) if path.exists() else {}

    def register_device(
        self, inventory: dict[str, Any], slug: str | None = None, name: str | None = None
    ) -> dict[str, str]:
        """Return the stable record for this model; the ID is random, not derived from hardware."""
        sections = inventory.get("sections", {})
        board = (sections.get("system") or {}).get("data") or {}
        cpu = (sections.get("cpu") or {}).get("data") or {}
        key = "|".join(str(v) for v in (board.get("vendor"), board.get("product"), cpu.get("model")))
        devices = self.devices()
        record = devices.get(key)
        if record is None or (slug and record["slug"] != slug):
            device_name = name or default_device_name(inventory)
            record = {
                "device_id": f"dev-{uuid.uuid4().hex[:12]}",
                "slug": slug or slugify(device_name),
                "name": device_name,
            }
            devices[key] = record
        elif name and record["name"] != name:
            record["name"] = name
        self.device_dir(record["slug"])  # validates the slug
        write_json(self.private / "devices.json", devices)
        return record

    @staticmethod
    def new_evaluation_id() -> str:
        return f"{datetime.now(UTC):%Y%m%dT%H%M%SZ}-{uuid.uuid4().hex[:6]}"

    def evaluation_dir(self, ev: Evaluation) -> Path:
        return self.device_dir(ev.device_slug) / "raw-data" / ev.evaluation_id

    def save(self, ev: Evaluation) -> Path:
        path = self.evaluation_dir(ev) / "evaluation.json"
        write_atomic(path, ev.model_dump_json(indent=2) + "\n")
        return path

    def evaluation_files(self) -> list[Path]:
        return sorted(self.private.glob("*/raw-data/*/evaluation.json"), key=lambda p: p.parent.name)

    def load(self, ref: str | None = None, slug: str | None = None) -> Evaluation:
        """Load by id prefix or file path; without ``ref`` the newest evaluation."""
        if ref and ref.endswith(".json"):
            return Evaluation.model_validate_json(Path(ref).read_text())
        candidates = [
            p
            for p in self.evaluation_files()
            if (not ref or p.parent.name.startswith(ref)) and (not slug or p.parts[-4] == slug)
        ]
        if not candidates:
            raise FileNotFoundError("no matching evaluation in this workspace")
        if ref and len(candidates) > 1:
            raise ValueError(f"evaluation id prefix {ref!r} is ambiguous")
        return Evaluation.model_validate_json(candidates[-1].read_text())

    def load_all(self, slug: str | None = None) -> list[Evaluation]:
        return [
            Evaluation.model_validate_json(p.read_text())
            for p in self.evaluation_files()
            if not slug or p.parts[-4] == slug
        ]
