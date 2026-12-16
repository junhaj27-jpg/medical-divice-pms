import asyncio
import ipaddress
from urllib.parse import urlparse

LEVELS = {1, 2, 5, 10, 20, 30, 50}


def validate_target(url, approved_hosts=()):
    parsed = urlparse(url)
    if parsed.scheme not in ("http", "https") or parsed.username or parsed.password or not parsed.hostname:
        raise ValueError("Explicit HTTP(S) target without credentials required")
    try:
        local = ipaddress.ip_address(parsed.hostname).is_loopback
    except ValueError:
        local = parsed.hostname == "localhost"
    if not local and parsed.hostname not in approved_hosts:
        raise ValueError("Only loopback or an explicitly approved test host may receive load")
    return parsed.hostname


async def delay(pattern, index, count):
    if pattern == "constant":
        await asyncio.sleep(index * 0.02)
    elif pattern == "ramp":
        await asyncio.sleep(0.02 * index * (count - index) / max(count, 1))
    elif pattern in ("burst", "mixed", "recovery"):
        if pattern == "recovery" and index >= count // 2:
            await asyncio.sleep(0.2)
    elif pattern == "long_running":
        await asyncio.sleep(index * 0.1)
    else:
        raise ValueError("Unknown workload pattern")


def resources_exceeded(max_ram_percent=80, max_cpu_percent=95, max_gpu_fraction=0.9):
    import psutil
    import torch

    reasons = []
    if psutil.virtual_memory().percent > max_ram_percent:
        reasons.append("RAM limit")
    if psutil.cpu_percent(interval=None) > max_cpu_percent:
        reasons.append("CPU limit")
    if torch.cuda.is_available():
        free, total = torch.cuda.mem_get_info()
        if 1 - free / total > max_gpu_fraction:
            reasons.append("GPU memory limit")
    return reasons
