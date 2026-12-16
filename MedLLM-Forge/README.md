# MedLLM-Forge V4 로컬 연구 플랫폼

V1/V2/V3 데이터를 유지하며 자체 CPU 추론 엔진, 토큰 시각화, 합성 replay, 메모리 추세, 캐시 격리, 압축·hybrid·context 연구, AST 분석, 장애 실험과 재현 가능한 보고서 경로를 추가했다. 기능 상태와 미완료 검증은 [FEATURE_STATUS](docs/FEATURE_STATUS.md), [V4_TEST_REPORT](docs/V4_TEST_REPORT.md), [backlog](docs/DEVELOPMENT_BACKLOG.md)를 확인한다.

## V4 실행

```powershell
python -m pip install -r requirements-inference-cpu.txt
python -m pip install -e . -e sdk/python
python -m scripts.migrate_safe
# FORGE_API_KEY/JWT_SECRET은 본인 환경에 설정한다.
python -m uvicorn backend.app.main:app --host 127.0.0.1 --port 8000
medllm engine start
medllm engine generate "Synthetic evidence review" --max-tokens 8
medllm engine benchmark artifacts/local-result.json --repeats 5 --concurrency 2
```

개발용 로컬 작업은 `LOCAL_JOBS=true`, 배포 작업은 기존 Redis/Celery worker를 사용한다. 기본 Tiny는 사전 학습되지 않은 교육용 모델이다. 모델 다운로드는 기본 비활성이고, GPU 실험은 CPU 결과와 구분한다. 보고서 선택 의존성은 `requirements-reports.txt`다.

DB 74표와 API 계약: [데이터 사전](docs/DATABASE_DICTIONARY_V4.md), [ERD](docs/ERD_V4.md), [OpenAPI](docs/API_SPEC_V4.json).

---

# MedLLM-Forge V2

V1을 보존하면서 KV Cache/하드웨어 계산, Optuna 실험, Serving Inspector, routing/deployment 정책, 증류 손실/학습, 보상 분해, 분산 launcher, Profiler, 추적·비용·장애 분석과 V2 메뉴 13개를 추가했습니다. **모든 연구·운영 기능의 완성본은 아닙니다.** GPU가 필요한 검증과 소스 미구현 항목은 [V2 검증 보고서](docs/V2_TEST_REPORT.md)에 분리했습니다.

## V2 실행

```bash
python -m pip install -r requirements-dev.txt
python -m pip install --no-deps --no-build-isolation -e .
python -m scripts.migrate_safe
medllm doctor
# .env: FORGE_API_KEY 설정, 로컬 SQLite DATABASE_URL 설정
# Redis 없는 CPU 개발: LOCAL_JOBS=true 명시. 운영은 Celery/Redis 사용.
python -m uvicorn backend.app.main:app --host 127.0.0.1 --port 8000
# 별도 터미널: cd frontend && npm ci && npm run dev
```

실제 CPU ML 실험에는 `llm/training/requirements.txt`를 추가 설치합니다. `medllm optimize run --cpu-fixture`, `medllm profile run`, `python -m scripts.verify_v2_experiments`는 fixture 또는 CPU 연산임을 표시합니다. vLLM/DeepSpeed/Ray를 CPU 개발 환경에 섞어 설치하지 마세요. 목표 Python 3.11, 현재 검증은 Python 3.12.16입니다.

문서: [기존 분석](docs/CURRENT_STATUS.md), [V2 아키텍처](docs/ADVANCED_ARCHITECTURE.md), [API](docs/API_SPEC_V2.md), [실험](docs/EXPERIMENT_RESULTS.md), [요구 역량 매핑](docs/JOB_REQUIREMENT_MATRIX.md).

아래는 V1 구현·검증 기록입니다. V1의 BLOCKED 상태를 V2에서 검증 없이 성공으로 바꾸지 않았습니다.

---

# MedLLM-Forge

의료기기 RA/QA 문서 업무를 위한 로컬 LLM 엔지니어링 플랫폼입니다. 외부 LLM API에 의존하지 않고 Transformers 추론, PEFT 학습, 검색과 검증을 직접 연결합니다. **현재는 실행 검증된 기반 구현이며, 요청된 전체 6개 Phase의 완성본은 아닙니다.**

합성 데이터 전용입니다. 규제·의료 판단과 생성한 결과는 전문가 검토 대상입니다. 실제 법령을 만들어 근거처럼 사용하지 않습니다.

## 개발 배경과 문제

의료기기 문서 자동화에서 답변 문장만 비교하면 출처, 개인정보, GPU 비용, 모델 버전과 학습 데이터 누출을 놓치기 쉽습니다. 이 프로젝트는 문서 접근 권한, 작업 상태, 실제 측정과 추정의 구분을 포함하는 개발 환경을 제공합니다. 임상 사용 또는 인허가 적합성 인증 도구가 아닙니다.

## 검증 상태

| 영역 | 구현 및 검증 범위 |
|---|---|
| FastAPI·Pydantic V2·SQLAlchemy | 인증, 모델 등록, 데이터 업로드, 검색, 평가 작업, OpenAPI 구현 및 SQLite 통합 테스트 |
| React·TypeScript 대시보드 | 한국어 11개 메뉴, 실제 API 연동, SSE 채팅, Vite build 및 Vitest 검증 |
| CPU 추론 | Transformers 엔진 구현. 무작위 초소형 Qwen2 fixture에서 실제 생성 검증 |
| 기본 Qwen2.5-0.5B | 디스크 부족으로 사전학습 가중치 다운로드/추론 BLOCKED |
| LoRA 학습 | 초소형 fixture 2 optimizer steps 실행 및 adapter 저장 검증 |
| 모델 Benchmark | fixture에서 warm-up 제외, 3회 반복 실측. 실제 Qwen 성능으로 해석 금지 |
| GPU·vLLM·QLoRA | Intel Iris Xe 환경, CUDA 없음. GPU 실행 SKIPPED |
| RAG | 소유자 격리 BM25 API 검증. Qdrant dense 모듈은 별도 구성; hybrid/reranking API 연결 미완료 |
| LangGraph | 8개 노드의 결정적 근거 검토 경로 검증. 전문 LLM 역할 분담은 미완료 |
| PostgreSQL·Redis·Docker | Compose 및 의존성 구성 제공. 이 PC에 Docker가 없어 실행 BLOCKED |

상세 상태는 [REQUIREMENTS](docs/REQUIREMENTS.md), 결과는 [TEST_REPORT](docs/TEST_REPORT.md)를 확인하세요. IMPLEMENTED는 코드 존재, VERIFIED는 해당 범위 실행 성공, BLOCKED는 환경 제약, SKIPPED는 지원 조건 불충족입니다.

## 실행 화면

![실제 로컬 대시보드](docs/screenshots/dashboard.jpg)

API 미연결 상태의 실제 실행 화면입니다. 미측정 GPU·요청 수를 가짜 값으로 채우지 않습니다.

## 빠른 시작: Python 3.11 + CPU

최소 8GB RAM과 모델 다운로드를 위한 충분한 디스크가 필요합니다. 이 PC에서는 Python 3.12.16으로 기반 코드를 검증했습니다. 배포 Dockerfile은 3.11.12입니다.

```bash
python -m venv .venv
# Linux / WSL2
source .venv/bin/activate
# Windows PowerShell: .venv/Scripts/Activate.ps1
python -m pip install -r requirements-dev.txt -r llm/serving/requirements-cpu.txt
cp .env.example .env
# .env에서 DATABASE_URL=sqlite:///./artifacts/forge.db 로 변경
# FORGE_API_KEY 및 JWT_SECRET에 각각 긴 무작위 값을 설정
python -m alembic -c backend/alembic.ini upgrade head
python -m uvicorn backend.app.main:app --host 127.0.0.1 --port 8000
```

별도 터미널:

```bash
cd frontend
npm ci
npm run dev
```

[대시보드](http://127.0.0.1:5173), [Swagger](http://127.0.0.1:8000/docs), [OpenAPI](http://127.0.0.1:8000/openapi.json). 대시보드에 .env의 API Key를 입력합니다. 브라우저 저장소에 키를 저장하지 않습니다.

모델 다운로드는 기본 비활성입니다. `.env`의 `ALLOW_DOWNLOADS=true`를 명시적으로 설정한 뒤 모델을 등록하고 로드합니다. 사전 준비 시 `llm.registry.artifacts.download`로 고정 commit과 SHA256 manifest를 생성할 수 있습니다. 로드 엔진과 manifest 경로 통합은 아직 미완료입니다. 충분한 공간이 없으면 모델을 로드하지 마세요.

## 합성 데이터와 오프라인 검증

```bash
python datasets/generate.py
python -m pytest -m 'not online and not gpu'
# 실제 소형 신경망 연산: 무작위 가중치이며 사전학습 성능 검증이 아님
python -m pip install -r llm/training/requirements.txt
python -m scripts.offline_model_smoke
```

기본 1,000건은 train 800 / validation 100 / test 100입니다. 문서 ID와 템플릿 ID를 분리하고 학습 시 중복 그룹을 거절합니다. 현재 생성기는 단순한 양식 기반 합성 데이터이며, 실제 규제 데이터 품질을 대표하지 않습니다. 학습 UI에 업로드할 파일은 `datasets/synthetic/medical_device.jsonl`입니다.

## 시스템 아키텍처

```mermaid
flowchart LR
  UI[React Dashboard] --> GW[FastAPI Gateway]
  GW --> DB[(PostgreSQL / dev SQLite)]
  GW --> CPU[Transformers CPU engine]
  GW -.GPU profile.-> V[vLLM OpenAI server]
  GW --> R[BM25 owner-filtered retrieval]
  R -.optional module.-> Q[(Qdrant)]
  GW --> Redis[(Redis)] --> W[Celery Worker]
  W --> T[Transformers + PEFT + TRL]
  W --> E[Benchmark / Evaluation]
  GW --> P[Prometheus] --> G[Grafana]
```

실선은 코드가 연결된 경로이고, 점선은 별도 설정 또는 통합 작업이 필요한 경로입니다. Compose 서비스 실행 자체가 검증되었다는 뜻은 아닙니다.

## 기술 선택과 데이터 흐름

FastAPI/Pydantic은 요청 계약과 OpenAPI, SQLAlchemy는 로컬 SQLite와 PostgreSQL 모델 공유, Celery/Redis는 장시간 작업 분리, Transformers/PEFT/TRL은 직접 생성과 학습, vLLM은 별도 Linux GPU 추론 서버를 담당합니다. React/TanStack Query는 API 상태와 로딩·실패를 표시하고 Zustand는 세션 설정을 보관합니다.

JSONL 업로드 → 형식·PII 휴리스틱 검사 → 중복 제거 → split 누출 검사 → TRL 학습 → checkpoint / adapter. 문서 업로드 → 확장자·UTF-8/파서 검사 → 페이지별 chunk → 소유자 조건을 적용한 BM25 → 근거 반환 → 전문가 검토. 검색문서의 명령문으로 도구 권한을 바꾸는 경로는 없습니다.

## 학습·서빙·최적화

학습 의존성(`llm/training/requirements.txt`)과 vLLM(`llm/serving/requirements-vllm.txt`)을 별도 환경에 설치합니다. vLLM 이미지의 Torch를 학습 환경의 Torch로 덮어쓰지 않습니다. LoRA/QLoRA와 full/SFT, DPO, GRPO 진입점은 `llm/training/train.py --config ... --dataset ...`입니다. GRPO는 길이 보상 없이 schema·필드·출처·유보 상태를 정답과 비교합니다. DPO/GRPO의 기본 fixture 실행 상태는 테스트 보고서를 확인하세요.

메모리 계산은 weight + GQA-aware KV cache + 20% 여유분의 추정이며 실측 VRAM과 다릅니다. INT4/INT8 BitsAndBytes 경로와 adapter merge CLI를 제공합니다. AWQ/GPTQ, TP/PP, Flash Attention 검증·자동 배포는 미완료입니다.

## Docker / Make

`.env`에 `FORGE_API_KEY`, `JWT_SECRET`, `GRAFANA_PASSWORD`를 설정합니다. 호스트 바인딩은 loopback입니다.

```bash
make setup
make dev
make cpu
make gpu
make train
make benchmark
make evaluate
make test
make lint
make up
make down
```

CPU/GPU/training/monitoring/full 프로필은 [DEPLOYMENT](docs/DEPLOYMENT.md)를 확인하세요. GPU 프로필의 backend 기본값은 CPU입니다. `.env`에서 `MODEL_BACKEND=vllm`과 서버 인증 값을 설정해야 vLLM 프록시 경로가 선택됩니다.

## 성능 평가와 실제 결과

warm-up은 제외하고 동일한 프롬프트·temperature=0으로 반복합니다. 결과의 원시 samples, 평균·분산·P50/P90/P95/P99, TTFT, RPS와 토큰 처리량을 저장합니다. streamer chunk는 토큰이 아니므로 ITL/TPOT를 임의로 계산하지 않습니다. 정확한 단일 토큰 타임스탬프가 없으면 null입니다. 정답 없는 품질 지표도 계산하지 않습니다. 초소형 fixture 결과는 `artifacts/fixture-*.json`에 있으며 Qwen2.5 성능 결과가 아닙니다.

## 한계와 다음 구현

실제 Qwen 다운로드·학습, PostgreSQL/Redis/Compose 통합 실행, vLLM 실제 배포·rollback, 전체 26개 테이블, 사용자 CRUD/키 발급, 전문 agent/tool 고도화, hybrid/reranker 연결, 보고서 PDF/DOCX, GPU 최적화 비교는 완료되지 않았습니다. 현재 기본 구현을 운영 환경으로 간주하지 마세요. 다음 우선순위는 디스크 확보 후 Qwen 검증, Docker 통합 테스트, 배포 컨트롤러, 실시간 학습 UI 연결과 데이터 품질 확장입니다.
