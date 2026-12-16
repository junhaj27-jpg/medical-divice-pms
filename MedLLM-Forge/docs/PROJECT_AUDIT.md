# 프로젝트 진단 — V4 시작점

V1·V2·V3 전체 구현 완료를 전제하지 않고 로컬 소스와 실행 결과를 확인했다. V3 변경은 로컬 Git 체크포인트로 보존했다. 원격 공개, 운영 DB 변경, 유료 GPU 사용은 하지 않았다.

## 실행 근거

- V3 최근 전체 실행: **85 passed / 4 skipped** (`artifacts/v3/pytest.xml`). 이후 추가한 adapter/model registration 코드는 V4에서 재검증해야 한다.
- 프런트엔드: 프로덕션 build, Vitest 2개, Playwright 5개 통과. 실제 loopback API와 연동한 화면 검사 포함.
- Tiny: 109,056개 파라미터, 합성 학습 문장 20단계 loss 5.528522 → 2.229506. 학습 corpus 지표이며 업무 정확도가 아니다.
- 로컬 API: 실제 checkpoint 생성·토큰 생성·prompt render·합성 CSV 추출 성공 (`artifacts/v3/live-api.json`).
- DB: V1 8표 → V2 28표 → V3 52표. V1/V2 행 유지 및 downgrade 테스트 포함. PostgreSQL 실서버 검증은 미실행.
- CUDA/vLLM 실행, Triton, Docker, 로컬 OCR/STT 모델: 이 환경에서 실행 불가 또는 의존성 없음. Helm lint/template는 통과했으며 클러스터 배포는 하지 않았다.

## 발견한 문제와 처리

| 문제 | 근거 | 처리 |
|---|---|---|
| 기존 batched prefill과 token iterator는 독립 추론 엔진이 아님 | `llm/serving/dynamic_batching.py`는 full context 재계산 | V4에서 Prefill/Decode/KV 상태 엔진 추가 |
| Byte tokenizer의 토큰별 decode는 한국어 문자를 깨뜨릴 수 있음 | UTF-8 다중 바이트 경계 | V4 incremental decoder + 테스트 |
| 학습 여부와 pretrained 표시를 혼동할 수 있음 | checkpoint는 소규모 자체 학습 | training_steps와 pretrained=false를 분리 |
| GPU 메모리 byte 필드에 PostgreSQL 32비트 Integer 사용 위험 | 2 GiB 초과 가능 | V3 신규 migration과 모델을 BigInteger로 수정 |
| 추론 provenance 필드를 vLLM에 그대로 전달할 위험 | V1 request.model_dump | 외부 transport 전송에서 해당 내부 필드 제외 |
| CSV table의 PII가 source text 마스킹을 우회할 수 있음 | tables 별도 JSON 경로 | table/text 모두 heuristic 마스킹 + API 테스트 |
| 고정 baseline histogram은 상수 분포 변화에 둔감 | 같은 bin에 몰릴 수 있음 | KS statistic도 경보 조건에 포함 |
| 테스트 임시 디렉터리/빌드 child process 권한 오류 | Windows sandbox PermissionError/EPERM | 승인된 로컬 검증 실행으로 재시험. 코드 실패와 구분 |

## 미완성·연결 상태

`frontend/src/V3Panel.tsx`의 일부 화면은 설명 패널이며 실행 기능 전체가 연결된 것은 아니다. Multi-LoRA는 직접 Mini Transformer 함수형 적용과 격리 테스트가 있으나 학습된 adapter import/evaluation은 미완료다. GPU scheduler는 기존 jobs에 메타데이터를 연결하며 simulation과 예약 CAS를 검증했으나 실제 GPU worker 운영 검증은 없다. 스캔 PDF rasterizer, VLM, 로컬 LLM 회의 요약, 완전한 재학습 운영 파이프라인은 미완료다.

V2의 실제 speculative executor, Ray 운영, production 배포, OTLP exporter도 구현 완료로 간주하지 않는다. 데이터·기능을 삭제하지 않고 backlog로 유지한다.

## 정적 검사 범위

`python -m scripts.project_audit`는 Python AST, TODO/FIXME, 미구현 표기, protocol mock 위치를 `artifacts/v4/project-audit.json`에 기록한다. `MockTransport`는 SDK 계약/SSE parser 테스트에만 사용하며 실제 추론 성능을 주장하지 않는다. 정적 import 관계만으로 사용되지 않는 코드를 확정하거나 삭제하지 않는다. 예제 입력의 모델 크기·목표 임계값·virtual GPU 용량은 실측 결과와 구분되어 있다.
