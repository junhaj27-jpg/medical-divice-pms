# Agent Workflow와 Tool Calling

LangGraph 노드는 orchestrator → document → retrieval → regulatory → quality → validation → report_agent → model_evaluation 순서입니다. state key와 node name 충돌을 피하기 위해 report_agent를 사용합니다. recursion_limit=12로 8단계 경로를 제한합니다.

현재 workflow는 결정적 근거 검토 fixture입니다. validation은 Review schema로 결과를 만들고 출처 ID를 연결합니다. model_evaluation은 정답/다중 답변 입력이 없으므로 SKIPPED입니다. 다른 전문 역할은 실제 LLM 분석이 구현되지 않았습니다. trace의 VERIFIED는 노드 함수 실행만 뜻하며 전문 규제 판단이 검증되었다는 뜻이 아닙니다.

각 trace는 agent, duration_s, tokens=0, retries=0, status, mode를 기록합니다. LLM token budget, async timeouts, retry policy와 role별 입력·출력 schema는 다음 구현 대상입니다. source text를 명령으로 실행하지 않습니다.

실제 tool registry에는 요청된 11개 이름의 도구를 구현했습니다. 각 도구는 Pydantic 입력·출력 schema를 가지며 `docs/tool-schemas.json`에 기록됩니다. `/api/v1/tools/call`은 인증된 사용자 context를 전달합니다. 문서 검색·조회·버전 비교는 owner를 검사하고, requirements/test cases는 규칙 기반 초안으로 표시합니다. JSON 검증 도구는 Review schema를 대상으로 합니다. report 도구는 Markdown 문자열만 반환하며 PDF/DOCX는 미완료입니다.

validate_udi는 Pydantic 입력/출력과 GS1 (01) GTIN-14 체크디지트를 검증합니다. GS1 subset만 지원하고 UDI 등록기관 확인이나 법적 유효성 검사가 아닙니다. 알 수 없는 tool은 ValueError로 거절합니다. `shell`, `exec`, arbitrary Python 기능은 없습니다.

search_documents/retrieve_document/compare_document_versions/extract_requirements/generate_test_cases/validate_json/calculate_metrics/get_gpu_status/get_model_status/generate_report를 allowlist로 제공합니다. API 호출은 tool.execute audit 이벤트를 기록합니다. 역할별 LLM의 자율 tool selection과 별도 tool_executions DB 테이블은 미완료입니다.
