"""Unit tests: statistics, parsers, privacy, storage, profiles, discovery on fixture trees."""

from __future__ import annotations

import math
import statistics
import wave
from pathlib import Path

import pytest

from conftest import FakeSystem, write_tree
from hweval import privacy
from hweval.capabilities import detect
from hweval.discovery import COLLECTORS, discover
from hweval.discovery.edid import parse_edid
from hweval.measure.sensors import Sampler, integrate_energy_j
from hweval.models import Availability, Provenance
from hweval.profiles import builtin_profiles, load_profile, parse_profile
from hweval.registry import load_registry
from hweval.stats import flag_outliers, quantile, spearman_with_order, summarize, t_quantile_975
from hweval.storage import Workspace, default_device_name, slugify, write_atomic
from hweval.tests_catalog.audio import analyze_wav, gain_analysis, parse_amixer_contents, parse_pactl_sources
from hweval.tests_catalog.network import default_gateway, parse_ping
from hweval.tests_catalog.storage import filesystem_of
from hweval.tests_catalog.system_tests import normalise_message

# ---------------------------------------------------------------- statistics


def test_summarize_matches_reference_values() -> None:
    values = [10.0, 12.0, 11.0, 13.0, 9.0, 11.0]
    s = summarize(values)
    assert s.n == 6 and s.median == 11.0
    assert s.mean == pytest.approx(11.0)
    assert s.stdev == pytest.approx(statistics.stdev(values))
    half = 2.571 * s.stdev / math.sqrt(6)
    assert s.ci95_low == pytest.approx(11.0 - half) and s.ci95_high == pytest.approx(11.0 + half)
    assert s.cv_percent == pytest.approx(100 * s.stdev / 11.0)
    assert "high_variability" in s.quality_flags  # CV is about 13 %


def test_small_samples_are_flagged_and_single_readings_are_not() -> None:
    assert "insufficient_sample" in summarize([1.0, 2.0]).quality_flags
    assert summarize([5.0]).stdev is None and summarize([5.0]).ci95_low is None
    assert summarize([5.0], repeated=False).quality_flags == []


def test_outliers_are_flagged_but_kept() -> None:
    values = [10.0, 10.1, 9.9, 10.0, 10.2, 9.8, 25.0]
    assert flag_outliers(values) == [6]
    s = summarize(values)
    assert s.outlier_indices == [6] and s.maximum == 25.0 and s.n == 7
    assert "outliers_present" in s.quality_flags


def test_trend_within_a_series_is_flagged() -> None:
    drifting = summarize([100.0, 98.0, 97.5, 95.0, 93.0, 90.0])
    assert drifting.trend_spearman == -1.0 and "trend_within_series" in drifting.quality_flags
    stable = summarize([100.0, 100.4, 99.8, 100.1, 99.9, 100.2])
    assert "trend_within_series" not in stable.quality_flags and abs(stable.trend_spearman or 0) < 0.9
    assert summarize([5.0, 5.0, 5.0, 5.0, 5.0]).trend_spearman is None  # constant series: undefined
    assert spearman_with_order([1.0, 3.0, 2.0, 5.0, 4.0]) == 0.8
    assert summarize([1.0, 2.0, 3.0]).trend_spearman is None  # too short to say anything


def test_timed_warm_up_is_time_based() -> None:
    from hweval.tests_catalog.science import timed

    calls: list[float] = []
    times, value = timed(lambda: calls.append(1.0) or len(calls), 3, warmup_s=0.05)
    assert len(times) == 3 and len(calls) > 4 and value == len(calls)
    calls.clear()
    timed(lambda: calls.append(1.0), 2, warmup_s=0.0)
    assert len(calls) == 3  # exactly one warm-up call


def test_statistics_reject_bad_input() -> None:
    with pytest.raises(ValueError):
        summarize([])
    with pytest.raises(ValueError):
        summarize([1.0, float("nan")])


def test_quantiles_and_t_table() -> None:
    assert quantile([1.0, 2.0, 3.0, 4.0], 0.5) == 2.5
    assert t_quantile_975(1) == 12.706 and t_quantile_975(30) == 2.042
    assert t_quantile_975(35) >= t_quantile_975(45) >= t_quantile_975(1000) >= 1.96  # conservative


# ---------------------------------------------------------------- EDID


def make_edid(extension: bytes | None = None) -> bytes:
    base = bytearray(128)
    base[0:8] = bytes.fromhex("00ffffffffffff00")
    base[8:10] = (((ord("T") - 64) << 10) | ((ord("S") - 64) << 5) | (ord("T") - 64)).to_bytes(2, "big")
    base[10:12] = (0x1234).to_bytes(2, "little")
    base[17], base[18], base[19], base[20] = 34, 1, 4, 0xB5  # year 2024, EDID 1.4, digital 10 bit
    # 1920x1080 @ 60 Hz: 148.5 MHz, blanking 280 x 45, 344 x 194 mm
    base[54:72] = bytes(
        [0x02, 0x3A, 0x80, 0x18, 0x71, 0x38, 0x2D, 0x40, 0, 0, 0, 0, 0x58, 0xC2, 0x10, 0, 0, 0]
    )
    base[72:90] = bytes([0, 0, 0, 0xFC, 0]) + b"TESTPANEL\n   "
    base[126] = 1 if extension else 0
    base[127] = (256 - sum(base[:127])) % 256
    return bytes(base) + (extension or b"")


def test_edid_parsing() -> None:
    info = parse_edid(make_edid())
    assert info["vendor_id"] == "TST" and info["product_code"] == "1234" and info["manufacture_year"] == 2024
    assert info["preferred_mode"] == {"width": 1920, "height": 1080, "refresh_hz": 60.0}
    assert info["bits_per_color"] == 10 and info["name"] == "TESTPANEL"
    assert info["size_mm"] == [344, 194] and info["hdr_static_metadata"] is None
    assert "serial" not in " ".join(info).lower()


def test_edid_hdr_block_and_rejection_of_garbage() -> None:
    cta = bytearray(128)
    cta[0], cta[1], cta[2] = 0x02, 3, 4 + 4
    cta[4:8] = bytes([0xE3, 0x06, 0x05, 0x00])  # extended tag 6, EOTF: SDR + PQ
    info = parse_edid(make_edid(bytes(cta)))
    assert info["cta_extension"] and info["hdr_static_metadata"] == {"eotfs": ["SDR", "SMPTE ST 2084 (PQ)"]}
    assert info["extension_types"] == ["CTA-861"]
    with pytest.raises(ValueError):
        parse_edid(b"\x00" * 128)
    broken = bytearray(make_edid())
    broken[30] ^= 0xFF
    with pytest.raises(ValueError):
        parse_edid(bytes(broken))


# ---------------------------------------------------------------- privacy


SECRETS = {
    "mac_address": "ab:cd:ef:12:34:56",
    "ipv4_address": "192.168.178.23",
    "ipv6_address": "fe80::1ff:fe23:4567:890a",
    "uuid": "db3af26a-b65b-4236-be60-3d7561eefa24",
    "home_path": "/home/someone/projects/x",
    "email": "person@example.org",
    "access_token": "ghp_" + "a" * 36,
    "mac_interface": "enx0011223344ff",
}


@pytest.mark.parametrize("kind", sorted(SECRETS))
def test_redaction_removes_each_identifier_kind(kind: str) -> None:
    text = f"before {SECRETS[kind]} after"
    clean = privacy.redact_text(text)
    assert SECRETS[kind] not in clean and clean.startswith("before <redacted:") and clean.endswith(" after")
    assert privacy.scan_text(text, "x") and not privacy.scan_text(clean, "x")


def test_harmless_technical_strings_survive() -> None:
    text = "kernel 7.3.5-200.fc44.x86_64, PCI 0000:c4:00.6, Mesa 26.2.7, 12:30:45, HID 0018:2808:0219.0002"
    assert privacy.redact_text(text) == text


def test_version_numbers_need_an_explicit_allowance() -> None:
    data = {"firmware_version": "1.1.2.64", "note": "talked to 10.0.0.7"}
    allowed = privacy.version_literals(data)
    assert allowed == frozenset({"1.1.2.64"})
    clean = privacy.sanitize(data, allowed=allowed)
    assert clean["firmware_version"] == "1.1.2.64" and "10.0.0.7" not in clean["note"]


def test_sanitize_drops_sensitive_keys_and_known_identifiers() -> None:
    data = {"serial": "ABC123", "hostname": "box", "nested": [{"mac": "x", "name": "disk of my-laptop-42"}]}
    clean = privacy.sanitize(data, known=("my-laptop-42",))
    assert clean == {"nested": [{"name": "disk of <redacted:local_identifier>"}]}


def test_scan_tree_reports_location_without_repeating_the_value(tmp_path: Path) -> None:
    (tmp_path / "a.md").write_text("fine\nserial: XYZ987654\n")
    (tmp_path / "b.bin").write_bytes(b"\xff\xfe\x00\x80binary")
    leaks = privacy.scan_tree(tmp_path)
    assert {(leak.kind, leak.location) for leak in leaks} == {
        ("labelled_identifier", "a.md:2"),
        ("binary_file_not_allowed", "b.bin"),
    }
    assert "XYZ987654" not in " ".join(map(str, leaks))


def test_local_identifiers_skip_generic_values(tmp_path: Path) -> None:
    write_tree(tmp_path, {"/etc/hostname": "fedora", "/etc/machine-id": "0123456789abcdef0123456789abcdef",
                          "/sys/class/net/wlan0/address": "ab:cd:ef:12:34:56",
                          "/sys/bus/usb/devices/usb1/serial": "0000:c4:00.4"})  # fmt: skip
    found = privacy.local_identifiers(FakeSystem(tmp_path))
    assert "ab:cd:ef:12:34:56" in found and "0123456789abcdef0123456789abcdef" in found
    assert "fedora" not in found and "0000:c4:00.4" not in found


# ---------------------------------------------------------------- storage and profiles


def test_slug_and_device_name() -> None:
    inventory = {"sections": {"system": {"data": {"vendor": "ASUSTeK COMPUTER INC.",
                                                   "product": "ASUS Zenbook S 16 UM5606WA_UM5606WA"}}}}  # fmt: skip
    assert default_device_name(inventory) == "ASUS Zenbook S 16 UM5606WA"
    assert slugify("ASUS Zenbook S 16 UM5606WA") == "asus-zenbook-s-16-um5606wa"
    assert slugify("???") == "unknown-device"


def test_device_registration_is_stable_and_not_derived_from_hardware(workspace: Workspace) -> None:
    inventory = {
        "sections": {"system": {"data": {"vendor": "V", "product": "P"}}, "cpu": {"data": {"model": "C"}}}
    }
    first = workspace.register_device(inventory)
    again = workspace.register_device(inventory)
    other = Workspace(workspace.root.parent / "other").register_device(inventory)
    assert first == again and first["device_id"] != other["device_id"]
    with pytest.raises(ValueError):
        workspace.device_dir("../escape")


def test_atomic_write_keeps_the_old_file_on_failure(tmp_path: Path) -> None:
    target = tmp_path / "data.json"
    write_atomic(target, "old")
    with pytest.raises(TypeError):
        write_atomic(target, 123)  # type: ignore[arg-type]
    assert target.read_text() == "old" and [p.name for p in tmp_path.iterdir()] == ["data.json"]
    assert target.stat().st_mode & 0o777 == 0o600


def test_builtin_profiles_reference_registered_tests_only() -> None:
    registry = load_registry()
    profiles = builtin_profiles()
    assert {"quick", "laptop", "desktop", "scientific", "linux-compatibility", "docking", "display", "storage",
            "ai", "stability", "manufacturer"} <= set(profiles)  # fmt: skip
    for profile in profiles.values():
        assert set(profile.tests) <= set(registry.tests), profile.name


def test_custom_profile_from_file(tmp_path: Path) -> None:
    path = tmp_path / "mine.toml"
    path.write_text('name = "mine"\ndescription = "d"\ntests = ["cpu.single_thread"]\n'
                    "[parameters.\"cpu.single_thread\"]\nrepetitions = 3\n")  # fmt: skip
    profile = load_profile(str(path))
    assert profile.parameters["cpu.single_thread"] == {"repetitions": 3}
    with pytest.raises(KeyError):
        load_profile("does-not-exist")
    with pytest.raises(ValueError):
        parse_profile('name = "x"\ndescription = "d"\ntests = []\nunknown_key = 1\n')


# ---------------------------------------------------------------- discovery on fixture trees

ALLOWED = {a.value for a in Availability}


def test_missing_hardware_never_raises_and_never_invents(empty_system: FakeSystem) -> None:
    inventory = discover(empty_system)
    assert set(inventory["sections"]) == set(COLLECTORS)
    for name, section in inventory["sections"].items():
        assert section["status"] in ALLOWED, name
    assert inventory["sections"]["batteries"]["status"] == "unsupported"
    assert inventory["sections"]["cpu"]["status"] == "unknown"
    assert inventory["sections"]["storage"]["data"] == []
    caps = detect(empty_system, inventory)
    assert caps["battery"]["status"] == "unsupported" and caps["os.linux"]["status"] == "unsupported"
    assert caps["tool.journalctl"]["status"] == "missing_dependency"
    assert caps["sensor.cpu_temperature"]["status"] == "unavailable"


def test_discovery_reads_a_fixture_machine(tmp_path: Path) -> None:
    cpu = "/sys/devices/system/cpu"
    files = {
        "/sys/class/dmi/id/sys_vendor": "Example Corp", "/sys/class/dmi/id/product_name": "Model X",
        "/sys/class/dmi/id/chassis_type": "10", "/sys/class/dmi/id/product_serial": "SERIAL-MUST-NOT-APPEAR",
        "/proc/cpuinfo": "model name\t: Example CPU\nflags\t\t: fpu avx2 aes\n",
        "/proc/meminfo": "MemTotal:       8000000 kB\nMemAvailable:   4000000 kB\n",
        "/sys/class/power_supply/BAT0/type": "Battery", "/sys/class/power_supply/BAT0/status": "Discharging",
        "/sys/class/power_supply/BAT0/energy_full": "40000000",
        "/sys/class/power_supply/BAT0/energy_full_design": "50000000",
        "/sys/class/power_supply/BAT0/capacity": "80", "/sys/class/power_supply/BAT0/power_now": "7000000",
        "/sys/class/power_supply/BAT0/serial_number": "SERIAL-MUST-NOT-APPEAR",
        "/sys/class/hwmon/hwmon0/name": "k10temp", "/sys/class/hwmon/hwmon0/temp1_input": "45500",
        "/sys/class/thermal/thermal_zone0/type": "acpitz", "/sys/class/thermal/thermal_zone0/temp": "41000",
        "/sys/class/thermal/thermal_zone0/trip_point_0_type": "critical",
        "/sys/class/thermal/thermal_zone0/trip_point_0_temp": "103000",
        f"{cpu}/cpufreq/boost": "1",
    }  # fmt: skip
    for index, (core, max_freq) in enumerate([(0, 4000000), (0, 4000000), (1, 2000000)]):
        files |= {f"{cpu}/cpu{index}/topology/core_id": str(core),
                  f"{cpu}/cpu{index}/topology/physical_package_id": "0",
                  f"{cpu}/cpu{index}/cpufreq/cpuinfo_max_freq": str(max_freq),
                  f"{cpu}/cpu{index}/cpufreq/scaling_max_freq": str(max_freq),
                  f"{cpu}/cpu{index}/cpufreq/boost": "0"}  # fmt: skip
    write_tree(tmp_path, files)
    system = FakeSystem(tmp_path)
    inventory = discover(system)
    data = {name: section["data"] for name, section in inventory["sections"].items()}
    assert data["system"]["category"] == "laptop" and data["system"]["product"] == "Model X"
    assert data["cpu"]["physical_cores"] == 2 and data["cpu"]["logical_cpus"] == 3
    assert [c["logical_cpus"] for c in data["cpu"]["core_classes"]] == [[0, 1], [2]]
    assert data["cpu"]["isa_extensions"] == ["avx2", "aes"]
    assert data["batteries"][0]["health_percent"] == 80.0 and data["batteries"][0]["power_now_w"] == 7.0
    assert data["power"]["boost_enabled"] is False and data["power"]["boost_global_switch"] is True
    assert data["thermal"] == [{"zone": "thermal_zone0", "type": "acpitz", "temp_c": 41.0,
                                "trip_points": [{"type": "critical", "temp_c": 103.0}]}]  # fmt: skip
    assert "SERIAL-MUST-NOT-APPEAR" not in str(inventory)
    caps = detect(system, inventory)
    assert caps["battery.discharge_power"]["status"] == "supported"
    assert caps["sensor.cpu_temperature"]["status"] == "supported"


def test_collector_failure_is_isolated(empty_system: FakeSystem, monkeypatch: pytest.MonkeyPatch) -> None:
    def explode(_system: object) -> dict[str, object]:
        raise RuntimeError("collector bug")

    monkeypatch.setitem(COLLECTORS, "cpu", explode)
    inventory = discover(empty_system)
    assert inventory["sections"]["cpu"]["status"] == "unknown"
    assert "RuntimeError" in inventory["sections"]["cpu"]["note"] and "memory" in inventory["sections"]


# ---------------------------------------------------------------- sensors


def test_sampler_guard_fires_once_and_energy_is_integrated(tmp_path: Path) -> None:
    write_tree(tmp_path, {"/sys/class/hwmon/hwmon0/name": "k10temp",
                          "/sys/class/hwmon/hwmon0/temp1_input": "50000"})  # fmt: skip
    fired: list[str] = []
    sampler = Sampler(FakeSystem(tmp_path), interval_s=0.02, max_temp_c=90, on_limit=fired.append)
    with sampler:
        (tmp_path / "sys/class/hwmon/hwmon0/temp1_input").write_text("97000")
        import time

        time.sleep(0.15)
    assert len(fired) == 1 and "97.0" in fired[0] and sampler.violation == fired[0]
    assert sampler.summary()["cpu_temp_c"]["max"] == 97.0
    rows = [{"t_s": 0.0, "package_power_w": 10.0}, {"t_s": 2.0, "package_power_w": 20.0}]
    assert integrate_energy_j(rows) == 30.0 and integrate_energy_j(rows[:1]) is None


# ---------------------------------------------------------------- parsers

AMIXER = """numid=32,iface=MIXER,name='Capture Volume'
  ; type=INTEGER,access=rw---R--,values=2,min=0,max=63,step=0
  : values=50,50
  | dBscale-min=-17.25dB,step=0.75dB,mute=0
numid=34,iface=MIXER,name='Internal Mic Boost Volume'
  ; type=INTEGER,access=rw---R--,values=2,min=0,max=3,step=0
  : values=0,0
  | dBscale-min=0.00dB,step=10.00dB,mute=0
numid=31,iface=MIXER,name='Capture Source'
  ; type=ENUMERATED,access=rw------,values=1,items=2
  ; Item #0 'Internal Mic'
  ; Item #1 'Internal Mic 1'
  : values=0
"""
PACTL = """Source #62
	Name: alsa_output.pci-0000_c4_00.6.analog-stereo.monitor
	Mute: no
Source #63
	State: SUSPENDED
	Name: alsa_input.pci-0000_c4_00.6.analog-stereo
	Mute: yes
	Volume: front-left: 14256 /  22% / -39.75 dB,   front-right: 14256 /  22% / -39.75 dB
	Base Volume: 6554 /  10% / -60.00 dB
	Flags: HARDWARE HW_MUTE_CTRL HW_VOLUME_CTRL DECIBEL_VOLUME LATENCY
"""


def test_audio_gain_chain_is_reconstructed_from_mixer_and_server_state() -> None:
    controls = parse_amixer_contents(AMIXER)
    assert [c["name"] for c in controls] == ["Capture Volume", "Internal Mic Boost Volume", "Capture Source"]
    assert controls[2]["items"] == ["Internal Mic", "Internal Mic 1"]
    sources = parse_pactl_sources(PACTL)
    assert len(sources) == 1 and sources[0]["muted"] is True and sources[0]["base_volume_db"] == -60.0
    assert "0000_c4" not in str(sources)  # device names are not kept
    analysis = gain_analysis(controls, sources)
    assert analysis["current_total_db"] == 20.25 and analysis["maximum_total_db"] == 60.0
    assert analysis["predicted_hardware_gain_db"] == 20.25 and analysis["mapping_consistent"] is True


def write_wav(path: Path, samples: list[int]) -> None:
    with wave.open(str(path), "wb") as wav:
        wav.setnchannels(1)
        wav.setsampwidth(2)
        wav.setframerate(8000)
        wav.writeframes(b"".join(v.to_bytes(2, "little", signed=True) for v in samples))


def test_wav_analysis_detects_clipping(tmp_path: Path) -> None:
    sine = [int(16000 * math.sin(2 * math.pi * 440 * i / 8000)) for i in range(8000)]
    write_wav(tmp_path / "clean.wav", sine)
    write_wav(tmp_path / "clipped.wav", [max(-32768, min(32767, 4 * v)) for v in sine])
    clean, clipped = analyze_wav(tmp_path / "clean.wav"), analyze_wav(tmp_path / "clipped.wav")
    assert clean["clipping_indicated"] is False and clean["channels"][0]["peak_dbfs"] == pytest.approx(
        -6.2, abs=0.1
    )
    assert clipped["clipping_indicated"] is True and clipped["channels"][0]["clipped_runs"] > 100
    assert clean["duration_s"] == 1.0


def test_network_parsers() -> None:
    table = "Iface\tDestination\tGateway\tFlags\nwlan0\t00000000\t0101A8C0\t0003\nwlan0\t0001A8C0\t00000000\t0001\n"
    assert default_gateway(table) == "192.168.1.1" and default_gateway("Iface\n") is None
    ping = "64 bytes: icmp_seq=1 ttl=64 time=2.31 ms\n64 bytes: time<1 ms\n3 packets transmitted, 2 received, 33% loss"
    assert parse_ping(ping) == ([2.31, 1.0], 3, 2)
    with pytest.raises(ValueError):
        parse_ping("garbage")


def test_filesystem_lookup_and_message_normalisation() -> None:
    mounts = ("/dev/mapper/luks-1234 / btrfs rw,compress=zstd:1,subvol=/root 0 0\n"
              "tmpfs /tmp tmpfs rw 0 0\n/dev/sda1 /mnt/data ext4 rw 0 0\n")  # fmt: skip
    root = filesystem_of(mounts, "/var/lib/x")
    assert root["type"] == "btrfs" and root["encrypted_mapping"] and "subvol=/root" not in root["options"]
    assert filesystem_of(mounts, "/tmp/work")["type"] == "tmpfs"
    assert filesystem_of(mounts, "/mnt/database")["type"] == "btrfs"  # prefix of a name is not a mount
    message = normalise_message("wlan0: ab:cd:ef:12:34:56 failed at 0xdeadbeef, 6466 callbacks suppressed")
    assert message == "wlan0: <redacted:mac_address> failed at 0x…, N callbacks suppressed"


def test_provenance_values_are_distinct() -> None:
    assert len({p.value for p in Provenance}) == len(Provenance) == 7
