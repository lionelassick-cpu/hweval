# Roadmap

Order reflects priority. Items move to the changelog only when implemented **and** tested.

## Next (needs the owner's authorisation or a person)

- Run the guided tests on the reference device: display, input, camera, suspend/resume, microphone.
- Comparison runs under other power profiles (`balanced`, `performance`) and on battery.
- Sustained load (`cpu.sustained`) and battery runtime under defined conditions.

## Phase 5 – more hardware

- GPU: Vulkan compute and rendering workloads; OpenCL/ROCm when a runtime is installed.
- NPU and local AI inference: adapter for an installed runtime; model, quantisation, context
  length, batch size and backend recorded; no downloads without consent.
- Storage: SMART for SATA through UDisks2, optional `fio` adapter, external drives, NAS (file level).
- Displays: external monitors, mode-switch test, DisplayID parsing (HDR/VRR), colorimeter adapter.
- Network: `iperf3` adapter against a local server, link stability log, Ethernet, Bluetooth.
- Docking stations: run and refine `manual.dock_hotplug`; USB4/Thunderbolt device details.
- Other systems: verify on Ubuntu, Debian, Arch; X11 session adapter; ARM and RISC-V boards.
- Remote targets through a `System` subclass: ssh hosts, Android over adb.

## Phase 6 – long-term

- External power meters (provenance `external_meter`), RAPL when readable.
- Long-running stability profiles with periodic checkpoints.
- SQLite index over many evaluations; fleet comparisons; trend detection across kernel updates.
- More statistics: bootstrap intervals, change-point detection in time series.
- Kernel-log rule packs per subsystem; automatic re-check of findings after updates.
- German report language.
- Plugin API stability guarantee (currently version 1, may still change before 1.0).
