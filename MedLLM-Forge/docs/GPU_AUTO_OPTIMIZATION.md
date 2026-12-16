# GPU Auto Optimization

상태: CPU 실행 검증 완료 / GPU 환경 필요. hardware_detector는 Torch CUDA capability, architecture(sm), GPU free/total memory, count, CUDA runtime, NVML과 vLLM package version을 읽습니다. 미설치 vLLM을 설치된 것처럼 표시하지 않습니다.

memory_estimator는 decoder-only dense 구조만 받습니다. MHA/GQA/MQA head divisibility와 context 범위를 검증하며 TP>KV heads에서는 KV 복제를 고려합니다. 단순 weights 균등 분할+margin 추정으로, 실제 allocator·communication workspace·activation을 정확하게 예측하는 도구는 아닙니다. model_profile은 로컬 safetensors tensor shape와 지원 모델 config에서 구조를 읽고 MoE/MLA 등 알 수 없는 구조는 거절합니다.

Optuna NSGA-II가 GPU 모드에서는 throughput↑, TTFT↓, P95↓, device VRAM snapshot↓, error rate↓의 다목적 trial을 평가합니다. 실제 설치 vLLM의 --help가 노출한 flag만 구성합니다. verified quantized artifact가 없어 quantization은 None만 탐색합니다. prefix/chunked prefill의 False는 negative flag가 실제 존재할 때만 사용하고, None은 서버 기본값 미지정입니다. 지원하지 않는 flag는 trial에서 prune합니다.

max_trials/timeout_s/trial_timeout_s/gpu_ids/shape를 입력합니다. Linux GPU executor는 각 trial에서 loopback vLLM을 새로 시작하고 offline cached artifact만 사용합니다. time budget/실패/종료 시 own process group을 정리합니다. GPU 상태 snapshot은 다른 프로세스를 포함하므로 per-model peak memory가 아닙니다. 고정 CAPA exact-output 검사는 smoke quality gate이며 의료기기 held-out 평가의 대체가 아닙니다.

```bash
medllm optimize run --max-trials 2 --timeout 60 --cpu-fixture
```

CPU 모드는 실제 128×128 matmul의 threads=1/2 탐색이며 GPU/LLM 최적화 실험이 아닙니다. CPU Pareto는 연산/s와 P95 2개 축입니다. GPU 5-objective Pareto는 GPU 환경에서만 측정합니다. 실측 없는 추천은 recommendation.py의 estimated 값으로 분리합니다. 자동 production 설정 적용은 하지 않습니다.
