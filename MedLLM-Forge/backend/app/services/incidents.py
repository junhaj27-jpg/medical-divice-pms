import re
from backend.app.services.data import PII

PATTERNS = [
    (
        "GPU_MEMORY",
        "HIGH",
        r"cuda.*out of memory|cuda oom",
        "GPU 메모리 부족 신호",
        ["batch/context 또는 동시 요청 축소 검토", "실측 VRAM과 다른 프로세스 점유 확인"],
    ),
    (
        "MODEL_LOADING",
        "HIGH",
        r"cannot load|model load.*fail",
        "모델 로드 실패 신호",
        ["경로·권한·manifest·safetensors 확인"],
    ),
    (
        "TOKENIZER",
        "MEDIUM",
        r"tokenizer.*error|token_type_ids",
        "Tokenizer 오류 신호",
        ["tokenizer/model 버전 및 입력 필드 확인"],
    ),
    ("TIMEOUT", "HIGH", r"timeout|timed out", "요청 시간 제한 신호", ["queue/latency/설정된 timeout 확인"]),
    (
        "OUTPUT_JSON",
        "MEDIUM",
        r"invalid json|jsondecodeerror",
        "JSON 형식 오류 신호",
        ["schema와 출력 validator 확인"],
    ),
    ("WORKER", "HIGH", r"worker.*(fail|lost|dead)", "worker 장애 신호", ["heartbeat와 checkpoint 존재 확인"]),
    (
        "DATABASE",
        "HIGH",
        r"connection refused|operationalerror|database.*fail",
        "연결 장애 신호",
        ["DB/Redis endpoint와 health 확인"],
    ),
]


def analyze_logs(text):
    text = PII.sub("[REDACTED]", text)
    text = re.sub(r"(?i)(bearer|api[_-]?key|password|token)\s*[:= ]+\S+", r"\1 [REDACTED]", text)
    findings = []
    for kind, severity, pattern, summary, actions in PATTERNS:
        lines = [line[:300] for line in text.splitlines() if re.search(pattern, line, re.I)]
        if lines:
            findings.append(
                {
                    "incident_type": kind,
                    "severity": severity,
                    "summary": summary,
                    "evidence": lines[:10],
                    "possible_causes": [{"claim": summary, "status": "hypothesis_not_confirmed"}],
                    "recommended_actions": actions,
                    "confidence": None,
                    "human_review_required": True,
                    "read_only": True,
                }
            )
    return {
        "findings": findings,
        "mode": "deterministic_log_patterns",
        "commands_executed": False,
        "limitations": "Pattern match is evidence of symptom, not confirmed root cause; utilization/quality drift requires metric baseline",
    }
