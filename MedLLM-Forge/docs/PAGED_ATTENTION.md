# PagedAttention 교육 메모

상태: 시뮬레이션 실행 검증 완료 / 실제 vLLM block 관측 미구현. logical token 범위를 고정 크기 block으로 나누고 physical KV storage를 참조하는 방식은 요청별 가변 길이 할당을 관리하는 데 유용합니다. 이 프로젝트의 block grid는 그 개념을 교육용으로 단순화한 것입니다.

kv_simulator는 sequence 길이에 대해 ceil(length/block_size) 블록과 마지막 블록의 unused token을 계산합니다. 총 logical bytes와 allocated bytes 차이가 내부 단편화입니다. FIFO eviction은 **교육용 가정**이며 실제 vLLM의 scheduler/preemption/eviction 정책이라고 주장하지 않습니다. 블록 재사용·prefix 공유·COW·swap·실제 allocator behavior는 구현하지 않았습니다.

block size는 8/16/32, capacity는 최대 4096 blocks, sequence는 최대 256개로 제한합니다. 지원 구조는 일반 decoder-only dense이고 attention dimension 검사를 거칩니다. UI mode=simulation과 measured_bytes=null을 유지합니다.
