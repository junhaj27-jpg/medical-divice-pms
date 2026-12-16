import math
import re
from collections import Counter


def tokenize(s):
    return re.findall(r"\w+", s.lower())


def bm25(query, texts):
    docs = [tokenize(x) for x in texts]
    avg = sum(map(len, docs)) / len(docs) if docs else 1
    scores = []
    for doc in docs:
        tf = Counter(doc)
        score = 0.0
        for term in set(tokenize(query)):
            df = sum(term in d for d in docs)
            idf = math.log(1 + (len(docs) - df + 0.5) / (df + 0.5))
            f = tf[term]
            score += idf * (f * 2.5) / (f + 1.5 * (0.25 + 0.75 * len(doc) / max(avg, 1))) if f else 0
        scores.append(score)
    return scores


def rrf(rankings, k=60):
    scores = {}
    for ranking in rankings:
        for rank, item in enumerate(ranking, 1):
            scores[item] = scores.get(item, 0) + 1 / (k + rank)
    return sorted(scores, key=scores.get, reverse=True)


def extract(raw, suffix):
    import io

    if suffix == ".pdf":
        from pypdf import PdfReader

        return [(i + 1, p.extract_text() or "") for i, p in enumerate(PdfReader(io.BytesIO(raw)).pages)]
    if suffix == ".docx":
        from docx import Document

        return [(1, "\n".join(p.text for p in Document(io.BytesIO(raw)).paragraphs))]
    if suffix not in {".txt", ".md", ".csv", ".json"}:
        raise ValueError("Unsupported extension")
    text = raw.decode("utf-8-sig")
    if suffix == ".json":
        import json

        json.loads(text)
    return [(1, text)]
