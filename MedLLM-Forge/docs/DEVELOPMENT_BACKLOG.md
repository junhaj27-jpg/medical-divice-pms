# V4 잔여 개발 및 검증

현재 phase 1~5의 CPU 연구 경로와 API/UI는 구현되어 있다. 완료 여부는 FEATURE_STATUS와 V4_TEST_REPORT를 따른다.

1. Windows pytest tmp_path 권한이 허용되는 환경에서 최종 전체 suite 및 migration/보고서 export 테스트 실행.
2. 마지막 차트·bundle UI를 포함한 production build와 전체 E2E 재검증.
3. 한국어 PDF/DOCX 최종 생성 및 모든 페이지 render inspection. 현재 LibreOffice 없음.
4. 실제 Redis integration과 승인된 local embedding 모델의 semantic cache 테스트.
5. 승인된 CUDA 환경에서 GPU memory/hybrid/Triton/vLLM 검증. GPU 수치 미생성.
6. RAM 보호 기준 안에서 synthetic replay 실험. 기존 ABORTED 근거 보존.
7. source graph의 동적 호출은 추정으로 유지. Open-source patch 전체 upstream suite는 미실행.

외부 공개, 운영 변경, 유료 인프라는 승인 없이 실행하지 않는다.
