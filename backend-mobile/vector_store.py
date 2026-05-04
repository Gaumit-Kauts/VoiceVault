from rag_types import EmbeddedChunk


def cosine_similarity(left: list[float], right: list[float]) -> float:
    if not left or not right or len(left) != len(right):
        return 0.0
    return sum(a * b for a, b in zip(left, right))


class InMemoryVectorStore:
    def search(
        self,
        query_embedding: list[float],
        chunks: list[EmbeddedChunk],
        limit: int = 10,
    ) -> list[dict]:
        scored = []
        for chunk in chunks:
            score = cosine_similarity(query_embedding, chunk.embedding)
            if score <= 0:
                continue
            scored.append({
                "chunk_id": chunk.chunk_id,
                "text": chunk.text,
                "start_time_seconds": chunk.start_time_seconds,
                "end_time_seconds": chunk.end_time_seconds,
                "score": round(score, 4),
            })

        scored.sort(key=lambda item: item["score"], reverse=True)
        return scored[:limit]
