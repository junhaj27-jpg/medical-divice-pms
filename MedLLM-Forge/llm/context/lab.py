import time
from rag.retrieval import bm25
from llm.inference_engine import CustomInferenceEngine, GenerationOptions

DOCUMENT_TYPES = {"requirements", "design", "test_report", "change_control", "CAPA", "PMS"}


def synthetic_document(length=512, position="middle", document_type="CAPA"):
    if (
        not 64 <= length <= 32768
        or position not in {"start", "middle", "end"}
        or document_type not in DOCUMENT_TYPES
    ):
        raise ValueError("Bounded synthetic length, known document type and needle position required")
    needle = "DEVICE-ID: SYN-0042"
    filler = (f"Synthetic {document_type} review evidence. " * (length // 20 + 1))[:length]
    offset = {"start": 0, "middle": (length - len(needle)) // 2, "end": length - len(needle)}[position]
    text = filler[:offset] + needle + filler[offset + len(needle) :]
    return {
        "text": text,
        "expected": "SYN-0042",
        "needle": needle,
        "offset": offset,
        "length_bytes": len(text.encode()),
        "position": position,
        "document_type": document_type,
        "source": "synthetic",
    }


async def evaluate_context(
    lengths=(512, 1024), methods=("full", "rag"), positions=("start", "middle", "end"), max_chunks=16
):
    if len(lengths) > 7 or len(methods) > 5 or not 1 <= max_chunks <= 128:
        raise ValueError("Bounded context experiment budget required")
    allowed = {"full", "sliding", "chunked", "hierarchical", "rag"}
    if not set(methods) <= allowed:
        raise ValueError("Unknown context method; prefix caching uses engine KV, not a cross-request feature")
    engine = CustomInferenceEngine()
    await engine.load_model()
    rows = []
    try:
        window = min(64, engine.runner.model.config.max_sequence_length - 32)
        for length in lengths:
            for position in positions:
                document = synthetic_document(length, position)
                for method in methods:
                    if method == "full" and length + 20 > engine.runner.model.config.max_sequence_length:
                        rows.append(
                            {
                                "length": length,
                                "position": position,
                                "method": method,
                                "status": "SKIPPED",
                                "reason": "Actual Tiny context window is 128 byte tokens",
                            }
                        )
                        continue
                    started = time.perf_counter()
                    stride = window // 2 if method == "sliding" else window
                    chunks = [(i, document["text"][i : i + window]) for i in range(0, length, stride)]
                    selected = chunks
                    if method == "full":
                        selected = [(0, document["text"])]
                    elif method == "rag":
                        scores = bm25("DEVICE ID SYN 0042", [text for _, text in chunks])
                        selected = [chunks[max(range(len(chunks)), key=lambda i: scores[i])]]
                    exhausted = len(selected) > max_chunks
                    selected = selected[:max_chunks]
                    outputs = []
                    for _, text in selected:
                        result = await engine.generate(
                            "synthetic-context", text + " ID?", GenerationOptions(max_new_tokens=8)
                        )
                        outputs.append(result["text"])
                    if method == "hierarchical":
                        combined = " ".join(outputs)
                        byte_ids = engine.tokenizer.tokenizer.encode(combined, bos=False)[:80]
                        reduced = engine.tokenizer.decode(byte_ids)
                        result = await engine.generate(
                            "synthetic-context", reduced + " ID?", GenerationOptions(max_new_tokens=8)
                        )
                        outputs = [result["text"]]
                    evidence_found = any(document["needle"] in text for _, text in selected)
                    rows.append(
                        {
                            "length": length,
                            "position": position,
                            "method": method,
                            "status": "PARTIAL" if exhausted else "VERIFIED",
                            "chunk_budget_exhausted": exhausted,
                            "evaluated_chunks": len(selected),
                            "total_chunks": len(chunks),
                            "generation_exact_id": int(any(document["expected"] in text for text in outputs)),
                            "evidence_location_recall": int(evidence_found),
                            "information_missing": int(not evidence_found),
                            "needle_byte_offset": document["offset"],
                            "selected_byte_offsets": [i for i, _ in selected],
                            "latency_s": time.perf_counter() - started,
                            "kv_bytes_after": engine.cache.bytes,
                        }
                    )
    finally:
        await engine.unload_model()
    return {
        "status": "PARTIAL" if any(row["status"] != "VERIFIED" for row in rows) else "VERIFIED",
        "mode": "measured_synthetic_cpu",
        "results": rows,
        "model_context_window": 128,
        "pretrained": False,
        "scope": "Tiny educational generation plus measured lexical evidence retrieval; no long-context model capability claim",
    }
