# 보안

기본 API Key가 비어 있으면 보호된 API에 접근할 수 없습니다. 평문 키는 환경변수로만 받고 비교 시 SHA256 digest와 constant-time compare를 사용합니다. DB 기반 key 발급/회수/해시 저장은 미구현입니다. JWT는 HS256, 최소 32-character secret, exp/sub/role 필수입니다. 임의의 사용자가 token을 발급하는 공개 endpoint는 없습니다. admin 검사가 변경 API에 적용됩니다.

password utility는 PBKDF2-HMAC-SHA256 600,000회와 매번 다른 salt를 사용합니다. 사용자 테이블·로그인·password policy UI와 연결되지 않았으므로 완성된 계정 관리 시스템으로 소개하지 않습니다.

업로드는 5MB 상한, 확장자 허용 목록과 실제 텍스트/JSON/PDF/DOCX 파서를 사용합니다. XML zip bomb, PDF parser exploit, malware scanning과 전역 request body 제한은 강화해야 합니다. PII regex는 email/국내 전화/주민번호 패턴 일부를 찾는 휴리스틱이며 완전한 개인정보 탐지나 의료정보 제거가 아닙니다.

문서 검색과 Job 조회는 owner를 확인합니다. API key와 JWT는 URL에 넣지 않습니다. WebSocket은 최초 메시지로 인증합니다. 브라우저 key는 Zustand memory에만 두며 localStorage에 보관하지 않습니다. 요청 prompt/본문을 audit log에 저장하지 않습니다. 일부 오류에는 exception message가 기록되어 추가 redaction 검토가 필요합니다.

추론 capacity와 per-process rate limit이 있습니다. Redis 기반 분산 rate limit, circuit breaker, exponential retry, graceful draining의 전체 검증은 남아 있습니다. CPU generation thread는 stopping criteria로 중단합니다. Tool registry는 allowlist이며 shell/Python 실행을 제공하지 않습니다.

출처 문서의 텍스트를 untrusted evidence로 취급합니다. 시스템 권한·tool allowlist를 검색문서로 변경하지 않습니다. 자동 외부 전송 도구는 구현되어 있지 않습니다. 기본 public deployment는 없습니다.
