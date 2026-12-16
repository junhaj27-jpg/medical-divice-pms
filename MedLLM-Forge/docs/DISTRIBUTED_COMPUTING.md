# Distributed Computing

상태: GPU 환경 필요 / Ray는 미구현. plan validator는 world_size≥2, GPU ID 중복·개수·실제 장치 존재를 확인합니다. CUDA가 없는 환경에서 Multi-GPU를 완료로 표시하지 않습니다.

distributed_launcher는 Linux에서 고정 repository trainer만 torch.distributed.run 또는 accelerate launch로 시작합니다. arbitrary Python entry point나 shell을 받지 않습니다. DDP 환경 변수, FSDP full-shard(Qwen2DecoderLayer), DeepSpeed ZeRO-2를 기존 trainer common 설정에 연결했습니다. worker log·결과 파일과 timeout 정리를 제공합니다. TP/PP inference는 vLLM optimization 경로를 사용합니다. Ray cluster adapter는 SKIPPED입니다.

heartbeat TTL 판정과 speedup/scaling efficiency 수학 계산은 CPU 테스트했습니다. DB의 distributed_workers와 launcher heartbeat/장애 복구 자동 연결은 남아 있습니다. 실제 GPU별 throughput/load balance, communication overhead와 checkpoint recovery 실험은 수행하지 않았습니다. 단일/다중 실측 쌍이 없으면 speedup 수치를 생성하지 않습니다.
