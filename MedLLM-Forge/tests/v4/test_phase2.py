import asyncio
from benchmark.replay import generate_workload, run_replay
from benchmark.replay.load_controller import validate_target
from llm.inference_engine import CustomInferenceEngine
from llm.monitoring.memory import analyze_timeline
from llm.benchmark.regression import check_regression
import pytest


def test_actual_synthetic_replay_and_resource_stop():
    async def run():
        engine = CustomInferenceEngine()
        await engine.load_model()
        workload = generate_workload(4, ("A", "F"))
        try:
            result = await run_replay(
                workload, engine, concurrency=2, pattern="burst", resource_check=lambda: []
            )
            assert result["summary"]["completed"] == 4
            assert result["summary"]["output_tokens_per_second"] > 0
            assert "prompt" not in result["results"][0]
            stopped = await run_replay(workload, engine, resource_check=lambda: ["test resource budget"])
            assert stopped["status"] == "ABORTED" and stopped["summary"]["completed"] == 0
        finally:
            await engine.unload_model()

    asyncio.run(run())
    assert validate_target("http://127.0.0.1:8000") == "127.0.0.1"
    with pytest.raises(ValueError):
        validate_target("https://unapproved.example")


def test_reserved_cache_is_not_called_a_leak_and_conditions_required():
    rows = [
        {
            "condition": "same",
            "allocated_bytes": 100,
            "reserved_bytes": i * 1000000,
            "process_rss_bytes": 1000,
        }
        for i in range(10)
    ]
    assert not analyze_timeline(rows)["suspected_leak"]
    growing = [{**row, "allocated_bytes": i * 2 * 1024 * 1024} for i, row in enumerate(rows)]
    assert analyze_timeline(growing)["suspected_leak"]
    assert analyze_timeline(rows[:3])["status"] == "INCONCLUSIVE"
    assert analyze_timeline([{**rows[0], "condition": "other"}, *rows[1:]])["status"] == "INCONCLUSIVE"


def test_regression_environment_variance_and_missing_metrics():
    from llm.benchmark.regression import CONDITIONS

    baseline = {key: "same" for key in CONDITIONS} | {
        "latency_samples_s": [1.0] * 30,
        "throughput": 10.0,
        "memory_bytes": 1000,
        "quality": 0.9,
        "error_rate": 0.0,
    }
    assert check_regression(baseline, baseline)["status"] == "VERIFIED"
    assert (
        check_regression(baseline, baseline | {"hardware_fingerprint": "different"})["status"]
        == "INCONCLUSIVE"
    )
    assert check_regression(baseline, baseline | {"latency_samples_s": [2.0] * 30})["status"] == "FAILED"
    assert (
        check_regression(baseline, baseline | {"latency_samples_s": [1.0, 10.0] * 15})["status"]
        == "INCONCLUSIVE"
    )
    assert check_regression(baseline, baseline | {"quality": None})["status"] == "INCONCLUSIVE"
