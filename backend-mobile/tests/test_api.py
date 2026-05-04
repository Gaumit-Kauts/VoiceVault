import io
import json
import tempfile
import unittest
from pathlib import Path

from main import create_app
from store import JsonStore


class MobileApiTests(unittest.TestCase):
    def setUp(self):
        self.temp_dir = tempfile.TemporaryDirectory()
        self.app = create_app({
            "TESTING": True,
            "UPLOAD_DIR": self.temp_dir.name,
            "STORE": {
                "vaults": {},
                "media": {},
            },
        })
        self.client = self.app.test_client()

    def tearDown(self):
        self.temp_dir.cleanup()

    def test_health_endpoint(self):
        response = self.client.get("/api/mobile/health")
        self.assertEqual(response.status_code, 200)
        data = response.get_json()
        self.assertEqual(data["status"], "running")

    def test_create_vault(self):
        response = self.client.post("/api/mobile/vaults", json={
            "device_name": "iPhone 15",
            "platform": "ios",
        })

        self.assertEqual(response.status_code, 201)
        data = response.get_json()
        self.assertIn("vault_id", data)
        self.assertEqual(data["message"], "Vault created successfully")

    def test_upload_media(self):
        vault_response = self.client.post("/api/mobile/vaults", json={
            "device_name": "Pixel 9",
            "platform": "android",
        })
        vault_id = vault_response.get_json()["vault_id"]

        response = self.client.post(
            "/api/mobile/media/upload",
            data={
                "vault_id": vault_id,
                "media_type": "audio",
                "source": "files",
                "file": (io.BytesIO(b"sample audio data"), "meeting.m4a"),
            },
            content_type="multipart/form-data",
        )

        self.assertEqual(response.status_code, 201)
        data = response.get_json()
        self.assertEqual(data["vault_id"], vault_id)
        self.assertEqual(data["status"], "uploaded")

    def test_upload_media_rejects_unsupported_extension(self):
        vault_response = self.client.post("/api/mobile/vaults", json={
            "device_name": "Pixel 9",
            "platform": "android",
        })
        vault_id = vault_response.get_json()["vault_id"]

        response = self.client.post(
            "/api/mobile/media/upload",
            data={
                "vault_id": vault_id,
                "media_type": "audio",
                "source": "files",
                "file": (io.BytesIO(b"not allowed"), "notes.txt"),
            },
            content_type="multipart/form-data",
        )

        self.assertEqual(response.status_code, 400)
        self.assertIn("file type is not supported", response.get_json()["error"])

    def test_list_media_for_vault(self):
        vault_response = self.client.post("/api/mobile/vaults", json={
            "device_name": "iPhone 15",
            "platform": "ios",
        })
        vault_id = vault_response.get_json()["vault_id"]

        self.client.post(
            "/api/mobile/media/upload",
            data={
                "vault_id": vault_id,
                "media_type": "video",
                "source": "gallery",
                "file": (io.BytesIO(b"video data"), "demo.mp4"),
            },
            content_type="multipart/form-data",
        )

        response = self.client.get(f"/api/mobile/media?vault_id={vault_id}")
        self.assertEqual(response.status_code, 200)
        data = response.get_json()
        self.assertEqual(len(data["items"]), 1)
        self.assertEqual(data["items"][0]["filename"], "demo.mp4")

    def test_upload_saves_file_to_disk(self):
        vault_response = self.client.post("/api/mobile/vaults", json={
            "device_name": "iPhone 15",
            "platform": "ios",
        })
        vault_id = vault_response.get_json()["vault_id"]

        response = self.client.post(
            "/api/mobile/media/upload",
            data={
                "vault_id": vault_id,
                "media_type": "audio",
                "source": "recording",
                "file": (io.BytesIO(b"voice memo"), "memo.wav"),
            },
            content_type="multipart/form-data",
        )

        media_id = response.get_json()["media_id"]
        detail = self.client.get(f"/api/mobile/media/{media_id}")
        saved_path = Path(detail.get_json()["storage_path"])

        self.assertTrue(saved_path.exists())
        self.assertEqual(saved_path.read_bytes(), b"voice memo")

    def test_transcribe_index_and_search_flow(self):
        vault_response = self.client.post("/api/mobile/vaults", json={
            "device_name": "iPhone 15",
            "platform": "ios",
        })
        vault_id = vault_response.get_json()["vault_id"]

        upload_response = self.client.post(
            "/api/mobile/media/upload",
            data={
                "vault_id": vault_id,
                "media_type": "audio",
                "source": "recording",
                "file": (io.BytesIO(b"voice memo"), "pricing.m4a"),
            },
            content_type="multipart/form-data",
        )
        media_id = upload_response.get_json()["media_id"]

        transcribe_response = self.client.post(
            f"/api/mobile/media/{media_id}/transcribe",
            json={
                "language": "en",
                "transcript_source": "mobile",
                "transcript_text": (
                    "We discussed pricing strategy for the mobile vault. "
                    "The annual plan should be tested before launch."
                ),
            },
        )
        self.assertEqual(transcribe_response.status_code, 200)
        self.assertEqual(
            transcribe_response.get_json()["transcription_status"],
            "completed",
        )

        index_response = self.client.post(
            f"/api/mobile/media/{media_id}/index",
            json={
                "use_selective_content_reduction": True,
                "use_quantization": True,
                "use_pca": False,
            },
        )
        self.assertEqual(index_response.status_code, 200)
        self.assertEqual(index_response.get_json()["index_status"], "completed")

        search_response = self.client.post("/api/mobile/search", json={
            "vault_id": vault_id,
            "query": "find pricing strategy annual plan",
        })
        self.assertEqual(search_response.status_code, 200)
        results = search_response.get_json()["results"]
        self.assertEqual(len(results), 1)
        self.assertEqual(results[0]["filename"], "pricing.m4a")
        self.assertIn("pricing strategy", results[0]["snippet"].lower())

    def test_job_status_reflects_processing_progress(self):
        vault_response = self.client.post("/api/mobile/vaults", json={
            "device_name": "Pixel 9",
            "platform": "android",
        })
        vault_id = vault_response.get_json()["vault_id"]

        upload_response = self.client.post(
            "/api/mobile/media/upload",
            data={
                "vault_id": vault_id,
                "media_type": "video",
                "source": "gallery",
                "file": (io.BytesIO(b"video bytes"), "roadmap.mp4"),
            },
            content_type="multipart/form-data",
        )
        media_id = upload_response.get_json()["media_id"]

        status_response = self.client.get(f"/api/mobile/jobs/{media_id}/status")
        self.assertEqual(status_response.status_code, 200)
        data = status_response.get_json()
        self.assertEqual(data["upload_status"], "completed")
        self.assertEqual(data["transcription_status"], "pending")
        self.assertEqual(data["index_status"], "pending")

    def test_search_explain_returns_message_for_valid_chunk(self):
        vault_response = self.client.post("/api/mobile/vaults", json={
            "device_name": "iPhone 15",
            "platform": "ios",
        })
        vault_id = vault_response.get_json()["vault_id"]

        upload_response = self.client.post(
            "/api/mobile/media/upload",
            data={
                "vault_id": vault_id,
                "media_type": "audio",
                "source": "files",
                "file": (io.BytesIO(b"audio bytes"), "meeting.wav"),
            },
            content_type="multipart/form-data",
        )
        media_id = upload_response.get_json()["media_id"]

        self.client.post(
            f"/api/mobile/media/{media_id}/transcribe",
            json={
                "transcript_text": (
                    "The team reviewed the quarterly roadmap and discussed "
                    "backend indexing changes."
                )
            },
        )
        self.client.post(
            f"/api/mobile/media/{media_id}/index",
            json={"use_selective_content_reduction": True},
        )

        search_response = self.client.post("/api/mobile/search", json={
            "vault_id": vault_id,
            "query": "backend indexing roadmap",
        })
        chunk_id = search_response.get_json()["results"][0]["chunk_id"]

        explain_response = self.client.post("/api/mobile/search/explain", json={
            "query": "backend indexing roadmap",
            "chunk_id": chunk_id,
        })
        self.assertEqual(explain_response.status_code, 200)
        self.assertIn("matched", explain_response.get_json()["explanation"].lower())
        self.assertIn("backend", explain_response.get_json()["explanation"].lower())

    def test_index_requires_transcript(self):
        vault_response = self.client.post("/api/mobile/vaults", json={
            "device_name": "iPhone 15",
            "platform": "ios",
        })
        vault_id = vault_response.get_json()["vault_id"]

        upload_response = self.client.post(
            "/api/mobile/media/upload",
            data={
                "vault_id": vault_id,
                "media_type": "audio",
                "source": "files",
                "file": (io.BytesIO(b"audio bytes"), "raw.wav"),
            },
            content_type="multipart/form-data",
        )
        media_id = upload_response.get_json()["media_id"]

        response = self.client.post(f"/api/mobile/media/{media_id}/index", json={})
        self.assertEqual(response.status_code, 400)
        self.assertEqual(response.get_json()["error"], "Transcript is required before indexing")

    def test_json_store_file_is_written(self):
        store_path = Path(self.temp_dir.name) / "store.json"
        app = create_app({
            "TESTING": True,
            "UPLOAD_DIR": self.temp_dir.name,
            "STORE_PATH": str(store_path),
        })
        client = app.test_client()

        response = client.post("/api/mobile/vaults", json={
            "device_name": "iPhone 15",
            "platform": "ios",
        })
        self.assertEqual(response.status_code, 201)
        self.assertTrue(store_path.exists())

        saved = json.loads(store_path.read_text(encoding="utf-8"))
        self.assertEqual(len(saved["vaults"]), 1)

    def test_json_store_loads_existing_state(self):
        store_path = Path(self.temp_dir.name) / "store.json"
        initial_store = JsonStore(store_path)
        initial_store.data["vaults"]["vault-1"] = {
            "vault_id": "vault-1",
            "device_name": "Seed Device",
            "platform": "ios",
            "created_at": "2026-05-03T00:00:00+00:00",
            "media_count": 1,
        }
        initial_store.data["media"]["media-1"] = {
            "media_id": "media-1",
            "vault_id": "vault-1",
            "filename": "seed.m4a",
            "media_type": "audio",
            "source": "files",
            "storage_path": "C:/tmp/seed.m4a",
            "upload_status": "completed",
            "transcription_status": "completed",
            "index_status": "completed",
            "created_at": "2026-05-03T00:00:00+00:00",
            "size_bytes": 10,
        }
        initial_store.save()

        app = create_app({
            "TESTING": True,
            "UPLOAD_DIR": self.temp_dir.name,
            "STORE_PATH": str(store_path),
        })
        client = app.test_client()

        vault_response = client.get("/api/mobile/vaults/vault-1")
        self.assertEqual(vault_response.status_code, 200)
        self.assertEqual(vault_response.get_json()["device_name"], "Seed Device")

        media_response = client.get("/api/mobile/media?vault_id=vault-1")
        self.assertEqual(media_response.status_code, 200)
        self.assertEqual(media_response.get_json()["items"][0]["filename"], "seed.m4a")

    def test_index_persists_embedded_chunks(self):
        vault_response = self.client.post("/api/mobile/vaults", json={
            "device_name": "Pixel 9",
            "platform": "android",
        })
        vault_id = vault_response.get_json()["vault_id"]

        upload_response = self.client.post(
            "/api/mobile/media/upload",
            data={
                "vault_id": vault_id,
                "media_type": "audio",
                "source": "files",
                "file": (io.BytesIO(b"audio bytes"), "rag.wav"),
            },
            content_type="multipart/form-data",
        )
        media_id = upload_response.get_json()["media_id"]

        self.client.post(
            f"/api/mobile/media/{media_id}/transcribe",
            json={
                "transcript_text": (
                    "Vector search should find this chunk using mobile rag indexing."
                )
            },
        )
        self.client.post(
            f"/api/mobile/media/{media_id}/index",
            json={
                "use_selective_content_reduction": True,
                "use_quantization": True,
                "use_pca": True,
            },
        )

        detail = self.client.get(f"/api/mobile/media/{media_id}")
        data = detail.get_json()
        self.assertIn("embedded_chunks", data)
        self.assertGreater(len(data["embedded_chunks"]), 0)
        self.assertLessEqual(len(data["embedded_chunks"][0]["embedding"]), 64)

    def test_search_uses_embedded_chunk_pipeline(self):
        vault_response = self.client.post("/api/mobile/vaults", json={
            "device_name": "Pixel 9",
            "platform": "android",
        })
        vault_id = vault_response.get_json()["vault_id"]

        upload_response = self.client.post(
            "/api/mobile/media/upload",
            data={
                "vault_id": vault_id,
                "media_type": "audio",
                "source": "files",
                "file": (io.BytesIO(b"audio bytes"), "semantic.wav"),
            },
            content_type="multipart/form-data",
        )
        media_id = upload_response.get_json()["media_id"]

        self.client.post(
            f"/api/mobile/media/{media_id}/transcribe",
            json={
                "transcript_text": (
                    "The mobile rag structure stores vector embeddings for search results."
                )
            },
        )
        self.client.post(
            f"/api/mobile/media/{media_id}/index",
            json={
                "use_selective_content_reduction": True,
                "use_quantization": False,
                "use_pca": False,
            },
        )

        response = self.client.post("/api/mobile/search", json={
            "vault_id": vault_id,
            "query": "vector embeddings search",
        })
        self.assertEqual(response.status_code, 200)
        results = response.get_json()["results"]
        self.assertGreater(len(results), 0)
        self.assertEqual(results[0]["filename"], "semantic.wav")


if __name__ == "__main__":
    unittest.main()
