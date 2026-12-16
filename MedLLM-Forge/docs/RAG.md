# RAG

현재 API 경로는 SQL에 저장된 문서 chunk에 소유자 필터를 적용한 BM25입니다. 이름을 hybrid로 표시하지 않습니다. `rag/qdrant_store.py`는 다국어 SentenceTransformer와 Qdrant owner payload filter를 사용하지만 upload/search API와 자동 통합하지 않았습니다. RRF utility는 단위 테스트했습니다. Cross-encoder reranking, metadata filter UI, 근거 기반 생성과 citation verification 통합은 남아 있습니다.

지원 파서: TXT/MD/CSV UTF-8, JSON syntax validation, pypdf PDF 페이지, python-docx DOCX paragraph. PDF/DOCX는 별도 RAG dependencies 설치가 필요합니다. DOCX 원문 pagination은 이 파서로 알 수 없어 logical page=1입니다. 스캔 PDF OCR은 없습니다. CSV 테이블 구조와 복잡한 DOCX 표·헤더 보존은 추가 구현 대상입니다.

chunk는 800자, stride=600(200자 overlap)입니다. PDF는 페이지마다 나눕니다. 업로드 파일 이름은 경로로 사용하지 않습니다. 본문 PII 휴리스틱에 걸리면 422입니다. 검사는 완전한 비식별화 보장을 뜻하지 않습니다.

`rag/query`는 아직 답변을 생성하지 않고 evidence와 review_required=true를 반환합니다. hits가 없으면 insufficient_evidence로 유보합니다. 검색문서가 system prompt나 도구 allowlist를 바꿀 수 있는 경로는 없습니다.

임베딩 설정은 EMBEDDING_MODEL, QDRANT_URL입니다. 기본 multilingual MiniLM은 별도 다운로드가 필요합니다. 문서마다 version 필드가 있으나 버전 차이 비교와 original-page highlight UI는 남아 있습니다.
