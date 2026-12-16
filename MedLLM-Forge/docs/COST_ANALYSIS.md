# Cost Analytics

상태: 요청별 계산 실행 검증 완료 / 자동 집계 부분 구현. Decimal로 token/time/시간당 GPU 단가/전력/전기요금/환율을 받아 계산합니다. 입력 요금은 사용자 설정이며 인터넷 시세를 가져오거나 사실처럼 표시하지 않습니다.

cloud는 기본 GPU hourly cost만 포함해 이미 가격에 포함될 수 있는 전기를 중복 계산하지 않습니다. include_cloud_electricity=true일 때만 별도 합산합니다. on_prem hourly cost는 감가·운영 배분 입력이며 전력 값이 없으면 total cost는 null입니다. tokens=0이면 1K/1M-token당 비용도 null입니다.

token/time provenance는 measured/user_input/estimated를 구분하며 최종 비용은 allocation estimate입니다. 공유 GPU의 동시 요청 시간을 단순 합산하면 이중 계산할 수 있습니다. UTC 일별 배분 합계와 30일 월 예상치는 costs/summary에서 통화별로 분리합니다. 실제 power integration·동시성 allocation 및 품질 대비 비용 그래프는 미완료입니다. inferred local GPU 비용이나 임의 환율을 넣지 않습니다.
