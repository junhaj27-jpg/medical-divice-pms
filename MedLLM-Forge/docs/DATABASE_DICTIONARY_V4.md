# 데이터 사전 V4

기존 52표를 보존하고 V4 22표를 추가한다. 총 74표. 신규 0004/0005 migration은 additive이다. SQLite upgrade/downgrade는 테스트로 확인했으며 PostgreSQL 실서버 실행은 미검증이다.

## audit_logs

| 필드 | 형식 | NULL | 관계 |
|---|---|---|---|
| owner | VARCHAR(128) | False |  |
| action | VARCHAR(128) | False |  |
| detail | JSON | False |  |
| id | VARCHAR(32) | False |  |
| created_at | DATETIME | False |  |
| updated_at | DATETIME | False |  |

## batching_metrics

| 필드 | 형식 | NULL | 관계 |
|---|---|---|---|
| data | JSON | False |  |
| owner | VARCHAR(128) | False |  |
| mode | VARCHAR(40) | False |  |
| id | VARCHAR(32) | False |  |
| created_at | DATETIME | False |  |
| updated_at | DATETIME | False |  |

## cache_entries

| 필드 | 형식 | NULL | 관계 |
|---|---|---|---|
| namespace_hash | VARCHAR(64) | False |  |
| key_hash | VARCHAR(64) | False |  |
| metadata_json | JSON | False |  |
| owner | VARCHAR(128) | False |  |
| mode | VARCHAR(40) | False |  |
| id | VARCHAR(32) | False |  |
| created_at | DATETIME | False |  |
| updated_at | DATETIME | False |  |

## cache_statistics

| 필드 | 형식 | NULL | 관계 |
|---|---|---|---|
| namespace_hash | VARCHAR(64) | False |  |
| data | JSON | False |  |
| owner | VARCHAR(128) | False |  |
| mode | VARCHAR(40) | False |  |
| id | VARCHAR(32) | False |  |
| created_at | DATETIME | False |  |
| updated_at | DATETIME | False |  |

## custom_model_configs

| 필드 | 형식 | NULL | 관계 |
|---|---|---|---|
| name | VARCHAR(128) | False |  |
| config | JSON | False |  |
| owner | VARCHAR(128) | False |  |
| mode | VARCHAR(40) | False |  |
| id | VARCHAR(32) | False |  |
| created_at | DATETIME | False |  |
| updated_at | DATETIME | False |  |

## datasets

| 필드 | 형식 | NULL | 관계 |
|---|---|---|---|
| owner | VARCHAR(128) | False |  |
| name | VARCHAR(256) | False |  |
| count | INTEGER | False |  |
| path | VARCHAR(512) | False |  |
| report | JSON | False |  |
| id | VARCHAR(32) | False |  |
| created_at | DATETIME | False |  |
| updated_at | DATETIME | False |  |

## distributed_workers

| 필드 | 형식 | NULL | 관계 |
|---|---|---|---|
| hostname | VARCHAR(128) | False |  |
| rank | INTEGER | False |  |
| gpu_id | INTEGER | True |  |
| heartbeat_s | FLOAT | False |  |
| status | VARCHAR(32) | False |  |
| owner | VARCHAR(128) | False |  |
| mode | VARCHAR(40) | False |  |
| id | VARCHAR(32) | False |  |
| created_at | DATETIME | False |  |
| updated_at | DATETIME | False |  |

## documents

| 필드 | 형식 | NULL | 관계 |
|---|---|---|---|
| owner | VARCHAR(128) | False |  |
| name | VARCHAR(256) | False |  |
| digest | VARCHAR(64) | False |  |
| version | INTEGER | False |  |
| id | VARCHAR(32) | False |  |
| created_at | DATETIME | False |  |
| updated_at | DATETIME | False |  |

## drift_baselines

| 필드 | 형식 | NULL | 관계 |
|---|---|---|---|
| name | VARCHAR(128) | False |  |
| data | JSON | False |  |
| owner | VARCHAR(128) | False |  |
| mode | VARCHAR(40) | False |  |
| id | VARCHAR(32) | False |  |
| created_at | DATETIME | False |  |
| updated_at | DATETIME | False |  |

## golden_datasets

| 필드 | 형식 | NULL | 관계 |
|---|---|---|---|
| name | VARCHAR(128) | False |  |
| digest | VARCHAR(64) | False |  |
| manifest | JSON | False |  |
| owner | VARCHAR(128) | False |  |
| mode | VARCHAR(40) | False |  |
| id | VARCHAR(32) | False |  |
| created_at | DATETIME | False |  |
| updated_at | DATETIME | False |  |

## hardware_profiles

| 필드 | 형식 | NULL | 관계 |
|---|---|---|---|
| data | JSON | False |  |
| owner | VARCHAR(128) | False |  |
| mode | VARCHAR(40) | False |  |
| id | VARCHAR(32) | False |  |
| created_at | DATETIME | False |  |
| updated_at | DATETIME | False |  |

## inference_costs

| 필드 | 형식 | NULL | 관계 |
|---|---|---|---|
| trace_id | VARCHAR(32) | True |  |
| inputs | JSON | False |  |
| result | JSON | False |  |
| owner | VARCHAR(128) | False |  |
| mode | VARCHAR(40) | False |  |
| id | VARCHAR(32) | False |  |
| created_at | DATETIME | False |  |
| updated_at | DATETIME | False |  |

## inference_engines

| 필드 | 형식 | NULL | 관계 |
|---|---|---|---|
| backend | VARCHAR(32) | False |  |
| model_revision | VARCHAR(512) | False |  |
| config | JSON | False |  |
| status | VARCHAR(32) | False |  |
| owner | VARCHAR(128) | False |  |
| mode | VARCHAR(40) | False |  |
| id | VARCHAR(32) | False |  |
| created_at | DATETIME | False |  |
| updated_at | DATETIME | False |  |

## jobs

| 필드 | 형식 | NULL | 관계 |
|---|---|---|---|
| owner | VARCHAR(128) | False |  |
| kind | VARCHAR(32) | False |  |
| status | VARCHAR(32) | False |  |
| progress | INTEGER | False |  |
| config | JSON | False |  |
| result | JSON | False |  |
| error | VARCHAR(1024) | True |  |
| id | VARCHAR(32) | False |  |
| created_at | DATETIME | False |  |
| updated_at | DATETIME | False |  |

## kernel_benchmarks

| 필드 | 형식 | NULL | 관계 |
|---|---|---|---|
| result | JSON | False |  |
| owner | VARCHAR(128) | False |  |
| mode | VARCHAR(40) | False |  |
| id | VARCHAR(32) | False |  |
| created_at | DATETIME | False |  |
| updated_at | DATETIME | False |  |

## kv_cache_metrics

| 필드 | 형식 | NULL | 관계 |
|---|---|---|---|
| configuration | JSON | False |  |
| data | JSON | False |  |
| owner | VARCHAR(128) | False |  |
| mode | VARCHAR(40) | False |  |
| id | VARCHAR(32) | False |  |
| created_at | DATETIME | False |  |
| updated_at | DATETIME | False |  |

## models

| 필드 | 형식 | NULL | 관계 |
|---|---|---|---|
| name | VARCHAR(128) | False |  |
| repository | VARCHAR(256) | False |  |
| revision | VARCHAR(128) | False |  |
| license | VARCHAR(128) | False |  |
| status | VARCHAR(32) | False |  |
| config | JSON | False |  |
| id | VARCHAR(32) | False |  |
| created_at | DATETIME | False |  |
| updated_at | DATETIME | False |  |

## performance_baselines

| 필드 | 형식 | NULL | 관계 |
|---|---|---|---|
| name | VARCHAR(128) | False |  |
| conditions | JSON | False |  |
| metrics | JSON | False |  |
| owner | VARCHAR(128) | False |  |
| mode | VARCHAR(40) | False |  |
| id | VARCHAR(32) | False |  |
| created_at | DATETIME | False |  |
| updated_at | DATETIME | False |  |

## prompt_templates

| 필드 | 형식 | NULL | 관계 |
|---|---|---|---|
| name | VARCHAR(128) | False |  |
| kind | VARCHAR(64) | False |  |
| owner | VARCHAR(128) | False |  |
| mode | VARCHAR(40) | False |  |
| id | VARCHAR(32) | False |  |
| created_at | DATETIME | False |  |
| updated_at | DATETIME | False |  |

## rag_diagnostics

| 필드 | 형식 | NULL | 관계 |
|---|---|---|---|
| request_id | VARCHAR(64) | False |  |
| data | JSON | False |  |
| owner | VARCHAR(128) | False |  |
| mode | VARCHAR(40) | False |  |
| id | VARCHAR(32) | False |  |
| created_at | DATETIME | False |  |
| updated_at | DATETIME | False |  |

## replay_workloads

| 필드 | 형식 | NULL | 관계 |
|---|---|---|---|
| name | VARCHAR(128) | False |  |
| config | JSON | False |  |
| owner | VARCHAR(128) | False |  |
| mode | VARCHAR(40) | False |  |
| id | VARCHAR(32) | False |  |
| created_at | DATETIME | False |  |
| updated_at | DATETIME | False |  |

## request_traces

| 필드 | 형식 | NULL | 관계 |
|---|---|---|---|
| trace_id | VARCHAR(32) | False |  |
| span_id | VARCHAR(16) | False |  |
| parent_span_id | VARCHAR(16) | True |  |
| stage | VARCHAR(128) | False |  |
| duration_ms | FLOAT | False |  |
| attributes | JSON | False |  |
| owner | VARCHAR(128) | False |  |
| mode | VARCHAR(40) | False |  |
| id | VARCHAR(32) | False |  |
| created_at | DATETIME | False |  |
| updated_at | DATETIME | False |  |

## research_experiments

| 필드 | 형식 | NULL | 관계 |
|---|---|---|---|
| name | VARCHAR(256) | False |  |
| hypothesis | VARCHAR(4000) | False |  |
| configuration | JSON | False |  |
| result | JSON | False |  |
| limitations | VARCHAR(4000) | False |  |
| command | VARCHAR(2000) | False |  |
| status | VARCHAR(32) | False |  |
| owner | VARCHAR(128) | False |  |
| mode | VARCHAR(40) | False |  |
| id | VARCHAR(32) | False |  |
| created_at | DATETIME | False |  |
| updated_at | DATETIME | False |  |

## retraining_pipelines

| 필드 | 형식 | NULL | 관계 |
|---|---|---|---|
| name | VARCHAR(128) | False |  |
| config | JSON | False |  |
| owner | VARCHAR(128) | False |  |
| mode | VARCHAR(40) | False |  |
| id | VARCHAR(32) | False |  |
| created_at | DATETIME | False |  |
| updated_at | DATETIME | False |  |

## routing_policies

| 필드 | 형식 | NULL | 관계 |
|---|---|---|---|
| name | VARCHAR(128) | False |  |
| policy | JSON | False |  |
| owner | VARCHAR(128) | False |  |
| mode | VARCHAR(40) | False |  |
| id | VARCHAR(32) | False |  |
| created_at | DATETIME | False |  |
| updated_at | DATETIME | False |  |

## serving_snapshots

| 필드 | 형식 | NULL | 관계 |
|---|---|---|---|
| data | JSON | False |  |
| owner | VARCHAR(128) | False |  |
| mode | VARCHAR(40) | False |  |
| id | VARCHAR(32) | False |  |
| created_at | DATETIME | False |  |
| updated_at | DATETIME | False |  |

## source_repositories

| 필드 | 형식 | NULL | 관계 |
|---|---|---|---|
| target | VARCHAR(128) | False |  |
| revision | VARCHAR(128) | False |  |
| manifest | JSON | False |  |
| owner | VARCHAR(128) | False |  |
| mode | VARCHAR(40) | False |  |
| id | VARCHAR(32) | False |  |
| created_at | DATETIME | False |  |
| updated_at | DATETIME | False |  |

## system_incidents

| 필드 | 형식 | NULL | 관계 |
|---|---|---|---|
| incident_type | VARCHAR(64) | False |  |
| severity | VARCHAR(16) | False |  |
| summary | VARCHAR(512) | False |  |
| owner | VARCHAR(128) | False |  |
| mode | VARCHAR(40) | False |  |
| id | VARCHAR(32) | False |  |
| created_at | DATETIME | False |  |
| updated_at | DATETIME | False |  |

## transcription_sessions

| 필드 | 형식 | NULL | 관계 |
|---|---|---|---|
| status | VARCHAR(32) | False |  |
| consent | JSON | False |  |
| owner | VARCHAR(128) | False |  |
| mode | VARCHAR(40) | False |  |
| id | VARCHAR(32) | False |  |
| created_at | DATETIME | False |  |
| updated_at | DATETIME | False |  |

## user_feedback

| 필드 | 형식 | NULL | 관계 |
|---|---|---|---|
| data | JSON | False |  |
| status | VARCHAR(32) | False |  |
| owner | VARCHAR(128) | False |  |
| mode | VARCHAR(40) | False |  |
| id | VARCHAR(32) | False |  |
| created_at | DATETIME | False |  |
| updated_at | DATETIME | False |  |

## adapter_versions

| 필드 | 형식 | NULL | 관계 |
|---|---|---|---|
| name | VARCHAR(128) | False |  |
| version | VARCHAR(64) | False |  |
| base_model_id | VARCHAR(32) | False | models.id |
| manifest | JSON | False |  |
| active | INTEGER | False |  |
| owner | VARCHAR(128) | False |  |
| mode | VARCHAR(40) | False |  |
| id | VARCHAR(32) | False |  |
| created_at | DATETIME | False |  |
| updated_at | DATETIME | False |  |

## attention_benchmarks

| 필드 | 형식 | NULL | 관계 |
|---|---|---|---|
| job_id | VARCHAR(32) | False | jobs.id |
| result | JSON | False |  |
| owner | VARCHAR(128) | False |  |
| mode | VARCHAR(40) | False |  |
| id | VARCHAR(32) | False |  |
| created_at | DATETIME | False |  |
| updated_at | DATETIME | False |  |

## compression_experiments

| 필드 | 형식 | NULL | 관계 |
|---|---|---|---|
| job_id | VARCHAR(32) | False | jobs.id |
| config | JSON | False |  |
| owner | VARCHAR(128) | False |  |
| mode | VARCHAR(40) | False |  |
| id | VARCHAR(32) | False |  |
| created_at | DATETIME | False |  |
| updated_at | DATETIME | False |  |

## context_experiments

| 필드 | 형식 | NULL | 관계 |
|---|---|---|---|
| job_id | VARCHAR(32) | False | jobs.id |
| config | JSON | False |  |
| result | JSON | False |  |
| owner | VARCHAR(128) | False |  |
| mode | VARCHAR(40) | False |  |
| id | VARCHAR(32) | False |  |
| created_at | DATETIME | False |  |
| updated_at | DATETIME | False |  |

## distillation_jobs

| 필드 | 형식 | NULL | 관계 |
|---|---|---|---|
| job_id | VARCHAR(32) | True | jobs.id |
| teacher_id | VARCHAR(32) | True | models.id |
| student_id | VARCHAR(32) | True | models.id |
| status | VARCHAR(32) | False |  |
| config | JSON | False |  |
| result | JSON | False |  |
| owner | VARCHAR(128) | False |  |
| mode | VARCHAR(40) | False |  |
| id | VARCHAR(32) | False |  |
| created_at | DATETIME | False |  |
| updated_at | DATETIME | False |  |

## document_chunks

| 필드 | 형식 | NULL | 관계 |
|---|---|---|---|
| document_id | VARCHAR(32) | False | documents.id |
| page | INTEGER | False |  |
| text | VARCHAR | False |  |
| id | VARCHAR(32) | False |  |
| created_at | DATETIME | False |  |
| updated_at | DATETIME | False |  |

## drift_observations

| 필드 | 형식 | NULL | 관계 |
|---|---|---|---|
| baseline_id | VARCHAR(32) | False | drift_baselines.id |
| result | JSON | False |  |
| owner | VARCHAR(128) | False |  |
| mode | VARCHAR(40) | False |  |
| id | VARCHAR(32) | False |  |
| created_at | DATETIME | False |  |
| updated_at | DATETIME | False |  |

## engine_metrics

| 필드 | 형식 | NULL | 관계 |
|---|---|---|---|
| engine_id | VARCHAR(32) | False | inference_engines.id |
| data | JSON | False |  |
| owner | VARCHAR(128) | False |  |
| mode | VARCHAR(40) | False |  |
| id | VARCHAR(32) | False |  |
| created_at | DATETIME | False |  |
| updated_at | DATETIME | False |  |

## engine_requests

| 필드 | 형식 | NULL | 관계 |
|---|---|---|---|
| engine_id | VARCHAR(32) | False | inference_engines.id |
| state | VARCHAR(32) | False |  |
| config | JSON | False |  |
| summary | JSON | False |  |
| sensitive | INTEGER | False |  |
| owner | VARCHAR(128) | False |  |
| mode | VARCHAR(40) | False |  |
| id | VARCHAR(32) | False |  |
| created_at | DATETIME | False |  |
| updated_at | DATETIME | False |  |

## experiment_manifests

| 필드 | 형식 | NULL | 관계 |
|---|---|---|---|
| research_id | VARCHAR(32) | True | research_experiments.id |
| job_id | VARCHAR(32) | True | jobs.id |
| data | JSON | False |  |
| owner | VARCHAR(128) | False |  |
| mode | VARCHAR(40) | False |  |
| id | VARCHAR(32) | False |  |
| created_at | DATETIME | False |  |
| updated_at | DATETIME | False |  |

## feedback_reviews

| 필드 | 형식 | NULL | 관계 |
|---|---|---|---|
| feedback_id | VARCHAR(32) | False | user_feedback.id |
| reviewer | VARCHAR(128) | False |  |
| decision | VARCHAR(32) | False |  |
| detail | JSON | False |  |
| id | VARCHAR(32) | False |  |
| created_at | DATETIME | False |  |
| updated_at | DATETIME | False |  |

## golden_test_cases

| 필드 | 형식 | NULL | 관계 |
|---|---|---|---|
| dataset_id | VARCHAR(32) | False | golden_datasets.id |
| data | JSON | False |  |
| id | VARCHAR(32) | False |  |
| created_at | DATETIME | False |  |
| updated_at | DATETIME | False |  |

## gpu_reservations

| 필드 | 형식 | NULL | 관계 |
|---|---|---|---|
| resource_key | VARCHAR(128) | True |  |
| gpu_id | VARCHAR(128) | False |  |
| job_id | VARCHAR(32) | True | jobs.id |
| lease | VARCHAR(64) | True |  |
| kind | VARCHAR(16) | False |  |
| total_bytes | BIGINT | False |  |
| used_bytes | BIGINT | False |  |
| version | INTEGER | False |  |
| expires_at | FLOAT | False |  |
| mode | VARCHAR(32) | False |  |
| state | VARCHAR(32) | False |  |
| id | VARCHAR(32) | False |  |
| created_at | DATETIME | False |  |
| updated_at | DATETIME | False |  |

## incident_analysis

| 필드 | 형식 | NULL | 관계 |
|---|---|---|---|
| incident_id | VARCHAR(32) | False | system_incidents.id |
| data | JSON | False |  |
| id | VARCHAR(32) | False |  |
| created_at | DATETIME | False |  |
| updated_at | DATETIME | False |  |

## memory_incidents

| 필드 | 형식 | NULL | 관계 |
|---|---|---|---|
| job_id | VARCHAR(32) | False | jobs.id |
| summary | JSON | False |  |
| owner | VARCHAR(128) | False |  |
| mode | VARCHAR(40) | False |  |
| id | VARCHAR(32) | False |  |
| created_at | DATETIME | False |  |
| updated_at | DATETIME | False |  |

## memory_snapshots

| 필드 | 형식 | NULL | 관계 |
|---|---|---|---|
| job_id | VARCHAR(32) | False | jobs.id |
| data | JSON | False |  |
| owner | VARCHAR(128) | False |  |
| mode | VARCHAR(40) | False |  |
| id | VARCHAR(32) | False |  |
| created_at | DATETIME | False |  |
| updated_at | DATETIME | False |  |

## model_versions

| 필드 | 형식 | NULL | 관계 |
|---|---|---|---|
| model_id | VARCHAR(32) | False | models.id |
| revision | VARCHAR(128) | False |  |
| manifest | JSON | False |  |
| id | VARCHAR(32) | False |  |
| created_at | DATETIME | False |  |
| updated_at | DATETIME | False |  |

## multimodal_documents

| 필드 | 형식 | NULL | 관계 |
|---|---|---|---|
| document_id | VARCHAR(32) | True | documents.id |
| manifest | JSON | False |  |
| owner | VARCHAR(128) | False |  |
| mode | VARCHAR(40) | False |  |
| id | VARCHAR(32) | False |  |
| created_at | DATETIME | False |  |
| updated_at | DATETIME | False |  |

## optimization_jobs

| 필드 | 형식 | NULL | 관계 |
|---|---|---|---|
| job_id | VARCHAR(32) | True | jobs.id |
| budget | JSON | False |  |
| status | VARCHAR(32) | False |  |
| result | JSON | False |  |
| owner | VARCHAR(128) | False |  |
| mode | VARCHAR(40) | False |  |
| id | VARCHAR(32) | False |  |
| created_at | DATETIME | False |  |
| updated_at | DATETIME | False |  |

## preference_datasets

| 필드 | 형식 | NULL | 관계 |
|---|---|---|---|
| dataset_id | VARCHAR(32) | True | datasets.id |
| data | JSON | False |  |
| owner | VARCHAR(128) | False |  |
| mode | VARCHAR(40) | False |  |
| id | VARCHAR(32) | False |  |
| created_at | DATETIME | False |  |
| updated_at | DATETIME | False |  |

## profiler_runs

| 필드 | 형식 | NULL | 관계 |
|---|---|---|---|
| job_id | VARCHAR(32) | True | jobs.id |
| result | JSON | False |  |
| owner | VARCHAR(128) | False |  |
| mode | VARCHAR(40) | False |  |
| id | VARCHAR(32) | False |  |
| created_at | DATETIME | False |  |
| updated_at | DATETIME | False |  |

## prompt_versions

| 필드 | 형식 | NULL | 관계 |
|---|---|---|---|
| template_id | VARCHAR(32) | False | prompt_templates.id |
| version | INTEGER | False |  |
| content | VARCHAR(16000) | False |  |
| variables | JSON | False |  |
| id | VARCHAR(32) | False |  |
| created_at | DATETIME | False |  |
| updated_at | DATETIME | False |  |

## regression_checks

| 필드 | 형식 | NULL | 관계 |
|---|---|---|---|
| baseline_id | VARCHAR(32) | False | performance_baselines.id |
| data | JSON | False |  |
| owner | VARCHAR(128) | False |  |
| mode | VARCHAR(40) | False |  |
| id | VARCHAR(32) | False |  |
| created_at | DATETIME | False |  |
| updated_at | DATETIME | False |  |

## regression_runs

| 필드 | 형식 | NULL | 관계 |
|---|---|---|---|
| dataset_id | VARCHAR(32) | False | golden_datasets.id |
| job_id | VARCHAR(32) | False | jobs.id |
| summary | JSON | False |  |
| owner | VARCHAR(128) | False |  |
| mode | VARCHAR(40) | False |  |
| id | VARCHAR(32) | False |  |
| created_at | DATETIME | False |  |
| updated_at | DATETIME | False |  |

## replay_runs

| 필드 | 형식 | NULL | 관계 |
|---|---|---|---|
| job_id | VARCHAR(32) | False | jobs.id |
| workload_id | VARCHAR(32) | False | replay_workloads.id |
| summary | JSON | False |  |
| owner | VARCHAR(128) | False |  |
| mode | VARCHAR(40) | False |  |
| id | VARCHAR(32) | False |  |
| created_at | DATETIME | False |  |
| updated_at | DATETIME | False |  |

## retraining_executions

| 필드 | 형식 | NULL | 관계 |
|---|---|---|---|
| pipeline_id | VARCHAR(32) | False | retraining_pipelines.id |
| job_id | VARCHAR(32) | False | jobs.id |
| stages | JSON | False |  |
| status | VARCHAR(32) | False |  |
| owner | VARCHAR(128) | False |  |
| mode | VARCHAR(40) | False |  |
| id | VARCHAR(32) | False |  |
| created_at | DATETIME | False |  |
| updated_at | DATETIME | False |  |

## reward_metrics

| 필드 | 형식 | NULL | 관계 |
|---|---|---|---|
| job_id | VARCHAR(32) | True | jobs.id |
| step | INTEGER | False |  |
| data | JSON | False |  |
| owner | VARCHAR(128) | False |  |
| mode | VARCHAR(40) | False |  |
| id | VARCHAR(32) | False |  |
| created_at | DATETIME | False |  |
| updated_at | DATETIME | False |  |

## routing_decisions

| 필드 | 형식 | NULL | 관계 |
|---|---|---|---|
| policy_id | VARCHAR(32) | True | routing_policies.id |
| result | JSON | False |  |
| owner | VARCHAR(128) | False |  |
| mode | VARCHAR(40) | False |  |
| id | VARCHAR(32) | False |  |
| created_at | DATETIME | False |  |
| updated_at | DATETIME | False |  |

## scheduler_events

| 필드 | 형식 | NULL | 관계 |
|---|---|---|---|
| job_id | VARCHAR(32) | False | jobs.id |
| event | VARCHAR(64) | False |  |
| detail | JSON | False |  |
| id | VARCHAR(32) | False |  |
| created_at | DATETIME | False |  |
| updated_at | DATETIME | False |  |

## scheduler_jobs

| 필드 | 형식 | NULL | 관계 |
|---|---|---|---|
| job_id | VARCHAR(32) | False | jobs.id |
| priority | INTEGER | False |  |
| memory_bytes | BIGINT | False |  |
| estimated_seconds | FLOAT | False |  |
| deadline | FLOAT | True |  |
| attempts | INTEGER | False |  |
| max_retries | INTEGER | False |  |
| worker | VARCHAR(128) | True |  |
| heartbeat | FLOAT | False |  |
| lease | VARCHAR(64) | True |  |
| id | VARCHAR(32) | False |  |
| created_at | DATETIME | False |  |
| updated_at | DATETIME | False |  |

## source_dependencies

| 필드 | 형식 | NULL | 관계 |
|---|---|---|---|
| repository_id | VARCHAR(32) | False | source_repositories.id |
| data | JSON | False |  |
| id | VARCHAR(32) | False |  |
| created_at | DATETIME | False |  |
| updated_at | DATETIME | False |  |

## source_symbols

| 필드 | 형식 | NULL | 관계 |
|---|---|---|---|
| repository_id | VARCHAR(32) | False | source_repositories.id |
| file_path | VARCHAR(1000) | False |  |
| name | VARCHAR(256) | False |  |
| line | INTEGER | False |  |
| data | JSON | False |  |
| id | VARCHAR(32) | False |  |
| created_at | DATETIME | False |  |
| updated_at | DATETIME | False |  |

## transformer_experiments

| 필드 | 형식 | NULL | 관계 |
|---|---|---|---|
| job_id | VARCHAR(32) | False | jobs.id |
| config_id | VARCHAR(32) | False | custom_model_configs.id |
| result | JSON | False |  |
| owner | VARCHAR(128) | False |  |
| mode | VARCHAR(40) | False |  |
| id | VARCHAR(32) | False |  |
| created_at | DATETIME | False |  |
| updated_at | DATETIME | False |  |

## compression_results

| 필드 | 형식 | NULL | 관계 |
|---|---|---|---|
| experiment_id | VARCHAR(32) | False | compression_experiments.id |
| data | JSON | False |  |
| id | VARCHAR(32) | False |  |
| created_at | DATETIME | False |  |
| updated_at | DATETIME | False |  |

## deployment_strategies

| 필드 | 형식 | NULL | 관계 |
|---|---|---|---|
| model_id | VARCHAR(32) | False | models.id |
| previous_version_id | VARCHAR(32) | True | model_versions.id |
| candidate_version_id | VARCHAR(32) | False | model_versions.id |
| strategy | VARCHAR(32) | False |  |
| state | VARCHAR(32) | False |  |
| limits | JSON | False |  |
| evidence | JSON | False |  |
| generation | INTEGER | False |  |
| owner | VARCHAR(128) | False |  |
| mode | VARCHAR(40) | False |  |
| id | VARCHAR(32) | False |  |
| created_at | DATETIME | False |  |
| updated_at | DATETIME | False |  |

## extraction_results

| 필드 | 형식 | NULL | 관계 |
|---|---|---|---|
| document_id | VARCHAR(32) | False | multimodal_documents.id |
| data | JSON | False |  |
| owner | VARCHAR(128) | False |  |
| mode | VARCHAR(40) | False |  |
| id | VARCHAR(32) | False |  |
| created_at | DATETIME | False |  |
| updated_at | DATETIME | False |  |

## model_deployments

| 필드 | 형식 | NULL | 관계 |
|---|---|---|---|
| model_id | VARCHAR(32) | False | models.id |
| version_id | VARCHAR(32) | False | model_versions.id |
| status | VARCHAR(32) | False |  |
| id | VARCHAR(32) | False |  |
| created_at | DATETIME | False |  |
| updated_at | DATETIME | False |  |

## optimization_trials

| 필드 | 형식 | NULL | 관계 |
|---|---|---|---|
| optimization_id | VARCHAR(32) | False | optimization_jobs.id |
| number | INTEGER | False |  |
| config | JSON | False |  |
| result | JSON | False |  |
| id | VARCHAR(32) | False |  |
| created_at | DATETIME | False |  |
| updated_at | DATETIME | False |  |

## profiler_operators

| 필드 | 형식 | NULL | 관계 |
|---|---|---|---|
| run_id | VARCHAR(32) | False | profiler_runs.id |
| name | VARCHAR(256) | False |  |
| data | JSON | False |  |
| id | VARCHAR(32) | False |  |
| created_at | DATETIME | False |  |
| updated_at | DATETIME | False |  |

## regression_results

| 필드 | 형식 | NULL | 관계 |
|---|---|---|---|
| run_id | VARCHAR(32) | False | regression_runs.id |
| case_id | VARCHAR(32) | False | golden_test_cases.id |
| result | JSON | False |  |
| id | VARCHAR(32) | False |  |
| created_at | DATETIME | False |  |
| updated_at | DATETIME | False |  |

## replay_results

| 필드 | 형식 | NULL | 관계 |
|---|---|---|---|
| run_id | VARCHAR(32) | False | replay_runs.id |
| data | JSON | False |  |
| id | VARCHAR(32) | False |  |
| created_at | DATETIME | False |  |
| updated_at | DATETIME | False |  |

## technical_reports

| 필드 | 형식 | NULL | 관계 |
|---|---|---|---|
| experiment_id | VARCHAR(32) | False | experiment_manifests.id |
| format | VARCHAR(16) | False |  |
| artifact_path | VARCHAR(1000) | False |  |
| manifest | JSON | False |  |
| owner | VARCHAR(128) | False |  |
| mode | VARCHAR(40) | False |  |
| id | VARCHAR(32) | False |  |
| created_at | DATETIME | False |  |
| updated_at | DATETIME | False |  |

## token_events

| 필드 | 형식 | NULL | 관계 |
|---|---|---|---|
| request_id | VARCHAR(32) | False | engine_requests.id |
| sequence | INTEGER | False |  |
| data | JSON | False |  |
| id | VARCHAR(32) | False |  |
| created_at | DATETIME | False |  |
| updated_at | DATETIME | False |  |

## deployment_events

| 필드 | 형식 | NULL | 관계 |
|---|---|---|---|
| strategy_id | VARCHAR(32) | False | deployment_strategies.id |
| event | VARCHAR(64) | False |  |
| detail | JSON | False |  |
| id | VARCHAR(32) | False |  |
| created_at | DATETIME | False |  |
| updated_at | DATETIME | False |  |
