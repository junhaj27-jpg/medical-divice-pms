# V2 아키텍처

상태: 부분 구현. V1 API와 8개 테이블을 보존하고 `/api/v2` 및 20개 테이블을 추가했습니다. 기본 공개 배포는 하지 않습니다.

```mermaid
flowchart LR
  UI[기존 11 + V2 13 메뉴] --> GW[FastAPI V1/V2]
  GW --> OTel[OpenTelemetry SDK]
  OTel --> Traces[(소유자별 request_traces)]
  GW --> Policy[Routing / Deployment validation]
  GW --> Queue[공통 Job submitter]
  Queue --> Redis[Celery / Redis]
  Queue -.명시적 LOCAL_JOBS.-> Local[단일 CPU 개발 worker]
  Redis --> Worker[작업 실행]
  Local --> Worker
  Worker --> Iso[독립 trial / profiler process]
  Iso --> CPU[실측 CPU fixture]
  Iso -.CUDA + Linux 필요.-> VLLM[독립 vLLM process]
  GW --> DB[(기존 8 + 신규 20 테이블)]
```

기존 trainer·benchmark percentile·auth·dataset validator·ORM Base/Record·GPU 수집 함수를 재사용합니다. V1/V2 Job 접수는 services/job_queue.py 하나로 합쳤습니다. Celery는 QUEUED→RUNNING의 원자적 claim으로 중복 배달을 거절합니다. LOCAL_JOBS=true는 Redis가 없는 로컬 검증용이며 서버 재시작 후 실행 복구/worker heartbeat 자동화는 미완료입니다.

신규 UI에서 실측/사용자 입력/추정/시뮬레이션/SKIPPED를 표시합니다. 24개 메뉴가 있다고 전체 연구·운영 기능이 완성되었다는 뜻은 아닙니다. 실제 GPU executor·분산 launcher는 코드를 제공하나 이 PC에서 검증하지 못했습니다. 정책 결정과 운영 트래픽 변경은 별개입니다.
