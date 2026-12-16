# V2 실제 실험 결과

검증일 2026-12-14. 모든 아래 CPU 수치는 실제 artifact에서 읽었습니다. random tiny model과 CPU 연산 결과를 pretrained Qwen/GPU 성능으로 사용하지 않습니다.

## 독립 프로세스 Optuna CPU fixture

workload: 128×128 torch.mm, warm-up 2회 후 5회 측정, threads 1/2, NSGA-II seed 42. Pareto axes는 연산/s↑ 및 P95↓입니다.

| Trial | CPU threads | 연산/s | P95 ms | 수치 정답 검사 |
|---|---|---|---|---|
| 0 | 2 | 28538.823 | 0.04642 | True |
| 1 | 1 | 16846.362 | 0.07684 | True |

원시 samples: [optimization-cpu.json](../artifacts/v2/optimization-cpu.json). API 접수한 별도 Job도 `VERIFIED`로 완료했습니다. 위 CLI 실험과 별도 API 실험을 섞어 평균내지 않습니다. TTFT/GPU VRAM은 null입니다.

## PyTorch Profiler

CPU fixture baseline=0.00098180s, profiled=0.00843710s, overhead delta=0.00745530s. profiler 자체의 오버헤드와 timer noise를 포함합니다. GPU kernel/attention 병목 결론은 없습니다. [원시 operator 결과](../artifacts/v2/profiler-cpu.json), [Chrome trace](../artifacts/v2/profiler-trace.json).

API profiler Job 최종 상태: `VERIFIED`. 최초 검증에서는 실행 중 서버가 이전 runner module을 캐시해 Unsupported trial kind로 실패했습니다. 최신 source로 서버를 재시작하고 새 작업으로 재검증했습니다. 실패 artifact도 보존합니다.

## 실제 logit distillation fixture

동일 random tiny Qwen2 teacher/student, temperature scaling KL+CE, 2 optimizer steps. loss: 1.53136051 → 1.52440858. 실제 autograd/weight 저장 경로를 검증했지만 teacher 지식 전이·압축·held-out quality retention은 평가하지 않았습니다. quality_retention=null입니다.

## GRPO callback

실제 tiny model 1-step GRPO에서 schema-invalid completion의 reward breakdown을 저장했습니다. reward=0, gradient=0이며 정책 향상을 입증하지 않습니다. Full/SFT/DPO/GRPO 진입점은 CPU fixture에서 실행했고 QLoRA는 CUDA 없어 SKIPPED입니다. 1-step warmup은 learning rate=0일 수 있습니다.

## 실행하지 못한 실험

CUDA/vLLM 실제 최적화, Speculative decoding, Multi-GPU, quantization 비교는 GPU 환경이 필요합니다. pretrained Qwen 다운로드는 전송이 진행되지 않아 중단했으며 실제 pretrained 추론/benchmark는 BLOCKED입니다. 속도 향상 또는 배포 성공 수치를 생성하지 않았습니다.
