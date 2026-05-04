import hashlib
import math

from rag_types import EmbeddedChunk, TranscriptChunk
from transcript_pipeline import tokenize


class HashEmbeddingModel:
    def __init__(self, dimension: int = 128):
        self.dimension = dimension

    def embed_text(self, text: str) -> list[float]:
        if not text.strip():
            return [0.0] * self.dimension

        vector = [0.0] * self.dimension
        tokens = list(tokenize(text))
        if not tokens:
            return vector

        for token in tokens:
            digest = hashlib.sha256(token.encode("utf-8")).digest()
            index = int.from_bytes(digest[:4], "big") % self.dimension
            sign = 1.0 if digest[4] % 2 == 0 else -1.0
            vector[index] += sign

        norm = math.sqrt(sum(value * value for value in vector))
        if norm == 0:
            return vector
        return [value / norm for value in vector]


class PcaReducer:
    def reduce(self, embedding: list[float], enabled: bool) -> list[float]:
        if not enabled:
            return embedding
        target_dim = min(64, len(embedding))
        return embedding[:target_dim]


class Quantizer:
    def quantize(self, embedding: list[float], enabled: bool) -> list[float]:
        if not enabled:
            return embedding
        return [round(value, 2) for value in embedding]


class EmbeddingPipeline:
    def __init__(self):
        self.model = HashEmbeddingModel()
        self.reducer = PcaReducer()
        self.quantizer = Quantizer()

    def embed_chunks(
        self,
        chunks: list[TranscriptChunk],
        use_pca: bool,
        use_quantization: bool,
    ) -> list[EmbeddedChunk]:
        embedded_chunks: list[EmbeddedChunk] = []
        for chunk in chunks:
            embedding = self.model.embed_text(chunk.text)
            embedding = self.reducer.reduce(embedding, enabled=use_pca)
            embedding = self.quantizer.quantize(embedding, enabled=use_quantization)
            embedded_chunks.append(
                EmbeddedChunk(
                    chunk_id=chunk.chunk_id,
                    text=chunk.text,
                    start_time_seconds=chunk.start_time_seconds,
                    end_time_seconds=chunk.end_time_seconds,
                    embedding=embedding,
                )
            )
        return embedded_chunks
