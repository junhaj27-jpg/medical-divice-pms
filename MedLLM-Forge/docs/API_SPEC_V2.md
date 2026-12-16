# V2 API 명세

모든 `/api/v2` API는 기존 Bearer/JWT 인증과 owner/admin 검사를 사용합니다. 실제 계약은 openapi-v2.json 및 실행 서버 `/docs`입니다.

| Method | Path | Summary |
|---|---|---|
| GET | `/api/v2/costs/summary` | Cost Summary |
| PUT | `/api/v2/models/{id}/routing-profile` | Routing Profile |
| GET | `/api/v2/profiler/runs` | Profiler Runs |
| GET | `/api/v2/profiler/runs/{id}/operators` | Profiler Operators |
| GET | `/api/v2/profiler/runs/{id}/trace` | Profiler Trace |
| GET | `/api/v2/models/{id}/versions` | Versions |
| GET | `/api/v2/hardware` | Hardware |
| POST | `/api/v2/optimization/recommend` | Recommendation |
| POST | `/api/v2/optimization/jobs` | Optimization |
| GET | `/api/v2/optimization/jobs` | Optimization Jobs |
| GET | `/api/v2/optimization/jobs/{id}/trials` | Optimization Trials |
| POST | `/api/v2/kv/simulate` | Kv |
| GET | `/api/v2/serving/inspector` | Inspector |
| POST | `/api/v2/router/decide` | Decide |
| POST | `/api/v2/distillation/filter` | Distillation Filter |
| POST | `/api/v2/reinforcement/reward` | Reward |
| POST | `/api/v2/distributed/validate` | Distributed |
| GET | `/api/v2/distributed/workers` | Workers |
| POST | `/api/v2/profiler/jobs` | Profiler |
| POST | `/api/v2/costs` | Costs |
| GET | `/api/v2/costs` | Cost History |
| POST | `/api/v2/incidents/analyze` | Incidents |
| GET | `/api/v2/traces` | Traces |
| GET | `/api/v2/traces/{trace_id}` | Trace Detail |
| POST | `/api/v2/deployments` | Deployment |
| GET | `/api/v2/deployments` | Deployments |
| POST | `/api/v2/deployments/{id}/validate` | Deploy Validate |
| POST | `/api/v2/deployments/{id}/transition` | Deploy Transition |
| POST | `/api/v2/research/experiments` | Experiment |
| GET | `/api/v2/research/experiments` | Experiments |
| GET | `/api/v2/research/experiments/{id}/export` | Export Experiment |

POST optimization/profiler jobs는 Job ID를 반환합니다. 결과는 기존 GET /api/v1/jobs/{id}로 조회합니다. 202는 실행 성공이 아닙니다. LOCAL_JOBS=true는 명시적 CPU 개발 모드이며 Celery/Redis 기본 운영 모드와 구분합니다.

배포 상태는 validation_only이며 production execution은 501입니다. Research export는 JSON/Markdown/CSV만 지원하고 PDF는 422로 명시합니다. Profiler trace 파일은 소유자와 고정 artifact 경로를 검사한 뒤 반환합니다.