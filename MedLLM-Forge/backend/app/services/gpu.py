def gpu_status():
    try:
        import pynvml as nv

        nv.nvmlInit()
        devices = []
        for i in range(nv.nvmlDeviceGetCount()):
            h = nv.nvmlDeviceGetHandleByIndex(i)
            m = nv.nvmlDeviceGetMemoryInfo(h)
            devices.append(
                dict(
                    index=i,
                    name=nv.nvmlDeviceGetName(h),
                    total_bytes=m.total,
                    used_bytes=m.used,
                    free_bytes=m.free,
                    utilization=nv.nvmlDeviceGetUtilizationRates(h).gpu,
                    temperature=nv.nvmlDeviceGetTemperature(h, 0),
                    power_watts=nv.nvmlDeviceGetPowerUsage(h) / 1000,
                )
            )
        return {
            "status": "VERIFIED",
            "devices": devices,
            "driver": nv.nvmlSystemGetDriverVersion(),
            "kv_cache": None,
        }
    except (ImportError, Exception) as exc:
        return {"status": "SKIPPED", "devices": [], "reason": type(exc).__name__, "kv_cache": None}


def estimate_vram(parameters, bits, layers, kv_heads, head_dim, context, concurrent):
    weights = parameters * bits / 8
    kv = 2 * layers * kv_heads * head_dim * context * concurrent * 2
    return {
        "estimated": True,
        "weights_bytes": weights,
        "kv_bytes": kv,
        "total_bytes": int((weights + kv) * 1.2),
        "measured_bytes": None,
        "assumptions": "FP16 KV, 20% overhead; allocator/workspace may differ",
    }
