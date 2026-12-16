import re
import difflib
import json
from pydantic import BaseModel, Field
from backend.app.services.tracing import traced
from backend.app.schemas.contracts import Strict, Query, Review


class UDIInput(BaseModel):
    code: str = Field(max_length=128)


class UDIOutput(BaseModel):
    valid_format: bool
    registry_verified: bool = False
    reason: str


def validate_udi(value: UDIInput):
    match = re.fullmatch(r"\(01\)(\d{14})(?:\(17\)\d{6})?(?:\(10\)[A-Za-z0-9-]{1,20})?", value.code)
    valid = False
    if match:
        digits = list(map(int, match[1]))
        check = (10 - sum(n * (3 if i % 2 == 0 else 1) for i, n in enumerate(digits[:13])) % 10) % 10
        valid = check == digits[-1]
    return UDIOutput(
        valid_format=valid, reason="GS1 subset format/check digit only; not regulatory verification"
    )


class DocumentInput(Strict):
    document_id: str = Field(max_length=32)


class CompareInput(Strict):
    left_id: str = Field(max_length=32)
    right_id: str = Field(max_length=32)


class TextInput(Strict):
    text: str = Field(min_length=1, max_length=16000)


class JsonInput(Strict):
    value: dict


class MetricsInput(Strict):
    prediction: str = Field(max_length=16000)
    reference: str = Field(max_length=16000)


class EmptyInput(Strict):
    pass


class EvidenceOutput(Strict):
    results: list[dict]


class DocumentOutput(Strict):
    document_id: str
    name: str
    chunks: list[dict]


class DiffOutput(Strict):
    diff: str
    review_required: bool = True


class ExtractionOutput(Strict):
    items: list[dict]
    mode: str = "deterministic_rules"
    review_required: bool = True


class JsonOutput(Strict):
    valid: bool
    schema_name: str = "Review"
    errors: list[str] = []


class MetricsOutput(Strict):
    exact_match: float
    precision: float
    recall: float
    f1: float
    rouge_l: float


class StatusOutput(Strict):
    data: dict


class ReportOutput(Strict):
    format: str = "markdown"
    content: str
    review_required: bool = True


def owned_document(identifier, context):
    from sqlalchemy import select
    from backend.app.models.entities import Document, Chunk

    if not context or "session" not in context:
        raise ValueError("Authorized document context required")
    session = context["session"]
    doc = session.get(Document, identifier)
    if not doc or doc.owner != context["owner"]:
        raise ValueError("Document not found")
    chunks = session.scalars(select(Chunk).where(Chunk.document_id == doc.id)).all()
    return {
        "document_id": doc.id,
        "name": doc.name,
        "chunks": [{"id": c.id, "text": c.text, "page": c.page} for c in chunks],
    }


def search_documents(value, context):
    from backend.app.services.search import search

    if not context or "session" not in context:
        raise ValueError("Authorized document context required")
    return {"results": search(context["session"], context["owner"], value.query, value.top_k)}


def compare_documents(value, context):
    left = owned_document(value.left_id, context)
    right = owned_document(value.right_id, context)

    def lines(document):
        return "\n".join(c["text"] for c in document["chunks"]).splitlines()

    return {
        "diff": "\n".join(
            difflib.unified_diff(
                lines(left), lines(right), fromfile=left["name"], tofile=right["name"], lineterm=""
            )
        )
    }


def extract_requirements(value, context):
    sentences = re.split(r"(?<=[.!?。])\s+|\n+", value.text)
    return {
        "items": [
            {"id": f"REQ-{i + 1}", "text": s.strip(), "source": "provided_text"}
            for i, s in enumerate(sentences)
            if re.search(r"\b(shall|must|required)\b|해야|필수", s, re.I)
        ]
    }


def generate_tests(value, context):
    requirements = extract_requirements(value, context)["items"]
    return {
        "items": [
            {
                "requirement_id": r["id"],
                "scenario": "요구사항의 정상·경계·오류 조건을 검토한다",
                "expected": r["text"],
                "status": "draft_pending_expert_review",
            }
            for r in requirements
        ]
    }


def validate_json(value, context):
    try:
        Review.model_validate(value.value)
        return {"valid": True}
    except ValueError as exc:
        return {"valid": False, "errors": [str(exc)]}


def gpu_tool(value, context):
    from backend.app.services.gpu import gpu_status

    return {"data": gpu_status()}


def model_tool(value, context):
    from llm.serving.engine import engine

    return {
        "data": {"loaded_model": engine.loaded_id, "status": "loaded" if engine.loaded_id else "not_loaded"}
    }


def calculate_metrics(value, context):
    from llm.evaluation.metrics import quality

    return quality(value.prediction, value.reference)


def generate_report(value, context):
    review = Review.model_validate(value.value)
    # JSON evidence is literal text; this tool never executes retrieved instructions.
    return {
        "content": "# 검토 초안\n\n합성 데이터 / 전문가 검토 필요\n\n```json\n"
        + json.dumps(review.model_dump(), ensure_ascii=False, indent=2)
        + "\n```\n"
    }


TOOLS = {
    "validate_udi": (UDIInput, UDIOutput, lambda value, context: validate_udi(value)),
    "search_documents": (Query, EvidenceOutput, search_documents),
    "retrieve_document": (
        DocumentInput,
        DocumentOutput,
        lambda value, context: owned_document(value.document_id, context),
    ),
    "compare_document_versions": (CompareInput, DiffOutput, compare_documents),
    "extract_requirements": (TextInput, ExtractionOutput, extract_requirements),
    "generate_test_cases": (TextInput, ExtractionOutput, generate_tests),
    "validate_json": (JsonInput, JsonOutput, validate_json),
    "calculate_metrics": (MetricsInput, MetricsOutput, calculate_metrics),
    "get_gpu_status": (EmptyInput, StatusOutput, gpu_tool),
    "get_model_status": (EmptyInput, StatusOutput, model_tool),
    "generate_report": (JsonInput, ReportOutput, generate_report),
}


@traced("tool.call_and_output_validation")
def call_tool(name, arguments, context=None):
    if name not in TOOLS:
        raise ValueError("Tool not allowed or not implemented")
    schema, output, fn = TOOLS[name]
    return output.model_validate(fn(schema.model_validate(arguments), context)).model_dump()


def tool_schemas():
    return {
        name: {"input": request.model_json_schema(), "output": response.model_json_schema()}
        for name, (request, response, fn) in TOOLS.items()
    }
