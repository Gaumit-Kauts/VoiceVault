import re
import uuid

from rag_types import TranscriptChunk


def tokenize(text: str) -> set[str]:
    return set(re.findall(r"[a-z0-9]+", text.lower()))


class TranscriptChunker:
    def __init__(self, words_per_chunk: int = 40):
        self.words_per_chunk = words_per_chunk

    def chunk(self, transcript_text: str) -> list[TranscriptChunk]:
        words = transcript_text.split()
        chunks: list[TranscriptChunk] = []

        for index in range(0, len(words), self.words_per_chunk):
            text = " ".join(words[index:index + self.words_per_chunk]).strip()
            if not text:
                continue
            chunks.append(
                TranscriptChunk(
                    chunk_id=str(uuid.uuid4()),
                    text=text,
                    start_time_seconds=float(index),
                    end_time_seconds=float(index + len(text.split())),
                )
            )
        return chunks


class SelectiveContentReducer:
    def filter(self, chunks: list[TranscriptChunk]) -> list[TranscriptChunk]:
        return [chunk for chunk in chunks if not self._is_low_value(chunk.text)]

    def _is_low_value(self, text: str) -> bool:
        lowered = text.lower().strip()
        if len(lowered.split()) < 4:
            return True
        if len(tokenize(lowered)) < 3:
            return True
        if lowered in {"um", "uh", "okay okay okay", "test test test"}:
            return True
        return False
