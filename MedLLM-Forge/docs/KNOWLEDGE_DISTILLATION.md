# Knowledge Distillation

상태: 로컬 tiny logit 학습 실행 검증 완료 / teacher→dataset→registry 전체 자동화는 부분 구현.

distillation.py는 tokenizer vocab/special mapping fingerprint, temperature scaling KL × T², alpha × KL + (1-alpha) × cross entropy를 구현합니다. labels=-100 위치는 무시하고 teacher logits는 detach합니다. 비호환 vocabulary/logit shape는 거절합니다. 같은 tokenizer라고 실제 teacher/student 학습 라이선스가 같다는 뜻은 아닙니다.

filter_teacher_responses는 license_approved/output_training_allowed/ground_truth_verified와 min_quality가 명시된 행만 받습니다. quality는 입력된 검토 결과이며 자동으로 측정된 점수라고 표시하지 않습니다. response-distillation SFT는 기존 trainer를 사용할 수 있지만 teacher 응답 생성·held-out 평가·registry 자동 승격 orchestrator는 아직 없습니다.

distillation_trainer는 로컬 safetensors만 읽고 새 artifacts/distillation 하위에 저장합니다. config에 두 라이선스 검토 flag가 필요합니다. 2-step 검증은 동일한 random tiny Qwen2 teacher/student로 실제 gradients를 계산한 fixture입니다. 큰 teacher의 지식 이전·모델 압축·품질 유지율을 입증하지 않습니다. quality_retention은 null입니다.

```bash
python -m scripts.verify_v2_experiments
```

실제 loss 원시는 artifacts/v2/distillation.json입니다. 정확도/F1/throughput 유지율은 검증된 정답과 paired model 측정이 생기기 전까지 계산하지 않습니다.
