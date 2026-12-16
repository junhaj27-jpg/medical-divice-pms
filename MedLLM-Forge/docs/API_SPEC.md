# API 명세

실행 중 `/docs`, `/openapi.json`이 실제 계약입니다. `/api/v1/health`와 `/ready` 외 API에는 `Authorization: Bearer <key-or-JWT>`가 필요합니다. 인증 실패 401, 역할 제한 403, 없는 소유 객체 404, 중복 409, 입력 오류 422, 포화 429, 모델/의존성 부재 503입니다.

| 그룹 | 경로 | 동작 |
|---|---|---|
| 상태 | GET health, ready | 프로세스/DB와 모델 준비 상태 분리 |
| 생성 | POST chat/completions | stream=true SSE, false JSON |
| 텍스트 생성 | POST completions | chat 기반 text completion JSON/SSE adapter |
| 배치 | POST batch/completions | 최대 8건, 순차 실행, 요청별 오류 분리 |
| 도구 | POST tools/call | 11개 허용 도구의 입력·출력 Pydantic 검증 |
| 모델 | GET/POST models; POST {id}/load, unload | 등록/중복/allowlist, 실제 load/unload |
| 모델 lifecycle | POST {id}/deploy, rollback | 501 명시 |
| GPU | GET gpus, gpus/metrics | 실측 가능하면 NVML, 없으면 SKIPPED |
| 데이터 | GET/POST datasets | multipart file / JSONL 검사 |
| 학습 | POST/GET training/jobs; GET {id}; POST stop/resume | Job 반환, cooperative stop/checkpoint resume |
| 진행 | GET jobs/{id}, jobs/{id}/events | 결과/진행 SSE |
| 학습 지표 | GET training/jobs/{id}/metrics | 소유자 제한 JSONL tail |
| 실험 | POST benchmark/run, evaluation/run; GET results | Job 생성·목록 |
| 문서 | POST documents/upload | multipart 파일, 5MB 제한 |
| 검색 | POST rag/search, rag/query | BM25 evidence, 근거 부족 유보 |
| 에이전트 | POST agents/run; GET agents/executions | bounded deterministic LangGraph |
| 운영 | GET metrics, audit-logs | in-process 지표, 관리자 로그 |

SSE는 `data: <JSON>\n\n`과 `data: [DONE]`을 사용합니다. 생성 후 발생하는 오류는 error event입니다. client는 response status뿐 아니라 event error도 처리해야 합니다. CPU는 chunk가 비어 있을 수 있고 chunk 개수를 토큰 수로 계산하지 않습니다. usage는 아직 null입니다.

작업 접수는 202여도 실행 성공을 의미하지 않습니다. result의 status와 error를 조회해야 합니다. Redis 연결 실패는 BLOCKED입니다. 프롬프트와 파일 본문을 감사 로그에 저장하지 않습니다.
