from embedding_pipeline import EmbeddingPipeline
from rag_types import EmbeddedChunk
from transcript_pipeline import SelectiveContentReducer, TranscriptChunk, TranscriptChunker
from vector_store import InMemoryVectorStore


class MobileRagPipeline:
    def __init__(self):
        self.chunker = TranscriptChunker()
        self.reducer = SelectiveContentReducer()
        self.embedding_pipeline = EmbeddingPipeline()
        self.vector_store = InMemoryVectorStore()

    def index_transcript(
        self,
        transcript_text: str,
        use_selective_content_reduction: bool,
        use_quantization: bool,
        use_pca: bool,
    ) -> tuple[list[TranscriptChunk], list[EmbeddedChunk]]:
        chunks = self.chunker.chunk(transcript_text)
        if use_selective_content_reduction:
            chunks = self.reducer.filter(chunks)

        embedded_chunks = self.embedding_pipeline.embed_chunks(
            chunks,
            use_pca=use_pca,
            use_quantization=use_quantization,
        )
        return chunks, embedded_chunks

    def search(
        self,
        query: str,
        embedded_chunks: list[EmbeddedChunk],
    ) -> list[dict]:
        query_embedding = self.embedding_pipeline.model.embed_text(query)
        if embedded_chunks and len(query_embedding) != len(embedded_chunks[0].embedding):
            query_embedding = query_embedding[:len(embedded_chunks[0].embedding)]
        return self.vector_store.search(query_embedding, embedded_chunks)
