"""Optional persistent dense retrieval. Payload owner filter is mandatory."""

import os


class DenseStore:
    def __init__(self):
        from qdrant_client import QdrantClient
        from sentence_transformers import SentenceTransformer

        self.client = QdrantClient(url=os.getenv("QDRANT_URL", "http://localhost:6333"))
        self.encoder = SentenceTransformer(
            os.getenv("EMBEDDING_MODEL", "sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2"),
            trust_remote_code=False,
        )
        self.collection = "forge_chunks"

    def index(self, rows):
        from qdrant_client.models import VectorParams, Distance, PointStruct

        if not self.client.collection_exists(self.collection):
            self.client.create_collection(
                self.collection,
                vectors_config=VectorParams(
                    size=self.encoder.get_sentence_embedding_dimension(), distance=Distance.COSINE
                ),
            )
        vectors = self.encoder.encode([r["text"] for r in rows], normalize_embeddings=True)
        self.client.upsert(
            self.collection,
            points=[PointStruct(id=r["id"], vector=v.tolist(), payload=r) for r, v in zip(rows, vectors)],
        )

    def search(self, query, owner, limit=10):
        from qdrant_client.models import Filter, FieldCondition, MatchValue

        return self.client.query_points(
            self.collection,
            query=self.encoder.encode(query, normalize_embeddings=True).tolist(),
            query_filter=Filter(must=[FieldCondition(key="owner", match=MatchValue(value=owner))]),
            limit=limit,
        ).points
