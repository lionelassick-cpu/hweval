# Supported platforms

| Platform | Status |
|---|---|
| Fedora 44, x86-64, Sway on Wayland | **verified**: 33 of the 41 test modules have run on one x86-64 laptop (AMD); the guided and the two class 2 tests have not |
| Other Fedora variants and desktops | expected to work; session test reports what it finds |
| Ubuntu, Debian, Arch Linux and others | experimental: only standard interfaces (sysfs, procfs, journald, UDisks2, PipeWire/ALSA tools) are used, but nothing was run there |
| X11 sessions | experimental: session type is detected; compositor-specific data comes from Sway only |
| Headless systems | experimental: display and session tests end as `unsupported` |
| ARM, RISC-V | experimental: device-tree model detection, portable C kernels (fallback without `-march=native`); never run |
| Virtual machines, containers | software tests only (CI); results are not hardware measurements |
| Windows, macOS, BSD, Android | planned through `System` adapters |

Requirements: Python ≥ 3.11, optionally `gcc` (CPU/memory tests), NumPy/SciPy/SymPy/threadpoolctl
(scientific tests). Optional programs used when present: `journalctl`, `busctl` (UDisks2),
`amixer`, `pactl`, `swaymsg`, `iw`, `ping`, `glxinfo`, `udevadm`, `upower`, `tuned-adm`,
`nmcli` (only to learn which names must be redacted). A missing program leads to
`missing_dependency`, never to a guess.

The hardware category matrix (implemented / experimental / planned) is in `support.py` and
exported by `hweval portfolio export`.
