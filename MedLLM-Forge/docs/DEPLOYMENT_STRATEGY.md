# Deployment Strategy

상태: 상태 전이·gate 실행 검증 완료 / 실제 운영 orchestration 미구현. Blue-Green/Canary/Shadow/A-B 선택 정책, 품질/오류율/latency/sample/VRAM/관측 시간 gate와 rollback 상태 머신을 구현했습니다. 동시 두 replica의 메모리가 부족하면 zero_downtime_possible=false와 BLOCKED를 반환합니다.

candidate/previous version은 기존 model_versions FK를 사용합니다. 제출된 검증 자료는 user_submitted_not_independently_measured로 기록합니다. DRAFT→VALIDATED→OBSERVING→ACTIVE 또는 breach→ROLLED_BACK은 **validation_only 상태**입니다. 실제 서버 실행·warm-up·traffic switch·draining을 수행했다는 뜻이 아닙니다.

generation optimistic-lock으로 stale transition을 409로 거절합니다. execute_production=true는 501로 거절하며 운영 배포 승인 흐름과 executor가 구현되기 전 트래픽을 변경하지 않습니다. shadow 정책은 primary 응답을 유지하고 side effect를 금지하는 계획만 반환합니다. 실제 shadow inference·automatic rollback controller는 남아 있습니다.
