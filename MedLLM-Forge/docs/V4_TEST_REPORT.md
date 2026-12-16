# V4 검증 현황

현재 로컬 개발본은 전체 요구사항 완료 선언이 아닌 검증 가능한 구현 체크포인트다.

## 이번 재검증

- Ruff: 전체 통과.
- 핵심 CPU 테스트: 21 passed (engine/cache/compression/hybrid/context/replay/source/fault).
- pip check: No broken requirements found.
- 전체 테스트: Windows sandbox 임시 디렉터리 PermissionError로 최종 완료 불가. 전체 통과로 기록하지 않는다.

## 앞서 실행한 검증

- Phase 1 전체: 92 passed, 4 skipped. 이후 코드가 추가되어 최종 전체 결과를 대체하지 않는다.
- 통합 V4: 25 passed. 이후 cleanup/provenance/optional-runtime 수정 포함 재검증 필요.
- 실제 queued experiment/report/cache API: 7 passed.
- 마지막 자원 cleanup/API subset: 14 passed. weakref로 idle worker의 KV tensor 참조 해제 확인.
- Frontend: V4 화면 통합 build 통과, 토큰 visualizer 실제 loopback E2E 1 passed. 이후 차트/보고서 bundle UI 변경은 최종 build/E2E 재검증 필요.
- 의존성 audit: V4 API/report pinned requirements 알려진 취약점 0.

## 실측 및 제한

초기 CPU engine P95 약 0.078초: 합성 입력, 동시2, 출력8토큰, 5회 반복. 환경이 같은 비교 baseline이 아니므로 개선율을 주장하지 않는다.

Pruning 50%: magnitude 파일 크기 444098 bytes 유지, structured 파일 444122 -> 308954 bytes. INT4 저장은 140346 bytes이며 매 forward 참조 dequantization을 사용한다. 파일 크기 감소와 속도 향상은 별도다.

부하 실험은 실제 RAM 제한으로 ABORTED. 합성 replay 기능 테스트에서는 실제 Tiny 생성이 완료되었다. 기본 자원 보호 기준을 우회해 부하 성공으로 기록하지 않는다.

CUDA 실측 없음. GPU/vLLM/Triton/offload 실행은 BLOCKED 또는 SKIPPED. Redis exact adapter 코드는 있으나 실제 Redis 서버 integration은 미실행. 의미 cache는 기본 비활성, 외부 embedding은 자동 호출하지 않는다.

PDF/DOCX exporter와 구조 테스트 코드는 있으나 최종 사용자 보고서의 페이지 렌더 검토는 아직 완료되지 않았다. 완성 문서로 제공하지 않는다.

## 최종 재개 검증

추가 API subset 40 passed (기존 API/V2 정책 및 V4 생성·queued experiment/report·cache). 핵심 module subset 21 passed. 두 범위 합계 61개 테스트를 통과했으며 전체 suite 통과를 의미하지 않는다. 최신 tsc -b 및 Python compileall 통과. Ruff 전체 통과, pip check 정상.
