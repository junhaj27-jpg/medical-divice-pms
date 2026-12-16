# Transformers timeout 검증 연구

설치된 4.51.3 소스를 로컬 복사해 재현했습니다. 음수/NaN/무한 timeout이 constructor를 통과해 이후 queue 단계에서 오류가 발생하거나 대기할 위험을 초기 검증으로 바꿨습니다. 정상 queue 동작은 동일했습니다.

설치본은 변경하지 않았습니다. upstream 전체 테스트는 미실행이며, 외부 PR을 제출하지 않았습니다. 생성자 시간은 raw 반복값만 제공하며 속도 향상을 주장하지 않습니다.

```json
{
  "framework": "transformers",
  "installed_version": "4.51.3",
  "upstream_sha256": "4e7d663f74dbea34d2a09c46d307fa0db7f44a81c2d79febff024b3982541a4c",
  "before": {
    "invalid_timeout_rejected_at_construction": [
      false,
      false,
      false
    ],
    "valid_stream_queue_behavior": "VERIFIED",
    "constructor_1000_calls_s": [
      0.010955600067973137,
      0.013505800045095384,
      0.011813099961727858,
      0.013784199953079224,
      0.011982300085946918
    ]
  },
  "after": {
    "invalid_timeout_rejected_at_construction": [
      true,
      true,
      true
    ],
    "valid_stream_queue_behavior": "VERIFIED",
    "constructor_1000_calls_s": [
      0.013117399998009205,
      0.01276990002952516,
      0.012684400076977909,
      0.014825199963524938,
      0.011159999994561076
    ]
  },
  "installed_source_modified": false,
  "public_pr_submitted": false,
  "scope": "local narrow behavior reproduction and smoke tests; full upstream suite not run"
}
```
