# V2 개발 시작 시점의 기존 구현

기준 커밋 f39ad368, 2026-12-14. 기존 8개 테이블(models/model_versions/model_deployments/jobs/datasets/documents/document_chunks/audit_logs), FastAPI 0.168/Pydantic V2, React 19/Vite, CPU Transformers 단일 엔진과 vLLM HTTP proxy가 있습니다. 기존 11개 UI 메뉴와 API는 유지합니다.

학습은 기존 TRL/PEFT SFT/LoRA/DPO/GRPO 진입점과 체크포인트 경로를 재사용합니다. RAG는 실제 BM25와 owner ACL이며 Qdrant는 별도 모듈입니다. registry deployment API는 기존 501이므로 V2에서 전략 검증/승격/rollback 상태 모델을 추가하되 운영 실행과 구분합니다.

환경: Windows 11, Python 3.12.16, Torch 2.6 CPU build, Intel Iris Xe. CUDA와 설치된 vLLM 없음, Docker 없음. GPU 최적화/분산 추론을 실제 성공으로 표시할 수 없습니다. vLLM 고정 목표는 0.8.5.post1이지만 로컬 설치 소스 분석은 BLOCKED입니다. 원격 고정 태그와 공식 메트릭 자료는 출처로 구분합니다.

기존 무작위 tiny Qwen2는 scripts/offline_model_smoke.py에 명시된 신경망 fixture입니다. mock inference 응답은 없습니다. 합성 RA/QA JSONL 1,000건과 fixture 실험 보고서가 존재하며 pretrained Qwen 품질을 대표하지 않습니다. GPU 사용률과 학습 그래프는 미측정 상태를 표시합니다. 일부 agent는 결정적 bookkeeping 노드로 전문 LLM 분석은 미완료입니다.

발견한 문제: 0001 migration이 최신 Base.metadata에 의존, 현재 DB를 create_all로 bootstrap, router/deployment lifecycle 부재, 고정 trace/cost 모델 없음. 0001은 기존 8개 테이블의 정의로 동작을 제한하고 0002는 새 20개 테이블만 추가합니다. SQLite 실제 파일의 기존 레코드를 보존하는 upgrade/downgrade 회귀 테스트를 추가합니다. 최초 회귀 테스트 결과와 V2 최종 결과는 V2_TEST_REPORT.md에 기록합니다.
