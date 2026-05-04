import os
import uuid
from datetime import datetime, timezone
from pathlib import Path

from flask import Blueprint, current_app, jsonify, request
from rag_types import EmbeddedChunk
from werkzeug.utils import secure_filename
from rag_pipeline import MobileRagPipeline
from transcript_pipeline import tokenize


mobile_api = Blueprint("mobile_api", __name__, url_prefix="/api/mobile")

ALLOWED_MEDIA_EXTENSIONS = {
    "mp4",
    "mov",
    "mkv",
    "webm",
    "m4a",
    "mp3",
    "wav",
    "ogg",
    "flac",
}
RAG_PIPELINE = MobileRagPipeline()


def _utc_now() -> str:
    return datetime.now(timezone.utc).isoformat()


def _error(message: str, status: int = 400):
    return jsonify({"error": message}), status


def _allowed_file(filename: str) -> bool:
    if "." not in filename:
        return False
    return filename.rsplit(".", 1)[1].lower() in ALLOWED_MEDIA_EXTENSIONS


def _store():
    store = current_app.config["STORE"]
    return store.data if hasattr(store, "data") else store


def _persist_store():
    store = current_app.config["STORE"]
    if hasattr(store, "save"):
        store.save()


def _upload_dir() -> Path:
    upload_dir = Path(current_app.config["UPLOAD_DIR"])
    upload_dir.mkdir(parents=True, exist_ok=True)
    return upload_dir


@mobile_api.get("/health")
def health_check():
    return jsonify({
        "status": "running",
        "service": "VoiceVault Mobile API",
    })


@mobile_api.post("/vaults")
def create_vault():
    payload = request.get_json(silent=True) or {}
    device_name = (payload.get("device_name") or "").strip()
    platform = (payload.get("platform") or "").strip().lower()

    if not device_name:
        return _error("device_name is required")

    if platform not in {"ios", "android"}:
        return _error("platform must be either 'ios' or 'android'")

    vault_id = str(uuid.uuid4())
    vault = {
        "vault_id": vault_id,
        "device_name": device_name,
        "platform": platform,
        "created_at": _utc_now(),
        "media_count": 0,
    }
    _store()["vaults"][vault_id] = vault
    _persist_store()

    return jsonify({
        "vault_id": vault_id,
        "message": "Vault created successfully",
    }), 201


@mobile_api.get("/vaults/<vault_id>")
def get_vault(vault_id: str):
    vault = _store()["vaults"].get(vault_id)
    if not vault:
        return _error("Vault not found", 404)

    return jsonify(vault)


@mobile_api.post("/media/upload")
def upload_media():
    file = request.files.get("file")
    vault_id = (request.form.get("vault_id") or "").strip()
    media_type = (request.form.get("media_type") or "").strip().lower()
    source = (request.form.get("source") or "").strip().lower()

    if not vault_id:
        return _error("vault_id is required")

    if vault_id not in _store()["vaults"]:
        return _error("Vault not found", 404)

    if not file or not file.filename:
        return _error("file is required")

    if media_type not in {"audio", "video"}:
        return _error("media_type must be either 'audio' or 'video'")

    if source not in {"gallery", "files", "recording"}:
        return _error("source must be one of: gallery, files, recording")

    original_filename = secure_filename(file.filename)
    if not original_filename:
        return _error("filename is invalid")

    if not _allowed_file(original_filename):
        allowed = ", ".join(sorted(ALLOWED_MEDIA_EXTENSIONS))
        return _error(f"file type is not supported. Allowed: {allowed}")

    media_id = str(uuid.uuid4())
    saved_name = f"{media_id}_{original_filename}"
    saved_path = _upload_dir() / saved_name
    file.save(saved_path)

    media_record = {
        "media_id": media_id,
        "vault_id": vault_id,
        "filename": original_filename,
        "media_type": media_type,
        "source": source,
        "storage_path": str(saved_path),
        "upload_status": "completed",
        "transcription_status": "pending",
        "index_status": "pending",
        "created_at": _utc_now(),
        "size_bytes": saved_path.stat().st_size,
    }

    _store()["media"][media_id] = media_record
    _store()["vaults"][vault_id]["media_count"] += 1
    _persist_store()

    return jsonify({
        "media_id": media_id,
        "vault_id": vault_id,
        "status": "uploaded",
        "message": "Media uploaded successfully",
    }), 201


@mobile_api.get("/media")
def list_media():
    vault_id = (request.args.get("vault_id") or "").strip()
    if not vault_id:
        return _error("vault_id is required")

    if vault_id not in _store()["vaults"]:
        return _error("Vault not found", 404)

    items = [
        {
            "media_id": item["media_id"],
            "filename": item["filename"],
            "media_type": item["media_type"],
            "status": item["index_status"],
        }
        for item in _store()["media"].values()
        if item["vault_id"] == vault_id
    ]

    return jsonify({"items": items})


@mobile_api.get("/media/<media_id>")
def get_media(media_id: str):
    item = _store()["media"].get(media_id)
    if not item:
        return _error("Media not found", 404)

    return jsonify(item)


@mobile_api.post("/media/<media_id>/extract-audio")
def extract_audio(media_id: str):
    item = _store()["media"].get(media_id)
    if not item:
        return _error("Media not found", 404)

    if item["media_type"] != "video":
        return jsonify({
            "media_id": media_id,
            "status": "skipped",
            "message": "Audio extraction is only needed for video files",
        })

    item["audio_extraction_status"] = "completed"
    _persist_store()
    return jsonify({
        "media_id": media_id,
        "status": "audio_extracted",
    })


@mobile_api.post("/media/<media_id>/transcribe")
def transcribe_media(media_id: str):
    item = _store()["media"].get(media_id)
    if not item:
        return _error("Media not found", 404)

    payload = request.get_json(silent=True) or {}
    transcript_text = (payload.get("transcript_text") or "").strip()
    transcript_source = (payload.get("transcript_source") or "backend").strip().lower()
    language = (payload.get("language") or "en").strip().lower()

    # For now, I allow the caller to send transcript_text directly so the
    # mobile app can upload native transcripts later. If no transcript is
    # provided, I create a placeholder backend transcript.
    if not transcript_text:
        transcript_text = (
            f"Transcript placeholder for {item['filename']}. "
            f"This media came from {item['source']} and is ready for indexing."
        )

    item["transcript_text"] = transcript_text
    item["language"] = language
    item["transcript_source"] = transcript_source
    item["transcription_status"] = "completed"
    _persist_store()

    return jsonify({
        "media_id": media_id,
        "transcription_status": "completed",
    })


@mobile_api.get("/media/<media_id>/transcript")
def get_transcript(media_id: str):
    item = _store()["media"].get(media_id)
    if not item:
        return _error("Media not found", 404)

    return jsonify({
        "media_id": media_id,
        "transcript_text": item.get("transcript_text", ""),
        "segments": item.get("transcript_segments", []),
    })


@mobile_api.post("/media/<media_id>/index")
def index_media(media_id: str):
    item = _store()["media"].get(media_id)
    if not item:
        return _error("Media not found", 404)

    transcript_text = (item.get("transcript_text") or "").strip()
    if not transcript_text:
        return _error("Transcript is required before indexing")

    payload = request.get_json(silent=True) or {}
    use_selective_content_reduction = bool(payload.get("use_selective_content_reduction", True))
    use_quantization = bool(payload.get("use_quantization", False))
    use_pca = bool(payload.get("use_pca", False))

    chunks, embedded_chunks = RAG_PIPELINE.index_transcript(
        transcript_text=transcript_text,
        use_selective_content_reduction=use_selective_content_reduction,
        use_quantization=use_quantization,
        use_pca=use_pca,
    )

    item["chunks"] = [
        {
            "chunk_id": chunk.chunk_id,
            "text": chunk.text,
            "start_time_seconds": chunk.start_time_seconds,
            "end_time_seconds": chunk.end_time_seconds,
        }
        for chunk in chunks
    ]
    item["embedded_chunks"] = [
        {
            "chunk_id": chunk.chunk_id,
            "text": chunk.text,
            "start_time_seconds": chunk.start_time_seconds,
            "end_time_seconds": chunk.end_time_seconds,
            "embedding": chunk.embedding,
        }
        for chunk in embedded_chunks
    ]
    item["index_status"] = "completed"
    item["index_config"] = {
        "use_selective_content_reduction": use_selective_content_reduction,
        "use_quantization": use_quantization,
        "use_pca": use_pca,
    }
    _persist_store()

    return jsonify({
        "media_id": media_id,
        "index_status": "completed",
        "chunk_count": len(item["chunks"]),
    })


@mobile_api.get("/media/<media_id>/chunks")
def get_chunks(media_id: str):
    item = _store()["media"].get(media_id)
    if not item:
        return _error("Media not found", 404)

    return jsonify({
        "media_id": media_id,
        "chunks": item.get("chunks", []),
    })


@mobile_api.post("/search")
def search_media():
    payload = request.get_json(silent=True) or {}
    vault_id = (payload.get("vault_id") or "").strip()
    query = (payload.get("query") or "").strip()

    if not vault_id:
        return _error("vault_id is required")
    if vault_id not in _store()["vaults"]:
        return _error("Vault not found", 404)
    if not query:
        return _error("query is required")

    results = []
    for item in _store()["media"].values():
        if item["vault_id"] != vault_id:
            continue
        embedded_chunks: list[EmbeddedChunk] = []
        for chunk in item.get("embedded_chunks", []):
            embedded_chunks.append(
                EmbeddedChunk(
                    chunk_id=chunk["chunk_id"],
                    text=chunk["text"],
                    start_time_seconds=chunk["start_time_seconds"],
                    end_time_seconds=chunk["end_time_seconds"],
                    embedding=chunk["embedding"],
                )
            )
        for match in RAG_PIPELINE.search(query, embedded_chunks):
            results.append({
                "media_id": item["media_id"],
                "filename": item["filename"],
                "score": match["score"],
                "snippet": match["text"],
                "start_time_seconds": match["start_time_seconds"],
                "chunk_id": match["chunk_id"],
            })

    results.sort(key=lambda item: item["score"], reverse=True)
    return jsonify({"results": results[:10]})


@mobile_api.post("/search/explain")
def explain_search_result():
    payload = request.get_json(silent=True) or {}
    query = (payload.get("query") or "").strip()
    chunk_id = (payload.get("chunk_id") or "").strip()

    if not query:
        return _error("query is required")
    if not chunk_id:
        return _error("chunk_id is required")

    for item in _store()["media"].values():
        for chunk in item.get("chunks", []):
            if chunk["chunk_id"] == chunk_id:
                query_tokens = tokenize(query)
                chunk_tokens = tokenize(chunk["text"])
                overlap = sorted(query_tokens & chunk_tokens)
                return jsonify({
                    "explanation": (
                        "This result matched because the transcript chunk shares "
                        f"these query words: {', '.join(overlap) or 'none'}."
                    )
                })

    return _error("Chunk not found", 404)


@mobile_api.get("/jobs/<media_id>/status")
def get_job_status(media_id: str):
    item = _store()["media"].get(media_id)
    if not item:
        return _error("Media not found", 404)

    return jsonify({
        "media_id": media_id,
        "upload_status": item.get("upload_status", "pending"),
        "transcription_status": item.get("transcription_status", "pending"),
        "index_status": item.get("index_status", "pending"),
    })
