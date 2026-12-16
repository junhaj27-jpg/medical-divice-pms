# 데이터베이스 ERD

실제 구현된 ORM만 표시합니다. PostgreSQL을 목표로 하며 로컬 검증은 SQLite입니다. PK는 32자리 UUID hex, 모든 테이블은 created_at/updated_at을 가집니다.

```mermaid
erDiagram
  models ||--o{ model_versions : versions
  models ||--o{ model_deployments : deployments
  model_versions ||--o{ model_deployments : selected
  documents ||--o{ document_chunks : chunks
  models { string id PK string name UK string repository string revision string status json config }
  model_versions { string id PK string model_id FK string revision json manifest }
  model_deployments { string id PK string model_id FK string version_id FK string status }
  datasets { string id PK string owner string name int count string path json report }
  jobs { string id PK string owner string kind string status int progress json config json result }
  documents { string id PK string owner string name string digest int version }
  document_chunks { string id PK string document_id FK int page string text }
  audit_logs { string id PK string owner string action json detail }
```

`model_versions(model_id, revision)`는 unique입니다. owner/kind/status, 문서 digest와 FK에 인덱스를 둡니다. SQLite 연결도 foreign_keys=ON입니다. 학습·평가·benchmark·agent는 통합 jobs의 kind로 구분합니다. 현재 users/roles/api_keys와 전문 metric/version 테이블은 없습니다. model_deployments는 스키마만 존재하고 lifecycle API는 501입니다.

```bash
python -m alembic -c backend/alembic.ini upgrade head
```

초기 migration은 ORM metadata를 사용합니다. 향후 스키마 변경은 immutable Alembic op migration으로 분리해야 합니다. 이 초기 구현에서 metadata를 변경하고 기존 revision을 재사용하면 이미 배포된 DB에 변경이 적용되지 않습니다.

## V2 추가 관계

기존 테이블과 FK를 보존합니다. `0002_v2`는 20개 새 테이블만 생성하며 downgrade도 새 테이블만 제거합니다. 실제 SQLite 기존 레코드 보존을 검증했습니다.

```mermaid
erDiagram
  jobs ||--o{ distillation_jobs : references
  models ||--o{ distillation_jobs : references
  models ||--o{ distillation_jobs : references
  system_incidents ||--o{ incident_analysis : references
  jobs ||--o{ optimization_jobs : references
  datasets ||--o{ preference_datasets : references
  jobs ||--o{ profiler_runs : references
  jobs ||--o{ reward_metrics : references
  routing_policies ||--o{ routing_decisions : references
  models ||--o{ deployment_strategies : references
  model_versions ||--o{ deployment_strategies : references
  model_versions ||--o{ deployment_strategies : references
  optimization_jobs ||--o{ optimization_trials : references
  profiler_runs ||--o{ profiler_operators : references
  deployment_strategies ||--o{ deployment_events : references
```

[데이터 사전](DATA_DICTIONARY_V2.md)
