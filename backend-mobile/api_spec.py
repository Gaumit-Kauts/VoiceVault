"""
VoiceVault Mobile API specification.

This file is intentionally a planning artifact, not a runnable API module.
I am using the existing Flask backend style so the mobile backend can follow
the same structure when implementation starts.

Scope for the first mobile version:
- video and audio only
- no authentication
- permission-based media import on the device
- backend used for transcription fallback, indexing support, and search support

Important boundary:
- the backend cannot directly fetch files from the phone gallery or device storage
- only the mobile app can access those files after the user grants permission
- the backend only receives files after the mobile app imports and uploads them
"""

from flask import Blueprint


# I will keep the mobile API under its own blueprint so it does not get mixed
# with the existing web routes.
mobile_api = Blueprint("mobile_api", __name__, url_prefix="/api/mobile")


# IMPORTANT:
# Gallery access is not a backend API responsibility.
# If I want to fetch all videos or audio files from a device, that work must
# happen inside the mobile app after the user grants permission.
# The backend should only handle uploaded files after that step.


# ---------------------------------------------------------------------------
# Health
# ---------------------------------------------------------------------------

# GET /api/mobile/health
# Purpose:
# - Lets the mobile app verify that the backend is reachable.
# - Useful for app startup checks and debugging.
#
# Example response:
# {
#   "status": "running",
#   "service": "VoiceVault Mobile API"
# }


# ---------------------------------------------------------------------------
# Vault Session
# ---------------------------------------------------------------------------

# I do not want authentication in the first version, but I still need a clean
# way to organize uploaded files and search history for one app install or one
# vault instance.
#
# I can do that with a lightweight vault id generated on-device and sent with
# each request.


# POST /api/mobile/vaults
# Purpose:
# - Creates a lightweight vault record for a mobile device or app install.
# - Returns a vault_id that the app stores locally.
# - This replaces login for the first version.
#
# Request body:
# {
#   "device_name": "iPhone 15",
#   "platform": "ios"
# }
#
# Example response:
# {
#   "vault_id": "uuid",
#   "message": "Vault created successfully"
# }


# GET /api/mobile/vaults/<vault_id>
# Purpose:
# - Returns basic vault metadata.
# - Useful to confirm the vault still exists and to show summary info.
#
# Example response:
# {
#   "vault_id": "uuid",
#   "media_count": 12,
#   "created_at": "2026-05-03T12:00:00Z"
# }


# DELETE /api/mobile/vaults/<vault_id>
# Purpose:
# - Deletes a vault and everything linked to it.
# - Useful if the user wants to clear all imported content from the backend.
#
# Example response:
# {
#   "message": "Vault deleted successfully"
# }


# ---------------------------------------------------------------------------
# Media Import
# ---------------------------------------------------------------------------

# POST /api/mobile/media/upload
# Purpose:
# - Uploads an audio or video file from the mobile app.
# - This is the main ingestion endpoint for the first version.
# - The app sends the selected file plus the local vault id.
#
# Request form-data:
# - file: binary media file
# - vault_id: string
# - media_type: "audio" | "video"
# - original_filename: string
# - source: "gallery" | "files" | "recording"
#
# Example response:
# {
#   "media_id": "uuid",
#   "vault_id": "uuid",
#   "status": "uploaded",
#   "message": "Media uploaded successfully"
# }


# GET /api/mobile/media
# Purpose:
# - Lists all media items stored for a vault.
# - Useful for showing the vault screen in the app.
#
# Query params:
# - vault_id: string
#
# Example response:
# {
#   "items": [
#     {
#       "media_id": "uuid",
#       "filename": "meeting-notes.m4a",
#       "media_type": "audio",
#       "status": "indexed"
#     }
#   ]
# }


# GET /api/mobile/media/<media_id>
# Purpose:
# - Returns metadata for one uploaded item.
# - Useful for the detail screen.
#
# Example response:
# {
#   "media_id": "uuid",
#   "vault_id": "uuid",
#   "filename": "demo-video.mp4",
#   "media_type": "video",
#   "transcription_status": "completed",
#   "index_status": "completed"
# }


# DELETE /api/mobile/media/<media_id>
# Purpose:
# - Removes one media item from the vault.
# - Should also remove transcript chunks and related vectors.
#
# Example response:
# {
#   "message": "Media deleted successfully"
# }


# ---------------------------------------------------------------------------
# Audio Extraction and Transcription
# ---------------------------------------------------------------------------

# For videos, I will need to extract the audio track before transcription.
# For audio files, I can transcribe directly.


# POST /api/mobile/media/<media_id>/extract-audio
# Purpose:
# - Extracts audio from a video file if needed.
# - Can be skipped for plain audio uploads.
# - Useful as a separate step if I want an explicit processing pipeline.
#
# Example response:
# {
#   "media_id": "uuid",
#   "status": "audio_extracted"
# }


# POST /api/mobile/media/<media_id>/transcribe
# Purpose:
# - Starts transcription for one media file.
# - This is where backend fallback transcription happens.
# - The implementation can later decide whether to use local transcript input,
#   native transcript upload from the app, or backend speech-to-text.
#
# Request body:
# {
#   "language": "en",
#   "transcript_source": "backend"
# }
#
# Example response:
# {
#   "media_id": "uuid",
#   "transcription_status": "processing"
# }


# GET /api/mobile/media/<media_id>/transcript
# Purpose:
# - Returns the full transcript for one media item.
# - Useful for transcript review and debugging retrieval quality.
#
# Example response:
# {
#   "media_id": "uuid",
#   "transcript_text": "Full transcript text...",
#   "segments": []
# }


# ---------------------------------------------------------------------------
# Chunking and Indexing
# ---------------------------------------------------------------------------

# POST /api/mobile/media/<media_id>/index
# Purpose:
# - Runs transcript chunking and prepares the media for retrieval.
# - This is where Selective Content Reduction can be applied before storing
#   searchable chunks.
#
# Request body:
# {
#   "use_selective_content_reduction": true,
#   "use_quantization": true,
#   "use_pca": false
# }
#
# Example response:
# {
#   "media_id": "uuid",
#   "index_status": "processing"
# }


# GET /api/mobile/media/<media_id>/chunks
# Purpose:
# - Returns the searchable transcript chunks for a media item.
# - Useful for debugging chunk quality and search relevance.
#
# Example response:
# {
#   "media_id": "uuid",
#   "chunks": [
#     {
#       "chunk_id": "uuid",
#       "text": "Important transcript excerpt...",
#       "start_time_seconds": 12.4
#     }
#   ]
# }


# ---------------------------------------------------------------------------
# Search
# ---------------------------------------------------------------------------

# POST /api/mobile/search
# Purpose:
# - Accepts a user prompt and returns matching audio/video results.
# - This is the main retrieval endpoint for the first version if search is
#   handled on the backend.
#
# Request body:
# {
#   "vault_id": "uuid",
#   "query": "Find the recording where I talked about pricing"
# }
#
# Example response:
# {
#   "results": [
#     {
#       "media_id": "uuid",
#       "filename": "pricing-call.m4a",
#       "score": 0.91,
#       "snippet": "We should test annual pricing first...",
#       "start_time_seconds": 134.2
#     }
#   ]
# }


# POST /api/mobile/search/explain
# Purpose:
# - Returns a user-friendly explanation of why a result matched.
# - Useful if I want the app to show grounded search reasoning.
#
# Request body:
# {
#   "query": "Find the recording where I talked about pricing",
#   "chunk_id": "uuid"
# }
#
# Example response:
# {
#   "explanation": "This result matched because the transcript mentions pricing strategy and annual plans."
# }


# ---------------------------------------------------------------------------
# Processing Status
# ---------------------------------------------------------------------------

# GET /api/mobile/jobs/<media_id>/status
# Purpose:
# - Returns upload, transcription, and indexing status in one place.
# - Useful for polling from the app while processing is running.
#
# Example response:
# {
#   "media_id": "uuid",
#   "upload_status": "completed",
#   "transcription_status": "completed",
#   "index_status": "processing"
# }


# ---------------------------------------------------------------------------
# Recommended Data Structure
# ---------------------------------------------------------------------------

# I recommend these core backend models for the first version:
#
# 1. vaults
# - id
# - device_name
# - platform
# - created_at
#
# 2. media_items
# - id
# - vault_id
# - filename
# - media_type
# - source
# - storage_path
# - transcript_text
# - upload_status
# - transcription_status
# - index_status
# - created_at
#
# 3. transcript_chunks
# - id
# - media_id
# - chunk_text
# - start_time_seconds
# - end_time_seconds
# - embedding_reference or vector column
#
# 4. processing_jobs
# - id
# - media_id
# - job_type
# - status
# - error_message
# - created_at
# - updated_at


# ---------------------------------------------------------------------------
# Recommended Build Order
# ---------------------------------------------------------------------------

# I recommend implementing the backend in this order:
#
# 1. GET /api/mobile/health
# 2. POST /api/mobile/vaults
# 3. POST /api/mobile/media/upload
# 4. POST /api/mobile/media/<media_id>/transcribe
# 5. POST /api/mobile/media/<media_id>/index
# 6. POST /api/mobile/search
# 7. GET /api/mobile/jobs/<media_id>/status
#
# This gives me the shortest path to a working mobile ingestion and search flow.
