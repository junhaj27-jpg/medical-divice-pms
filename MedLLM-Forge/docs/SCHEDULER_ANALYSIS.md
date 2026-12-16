# Scheduler 분석

상태: 부분 구현. Inspector는 노출된 running/waiting request gauge를 수집할 수 있으나 token scheduler의 실제 실행 목록이나 batch 내부 구조를 추정으로 채우지 않습니다.

prefill과 decode의 자원 특성, max_num_seqs, max_num_batched_tokens, max_model_len은 서로 영향을 줍니다. chunked prefill을 사용할 수 없는 구성에서는 batched token budget이 model context를 처리할 수 있어야 한다는 검사를 적용합니다. GPU별 지원과 실제 vLLM version flag가 일치해야 trial을 시작합니다.

관측 불가능한 batch size 변화, token-generation timeline, request별 prefill/decode 시간은 null/미지원입니다. 정확한 per-request tracing을 추가하려면 해당 버전의 공식 tracing·request metric 지원 여부와 exporter를 확인해야 합니다. upstream을 덮어쓰거나 monkey-patch하지 않습니다.
