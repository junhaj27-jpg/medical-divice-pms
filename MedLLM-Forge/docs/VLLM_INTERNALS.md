# vLLM 내부 구조와 관측 범위

상태: 부분 구현 / GPU 환경 필요. 현재 로컬에 vLLM이 설치되지 않아 **설치된 소스 분석은 BLOCKED**입니다. inspector의 installed_source는 실제 설치 경로·버전·해당 파일 SHA256만 반환하며 site-packages를 수정하지 않습니다. 아래 구조 설명은 고정 0.8.5 계열 upstream 참고 설명입니다.

request scheduling은 대기/실행 sequence와 token budget을 관리하고, prefill은 prompt 토큰을 처리하며 decode는 기존 KV를 재사용해 다음 토큰을 계산합니다. Continuous batching은 요청 도착/완료에 따라 실행 구성을 바꾸는 방식입니다. GPU worker/model executor는 실제 model 실행을 담당합니다. V0/V1 내부 모듈과 metric 이름은 버전에 따라 다르므로 경로가 없으면 임의로 생성하지 않습니다.

`GET /api/v2/serving/inspector`는 설정된 신뢰 endpoint `/metrics`를 읽고 vllm: / vllm_ samples를 parser로 반환합니다. 임의 URL을 요청 body로 받지 않습니다. running/waiting, cache usage, aggregate latency histogram 등이 **실제로 노출된 경우에만** 표시됩니다. prefill/decode별 요청 timeline과 block allocation은 aggregate Prometheus data로 복원할 수 없어 null입니다.

참고: [0.8.5 공식 메트릭](https://docs.vllm.ai/en/v0.8.5/serving/metrics.html), [고정 v0.8.5.post1 metrics 소스](https://github.com/vllm-project/vllm/blob/v0.8.5.post1/vllm/engine/metrics.py). 이 참고 소스와 로컬 설치 소스 확인을 혼동하지 않습니다.
