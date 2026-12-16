import time
from backend.app.schemas.contracts import Review

NODES = [
    "orchestrator",
    "document",
    "retrieval",
    "regulatory",
    "quality",
    "validation",
    "report_agent",
    "model_evaluation",
]


def run_workflow(query, hits):
    # Deterministic evidence workflow; model evaluator requires separate answer/ground-truth inputs.
    from langgraph.graph import StateGraph, START, END
    from typing import TypedDict

    class State(TypedDict):
        query: str
        hits: list
        trace: list
        report: dict

    graph = StateGraph(State)

    def node(name):
        def execute(state):
            start = time.perf_counter()
            report = state.get("report", {})
            status = "VERIFIED"
            if name == "validation":
                report = Review(
                    document_type="미분류",
                    summary="검색 근거를 전문가가 검토해야 합니다."
                    if hits
                    else "근거 부족으로 답변을 유보합니다.",
                    references=[h["id"] for h in hits],
                    status="pending_review" if hits else "insufficient_evidence",
                ).model_dump()
            if name == "model_evaluation":
                status = "SKIPPED"
            entry = {
                "agent": name,
                "duration_s": time.perf_counter() - start,
                "tokens": 0,
                "retries": 0,
                "status": status,
                "mode": "deterministic_evidence_review",
            }
            return {"trace": state.get("trace", []) + [entry], "report": report}

        return execute

    for name in NODES:
        graph.add_node(name, node(name))
    for left, right in zip([START] + NODES, NODES + [END]):
        graph.add_edge(left, right)
    result = graph.compile().invoke(
        {"query": query, "hits": hits, "trace": [], "report": {}}, {"recursion_limit": 12}
    )
    return result
