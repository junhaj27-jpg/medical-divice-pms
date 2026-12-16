# Intelligent Model Router

상태: 정책 실행 검증 완료 / inference 자동 전환 부분 구현. Fastest/Highest Quality/Lowest Cost/Balanced/Local Only/Custom Policy를 제공합니다. ready 상태·owner ACL·context(입력+출력)·task capability·memory·품질 floor를 먼저 필터링하고 정책 점수를 계산합니다. 외부 모델은 항상 제외하며 민감한 데이터를 자동 전송하지 않습니다.

모델 지표는 등록 모델 config.routing에서 읽습니다. 측정하지 않은 latency/quality/cost가 필요한 정책에서는 값을 만들어 쓰지 않고 BLOCKED를 반환합니다. 질문의 복잡도나 입력 token 수를 자동 추정하는 NLP/tokenizer routing은 아직 통합하지 않았습니다. 현재 API는 routing decision과 fallback 후보 순서만 반환하며 Gateway의 다중 모델 generation transport는 미완료입니다.

동일 조건을 만족하는 로컬 대체 모델만 fallback_order에 포함합니다. unhealthy/failed ID를 제외하고 선택 이유와 제외 이유를 사용자에게 반환합니다. 테스트는 ACL·외부 전송 차단·품질 floor·고장 모델 제외와 정책 선택을 검증합니다. API에서 지표를 임의로 measured로 승격하지 않습니다.
