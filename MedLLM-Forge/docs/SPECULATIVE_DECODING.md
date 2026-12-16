# Speculative Decoding

상태: 부분 구현 / GPU 환경 필요. target/draft tokenizer fingerprint, vocabulary 크기, draft token 1..16과 version capability를 검사하는 validator를 제공합니다. tokenizer 크기만 같은 서로 다른 token-ID mapping은 호환되지 않습니다. 실제 speculative model 실행 adapter와 acceptance/rejected-token 수집은 미완료입니다.

0.8.5 공식 문서는 speculative_config를 통한 draft-model 구성과 pipeline parallel 제약을 설명합니다. 버전별 API가 다르므로 임의의 최신 설정을 적용하지 않습니다. 속도 향상이 항상 발생한다고 가정하지 않으며 검증·draft overhead를 포함한 동일 prompt/seed/생성 조건 비교가 필요합니다.

현재 결과: acceptance_rate=null, speedup=null, verification_time=null. 일반 decoding/Speculative/Prefix caching의 실제 GPU 비교는 실행하지 않았습니다. [고정 버전 공식 문서](https://docs.vllm.ai/en/v0.8.5/features/spec_decode.html)를 참조합니다.
