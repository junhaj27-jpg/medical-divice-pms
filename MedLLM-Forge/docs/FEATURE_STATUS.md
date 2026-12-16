# 기능 상태

VERIFIED는 명시한 환경·범위의 실행 근거가 있다는 뜻이다. IMPLEMENTED는 코드가 있으나 해당 실행 검증 전이다. PARTIAL은 요청 기능의 일부만 제공한다. FAILED는 실행 실패, BLOCKED는 환경/입력 조건 부족, NOT_IMPLEMENTED는 구현이 없음을 뜻한다.

| 기능 | 상태 | 근거·제약 |
|---|---|---|
| V1 인증·소유권·모델 registry·검색·평가 API | VERIFIED | 기존 API/보안 테스트; 실제 pretrained inference는 별도 |
| Tiny Transformer, KV, 학습/재개 | VERIFIED | V3 수치/체크포인트 테스트·CPU 보고서 |
| MHA/GQA/MQA manual/SDPA | VERIFIED | 동일 가중치 출력·causal·gradient 테스트 |
| GPU FlashAttention/Triton/vLLM | BLOCKED | CUDA 및 해당 runtime 없음; 실제 GPU 수치 없음 |
| GPU scheduler | PARTIAL | atomic reservation/aging/recovery simulation 검증; 운영 연결 미완료 |
| V3 batching | PARTIAL | bounded prefill/greedy iterator; paged attention 미구현 |
| Prompt/drift/feedback/SDK | VERIFIED | CPU/API/계약 테스트 범위; human review 및 heuristic 제약 |
| Multi-LoRA | PARTIAL | 요청별 Q/V 적용 및 동시 격리; 학습 adapter pipeline 미완료 |
| Multimodal/audio | PARTIAL | text/CSV 실제 실행, VAD/consent; OCR/STT runtime 미설치 |
| Kubernetes | IMPLEMENTED | Helm lint/render 통과, 실제 cluster 배포 미실행 |
| V4 custom inference engine | VERIFIED | 실제 CPU 생성·SSE·취소·timeout·KV tensor release; production 엔진 아님 |
| V4 token visualizer | VERIFIED | 실제 loopback E2E; 후속 차트 변경은 tsc 통과, 최종 브라우저 재검증 필요 |
| Replay | PARTIAL | 실제 모델 기능 테스트 통과, host RAM 보호로 실제 부하 실험 ABORTED |
| Memory trend | VERIFIED | CPU 반복 측정; GPU 미지원, allocator 추세는 누수 확정이 아님 |
| Exact/semantic cache | PARTIAL | 사용자/버전 격리 테스트, Redis 실서버 미검증, semantic 기본 비활성 |
| Compression/hybrid/context | PARTIAL | CPU 실제 측정 및 구조 검증, GPU 미지원, Tiny 128 context 제약 |
| RAG diagnosis | PARTIAL | owned BM25·oracle 경로, 제한된 unsupported heuristic |
| Source analyzer/local patch | VERIFIED | AST 실제 위치, 설치 Transformers 로컬 before/after; 외부 PR 미제출 |
| Fault controls | PARTIAL | 자체 프로세스/예외/DB/queue 테스트, 실제 Redis 중단·GPU OOM 미실행 |
| Experiment manifest/reproduce | VERIFIED | allowlist dispatch·환경/소스 비교 테스트, 임의 shell 재실행 없음 |
| MD/JSON/CSV reports | VERIFIED | 실제 queued report 생성·다운로드·권한 검사 |
| PDF/DOCX report | PARTIAL | exporter 구현, 최종 render review 미완료 |

최종 통합 검증의 권한 제약은 V4_TEST_REPORT.md에 기록했다.
