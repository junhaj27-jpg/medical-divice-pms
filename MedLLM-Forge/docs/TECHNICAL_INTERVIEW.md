# 기술 면접 설명

**V2에서 실제로 검증한 범위는 무엇인가요?**
KV 계산/블록 배치, routing ACL/quality/health policy, immutable additive migration, trace propagation/ownership, cost arithmetic, read-only incident patterns, CLI, CPU Optuna/process isolation, profiler, tiny logit distillation입니다. GPU 성능·운영 배포·teacher 품질 유지율을 입증했다고 말하지 않습니다.

**왜 이론값과 실측값을 구분하나요?**
KV 공식은 정밀도·구조 가정에 의존하고 GPU memory에는 allocator/workspace/다른 process가 포함되기 때문입니다. CPU matmul 처리량은 LLM GPU throughput과 다릅니다. 같은 이유로 streamer chunk 간격을 token ITL로 계산하지 않습니다.

**어떤 실제 오류를 해결했나요?**
Typer 0.15.3과 새 Click의 help API mismatch를 Click 8.1.8 고정으로 해결했습니다. V2 TS 설정 문자열 newline 오류를 수정했습니다. V1/V2 duplicate queue를 공통 module로 합쳤고, DB migration은 mutable ORM dependency에서 explicit Alembic operations로 바꿨습니다. duplicate job delivery는 atomic claim으로 차단했습니다.

**무중단 배포를 구현했나요?**
현재 gate/state/traffic policy 검증만 구현했습니다. replica lifecycle과 traffic transport는 미구현입니다. 2개 모델을 올릴 자원이 없을 때 zero-downtime으로 주장하지 않습니다. 실제 실행은 별도 승인과 executor 연결 이후에만 가능합니다.

**이후 우선순위는 무엇인가요?**
CUDA 장비의 vLLM integration test, true multi-model transport/benchmark provenance, teacher dataset/evaluation/registry pipeline, distributed worker heartbeat/recovery, OTLP exporter, 모델 workload profiler와 자동 비용 allocation입니다.
