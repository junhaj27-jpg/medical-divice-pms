# 성능 검증 범위

상태: CPU fixture 실행 검증 완료 / GPU 환경 필요. 실제 CPU 실험과 원시 자료는 EXPERIMENT_RESULTS.md에 있습니다. API 비동기 optimization=VERIFIED, profiler=VERIFIED입니다.

- Optuna는 독립 child process에서 실제 torch 연산을 측정했습니다. 프로세스 시작 시간은 trial budget에 포함되며 throughput은 연산 부분만의 값입니다.
- CPU fixture throughput 단위는 matmul operations/s입니다. LLM tokens/s 또는 requests/s가 아닙니다.
- profiler overhead는 baseline과 profile 실행의 차이이며 하나의 작은 반복 실험입니다. CPU scheduling noise가 커질 수 있으므로 일반적인 overhead 비율로 확대 해석하지 않습니다.
- tiny distillation은 gradient/loss/serialization의 smoke test이며 모델 압축의 품질·비용 효과를 검증하지 않았습니다.
- GPU memory snapshot은 구현 경로가 있어도 이 장비에서는 미측정입니다. 이론 KV 계산과 실측 VRAM을 합쳐 실제 메모리 그래프로 표시하지 않습니다.
- Vite production JS는 약 690KB이며 bundle-size 경고가 남아 있습니다. 성능 회귀나 브라우저 응답성 개선 수치를 주장하지 않습니다.

향후 비교는 실제 동일 모델 revision/tokenizer/dataset/seed/생성 조건과 장비를 고정하고 warm-up 제외 반복, 평균·분산·분위수, 품질 floor를 함께 기록해야 합니다. 현재 GPU speedup/scaling efficiency 표는 SKIPPED입니다.
