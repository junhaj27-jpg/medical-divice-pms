from pydantic import BaseModel, Field, ConfigDict
from llm.optimization.hardware_detector import detect_hardware
from llm.optimization.optimization_runner import run_isolated
from llm.optimization.memory_estimator import ModelShape, estimate_memory
from llm.optimization.config_optimizer import ServingConfig, supported_flags, validate_config
import time


class TuningBudget(BaseModel):
    model_config = ConfigDict(extra="forbid")
    max_trials: int = Field(default=3, ge=1, le=50)
    timeout_s: int = Field(default=60, ge=5, le=3600)
    trial_timeout_s: int = Field(default=30, ge=1, le=600)
    gpu_ids: list[int] = Field(default_factory=list, max_length=16)
    cpu_fixture: bool = False
    shape: ModelShape | None = None


def tune(budget: TuningBudget):
    hardware = detect_hardware()
    if not budget.cpu_fixture and (not hardware["cuda_available"] or hardware["vllm_version"] is None):
        return {
            "status": "SKIPPED",
            "reason": "CUDA GPU and installed vLLM required; recommendations remain estimates",
            "hardware": hardware,
            "trials": [],
            "pareto": [],
        }
    import optuna

    trials = []
    deadline = time.monotonic() + budget.timeout_s
    if not budget.cpu_fixture:
        if (
            budget.shape is None
            or not budget.gpu_ids
            or len(set(budget.gpu_ids)) != len(budget.gpu_ids)
            or not set(budget.gpu_ids) <= {d["index"] for d in hardware["devices"]}
        ):
            raise ValueError("Exact model shape and explicit available GPU allocation required")
        hardware = {
            **hardware,
            "devices": [d for d in hardware["devices"] if d["index"] in budget.gpu_ids],
            "gpu_count": len(budget.gpu_ids),
        }
        flags = supported_flags()["flags"]

    def objective(trial):
        remaining = int(deadline - time.monotonic())
        if remaining < 1:
            raise optuna.TrialPruned("Total time budget exhausted")
        trial_limit = min(budget.trial_timeout_s, remaining)
        if budget.cpu_fixture:
            config = {"threads": trial.suggest_categorical("threads", [1, 2])}
            result = run_isolated(config, [], trial_limit, kind="cpu_fixture")
        else:
            shape = budget.shape
            contexts = [n for n in [512, 1024, 2048, 4096] if n <= shape.context_length]
            if not contexts:
                raise optuna.TrialPruned("Context below supported search space")
            tp = trial.suggest_categorical(
                "tensor_parallel_size",
                [n for n in [1, 2, 4, 8] if n <= hardware["gpu_count"] and shape.attention_heads % n == 0],
            )
            pp = trial.suggest_categorical(
                "pipeline_parallel_size",
                [n for n in [1, 2, 4] if n * tp <= hardware["gpu_count"] and n <= shape.layers],
            )

            def boolean_option(name, flag):
                options = [None]
                if flag in flags:
                    options.append(True)
                if "--no-" + flag[2:] in flags:
                    options.append(False)
                return trial.suggest_categorical(name, options)

            values = dict(
                gpu_memory_utilization=trial.suggest_float("gpu_memory_utilization", 0.5, 0.9),
                max_model_len=trial.suggest_categorical("max_model_len", contexts),
                max_num_seqs=trial.suggest_categorical("max_num_seqs", [1, 4, 8]),
                max_num_batched_tokens=trial.suggest_categorical("max_num_batched_tokens", [4096, 8192]),
                tensor_parallel_size=tp,
                pipeline_parallel_size=pp,
                dtype=trial.suggest_categorical(
                    "dtype", ["half", "bfloat16"] if all(d["bf16"] for d in hardware["devices"]) else ["half"]
                ),
                quantization=None,
                prefix_caching=boolean_option("prefix_caching", "--enable-prefix-caching"),
                chunked_prefill=boolean_option("chunked_prefill", "--enable-chunked-prefill"),
            )
            serving = ServingConfig(**values)
            validation = validate_config(serving, shape, hardware, flags)
            memory = estimate_memory(
                shape, serving.max_model_len, serving.max_num_seqs, tensor_parallel=tp, pipeline_parallel=pp
            )
            if (
                not validation["valid"]
                or memory["total_bytes_per_gpu"]
                > min(d["free_bytes"] for d in hardware["devices"]) * serving.gpu_memory_utilization
            ):
                raise optuna.TrialPruned("Unsupported config or memory admission failed")
            config = serving.model_dump()
            result = run_isolated(config, budget.gpu_ids, trial_limit)
        trials.append({"number": trial.number, "config": config, **result})
        if result["status"] != "VERIFIED" or not result["quality_pass"]:
            raise optuna.TrialPruned(result.get("reason", "failed quality"))
        if budget.cpu_fixture:
            return result["throughput"], result["p95_s"]
        return (
            result["throughput"],
            result["ttft_s"],
            result["p95_s"],
            result["memory_bytes"],
            result["error_rate"],
        )

    study = optuna.create_study(
        directions=["maximize", "minimize"]
        if budget.cpu_fixture
        else ["maximize", "minimize", "minimize", "minimize", "minimize"],
        sampler=optuna.samplers.NSGAIISampler(seed=42),
    )
    study.optimize(objective, n_trials=budget.max_trials, timeout=budget.timeout_s)
    return {
        "status": "VERIFIED" if study.best_trials else "FAILED",
        "mode": "measured_cpu_operator_fixture" if budget.cpu_fixture else "measured_vllm_gpu",
        "trials": trials,
        "pareto": [t.number for t in study.best_trials],
        "limitations": "No GPU metrics in CPU fixture; GPU runs require separate held-out quality validation before production",
    }
