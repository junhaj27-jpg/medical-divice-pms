# PyTorch Profiler

상태: CPU fixture 실행 검증 완료 / GPU 모델 분석은 환경 필요. profiler.py는 CPU operator, self/total time, count, memory event를 수집하고 Chrome Trace JSON을 내보냅니다. baseline과 profiled 시간을 따로 기록하며 오버헤드는 profiled-baseline 그대로 보존합니다. 타이머 노이즈 때문에 음수라면 임의로 0으로 덮어쓰지 않습니다.

API의 profiler job은 일반 inference와 분리된 child process에서 실행합니다. CLI는 별도 CLI process에서 실행됩니다. 기본 workload는 128×128 matmul이며 실제 pretrained LLM bottleneck이 아닙니다. CUDA/kernel/data-transfer/synchronization은 현재 측정하지 않아 null입니다.

```bash
medllm profile run --steps 3
```

trace_path의 JSON을 Chrome trace viewer/Perfetto에서 열 수 있습니다. TensorBoard exporter 자동 연동과 모델 단위 attention/kernel profiler, 전체 flame graph는 후속 구현입니다. Frontend는 실제 operator self CPU time 순위를 bar chart로 표시합니다. raw trace는 로컬 artifact이며 원문 prompt를 trace attributes로 저장하지 않습니다.
