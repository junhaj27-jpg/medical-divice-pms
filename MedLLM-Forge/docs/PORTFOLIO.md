# 포트폴리오 설명

## 프로젝트 요약

의료기기 RA/QA 합성 문서로 로컬 LLM의 생성·학습·검색·측정을 연결하는 Python/React 엔지니어링 기반을 구현했습니다. 실제 구현 범위는 REQUIREMENTS에 공개하며, GPU 미보유와 디스크 부족 때문에 완료되지 않은 검증을 성공으로 표시하지 않습니다.

## 시연 가능한 흐름

1. 대시보드와 API health를 확인하고 관리자 key로 연결합니다.
2. 합성 JSONL 1,000건을 생성·업로드해 중복 및 PII 검사를 확인합니다.
3. 합성 CAPA 문서를 올려 소유자별 BM25 검색을 실행합니다.
4. random tiny Qwen2 fixture에서 실제 SSE 생성과 2-step LoRA adapter 저장을 보여 줍니다.
5. fixture benchmark의 warm-up 제외 samples와 측정 분산을 확인합니다.
6. CUDA가 없는 장비에서 GPU를 SKIPPED로 표시하고 미지원 deployment를 501로 거절합니다.

## 기술적 의사결정

- CPU/GPU·학습/서빙 의존성을 분리해 vLLM의 Torch 종속성을 격리했습니다.
- source owner 조건을 retrieval SQL 단계에 넣어 다른 사용자의 문서가 검색 후보에 들어오지 않도록 했습니다.
- streamer chunk를 token으로 가정하지 않아 ITL/TPOT를 잘못 보고하지 않습니다.
- model load 실패, queue 부재, 미측정 GPU를 실제 운영 상태와 구분합니다.
- template/document split ID 중복을 학습 시작 전 검사합니다.

## 입증 범위

API 테스트·Frontend build/test·browser 렌더링·random fixture 추론/학습은 실행했습니다. 사전학습 Qwen의 실제 업무 품질, GPU throughput, 실제 규제 적합성, 서비스 운영 수준 안정성은 입증하지 않았습니다. 이 구분을 포트폴리오 설명과 면접에서 유지해야 합니다.
