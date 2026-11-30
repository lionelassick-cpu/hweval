"""Minimal EDID 1.4 / CTA-861 parser. Serial numbers are deliberately not extracted."""

from __future__ import annotations

from typing import Any

HEADER = bytes.fromhex("00ffffffffffff00")


def parse_edid(blob: bytes) -> dict[str, Any]:
    if len(blob) < 128 or blob[:8] != HEADER:
        raise ValueError("not an EDID block")
    if sum(blob[:128]) % 256 != 0:
        raise ValueError("EDID base block checksum mismatch")
    word = (blob[8] << 8) | blob[9]
    vendor = "".join(chr(((word >> shift) & 0x1F) + 64) for shift in (10, 5, 0))
    info: dict[str, Any] = {
        "vendor_id": vendor,
        "product_code": f"{blob[10] | blob[11] << 8:04x}",
        "manufacture_year": 1990 + blob[17] if blob[17] else None,
        "edid_version": f"{blob[18]}.{blob[19]}",
        "bytes": len(blob),
        "extension_blocks": blob[126],
    }
    digital = bool(blob[20] & 0x80)
    info["digital"] = digital
    if digital and blob[19] >= 4:
        depth = (blob[20] >> 4) & 0x7
        info["bits_per_color"] = {1: 6, 2: 8, 3: 10, 4: 12, 5: 14, 6: 16}.get(depth)
    if blob[21] and blob[22]:
        info["size_cm"] = [blob[21], blob[22]]
    for off in (54, 72, 90, 108):
        d = blob[off : off + 18]
        if d[0] or d[1]:
            if "preferred_mode" not in info:
                info.update(_timing(d))
        elif d[3] == 0xFC:
            info["name"] = d[5:].split(b"\n")[0].decode("ascii", "replace").strip()
        elif d[3] == 0xFD:
            info["vertical_rate_range_hz"] = [d[5], d[6]]
    info.update(_extensions(blob))
    return info


def _timing(d: bytes) -> dict[str, Any]:
    clock_hz = (d[0] | d[1] << 8) * 10_000
    h_active = d[2] | (d[4] & 0xF0) << 4
    h_blank = d[3] | (d[4] & 0x0F) << 8
    v_active = d[5] | (d[7] & 0xF0) << 4
    v_blank = d[6] | (d[7] & 0x0F) << 8
    total = (h_active + h_blank) * (v_active + v_blank)
    out: dict[str, Any] = {
        "preferred_mode": {
            "width": h_active,
            "height": v_active,
            "refresh_hz": round(clock_hz / total, 2) if total else None,
        }
    }
    width_mm = d[12] | (d[14] & 0xF0) << 4
    height_mm = d[13] | (d[14] & 0x0F) << 8
    if width_mm and height_mm:
        out["size_mm"] = [width_mm, height_mm]
        diagonal_in = (width_mm**2 + height_mm**2) ** 0.5 / 25.4
        out["diagonal_inch"] = round(diagonal_in, 2)
        out["ppi"] = round((h_active**2 + v_active**2) ** 0.5 / diagonal_in, 1)
    return out


def _extensions(blob: bytes) -> dict[str, Any]:
    """Look for the CTA HDR static metadata block. Absence in EDID is not proof of absence."""
    hdr: dict[str, Any] | None = None
    cta = False
    tags: list[str] = []
    for start in range(128, len(blob) - 127, 128):
        block = blob[start : start + 128]
        tags.append(
            {0x02: "CTA-861", 0x70: "DisplayID", 0xF0: "block map"}.get(block[0], f"0x{block[0]:02x}")
        )
        if block[0] != 0x02:
            continue
        cta = True
        end = block[2] if block[2] >= 4 else 4
        i = 4
        while i < end:
            tag, length = block[i] >> 5, block[i] & 0x1F
            payload = block[i + 1 : i + 1 + length]
            if tag == 7 and payload[:1] == b"\x06" and len(payload) >= 2:
                eotf = payload[1]
                names = ["SDR", "traditional HDR gamma", "SMPTE ST 2084 (PQ)", "HLG"]
                hdr = {"eotfs": [n for bit, n in enumerate(names) if eotf & (1 << bit)]}
            i += 1 + length
    # Only CTA-861 blocks are searched for HDR metadata. Without one the answer is "unknown".
    return {"extension_types": tags, "cta_extension": cta, "hdr_static_metadata": hdr}
