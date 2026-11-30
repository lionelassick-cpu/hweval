"""Read-only audio configuration diagnostics and WAV signal analysis. Nothing is recorded."""

from __future__ import annotations

import array
import math
import re
import sys
import wave
from pathlib import Path
from typing import Any

from ..models import (
    CompatibilityEntry,
    EvidenceLevel,
    ExecStatus,
    Finding,
    FunctionState,
    Provenance,
    RiskClass,
)
from ..testing import Context, Outcome, Skip, TestMeta, TestModule

CAPTURE_CONTROL = re.compile(r"(mic|capture|input|boost)", re.I)


def parse_amixer_contents(text: str) -> list[dict[str, Any]]:
    """Parse ``amixer contents``: name, type, range, current values and dB scale."""
    controls: list[dict[str, Any]] = []
    for line in text.splitlines():
        stripped = line.strip()
        if stripped.startswith("numid="):
            name = re.search(r"name='(.*?)'", stripped)
            index = re.search(r",index=(\d+)", stripped)
            iface = re.search(r"iface=(\w+)", stripped)
            controls.append(
                {
                    "name": name[1] if name else "?",
                    "index": int(index[1]) if index else 0,
                    "iface": iface[1] if iface else None,
                }
            )
        elif not controls:
            continue
        elif stripped.startswith("; type="):
            for key, value in re.findall(r"(type|min|max|step)=([\w-]+)", stripped):
                controls[-1][key] = value if key == "type" else int(value)
        elif stripped.startswith("; Item #"):
            item = re.search(r"'(.*)'", stripped)
            controls[-1].setdefault("items", []).append(item[1] if item else "?")
        elif stripped.startswith(": values="):
            controls[-1]["values"] = stripped.split("=", 1)[1].split(",")
        elif "dBscale-min" in stripped:
            low = re.search(r"dBscale-min=(-?[\d.]+)dB", stripped)
            step = re.search(r"step=(-?[\d.]+)dB", stripped)
            if low and step:
                controls[-1]["db_min"], controls[-1]["db_step"] = float(low[1]), float(step[1])
    return controls


def parse_codec_pins(text: str) -> list[dict[str, str]]:
    """Input pins of an HDA codec from /proc/asound/card*/codec#*: description and connection type."""
    pins = []
    for block in re.split(r"^(?=Node 0x)", text, flags=re.M):
        head = re.match(r"Node (0x[0-9a-f]+) \[Pin Complex\]", block)
        default = re.search(r"Pin Default 0x[0-9a-f]{8}: (.+)", block)
        if not head or not default or not re.search(r"\b(Mic|Line In)\b", default[1]):
            continue
        if default[1].startswith("[N/A]"):
            continue
        conn = re.search(r"Conn = ([^,]+)", block)
        pins.append(
            {
                "node": head[1],
                "description": default[1].strip(),
                "connection": conn[1].strip() if conn else "unknown",
            }
        )
    return pins


def gain_of(control: dict[str, Any]) -> dict[str, float] | None:
    if "db_min" not in control or control.get("type") != "INTEGER" or "values" not in control:
        return None
    low, step = control["db_min"], control["db_step"]
    current = max(int(v) for v in control["values"])
    base = control.get("min", 0)
    return {"current_db": low + (current - base) * step, "max_db": low + (control["max"] - base) * step}


def parse_pactl_sources(text: str) -> list[dict[str, Any]]:
    out: list[dict[str, Any]] = []
    for block in re.split(r"^Source #\d+$", text, flags=re.M)[1:]:
        name = re.search(r"^\s*Name:\s*(\S+)", block, re.M)
        if not name or name[1].endswith(".monitor"):
            continue
        base = re.search(r"Base Volume:.*?/\s*(-?[\d.]+|-inf) dB", block)
        volume = re.search(r"^\s*Volume:.*?/\s*(\d+)%\s*/\s*(-?[\d.]+|-inf) dB", block, re.M)
        flags = re.search(r"Flags:\s*(.+)", block)
        mute = re.search(r"Mute:\s*(\w+)", block)
        kind = "alsa_internal" if name[1].startswith("alsa_input.pci") else "other"
        out.append(
            {
                # Node names of external devices embed serial numbers; keep only the class.
                "kind": kind,
                "volume_percent": int(volume[1]) if volume else None,
                "volume_db": float(volume[2]) if volume else None,
                "base_volume_db": float(base[1]) if base else None,
                "muted": mute[1] == "yes" if mute else None,
                "hardware_volume": bool(flags and "HW_VOLUME_CTRL" in flags[1]),
            }
        )
    return out


def gain_analysis(controls: list[dict[str, Any]], sources: list[dict[str, Any]]) -> dict[str, Any]:
    """Compare the ALSA capture gain with the PipeWire source volume (single snapshot)."""
    chain = []
    for c in controls:
        if c["name"] in ("Capture Volume",) or ("Mic Boost" in c["name"] and c["index"] == 0):
            gain = gain_of(c)
            if gain:
                chain.append({"control": c["name"], **gain})
    result: dict[str, Any] = {"controls": chain}
    if not chain:
        return result
    result["current_total_db"] = round(sum(c["current_db"] for c in chain), 2)
    result["maximum_total_db"] = round(sum(c["max_db"] for c in chain), 2)
    source = next((s for s in sources if s["kind"] == "alsa_internal" and s["hardware_volume"]), None)
    if source and source.get("volume_db") is not None and source.get("base_volume_db") is not None:
        predicted = result["maximum_total_db"] + source["volume_db"]
        result.update(
            {
                "source_volume_percent": source["volume_percent"],
                "source_volume_db": source["volume_db"],
                "base_volume_db": source["base_volume_db"],
                "predicted_hardware_gain_db": round(predicted, 2),
                "mapping_consistent": abs(predicted - result["current_total_db"]) <= 1.0
                and abs(source["base_volume_db"] + result["maximum_total_db"]) <= 1.0,
            }
        )
    return result


class AudioConfig(TestModule):
    meta = TestMeta(
        "audio.config",
        "1.1",
        "Audio configuration diagnostics",
        "Read codec, ALSA mixer and PipeWire state. No audio is recorded and nothing is changed.",
        "audio",
        RiskClass.READ_ONLY,
        5,
        metrics={"capture_gain_current": "dB", "capture_gain_maximum": "dB"},
        requires=("audio", "tool.amixer"),
        programs=("amixer", "pactl"),
    )

    def run(self, ctx: Context) -> Outcome:
        cards = ((ctx.inventory.get("sections", {}).get("audio") or {}).get("data")) or []
        out = Outcome(data={"cards": cards, "mixers": {}})
        pactl = ctx.system.run(["pactl", "list", "sources"])
        sources = parse_pactl_sources(pactl.stdout) if pactl.ok else []
        out.data["pipewire_status"] = pactl.status.value
        out.data["sources"] = sources
        server = ctx.system.run(["pactl", "info"])
        match = re.search(r"Server Name:\s*(.+)", server.stdout)
        if match:
            out.software["audio_server"] = match[1].strip()
        for card in cards:
            res = ctx.system.run(["amixer", "-c", str(card["index"]), "contents"])
            if not res.ok:
                continue
            controls = parse_amixer_contents(res.stdout)
            relevant = [c for c in controls if c["iface"] == "MIXER" and CAPTURE_CONTROL.search(c["name"])]
            out.data["mixers"][str(card["index"])] = relevant
            pins = []
            for path in ctx.system.glob(f"/proc/asound/card{card['index']}/codec#*"):
                pins += parse_codec_pins(ctx.system.read(path) or "")
            out.data.setdefault("capture_pins", {})[str(card["index"])] = pins
            if not card.get("capture"):
                continue
            analysis = gain_analysis(relevant, sources)
            out.data.setdefault("capture_gain", {})[str(card["index"])] = analysis
            if "current_total_db" not in analysis:
                continue
            note = "ALSA mixer dB scale (nominal values reported by the driver, not measured)"
            out.measure(
                "capture_gain_current",
                "dB",
                [analysis["current_total_db"]],
                note,
                provenance=Provenance.OS_REPORTED,
                card=card["index"],
            )
            out.measure(
                "capture_gain_maximum",
                "dB",
                [analysis["maximum_total_db"]],
                note,
                provenance=Provenance.OS_REPORTED,
                card=card["index"],
            )
            if analysis["maximum_total_db"] >= 40 and analysis.get("mapping_consistent"):
                out.findings.append(_gain_finding(card, analysis, pins))
        has_sink = pactl.ok
        out.compatibility = [
            CompatibilityEntry(
                function="audio playback",
                state=FunctionState.MANUAL_CHECK_REQUIRED if has_sink else FunctionState.DETECTED,
                method="configuration read-out",
                detail="devices and driver present; audible output was not verified",
            ),
            CompatibilityEntry(
                function="microphone capture",
                state=FunctionState.MANUAL_CHECK_REQUIRED
                if any(c.get("capture") for c in cards)
                else FunctionState.DETECTED,
                method="configuration read-out",
                detail="capture path present; no recording was made",
            ),
        ]
        if not out.data["mixers"]:
            raise Skip("no ALSA mixer could be read", ExecStatus.INCONCLUSIVE)
        return out


def _gain_finding(card: dict[str, Any], a: dict[str, Any], pins: list[dict[str, str]]) -> Finding:
    codec = ", ".join(c.get("Codec", "?") for c in card.get("codecs", [])) or card["name"]
    parts = " + ".join(f"{c['control']} (up to {c['max_db']:+.2f} dB)" for c in a["controls"])
    return Finding(
        id="audio-capture-gain-range",
        title="Microphone source volume drives a hardware gain range of up to "
        f"{a['maximum_total_db']:+.0f} dB",
        component=f"audio capture ({codec})",
        evidence_level=EvidenceLevel.OBSERVED,
        severity="info",
        observed=(
            f"PipeWire source volume {a['source_volume_percent']} % ({a['source_volume_db']:+.2f} dB) "
            f"coincides with {a['current_total_db']:+.2f} dB ALSA capture gain; the base volume is "
            f"{a['base_volume_db']:+.2f} dB. Available chain: {parts}. Single configuration snapshot."
        ),
        evidence=[
            f"maximum chain gain {a['maximum_total_db']:+.2f} dB",
            f"predicted gain from the source volume {a['predicted_hardware_gain_db']:+.2f} dB, "
            f"read from ALSA {a['current_total_db']:+.2f} dB",
            f"0 dB hardware gain corresponds to the base volume; 100 % source volume corresponds to "
            f"{a['maximum_total_db']:+.2f} dB",
            *(f"capture pin {p['node']}: {p['description']} (connection: {p['connection']})" for p in pins),
        ],
        cause_status=EvidenceLevel.UNCONFIRMED_HYPOTHESIS,
        hypotheses=[
            f"High source volume settings apply up to {a['maximum_total_db']:+.0f} dB of codec capture "
            "gain and boost, which may drive the microphone signal into clipping. NOT verified: no "
            "recording was made and no setting was changed."
        ],
        reproduction=[
            "Note the current source volume (pactl list sources) so that it can be restored.",
            "With explicit consent, record the same spoken passage at 10 %, 30 %, 60 % and 100 % "
            "source volume, keeping distance and room unchanged.",
            "For every step save the capture-related output of: amixer -c <card> contents.",
            "Analyse each file with: hweval audio analyze <file.wav> (peak level, clipped runs).",
            "Restore the original source volume.",
        ],
        next_steps=[
            "Confirm or reject the clipping hypothesis with the recordings.",
            "If clipping occurs only above the base volume, compare with the boost control held at 0 dB.",
        ],
    )


def analyze_wav(path: Path, clip_run: int = 3) -> dict[str, Any]:
    """Peak, RMS, DC offset and runs of full-scale samples of a 16/32-bit PCM file."""
    with wave.open(str(path), "rb") as wav:
        width, channels, rate = wav.getsampwidth(), wav.getnchannels(), wav.getframerate()
        if width not in (2, 4):
            raise ValueError("only 16 bit and 32 bit PCM WAV files are supported")
        frames = wav.getnframes()
        if frames == 0 or frames > rate * 600:
            raise ValueError("file is empty or longer than ten minutes")
        samples = array.array("h" if width == 2 else "i", wav.readframes(frames))
    if sys.byteorder == "big":
        samples.byteswap()
    full = 2 ** (8 * width - 1)
    report: dict[str, Any] = {"sample_rate_hz": rate, "channels": []}
    for ch in range(channels):
        data = samples[ch::channels]
        peak = max(abs(v) for v in data)
        rms = math.sqrt(sum(v * v for v in data) / len(data))
        runs = clipped = current = 0
        for v in data:
            if abs(v) >= full - 1 or v == -full:
                current += 1
                clipped += 1
                if current == clip_run:
                    runs += 1
            else:
                current = 0
        report["channels"].append(
            {
                "peak_dbfs": _dbfs(peak / full),
                "rms_dbfs": _dbfs(rms / full),
                "dc_offset_fraction": sum(data) / len(data) / full,
                "full_scale_samples": clipped,
                "full_scale_fraction": clipped / len(data),
                "clipped_runs": runs,
            }
        )
    report["duration_s"] = frames / rate
    report["clipping_indicated"] = any(c["clipped_runs"] for c in report["channels"])
    report["limitations"] = [
        "Detects digital full scale only; analogue overload ahead of the converter can distort "
        "without reaching full scale.",
    ]
    return report


def _dbfs(ratio: float) -> float | None:
    return round(20 * math.log10(ratio), 2) if ratio > 0 else None


TESTS: list[type[TestModule]] = [AudioConfig]
