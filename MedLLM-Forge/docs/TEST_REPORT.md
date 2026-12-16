# 실제 실행 검증 보고서

검증일: 2026-12-14 (Asia/Seoul). **요청된 전체 플랫폼은 미완료입니다.** 코드 존재와 실행 성공을 구분했습니다. 아래 수치는 실제 생성된 artifact에서 읽었습니다.

## 1. 구현된 기능

FastAPI/Pydantic API, SQLAlchemy DB 모델/Alembic 초기 migration, Bearer key/JWT·admin 검사, 등록 allowlist/중복 처리, 실제 CPU Transformers load/unload 및 SSE, rate/capacity 제한, JSONL 검사·중복 제거·PII 휴리스틱, 합성 1,000건 생성과 split 검사, 소유자별 문서 chunk/BM25 검색, Qdrant optional 모듈/RRF, TRL 학습 진입점과 cooperative stop/resume, LoRA adapter/merge, benchmark 계산, 기본 정답 기반 품질 지표, bounded LangGraph 경로, 11개 schema 기반 allowlist tool, Job 조회·SSE·WebSocket, Prometheus 지표와 한국어 React Dashboard를 구현했습니다.

## 2. 생성 파일

전체 파일은 [FILE_MANIFEST](FILE_MANIFEST.md)에 상대 경로로 기록합니다. 핵심 디렉터리: backend, frontend, llm, rag, agents, datasets, monitoring, infrastructure, scripts, configs, docs, tests, .github/workflows. 새로운 작업 공간이었으므로 기존 프로젝트를 삭제하거나 수정하지 않았습니다. secrets·모델 다운로드 cache·가상환경은 배포 ZIP에 넣지 않습니다.

## 3. 실행 방법

[README](../README.md)의 Python 3.11/Node 22 로컬 실행과 [DEPLOYMENT](DEPLOYMENT.md)의 Linux/WSL2/Compose 명령을 따릅니다. 실행 전 requirements 설치와 .env secret 설정이 필요합니다. 로컬 CPU 기본 DB는 SQLite입니다. Docker 구성은 PostgreSQL입니다. 사용자가 선택하지 않은 외부 공개나 클라우드 배포는 수행하지 않았습니다.

## 4. 테스트 결과

| 검사 | 최종 관측 |
|---|---|
| Pytest | total 29, failures 0, errors 0, skipped 1 (GPU), runtime 37.174s |
| 학습 smoke | FORGE_RUN_TRAINING_SMOKE=1로 실제 tiny neural model 생성/학습 포함 |
| Ruff | All checks passed; 초기 style/import 오류는 수정 |
| mypy | llm/evaluation/metrics.py --check-untyped-defs 통과; 전체 repo typing 완료 아님 |
| pip check | No broken requirements found |
| Vitest | 4.1.12에서 2개 테스트 최종 통과 |
| Playwright | 설치된 Edge로 E2E 1개 통과 (연결 대기/메뉴 이동) |
| Frontend build | TypeScript + Vite production build 통과, JS bundle ~658KB 경고 |
| 실제 HTTP | loopback 서버 health=ok, metrics=실제 0 요청, GPU=NVMLError_LibraryNotFound |
| Alembic | SQLite upgrade head 실행 성공; PostgreSQL은 BLOCKED |
| Docker/Redis/Qdrant 서비스 통합 | Docker 없음, BLOCKED |

테스트는 인증 실패, RBAC, 등록/중복/allowlist, 미로드 추론 거절, 소유자 문서 격리, 업로드 크기/형식/PII, JSONL dedup, schema, 도구 allowlist, 지표, 템플릿 split, bounded workflow, password salt와 실제 LoRA smoke를 포함합니다. 통과 수가 전체 요구사항 커버리지를 뜻하지 않습니다.

## 5. 실제 모델 추론

Qwen2.5-0.5B 사전학습 모델: **BLOCKED**. 다운로드 시 약 988 MB weights에 비해 사용 가능 공간이 부족했습니다. 실패 중 생성된 807 MB incomplete 파일만 삭제해 공간을 복원했습니다. 실제 pretrained 답변 결과는 없습니다.

별도 오프라인 fixture: 임의 초기화한 Qwen2, hidden size 32, 2 layers, vocab 20. 실제 Transformers.generate에서 `report input report input`을 생성했습니다. 이 문자열은 무작위 모델 동작 점검 결과이며 의료·규제 답변 또는 pretrained Qwen 추론 결과가 아닙니다. 원시 SSE events는 [fixture-inference.json](../artifacts/fixture-inference.json)에 있습니다.

## 6. 실제 학습

LoRA fixture 2-step: train_loss=2.859682, runtime=0.1987s. adapter_model.safetensors 저장과 별도 새 폴더 merge를 실행했습니다. validation/test 품질 향상을 입증하지 않았습니다.

다른 entry point의 1-step fixture smoke:

| method | 실행 상태 | train_loss |
|---|---|---|
| full | COMPLETED | 2.858722448348999 |
| sft | COMPLETED | 2.858722448348999 |
| dpo | COMPLETED | 0.6931471824645996 |
| grpo | COMPLETED | 0.0 |
| qlora | SKIPPED | — |

1-step 학습은 warmup 때문에 learning rate가 0일 수 있으므로 유효한 fine-tuning 성능 결과가 아닙니다. GRPO fixture는 모든 생성물이 schema 검사에 실패하여 reward=0, gradient=0이었습니다. 경로 실행 성공과 정책 개선을 구분합니다. QLoRA는 CUDA 없어 SKIPPED입니다. pretrained 모델 fine-tuning, MLflow run 기록과 학습 전후 정답 비교는 미완료입니다.

## 7. 실제 Benchmark

**무작위 초소형 fixture만 측정했습니다. Qwen2.5 성능 수치가 아닙니다.** concurrency=1, output limit=8, repeats=3, warm-up=1 excluded, temperature=0.

| 지표 | 실측 |
|---|---|
| mean end-to-end | 57.186 ms |
| P50 | 55.710 ms |
| P95 | 61.346 ms |
| P99 | 61.847 ms |
| successful requests/s | 17.350 |
| decoded output tokens/s | 69.398 |
| error rate | 0.000 |
| ITL / TPOT / measured GPU memory | 미측정(null) |

원시 samples, TTFT와 분산: [fixture-benchmark.json](../artifacts/fixture-benchmark.json). streamer chunk를 token으로 해석하지 않습니다. 소수 sample은 안정적인 생산 성능 추정으로 사용할 수 없습니다. vLLM/quantization/multi-GPU 비교는 모두 미실행입니다.

## 8. GPU 환경과 제약

Windows 11 build 22621, Python 3.12.16, Node 24.22.3. GPU: Intel Iris Xe Graphics (reported adapter memory 1 GiB). NVIDIA NVML/CUDA/nvidia-smi 없음. Docker command 없음. WSL 실행 파일은 있으나 usable distribution을 검증하지 못했습니다. 배포 목표 Python 3.11과 실제 3.12 검증 결과를 구분합니다. GPU 최적화·multi-GPU·vLLM은 SKIPPED, container/PostgreSQL/Redis 통합은 BLOCKED입니다.

## 9. 미완료 기능

독립 모델 deployment/rollback controller, 요청 대기열·고성능 batch scheduler·전체 OpenAI 선택 계약, 모델별 GPU 배정과 KV process 측정, 사용자/roles/API key DB 관리, 요청된 전체 26개 테이블, hybrid/reranker API 통합, grounded generation/citation 검증, 전문 역할별 LLM agent와 도구 도메인 정확도 고도화, PDF/DOCX report export, 실시간 학습 UI, MLflow registry 연결, AWQ/GPTQ/DeepSpeed 실행, backup/restore 통합 테스트, 전체 의료기기 품질 평가가 미완료입니다. 전체 목록은 [REQUIREMENTS](REQUIREMENTS.md)에 있습니다. 환경 제약과 소스 미구현을 혼동하지 않습니다.

## 10. 추가 개선

1. 충분한 저장 공간과 Python 3.11/Docker 환경에서 실제 Qwen CPU smoke 및 PostgreSQL/queue 통합 검증.
2. manifest 기반 모델 artifact 경로 통합과 immutable migration, 운영 job retry/idempotency.
3. Qdrant hybrid/reranker·정확한 citation validator·역할별 bounded LLM workflow.
4. 합성 데이터 템플릿 다양성 확대, 전문가 ground truth와 실제 held-out 평가.
5. NVIDIA 지원 장비에서 isolated vLLM·precision/TP/PP·학습 비교 실험.

## 보안 의존성 검사

초기 고정 버전에서 실제 취약점을 발견했습니다. npm의 Vite/Playwright/PostCSS/Vitest와 Python의 FastAPI/Starlette/PyJWT/python-multipart를 수정 버전으로 교체했습니다. 초기/최종 audit artifact를 보존합니다. 최종 audit 결과는 `artifacts/dependency-audit-final.json`, `artifacts/npm-audit-final.json`을 확인하세요. 학습·GPU 이미지의 전체 전이 의존성 감사는 아직 완료하지 않았습니다. 보안 검사 성공을 플랫폼 전체 보안 인증으로 해석하지 않습니다.

최종 npm audit: 0건. 최종 Python backend requirements audit: 0건. 두 결과 모두 실제 audit artifact로 확인했습니다. ML/GPU 환경 전체에 대한 결론은 아닙니다.
