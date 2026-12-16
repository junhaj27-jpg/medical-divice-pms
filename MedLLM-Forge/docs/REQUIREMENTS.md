# 요구사항 구현 추적

2026-12-14 기준. VERIFIED는 아래에 명시된 작은 범위의 실행 검증을 뜻하며 Phase 전체 통과를 뜻하지 않습니다.

| Phase | 상태 | 완료된 범위 | 남은 범위 |
|---|---|---|---|
| 1 | 부분 VERIFIED / BLOCKED | FastAPI, React, SQLite, fixture CPU 생성, SSE | 실제 Qwen, PostgreSQL·Docker 실행, 모든 OpenAI 계약 |
| 2 | 부분 IMPLEMENTED / SKIPPED | 모델 등록/버전 행, CPU load/unload, vLLM proxy, NVML, benchmark | 독립 배포/rollback, GPU 실제 실험, adaptive load matrix |
| 3 | 부분 VERIFIED | TRL SFT/LoRA 경로, fixture 2-step LoRA, 로그/adapter | 실제 Qwen 학습, 전체 방식 smoke, MLflow 자동 기록, adapter registry |
| 4 | 부분 VERIFIED | BM25 ACL, schema, UDI allowlist, bounded LangGraph | hybrid 통합, rerank, grounded generation, 도구의 도메인 정확도 확장, 역할별 LLM |
| 5 | IMPLEMENTED / SKIPPED | BnB quantize 함수, DPO/GRPO 분기 | AWQ/GPTQ calibration, Multi-GPU, distributed training 검증 |
| 6 | 부분 VERIFIED | JWT/API key 검사, 역할 제한, PII 휴리스틱, 테스트/CI 구성 | 사용자 CRUD, circuit breaker, backup restore 검증, 전체 운영 검증 |

## 범위별 미완료

- Serving: 프로세스/컨테이너 lifecycle, 모델별 GPU 배정, deployment transaction/rollback, 고성능 batch scheduler, request queue, exact cancellation timeout semantics.
- GPU: NVML이 있는 NVIDIA 장비의 확장 process/KV metrics, bf16/Flash Attention capability matrix, memory admission control, 승인된 경량 모델 전환.
- Training: mixed precision/optimizer/scheduler/DeepSpeed 세부 설정, 학습 live UI 연결, post-training registry/MLflow, 학습 전후 품질 비교.
- Data: 현재 템플릿 기반 1,000건은 단순 fixture입니다. 문장 양식의 실질적 다양성 및 전문가 정답 검토가 필요합니다.
- RAG: dense 모듈은 HTTP API와 분리되어 있습니다. BM25 API를 hybrid라고 표시하지 않습니다. DOCX는 원문 페이지 정보를 복구할 수 없어 logical page=1입니다.
- Agents: 8개 노드의 실행 흐름이 존재하지만 일부 노드는 bookkeeping입니다. 실제 전문 LLM 추론/비교와 PDF/DOCX export는 없습니다.
- Database: 현재 총 8개 테이블과 통합 jobs 구조입니다. 요청된 26개 표준 테이블과 동일하지 않습니다.
- Frontend: 메뉴와 구현된 API만 연동합니다. 학습 그래프는 미측정 상태이며 자동 그래프/API 연결은 남아 있습니다.
- Security: upload parser hardening, document AV scan, distributed rate limit, full audit coverage, DB role management는 추가 구현이 필요합니다.

## 완료 판정 기준

기능별 오프라인 단위 테스트 → 실제 DB/queue integration → real model online smoke → GPU 지원 실험 → 문서의 실제 결과 갱신 순서로 승격합니다. 빈 데이터·샘플 그래프·랜덤 가중치 결과로 실제 Qwen 성공을 대체하지 않습니다.
