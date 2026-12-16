# Reinforcement Learning

상태: 보상 함수/API 실행 검증 완료 / 전체 단계 자동화 부분 구현. 기존 SFT/DPO/GRPO trainer를 재사용하고 GRPO에는 항목별 reward callback을 연결했습니다.

reward_breakdown은 schema, document_type/summary/issues 일치, citation 집합, issue evidence의 페이지 원문 포함 여부, 불필요한 과다 생성 제한, abstention status, expected/actual tool 이름을 분리합니다. 길이가 길수록 보상이 커지지 않습니다. 실제 trainer callback은 원문과 completion을 저장하지 않고 reward_breakdown.jsonl에 점수만 저장합니다. quality judge는 결정적 정답 비교이며 사람 검토와 구별합니다.

SFT → DPO → 선택적 GRPO → 고정 held-out evaluation → registry review 순서를 권장합니다. 아직 단일 자동 orchestrator가 아니라 기존 CLI와 adapter merge를 연결하는 수동 절차입니다. 고정 test split은 train/validation에서 분리되어 trainer에 전달되지 않습니다. held-out 품질이 낮은데 training reward만 높으면 reward/quality divergence를 표시합니다.

random tiny fixture GRPO는 기존 실험에서 reward=0, gradient=0이었습니다. 이 결과를 정책 성능 향상으로 표시하지 않습니다. 현재 V2 추가 callback의 실제 fixture 실행 결과는 검증 보고서에 따로 기록합니다. reward curve UI는 평가 응답 JSON과 저장된 로그를 제공하며 전체 학습 live chart 자동 연결은 미완료입니다.
