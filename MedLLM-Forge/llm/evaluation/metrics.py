import math
import re
from collections import Counter


def tokens(s):
    return re.findall(r"\w+", s.casefold())


def quality(prediction, reference):
    p, r = tokens(prediction), tokens(reference)
    overlap = sum((Counter(p) & Counter(r)).values())
    precision = overlap / len(p) if p else float(not r)
    recall = overlap / len(r) if r else float(not p)
    row = [0] * (len(r) + 1)
    for word in p:
        previous = row[:]
        for j, other in enumerate(r, 1):
            row[j] = previous[j - 1] + 1 if word == other else max(previous[j], row[j - 1])
    return dict(
        exact_match=float(prediction.strip() == reference.strip()),
        precision=precision,
        recall=recall,
        f1=2 * precision * recall / (precision + recall) if precision + recall else 0,
        rouge_l=2 * row[-1] / (len(p) + len(r)) if p or r else 1,
    )


def retrieval(ranked, relevant, k):
    if not relevant:
        return {"status": "SKIPPED", "reason": "Ground truth required"}
    seen = set()
    unique = []
    for item in ranked:
        if item not in seen:
            unique.append(item)
            seen.add(item)
    hits = [int(x in relevant) for x in unique[:k]]
    ideal = sum(1 / math.log2(i + 2) for i in range(min(k, len(relevant))))
    return {
        "recall_at_k": sum(hits) / len(relevant),
        "mrr": next((1 / (i + 1) for i, x in enumerate(hits) if x), 0),
        "ndcg": sum(x / math.log2(i + 2) for i, x in enumerate(hits)) / ideal,
    }
