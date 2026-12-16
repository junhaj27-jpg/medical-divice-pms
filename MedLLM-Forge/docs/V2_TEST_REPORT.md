# MedLLM-Forge V2 실행 검증 보고서

2026-12-14 (Asia/Seoul). **V2 기반 고도화와 아래 범위의 검증을 수행했으며 전체 연구·운영 요구사항은 아직 미완료입니다.**

## 기존 대비 추가된 기능

- V2 메뉴 13개, 총 24개 메뉴와 실제 V2 API, 실측/사용자 입력/추정/시뮬레이션/미지원 구분.
- 하드웨어 검사, supported-flag/구조 검증, KV 계산·블록 시뮬레이션, 추정 추천, 독립 Optuna trial/Pareto.
- vLLM Prometheus inspector·설치 소스 식별기, speculative compatibility validator.
- ACL/상태/품질/context/memory 기반 router 정책 및 명시적 operator profile 입력.
- Teacher 응답 필터·KL/CE distillation trainer, 실제 tiny 2-step 학습, GRPO reward breakdown callback.
- DDP/FSDP/ZeRO/Accelerate launcher와 GPU plan 검증. Ray executor는 미구현.
- 독립 CPU Profiler job/Chrome trace, OTel Trace ID·owner 격리·duration 시각화.
- 배포 gate/상태 전이/rollback 정책, 비용 계산·UTC 일별/월 추정 집계, 읽기 전용 incident 분석, research JSON/Markdown/CSV export, Typer CLI.

## DB 변경 및 보존

기존 8개 테이블 + V2 20개, 총 28개입니다. 0001은 기존 스키마의 explicit Alembic operations로 고정하고 0002_v2는 새 테이블만 추가했습니다. 실제 SQLite 기존 row가 upgrade/downgrade 후 유지되는지 검증했습니다. V1 create_all로 만든 비버전 스키마는 `python -m scripts.migrate_safe`가 schema 일치 여부를 확인한 뒤 baseline을 기록하고 additive migration을 적용합니다. 알 수 없는 부분 스키마는 거절합니다. PostgreSQL 실제 migration은 Docker/서비스 부재로 BLOCKED입니다.

[ERD](ERD.md), [V2 데이터 사전](DATA_DICTIONARY_V2.md), [실제 API 목록](API_SPEC_V2.md), [OpenAPI JSON](openapi-v2.json).

## 최종 테스트와 검사

| 검사 | 결과 |
|---|---|
| Backend Pytest | **55 passed / 0 failed / 2 skipped**, 46.06s |
| 실제 ML smoke | FORGE_RUN_TRAINING_SMOKE=1, tiny streaming/LoRA 포함 |
| GPU marker | CUDA 없는 장비에서 2개 SKIPPED |
| Ruff | All checks passed |
| mypy | 기존 metrics.py 범위 통과; repo 전체 typing 완료 아님 |
| pip check | No broken requirements found |
| Frontend build | TypeScript + Vite 통과, 큰 JS chunk 경고 유지 |
| Vitest | 2 passed |
| Playwright | 3 passed, 실제 V2 API의 KV block/trace 조회 포함 |
| V2 Python dependency audit | 알려진 취약점 0건 |
| npm audit | 알려진 취약점 0건 |
| Compose | offline 구조 검사 통과; 실제 docker compose config/build BLOCKED |

테스트에는 KV exact integer/TP KV 복제/fragmentation/eviction, router ACL/외부 전송/quality floor, unsupported search flags/quantization, tokenizer compatibility, distillation gradient/mask, reward hack flag, worker heartbeat/duplicate delivery, deployment rollback/stale generation/production 차단, 비용/통화 분리, Trace ID/owner 격리, CLI help/report, 기존 V1 회귀가 포함됩니다.

## 실제 측정 결과

[EXPERIMENT_RESULTS](EXPERIMENT_RESULTS.md)의 원시 JSON에서 확인합니다. API optimization=VERIFIED, profiler=VERIFIED. CPU matmul/무작위 tiny Qwen2 결과이며 실제 pretrained Qwen 또는 CUDA 최적화 결과가 아닙니다. 실제 Qwen weight 다운로드는 정체되어 중단했고 성공을 주장하지 않습니다.

## 발견·해결한 문제

1. mutable ORM 기반 초기 migration → immutable explicit migration과 additive 0002, 비버전 DB 안전 승격 테스트.
2. V1/V2 queue 중복 → 공통 submitter, bounded local CPU worker, QUEUED atomic claim.
3. Typer help/Click API mismatch → Click 8.1.8 고정 후 CLI 검증.
4. TypeScript newline literal → 수정 후 production build 통과.
5. 이력 없는 메뉴에서 /api/v2undefined 요청 → conditional refetch 수정과 E2E regression assertion.
6. Profiler worker의 오래된 module cache → 검증 서버 재시작 후 새 Job VERIFIED.
7. 24개 메뉴 sidebar의 가로 overflow → wrapping/overflow 수정, 실제 화면 확인.
8. 초기 자동 승인 검토 사용량 제한 → 사용자 재개 후 동일 승인 경로로 검증 재개. 승인 검사를 우회하지 않았습니다.

## GPU 미지원 및 남은 개발

| 기능 | 상태 | 남은 작업 |
|---|---|---|
| GPU Optuna/vLLM executor | GPU 환경 필요 | Linux/CUDA real integration, full held-out quality gate, peak/per-model VRAM |
| Serving 내부 요청 timeline | 부분 구현 | 설치 버전의 request-level official tracing |
| Speculative decoding | 부분 구현 | 실제 pair executor·acceptance/rejection/verification 측정 |
| Model Router | 부분 구현 | 다중 모델 generation transport·자동 복잡도/token 분석·실제 fallback dispatch |
| Distillation | 부분 구현 | Teacher 생성→데이터 평가→registry 자동화와 실제 quality retention |
| SFT→DPO→GRPO | 부분 구현 | 자동 stage orchestration·held-out reward audit/live chart |
| Distributed | GPU 환경 필요 / 일부 미구현 | CUDA integration, worker heartbeat/recovery 자동화, Ray executor |
| Deployment Manager | 부분 구현 | replica lifecycle·real traffic/drain·운영 승인 executor |
| Observability | 부분 구현 | OTLP collector/exporter, vLLM 내부 spans, 완전한 offset waterfall |
| Cost | 부분 구현 | 자동 token/power/time allocation·품질 대비 비용 그래프 |
| Research | 부분 구현 | PDF export·GPU 연구 matrix |
| 운영 인프라 | 환경 필요 | PostgreSQL/Redis/Qdrant/Docker 실제 통합 실행 |

GPU 부재 때문에 못 돌린 코드와 **소스 자체가 미구현인 항목을 구분**합니다. 운영 배포·외부 유료 GPU·공개 서비스 배포는 수행하지 않았습니다.

## 실행 명령

```bash
python -m pip install -r requirements-dev.txt
python -m pip install --no-deps --no-build-isolation -e .
python -m scripts.migrate_safe
medllm doctor
medllm gpu status
medllm optimize run --cpu-fixture --max-trials 2 --timeout 60
medllm profile run --steps 3
python -m scripts.verify_v2_experiments
python -m pytest
ruff check .
cd frontend
npm ci
npm run build
npm test
npm run test:e2e
```

Windows: `LOCAL_JOBS=true`, `DATABASE_URL=sqlite:///./artifacts/forge.db`, `FORGE_API_KEY`를 환경변수/.env에 설정한 뒤 uvicorn을 127.0.0.1:8000으로 실행합니다. Linux/GPU 전용 환경은 기존 serving/training requirements를 분리해 설치하고 GPU tests를 따로 실행합니다.
