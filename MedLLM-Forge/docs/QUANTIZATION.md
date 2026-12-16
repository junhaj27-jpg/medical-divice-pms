# 양자화와 메모리

`llm/quantization/quantize.py`는 사전 다운로드된 모델을 BitsAndBytes INT4(NF4)/INT8로 로드·내보내는 함수입니다. CUDA가 없으면 SKIPPED를 반환하고 FP32 실행을 양자화 결과로 표시하지 않습니다. 기존 출력 폴더를 덮어쓰지 않습니다.

FP32/FP16/BF16 weight 용량은 각각 parameter_count × 4/2/2 bytes의 대략적인 하한입니다. INT4는 scale/zero-point metadata와 runtime workspace가 추가됩니다. `estimate_vram`은 GQA KV head 수를 받아 `2 × layers × kv_heads × head_dim × context × concurrent × kv_dtype_bytes`를 계산하고 20% 여유분을 더합니다. measured_bytes는 별도 null로 둡니다.

AWQ/GPTQ는 calibration 데이터·지원 kernel·모델 architecture 검토가 필요하며 아직 구현되지 않았습니다. 양자화 전후 동일 test set의 F1/schema/citation과 같은 생성 설정의 latency를 비교하기 전 배포 적합 판정을 하지 않습니다. 작은 weight 파일만으로 품질 또는 처리량 향상을 주장하지 않습니다.
