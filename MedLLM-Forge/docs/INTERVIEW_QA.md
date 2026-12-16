# 면접 Q&A

**왜 단순 외부 LLM API 프로젝트가 아닌가요?**
Transformers generate, stopping criteria/SSE, PEFT adapter 학습과 저장, TRL trainer, retrieval scoring, 지표 계산을 직접 구성했습니다. 외부 상용 inference API는 필요하지 않습니다. 다만 실제 사전학습 Qwen 검증은 디스크 제약으로 완료하지 못했습니다.

**vLLM과 Transformers의 차이는 실제 비교했나요?**
아직 아닙니다. 별도 vLLM proxy와 Compose GPU 서비스는 존재하지만 NVIDIA CUDA가 없어 비교 결과를 만들지 않았습니다. random fixture throughput을 vLLM 개선율로 해석하지 않습니다.

**TTFT와 TPOT는 어떻게 측정했나요?**
첫 nonempty content까지의 시간을 TTFT로 기록합니다. TextIteratorStreamer는 토큰을 묶어 보내므로 chunk 간 시간을 ITL로 사용하지 않습니다. 정확한 토큰 timestamp가 없으면 TPOT/ITL은 null입니다.

**데이터 누출은 어떻게 막았나요?**
문서/템플릿 ID를 split별로 분리하고 교집합을 거절합니다. 하지만 단순 합성 생성기의 문장 패턴이 유사하므로 ID 분리만으로 실질적 의미 누출 방지가 완성되었다고 주장하지 않습니다. 실제 문서 family와 source provenance로 그룹 분할을 확장해야 합니다.

**DPO와 GRPO는 같은가요?**
DPO는 chosen/rejected 선호쌍과 reference 대비 log-probability를 사용합니다. GRPO는 prompt별 여러 completion을 생성하고 검증 가능한 reward의 그룹 내 상대 신호를 사용합니다. 여기서는 schema/field/source/abstention 비교를 정의하고 길이 보상을 주지 않습니다. 각 trainer의 실행 검증 상태는 TEST_REPORT에 분리합니다.

**왜 RAG가 충분한 근거 없으면 답변을 유보하나요?**
출처 없는 규제 판단을 만들면 안 되기 때문입니다. 현재 API는 evidence만 반환하며 generated answer는 null입니다. 출처 검증이 연결되기 전 근거 기반 생성이 완성되었다고 표시하지 않습니다.

**무엇을 우선 개선하겠나요?**
저장 공간 확보 후 실제 Qwen CPU 추론/학습, Docker/PostgreSQL/Redis 통합 검증, immutable migrations, 모델 deployment controller와 rolling rollback, 모든 agent/tool의 실제 입력·출력 계약, Qdrant hybrid/reranking, 계정/키 관리 순서입니다.
