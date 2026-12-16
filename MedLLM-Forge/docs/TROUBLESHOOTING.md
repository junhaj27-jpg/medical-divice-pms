# 문제 해결

| 증상 | 원인과 조치 |
|---|---|
| Python/npm command not found | 실제 설치 경로 확인. 이 PC는 Python 3.12 runtime과 작업 폴더 npm을 사용해 검증 |
| pip No matching distribution | PIP_NO_INDEX 또는 네트워크 정책 확인. 패키지 없음과 네트워크 차단을 구분 |
| vLLM native Windows 실패 | Linux/WSL2와 supported GPU 환경으로 분리 |
| inference 503 | 실제 model 미로드 또는 dependencies/cache 부재. registry load 결과 확인 |
| safetensors load 오류 | 파일 다운로드·여유 디스크 확인. remote conversion 또는 pickle fallback으로 우회하지 않음 |
| ENOSPC | 모델/패키지 설치 중 디스크 부족. 생성된 incomplete 파일만 확인 후 정리; 사용자 파일 임의 삭제 금지 |
| Model busy / 429 | CPU 단일 active generation. 진행 요청 완료/취소 후 재시도 |
| Job BLOCKED | Redis/worker 시작. 작업 접수와 작업 성공을 구분 |
| LangGraph report state 충돌 | 노드는 report_agent, state key는 report로 구분한 수정 포함 |
| 학습 token_type_ids 오류 | tokenizer model_input_names 확인. serving은 return_token_type_ids=False |
| checkpoint resume 409 | fixture 2-step은 5-step checkpoint 주기보다 짧음. checkpoint 저장 후 재개 |
| DOCX page=1 | 문서 원본 pagination 정보가 없으므로 logical page로 처리 |
| 테스트 경고 | AnyIO/TestClient 및 LangGraph deprecation은 테스트 실패와 구분 |
| Vite bundle 크기 경고 | 658KB JS에 chart 의존성 포함. code splitting은 후속 최적화 |

알 수 없는 tool 실행이나 미지원 배포 API는 의도적으로 거절합니다. UI에 없는 기능이 필요하면 REQUIREMENTS의 남은 항목을 먼저 확인하세요.

## V2 추가 문제 해결

- Typer make_metavar 오류: requirements-v2의 Click 8.1.8 pin을 사용하세요.
- 기존 DB에 alembic_version이 없음: `python -m scripts.migrate_safe`로 일치 schema를 확인한 뒤 승격합니다. 데이터 삭제로 우회하지 않습니다.
- Profiler Unsupported trial kind: source 수정 후 API/worker를 재시작하세요.
- Redis 없는 CPU 개발: LOCAL_JOBS=true를 명시합니다. 운영 모드의 Redis 실패를 성공으로 바꾸지 않습니다.
- GPU 없음: SKIPPED가 정상이며 fixture 수치를 GPU 결과로 사용하지 않습니다.
- Qwen weights 다운로드 정체: network/cache 접근과 여유 공간을 확인하고 bounded 재시도합니다. 결과 없음은 BLOCKED로 유지합니다.
- Docker command 없음: 오프라인 구조 검사는 실제 compose config/build 검증을 대체하지 않습니다.
