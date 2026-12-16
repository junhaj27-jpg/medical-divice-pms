# Benchmark

`llm/benchmark/runner.py`는 실제 엔진 stream을 호출합니다. 동일 프롬프트/temperature=0으로 warm-up 1회를 제외한 반복 sample을 기록합니다. CPU engine은 1개 active generation이므로 concurrency>1은 SKIPPED입니다. 1/5/10/20/50 값 자체를 허용하지만 자원별 단계 증가 matrix orchestrator는 아직 없습니다.

원시 sample에는 end-to-end latency, 첫 nonempty content 도착 TTFT, output 및 tokenizer가 계산한 output_tokens가 있습니다. P50/P90/P95/P99는 선형 보간, 평균과 sample variance, 성공 RPS, aggregate tokens/s를 저장합니다. errors를 전체 요청 수로 나눠 error_rate를 기록합니다. error와 timeout의 세부 분리는 미완료입니다.

streamer chunk는 token이 아닙니다. ITL과 TPOT는 null입니다. vLLM proxy는 tokenizer가 없으므로 usage 연동 전에는 output_tokens/tokens_per_second도 null입니다. GPU utilization, peak memory, model commit, CUDA와 모든 라이브러리 버전의 자동 수집은 추가 작업이 필요합니다.

실제 Qwen 측정: BLOCKED. 988MB 가중치 다운로드에 필요한 공간이 부족했고 incomplete 임시 파일은 정리했습니다. fixture 측정은 `artifacts/fixture-benchmark.json`입니다. 무작위 2-layer 모델의 실제 연산 결과이며 Qwen2.5 성능 또는 의료기기 업무 처리량으로 사용하면 안 됩니다.

품질 지표는 `llm/evaluation/metrics.py`의 Exact Match, token overlap P/R/F1, LCS 기반 ROUGE-L, retrieval Recall@K/MRR/nDCG입니다. relevant 정답이 비면 SKIPPED입니다. citation/field/unsupported-claim/abstention/tool accuracy와 human/LLM judge는 미완료입니다.
