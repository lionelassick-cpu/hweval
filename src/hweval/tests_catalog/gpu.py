"""GPU and accelerator capability checks. No downloads, no shaders, no models."""

from __future__ import annotations

import ctypes
from typing import Any

from ..models import CompatibilityEntry, ExecStatus, FunctionState, Provenance, RiskClass
from ..testing import Context, Outcome, Skip, TestMeta, TestModule

_DEVICE_TYPES = {0: "other", 1: "integrated_gpu", 2: "discrete_gpu", 3: "virtual_gpu", 4: "cpu"}


def _version(v: int) -> str:
    return f"{(v >> 22) & 0x7F}.{(v >> 12) & 0x3FF}.{v & 0xFFF}"


class _AppInfo(ctypes.Structure):
    _fields_ = [
        ("sType", ctypes.c_int),
        ("pNext", ctypes.c_void_p),
        ("pApplicationName", ctypes.c_char_p),
        ("applicationVersion", ctypes.c_uint32),
        ("pEngineName", ctypes.c_char_p),
        ("engineVersion", ctypes.c_uint32),
        ("apiVersion", ctypes.c_uint32),
    ]


class _InstanceInfo(ctypes.Structure):
    _fields_ = [
        ("sType", ctypes.c_int),
        ("pNext", ctypes.c_void_p),
        ("flags", ctypes.c_uint32),
        ("pApplicationInfo", ctypes.POINTER(_AppInfo)),
        ("enabledLayerCount", ctypes.c_uint32),
        ("ppEnabledLayerNames", ctypes.c_void_p),
        ("enabledExtensionCount", ctypes.c_uint32),
        ("ppEnabledExtensionNames", ctypes.c_void_p),
    ]


def enumerate_vulkan(library: str = "libvulkan.so.1") -> list[dict[str, Any]]:
    """Create a Vulkan 1.0 instance and list physical devices through the loader."""
    try:
        vk = ctypes.CDLL(library)
    except OSError:
        raise Skip("Vulkan loader not available", ExecStatus.UNSUPPORTED) from None
    app = _AppInfo(0, None, b"hweval", 1, b"hweval", 1, 1 << 22)
    info = _InstanceInfo(1, None, 0, ctypes.pointer(app), 0, None, 0, None)
    instance = ctypes.c_void_p()
    vk.vkCreateInstance.argtypes = [ctypes.c_void_p, ctypes.c_void_p, ctypes.POINTER(ctypes.c_void_p)]
    code = vk.vkCreateInstance(ctypes.byref(info), None, ctypes.byref(instance))
    if code != 0:
        raise Skip(f"vkCreateInstance failed with VkResult {code}", ExecStatus.FAILED)
    try:
        count = ctypes.c_uint32()
        enum = vk.vkEnumeratePhysicalDevices
        enum.argtypes = [ctypes.c_void_p, ctypes.POINTER(ctypes.c_uint32), ctypes.c_void_p]
        if enum(instance, ctypes.byref(count), None) != 0:
            raise Skip("vkEnumeratePhysicalDevices failed", ExecStatus.FAILED)
        handles = (ctypes.c_void_p * count.value)()
        enum(instance, ctypes.byref(count), handles)
        get = vk.vkGetPhysicalDeviceProperties
        get.argtypes = [ctypes.c_void_p, ctypes.c_void_p]
        devices = []
        for handle in handles[: count.value]:
            blob = ctypes.create_string_buffer(4096)  # larger than VkPhysicalDeviceProperties
            get(handle, blob)
            head = (ctypes.c_uint32 * 5).from_buffer(blob)
            devices.append(
                {
                    "name": blob.raw[20:276].split(b"\0")[0].decode(errors="replace"),
                    "api_version": _version(head[0]),
                    "driver_version": _version(head[1]),
                    "vendor_id": f"{head[2]:04x}",
                    "device_id": f"{head[3]:04x}",
                    "type": _DEVICE_TYPES.get(head[4], "unknown"),
                }
            )
        return devices
    finally:
        vk.vkDestroyInstance.argtypes = [ctypes.c_void_p, ctypes.c_void_p]
        vk.vkDestroyInstance(instance, None)


class Vulkan(TestModule):
    meta = TestMeta(
        "gpu.vulkan_enumeration",
        "1.0",
        "Vulkan device enumeration",
        "Create a Vulkan instance and enumerate physical devices (no rendering or compute work).",
        "gpu",
        RiskClass.LOW_IMPACT,
        5,
        metrics={"vulkan_devices": "1"},
        requires=("gpu.vulkan_loader",),
    )

    def run(self, ctx: Context) -> Outcome:
        devices = enumerate_vulkan()
        hardware = [d for d in devices if d["type"] != "cpu"]
        out = Outcome(
            status=ExecStatus.PASSED if hardware else ExecStatus.FAILED,
            status_detail=f"{len(hardware)} hardware device(s), {len(devices)} in total",
            data={"devices": devices},
        )
        out.measure(
            "vulkan_devices",
            "1",
            [len(devices)],
            "vkEnumeratePhysicalDevices",
            provenance=Provenance.OS_REPORTED,
        )
        out.compatibility.append(
            CompatibilityEntry(
                function="Vulkan",
                state=FunctionState.TESTED_LIMITED if hardware else FunctionState.TESTED_FAILING,
                method="instance creation and device enumeration",
                detail="enumeration works; rendering and compute were not exercised"
                if hardware
                else "only software rasterisers were enumerated",
            )
        )
        return out


class GpuCapabilities(TestModule):
    meta = TestMeta(
        "gpu.capabilities",
        "1.0",
        "Graphics and accelerator capabilities",
        "Summarise graphics drivers, compute interfaces and NPU presence and what is usable.",
        "gpu",
        RiskClass.READ_ONLY,
        3,
        requires=("os.linux",),
    )

    def run(self, ctx: Context) -> Outcome:
        sections = ctx.inventory.get("sections", {})
        gpu = (sections.get("gpu") or {}).get("data") or {}
        accels = (sections.get("accelerators") or {}).get("data") or []
        if not gpu.get("devices") and not accels:
            raise Skip("no GPU or accelerator detected", ExecStatus.UNSUPPORTED)
        out = Outcome(data={"gpu": gpu, "accelerators": accels})

        def add(*a):
            return out.compatibility.append(
                CompatibilityEntry(function=a[0], state=a[1], detail=a[2], method=a[3])
            )

        for device in gpu.get("devices", []):
            add(
                f"graphics driver ({device.get('pci_id')})",
                FunctionState.DRIVER_BOUND if device.get("driver") else FunctionState.NO_DRIVER,
                f"kernel driver: {device.get('driver')}",
                "sysfs",
            )
        if gpu.get("accelerated") == "yes" or gpu.get("direct_rendering") == "Yes":
            add(
                "OpenGL acceleration",
                FunctionState.TESTED_LIMITED,
                f"context created on {gpu.get('opengl_renderer')}; rendering not exercised",
                "glxinfo -B",
            )
        compute = gpu.get("compute", {})
        tooling = [k for k in ("rocminfo", "clinfo", "opencl_loader", "nvidia_smi") if compute.get(k)]
        add(
            "GPU compute (OpenCL / ROCm / CUDA)",
            FunctionState.DETECTED,
            f"kfd node: {compute.get('kfd_node')}; user-space tooling found: {', '.join(tooling) or 'none'}; "
            "no compute workload executed",
            "file and program presence",
        )
        for accel in accels:
            add(
                f"NPU / accelerator ({accel.get('name') or accel.get('pci_id')})",
                FunctionState.DRIVER_BOUND if accel.get("driver") else FunctionState.NO_DRIVER,
                f"driver {accel.get('driver')}, firmware {accel.get('firmware_version')}; "
                f"user-space runtime: {accel.get('userspace_runtime') or 'none found'}; no inference executed",
                "sysfs accel class",
            )
        return out


TESTS: list[type[TestModule]] = [GpuCapabilities, Vulkan]
