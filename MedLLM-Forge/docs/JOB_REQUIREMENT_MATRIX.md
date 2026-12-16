# 채용 요구 역량과 구현 근거

조회일 2026-12-14. 특정 공고의 모든 자격 요건을 충족한다는 주장이 아니라, 공개 공고에서 확인한 기술 영역과 현재 증거를 연결합니다.

출처: [OpenAI Model Inference](https://jobs.ashbyhq.com/openai/83b6755d-7785-4186-9050-5ef3ad127941), [Compute Infrastructure](https://openai.com/careers/software-engineer-compute-infrastructure-san-francisco/), [Inference Services Multicloud](https://openai.com/careers/software-engineer-inference-services-multicloud-san-francisco/). 공고는 변경·종료될 수 있습니다. 근무 조건·보상·합격 적합성은 평가하지 않았습니다.

| 공고의 기술 영역 | 실제 코드 | 테스트 / 결과 | 상태 |
|---|---|---|---|
| PyTorch·GPU software stack | memory_estimator, profiler, distributed_launcher | 정확한 KV 계산·CPU profiler·GPU SKIPPED | 부분 구현 / GPU 환경 필요 |
| inference hardware utilization | hardware_detector, auto_tuner, gpu_trial | 실제 CPU process trial, GPU 미실행 | 부분 구현 / GPU 환경 필요 |
| observability / production debugging | tracing.py, incidents.py | Trace ID·owner 격리·redaction tests | 실행 검증 완료(로컬 범위) |
| scheduling / workload profiling | config_optimizer, profiler | search bounds / operator trace | 부분 구현 |
| distributed systems / reliability | job_queue, deployment.py | 중복 배달 방지·상태 rollback·migration 보존 | 실행 검증 완료(정책/로컬 범위) |
| production multi-cloud operations | 운영 controller / cloud executor | 유료 GPU/클라우드 실행 없음 | 미구현 |
| infrastructure tooling / developer experience | Typer CLI, React V2 lab | CLI help/report, Frontend build, Playwright | 실행 검증 완료 |
| networking/RDMA/NCCL/Kubernetes | 실제 GPU/cluster components | 문서와 launcher 일부, cluster 측정 없음 | GPU 환경 필요 / 미구현 |

실행 결과는 EXPERIMENT_RESULTS.md와 V2_TEST_REPORT.md를 확인합니다. 학습/정책 코드 존재를 대규모 production 운영 경험과 동일시하지 않습니다.
