from prometheus_client.parser import text_string_to_metric_families
from llm.optimization.hardware_detector import installed_source


def parse_metrics(text):
    samples = []
    for family in text_string_to_metric_families(text):
        for sample in family.samples:
            if sample.name.startswith(("vllm:", "vllm_")):
                samples.append({"name": sample.name, "labels": sample.labels, "value": sample.value})
    return {
        "mode": "measured_prometheus",
        "samples": samples,
        "request_prefill_timeline": None,
        "limitations": "Aggregate histograms cannot reconstruct per-request prefill/decode timeline; prefix hit ratio requires interval counter deltas",
    }


def inspect_installed():
    return installed_source()


async def collect():
    import httpx
    from backend.app.core.config import settings

    if settings.model_backend != "vllm":
        return {
            "status": "SKIPPED",
            "reason": "Configured backend is not vLLM",
            "source": installed_source(),
            "samples": [],
        }
    async with httpx.AsyncClient(timeout=5) as client:
        response = await client.get(
            settings.vllm_url + "/metrics", headers={"Authorization": "Bearer " + settings.vllm_api_key}
        )
        response.raise_for_status()
    return {"status": "VERIFIED", **parse_metrics(response.text), "source": installed_source()}
