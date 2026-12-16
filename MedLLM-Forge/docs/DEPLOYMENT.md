# 실행 및 배포

## 로컬 Windows

Python 3.11과 Node 22를 설치한 환경에서 README의 가상환경/서버 명령을 사용합니다. PowerShell은 `Copy-Item .env.example .env`로 복사할 수 있습니다. Make가 없으면 Makefile의 명령을 직접 실행합니다. `.venv/Scripts/python.exe -m uvicorn ...`으로 활성화 없이 실행할 수 있습니다.

## Linux / WSL2

Docker Engine/Compose 또는 Docker Desktop WSL2 integration을 준비합니다. 이 작업에서는 시스템 WSL/Docker 설치나 재부팅을 하지 않았습니다. vLLM은 native Windows 지원 환경이 아니므로 Linux/WSL2 GPU 환경을 사용합니다. NVIDIA driver와 NVIDIA Container Toolkit은 해당 장비에서 별도 확인해야 합니다.

## Compose

```bash
cp .env.example .env
# 모든 placeholder secret 교체; GRAFANA_PASSWORD 추가
docker compose config
docker compose --profile cpu up --build
docker compose --profile training up --build
docker compose --profile gpu up --build
docker compose --profile monitoring up --build
docker compose --profile full up --build
```

base: frontend/backend/postgres/redis. cpu/gpu/full에는 qdrant, gpu/full에는 vllm, training/full에는 worker/mlflow, monitoring/full에는 prometheus/grafana가 추가됩니다. CPU profile만 켜면 장시간 학습 worker는 실행되지 않습니다. CPU+training을 함께 사용하려면 두 profile을 지정합니다.

Gateway·frontend·Grafana는 호스트 127.0.0.1에만 publish합니다. Postgres/Redis/Qdrant/vLLM/MLflow/Prometheus는 호스트 포트를 publish하지 않습니다. 단, Docker network 내부 서비스 인증까지 모두 강화된 구성은 아닙니다. 사용자 LAN 공개 전 TLS·각 서비스 인증·네트워크 분리가 필요합니다.

GPU profile에서도 backend는 CPU 기본값입니다. `.env`의 MODEL_BACKEND=vllm, VLLM_URL/VLLM_API_KEY가 backend environment로 전달되도록 Compose 구성을 확인하세요. 모델은 서버마다 독립적이며 자동 deployment controller는 없습니다.

DB migration은 production 시작 전 명시적으로 실행합니다. 현재 app lifespan의 create_all은 로컬 bootstrap을 위한 것이며 production migration의 대체가 아닙니다.

백업/복원 scripts는 제공하지만 Docker 부재로 검증하지 못했습니다. restore는 forge_restore_test 데이터베이스만 허용하며 운영 DB를 덮어쓰지 않습니다. restore 성공 뒤 테이블 count/checksum 및 FK를 검사하는 작업은 남아 있습니다.
