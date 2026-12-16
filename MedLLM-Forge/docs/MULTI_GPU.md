# Multi-GPU와 분산 학습

현재 장치: Intel Iris Xe, NVIDIA CUDA 없음. Tensor Parallel/Pipeline Parallel/DeepSpeed 실험은 SKIPPED입니다. 분산 성능 수치는 없습니다.

vLLM profile은 단일 GPU 기본값입니다. TP/PP를 추가하려면 서버가 실제 지원하는 flag, GPU 개수, P2P/NVLink/PCIe topology와 모델 head divisibility를 확인해야 합니다. Gateway가 사용자 명령을 shell로 실행하는 기능은 제공하지 않습니다.

학습과 추론 GPU의 동시 할당을 피하고, 모델 weights + KV cache + workspace + NCCL 여유분을 포함해 admission을 수행하는 controller가 다음 구현 대상입니다. DeepSpeed requirements는 학습 환경에만 존재하며 실제 config/launcher 통합과 distributed checkpoint 검증은 완료되지 않았습니다.

권장 검증 순서는 단일 GPU 기준 측정 → 동일 입력·precision의 TP=2 → 동일 자원 budget의 PP → 총 latency/throughput 및 peak VRAM 기록입니다. 자원이 없으면 결과표를 SKIPPED로 유지합니다.
