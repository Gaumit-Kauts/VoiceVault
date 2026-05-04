from dataclasses import dataclass


@dataclass(slots=True)
class TranscriptChunk:
    chunk_id: str
    text: str
    start_time_seconds: float
    end_time_seconds: float


@dataclass(slots=True)
class EmbeddedChunk:
    chunk_id: str
    text: str
    start_time_seconds: float
    end_time_seconds: float
    embedding: list[float]
