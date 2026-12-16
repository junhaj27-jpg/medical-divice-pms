# Fine-tuning

환경을 serving과 분리하여 Python 3.11에 `llm/training/requirements.txt`를 설치합니다. Transformers 4.51.3, Torch 2.6.0, PEFT 0.15.2, TRL 0.16.1, Accelerate 1.6.0을 고정했습니다. 이 PC의 실제 smoke는 Python 3.12 CPU입니다. GPU 전용 추가 의존성은 `llm/training/requirements-gpu.txt`로 분리했으며 DeepSpeed/BitsAndBytes GPU 조합은 미검증입니다.

| method | 구현 방식 | 평가 기준 |
|---|---|---|
| full / sft | SFTTrainer 전체 파라미터 | validation loss + 정답 기반 품질 |
| lora | q_proj/v_proj PEFT adapter | adapter 저장, base 대비 동일 평가 |
| qlora | NF4 + PEFT | CUDA 없으면 SKIPPED |
| dpo | prompt/chosen/rejected + DPOTrainer | preference margin/accuracy; SFT loss와 구별 |
| grpo | GRPOTrainer + deterministic reward | schema/fields/citations/abstention; 길이 보상 없음 |

`TrainConfig`에 dataset_id, method, learning_rate, batch_size, gradient_accumulation_steps, num_train_epochs, warmup_ratio, weight_decay, max_seq_length, lora_rank/alpha/dropout, seed와 max_steps가 있습니다. optimizer/scheduler/mixed_precision/gradient_checkpointing UI와 세부 설정은 남아 있습니다. GRPO는 num_generations=2로 배치를 맞춥니다.

데이터에는 metadata.split, document_id, template_id가 필요합니다. train/validation/test 사이 문서·양식 ID 교집합을 거절합니다. validation은 early stopping용이며 test는 trainer에 전달하지 않습니다. 테스트 정답은 별도 최종 평가에만 사용해야 합니다.

학습 callback은 loss, grad_norm, learning_rate와 trainer log를 `artifacts/training/<job>/metrics.jsonl`에 기록합니다. checkpoint는 5 step마다 저장하며 max_steps가 2인 fixture에서는 checkpoint가 없을 수 있습니다. STOP 파일은 다음 optimizer step에서 정지·저장합니다. 강제 프로세스 종료는 하지 않습니다.

checkpoint 재개는 같은 Job의 디렉터리 내부 경로만 허용합니다. adapter merge는 새 출력 폴더에만 저장합니다:

```bash
python -m llm.adapters.merge --base artifacts/tiny-qwen-fixture --adapter artifacts/training/fixture-smoke/final --output artifacts/new-merged-model
```

초소형 fixture는 20단어 vocab, 2-layer random Qwen2이며 한국어 업무 능력을 학습했다는 증거가 아닙니다. LoRA 2-step의 실제 loss는 TEST_REPORT에 있습니다. MLflow 서비스는 제공하지만 자동 run/metric 기록은 미완료입니다.
