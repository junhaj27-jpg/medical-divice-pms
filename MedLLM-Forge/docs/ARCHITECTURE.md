# 아키텍처

Gateway는 `backend/app/main.py`, DB 모델은 `models/entities.py`, 권한 검사는 `security/auth.py`, Job worker는 `workers/tasks.py`입니다. 추론 CPU 경로는 프로세스 내부 단일 모델과 threading lock을 사용합니다. GPU 경로는 별도 vLLM HTTP 서버입니다. 두 경로가 동일한 Pydantic 생성 계약을 공유합니다.

```mermaid
sequenceDiagram
  participant U as Dashboard
  participant A as Gateway
  participant M as Model engine
  U->>A: Bearer 인증 + chat request
  A->>A: schema / rate / capacity 검사
  A->>M: stream request
  loop generation
    M-->>A: content chunk
    A-->>U: SSE data
  end
  U->>A: AbortController 취소
  A->>M: stopping criteria
```

작업은 Job ID를 반환하고 DB에 QUEUED/RUNNING/COMPLETED 또는 FAILED/BLOCKED/SKIPPED를 기록합니다. worker는 별도 프로세스이므로 Gateway에 로드한 CPU 모델을 공유하지 않습니다. benchmark worker는 자신의 엔진을 로드합니다. Redis가 없으면 요청을 성공한 작업처럼 표시하지 않고 BLOCKED로 기록합니다.

`/jobs/{id}/events` SSE와 `/ws/jobs/{id}` WebSocket은 소유자 검사를 수행합니다. WebSocket은 최초 JSON 메시지 `{"token":"..."}`로 인증하고 5초 제한을 적용합니다. 사용자별 문서 조건은 BM25 검색 전 SQL 단계에서 적용합니다.

현재 한계: singleton CPU engine, 일부 서비스 로직이 route에 위치, API key는 환경변수 단일 관리자 키, 서버 여러 개의 분산 rate limit 미구현. 설계 확장은 vLLM 독립 배포와 DB 기반 API Key/RBAC입니다.
