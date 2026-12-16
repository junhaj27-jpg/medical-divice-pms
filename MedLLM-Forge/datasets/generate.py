import hashlib
import json
from datetime import datetime, timezone
from pathlib import Path

TASKS = [
    "인허가 분류",
    "GMP 검토",
    "CAPA 구조화",
    "불만 분류",
    "PMS 정보 추출",
    "UDI 검증",
    "변경관리 검토",
    "요구사항 분석",
    "테스트 생성",
    "위험관리 추출",
    "사이버보안 분류",
    "기술문서 누락 탐지",
]


def generate(count=1000):
    for i in range(count):
        # Family determines split, preventing template leakage across partitions.
        family = i % 100
        split = "test" if family >= 90 else "validation" if family >= 80 else "train"
        task = TASKS[i % len(TASKS)]
        text = f"합성 문서 SYN-{i:06d}. 장비 부품 {i % 31}. 검토 유형 {task}. 담당자 확인란이 비어 있음. 양식 계열 {family}."
        output = json.dumps(
            {
                "document_type": task,
                "summary": "담당자 확인 누락",
                "review_required": True,
                "references": [],
                "status": "pending_review",
            },
            ensure_ascii=False,
        )
        yield {
            "instruction": "제공된 합성 문서의 누락 항목을 JSON으로 구조화하라. 전문가 검토 필요.",
            "input": text,
            "output": output,
            "messages": [{"role": "user", "content": text}, {"role": "assistant", "content": output}],
            "chosen": output,
            "rejected": "모든 규정을 준수합니다.",
            "metadata": {
                "dataset_id": hashlib.sha256(text.encode()).hexdigest(),
                "document_id": f"SYN-{i:06d}",
                "template_id": family,
                "split": split,
                "source_type": "synthetic",
                "task_type": task,
                "difficulty": "basic",
                "language": "ko",
                "version": "1.0",
                "generated_at": datetime.now(timezone.utc).isoformat(),
                "validation_status": "syntactic_only",
            },
        }


if __name__ == "__main__":
    path = Path("datasets/synthetic/medical_device.jsonl")
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("".join(json.dumps(r, ensure_ascii=False) + "\n" for r in generate()), encoding="utf-8")
    print(path, 1000)
