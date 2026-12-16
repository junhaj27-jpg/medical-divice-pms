# KV Cache 분석

상태: 실행 검증 완료(이론 계산·교육 시뮬레이션).

KV_BYTES = 2 × layers × kv_heads × head_dim × sequence_length × batch × bytes_per_element. head_dim=hidden_size/attention_heads입니다. FP16/BF16은 2 bytes, FP8 이론 계산은 1 byte입니다. FP8을 계산할 수 있다고 해당 GPU/kernel에서 실행 가능하다는 뜻은 아닙니다.

MHA는 KV heads=attention heads, MQA는 KV heads=1, GQA는 그 사이입니다. layer/token/sequence별 값과 TP에서의 KV-head 복제를 계산합니다. MoE/MLA/비표준 attention은 별도 모델링 없이 일반식을 적용하지 않습니다. Sliding-window와 prefix sharing은 단순식과 다를 수 있습니다.

실제 GPU total-used 값에는 weights, activation, workspace, allocator reserve, 다른 프로세스가 포함됩니다. theoretical KV와 measured VRAM의 차이를 모두 KV overhead라고 해석하면 안 됩니다. 이 PC에는 CUDA가 없으므로 실측 GPU와 이론값의 차이 실험은 미실행입니다. 테스트는 수식의 정확한 정수 결과와 GQA/MQA 비율 및 block rounding/eviction을 검증합니다.
