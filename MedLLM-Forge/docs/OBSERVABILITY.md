# Observability

상태: 실행 검증 완료(현재 계측 범위). OpenTelemetry SDK custom SpanProcessor가 gateway/auth/router/RAG retrieval/tool/output validation/prompt build+tokenization/inference+streaming span을 저장합니다. W3C traceparent를 검증·이어받고 X-Trace-ID를 응답합니다. vLLM HTTP transport에도 trace context를 inject합니다.

trace는 owner 조건을 적용합니다. 다른 사용자의 Trace ID를 알아도 조회할 수 없습니다. attrs allowlist는 http method/status 및 제한된 상태와 start/end timestamp만 포함합니다. prompt·원문·Authorization·API Key·query string은 저장하지 않습니다. telemetry DB 저장 실패는 이미 전송된 응답을 뒤집지 않도록 경고만 기록합니다.

DB에는 trace_id/span_id/parent_span_id/stage/duration_ms/attributes를 저장하고 UI는 stage별 duration을 표시합니다. 현재 UI는 완전한 시작-offset waterfall이 아니라 duration 목록 시각화입니다. vLLM 내부 prefill/decode는 미계측이며 OTLP exporter/collector 구성과 reranker span은 남아 있습니다. Prometheus/Grafana 기본 compose를 유지하지만 Docker가 없어 서비스 통합 검증은 BLOCKED입니다.
