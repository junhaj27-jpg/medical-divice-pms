# LLM 서빙

기본 모델: `Qwen/Qwen2.5-0.5B-Instruct`, 모델 카드 라이선스 Apache-2.0. 모델 저장소 allowlist는 `schemas/contracts.py`에 있습니다. 다른 Qwen/Llama/Gemma/Mistral 모델은 라이선스와 접근권한 검토 후 allowlist 및 엔진 capability를 추가해야 합니다. 현재 모두 지원한다고 주장하지 않습니다.

CPU 엔진은 FP32, 최대 context 4096, 출력 512 상한입니다. temperature/top_p/top_k/repetition_penalty를 Pydantic으로 검증합니다. 한 번에 하나의 generate를 lock으로 보호하고 정지 event를 StoppingCriteria로 전달합니다. HTTP disconnect는 SSE를 종료합니다. Transformer 작업 스레드가 실제 종료하기 전 lock을 풀지 않습니다.

GPU vLLM 환경은 Linux/WSL2 별도 환경입니다. `vllm/vllm-openai:v0.8.5.post1`을 사용하며 해당 이미지의 Torch/CUDA 조합을 보존합니다. 이 버전의 실행은 현재 GPU 부재로 미검증입니다. backend의 MODEL_BACKEND=vllm, VLLM_URL=http://vllm:8000, VLLM_API_KEY를 동일하게 설정해야 합니다.

Gateway는 원시 vLLM CLI 명령을 사용자로부터 받지 않습니다. registry load는 vLLM `/v1/models`의 실제 model ID를 확인합니다. 서버별 독립 deployment controller, supported-flag discovery, rollback은 미완료입니다. 지원하지 않는 생성 필드는 Pydantic extra=forbid로 거절합니다.

`llm/registry/artifacts.py`는 허용 저장소에서 commit SHA를 고정하고 safetensors만 다운로드하여 LFS SHA256을 검증합니다. 여유 디스크를 먼저 검사합니다. 이 도구와 API load의 manifest 자동 연동은 아직 없습니다. `trust_remote_code=False`, `use_safetensors=True` 기본값을 유지합니다.

근거: [모델 카드](https://huggingface.co/Qwen/Qwen2.5-0.5B-Instruct), [vLLM GPU 설치](https://docs.vllm.ai/en/v0.8.5.post1/getting_started/installation/gpu.html).
