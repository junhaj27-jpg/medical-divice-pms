# V2 데이터 사전

기존 8개 테이블은 유지하고 다음 20개를 추가합니다. owner는 접근 주체, mode는 데이터 출처입니다. JSON 필드도 API 입력 계약을 통과해야 합니다.

## distributed_workers

| 컬럼 | SQLAlchemy 타입 | 제약 |
|---|---|---|
| hostname | VARCHAR(128) | NOT NULL |
| rank | INTEGER | NOT NULL |
| gpu_id | INTEGER |  |
| heartbeat_s | FLOAT | NOT NULL |
| status | VARCHAR(32) | NOT NULL |
| owner | VARCHAR(128) | NOT NULL, INDEX |
| mode | VARCHAR(40) | NOT NULL |
| id | VARCHAR(32) | PK, NOT NULL |
| created_at | DATETIME | NOT NULL |
| updated_at | DATETIME | NOT NULL |

## hardware_profiles

| 컬럼 | SQLAlchemy 타입 | 제약 |
|---|---|---|
| data | JSON | NOT NULL |
| owner | VARCHAR(128) | NOT NULL, INDEX |
| mode | VARCHAR(40) | NOT NULL |
| id | VARCHAR(32) | PK, NOT NULL |
| created_at | DATETIME | NOT NULL |
| updated_at | DATETIME | NOT NULL |

## inference_costs

| 컬럼 | SQLAlchemy 타입 | 제약 |
|---|---|---|
| trace_id | VARCHAR(32) | INDEX |
| inputs | JSON | NOT NULL |
| result | JSON | NOT NULL |
| owner | VARCHAR(128) | NOT NULL, INDEX |
| mode | VARCHAR(40) | NOT NULL |
| id | VARCHAR(32) | PK, NOT NULL |
| created_at | DATETIME | NOT NULL |
| updated_at | DATETIME | NOT NULL |

## kv_cache_metrics

| 컬럼 | SQLAlchemy 타입 | 제약 |
|---|---|---|
| configuration | JSON | NOT NULL |
| data | JSON | NOT NULL |
| owner | VARCHAR(128) | NOT NULL, INDEX |
| mode | VARCHAR(40) | NOT NULL |
| id | VARCHAR(32) | PK, NOT NULL |
| created_at | DATETIME | NOT NULL |
| updated_at | DATETIME | NOT NULL |

## request_traces

| 컬럼 | SQLAlchemy 타입 | 제약 |
|---|---|---|
| trace_id | VARCHAR(32) | NOT NULL, INDEX |
| span_id | VARCHAR(16) | NOT NULL |
| parent_span_id | VARCHAR(16) |  |
| stage | VARCHAR(128) | NOT NULL |
| duration_ms | FLOAT | NOT NULL |
| attributes | JSON | NOT NULL |
| owner | VARCHAR(128) | NOT NULL, INDEX |
| mode | VARCHAR(40) | NOT NULL |
| id | VARCHAR(32) | PK, NOT NULL |
| created_at | DATETIME | NOT NULL |
| updated_at | DATETIME | NOT NULL |

## research_experiments

| 컬럼 | SQLAlchemy 타입 | 제약 |
|---|---|---|
| name | VARCHAR(256) | NOT NULL |
| hypothesis | VARCHAR(4000) | NOT NULL |
| configuration | JSON | NOT NULL |
| result | JSON | NOT NULL |
| limitations | VARCHAR(4000) | NOT NULL |
| command | VARCHAR(2000) | NOT NULL |
| status | VARCHAR(32) | NOT NULL |
| owner | VARCHAR(128) | NOT NULL, INDEX |
| mode | VARCHAR(40) | NOT NULL |
| id | VARCHAR(32) | PK, NOT NULL |
| created_at | DATETIME | NOT NULL |
| updated_at | DATETIME | NOT NULL |

## routing_policies

| 컬럼 | SQLAlchemy 타입 | 제약 |
|---|---|---|
| name | VARCHAR(128) | NOT NULL |
| policy | JSON | NOT NULL |
| owner | VARCHAR(128) | NOT NULL, INDEX |
| mode | VARCHAR(40) | NOT NULL |
| id | VARCHAR(32) | PK, NOT NULL |
| created_at | DATETIME | NOT NULL |
| updated_at | DATETIME | NOT NULL |

## serving_snapshots

| 컬럼 | SQLAlchemy 타입 | 제약 |
|---|---|---|
| data | JSON | NOT NULL |
| owner | VARCHAR(128) | NOT NULL, INDEX |
| mode | VARCHAR(40) | NOT NULL |
| id | VARCHAR(32) | PK, NOT NULL |
| created_at | DATETIME | NOT NULL |
| updated_at | DATETIME | NOT NULL |

## system_incidents

| 컬럼 | SQLAlchemy 타입 | 제약 |
|---|---|---|
| incident_type | VARCHAR(64) | NOT NULL, INDEX |
| severity | VARCHAR(16) | NOT NULL |
| summary | VARCHAR(512) | NOT NULL |
| owner | VARCHAR(128) | NOT NULL, INDEX |
| mode | VARCHAR(40) | NOT NULL |
| id | VARCHAR(32) | PK, NOT NULL |
| created_at | DATETIME | NOT NULL |
| updated_at | DATETIME | NOT NULL |

## distillation_jobs

| 컬럼 | SQLAlchemy 타입 | 제약 |
|---|---|---|
| job_id | VARCHAR(32) | FK jobs.id |
| teacher_id | VARCHAR(32) | FK models.id |
| student_id | VARCHAR(32) | FK models.id |
| status | VARCHAR(32) | NOT NULL |
| config | JSON | NOT NULL |
| result | JSON | NOT NULL |
| owner | VARCHAR(128) | NOT NULL, INDEX |
| mode | VARCHAR(40) | NOT NULL |
| id | VARCHAR(32) | PK, NOT NULL |
| created_at | DATETIME | NOT NULL |
| updated_at | DATETIME | NOT NULL |

## incident_analysis

| 컬럼 | SQLAlchemy 타입 | 제약 |
|---|---|---|
| incident_id | VARCHAR(32) | NOT NULL, INDEX, FK system_incidents.id |
| data | JSON | NOT NULL |
| id | VARCHAR(32) | PK, NOT NULL |
| created_at | DATETIME | NOT NULL |
| updated_at | DATETIME | NOT NULL |

## optimization_jobs

| 컬럼 | SQLAlchemy 타입 | 제약 |
|---|---|---|
| job_id | VARCHAR(32) | INDEX, FK jobs.id |
| budget | JSON | NOT NULL |
| status | VARCHAR(32) | NOT NULL |
| result | JSON | NOT NULL |
| owner | VARCHAR(128) | NOT NULL, INDEX |
| mode | VARCHAR(40) | NOT NULL |
| id | VARCHAR(32) | PK, NOT NULL |
| created_at | DATETIME | NOT NULL |
| updated_at | DATETIME | NOT NULL |

## preference_datasets

| 컬럼 | SQLAlchemy 타입 | 제약 |
|---|---|---|
| dataset_id | VARCHAR(32) | FK datasets.id |
| data | JSON | NOT NULL |
| owner | VARCHAR(128) | NOT NULL, INDEX |
| mode | VARCHAR(40) | NOT NULL |
| id | VARCHAR(32) | PK, NOT NULL |
| created_at | DATETIME | NOT NULL |
| updated_at | DATETIME | NOT NULL |

## profiler_runs

| 컬럼 | SQLAlchemy 타입 | 제약 |
|---|---|---|
| job_id | VARCHAR(32) | FK jobs.id |
| result | JSON | NOT NULL |
| owner | VARCHAR(128) | NOT NULL, INDEX |
| mode | VARCHAR(40) | NOT NULL |
| id | VARCHAR(32) | PK, NOT NULL |
| created_at | DATETIME | NOT NULL |
| updated_at | DATETIME | NOT NULL |

## reward_metrics

| 컬럼 | SQLAlchemy 타입 | 제약 |
|---|---|---|
| job_id | VARCHAR(32) | INDEX, FK jobs.id |
| step | INTEGER | NOT NULL |
| data | JSON | NOT NULL |
| owner | VARCHAR(128) | NOT NULL, INDEX |
| mode | VARCHAR(40) | NOT NULL |
| id | VARCHAR(32) | PK, NOT NULL |
| created_at | DATETIME | NOT NULL |
| updated_at | DATETIME | NOT NULL |

## routing_decisions

| 컬럼 | SQLAlchemy 타입 | 제약 |
|---|---|---|
| policy_id | VARCHAR(32) | FK routing_policies.id |
| result | JSON | NOT NULL |
| owner | VARCHAR(128) | NOT NULL, INDEX |
| mode | VARCHAR(40) | NOT NULL |
| id | VARCHAR(32) | PK, NOT NULL |
| created_at | DATETIME | NOT NULL |
| updated_at | DATETIME | NOT NULL |

## deployment_strategies

| 컬럼 | SQLAlchemy 타입 | 제약 |
|---|---|---|
| model_id | VARCHAR(32) | NOT NULL, INDEX, FK models.id |
| previous_version_id | VARCHAR(32) | FK model_versions.id |
| candidate_version_id | VARCHAR(32) | NOT NULL, FK model_versions.id |
| strategy | VARCHAR(32) | NOT NULL |
| state | VARCHAR(32) | NOT NULL |
| limits | JSON | NOT NULL |
| evidence | JSON | NOT NULL |
| generation | INTEGER | NOT NULL |
| owner | VARCHAR(128) | NOT NULL, INDEX |
| mode | VARCHAR(40) | NOT NULL |
| id | VARCHAR(32) | PK, NOT NULL |
| created_at | DATETIME | NOT NULL |
| updated_at | DATETIME | NOT NULL |

## optimization_trials

| 컬럼 | SQLAlchemy 타입 | 제약 |
|---|---|---|
| optimization_id | VARCHAR(32) | NOT NULL, INDEX, FK optimization_jobs.id |
| number | INTEGER | NOT NULL |
| config | JSON | NOT NULL |
| result | JSON | NOT NULL |
| id | VARCHAR(32) | PK, NOT NULL |
| created_at | DATETIME | NOT NULL |
| updated_at | DATETIME | NOT NULL |

## profiler_operators

| 컬럼 | SQLAlchemy 타입 | 제약 |
|---|---|---|
| run_id | VARCHAR(32) | NOT NULL, INDEX, FK profiler_runs.id |
| name | VARCHAR(256) | NOT NULL |
| data | JSON | NOT NULL |
| id | VARCHAR(32) | PK, NOT NULL |
| created_at | DATETIME | NOT NULL |
| updated_at | DATETIME | NOT NULL |

## deployment_events

| 컬럼 | SQLAlchemy 타입 | 제약 |
|---|---|---|
| strategy_id | VARCHAR(32) | NOT NULL, INDEX, FK deployment_strategies.id |
| event | VARCHAR(64) | NOT NULL |
| detail | JSON | NOT NULL |
| id | VARCHAR(32) | PK, NOT NULL |
| created_at | DATETIME | NOT NULL |
| updated_at | DATETIME | NOT NULL |
