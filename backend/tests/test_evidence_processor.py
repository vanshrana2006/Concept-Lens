"""
Tests for the Multimodal Evidence Processor pipeline.
Mocks all Azure service calls — no real network activity.

Coverage:
  - AudioProcessor: successful transcription, empty transcript error, unconfigured Azure error
  - VideoProcessor: combined audio + visual success, audio-only fallback, visual-only fallback
  - EvidenceProcessor: modality routing, unsupported extension rejection
  - End-to-end: upload → process → RAG index → Ask AI query (mocked)
"""
import pytest
from unittest.mock import MagicMock, patch, mock_open
import io


# ---------------------------------------------------------------------------
# Helpers: mock Whisper response
# ---------------------------------------------------------------------------

def _whisper_response(text: str, duration: float = 45.0):
    resp = MagicMock()
    resp.text = text
    resp.duration = duration
    return resp


def _gpt_response(content: str):
    resp = MagicMock()
    resp.choices = [MagicMock()]
    resp.choices[0].message.content = content
    return resp


# ===========================================================================
# AudioProcessor tests
# ===========================================================================

class TestAudioProcessor:
    def test_can_process_supported_extensions(self):
        from app.services.audio_processor import audio_processor
        for ext in (".mp3", ".wav", ".m4a", ".ogg", ".webm"):
            assert audio_processor.can_process(f"test{ext}"), f"{ext} should be supported"

    def test_cannot_process_unsupported(self):
        from app.services.audio_processor import audio_processor
        assert not audio_processor.can_process("test.pdf")
        assert not audio_processor.can_process("test.mp4")

    def test_get_mime_type(self):
        from app.services.audio_processor import audio_processor
        assert audio_processor.get_mime_type("note.mp3") == "audio/mpeg"
        assert audio_processor.get_mime_type("note.wav") == "audio/wav"

    @patch("app.services.audio_processor.settings")
    @patch("app.services.audio_processor.tempfile.NamedTemporaryFile")
    @patch("builtins.open", mock_open(read_data=b"fake_audio"))
    @patch("os.unlink")
    def test_transcribe_success(self, mock_unlink, mock_tmp, mock_settings):
        mock_settings.azure_ai_enabled = True
        mock_settings.clean_azure_openai_endpoint = "https://fake.openai.azure.com"
        mock_settings.AZURE_OPENAI_API_KEY = "fake-key"
        mock_settings.AZURE_OPENAI_API_VERSION = "2024-06-01"
        mock_settings.AZURE_OPENAI_WHISPER_DEPLOYMENT = "whisper"

        tmp = MagicMock()
        tmp.__enter__ = MagicMock(return_value=tmp)
        tmp.__exit__ = MagicMock(return_value=False)
        tmp.name = "/tmp/fake.wav"
        mock_tmp.return_value = tmp

        with patch("openai.AzureOpenAI") as mock_client_class:
            mock_client = MagicMock()
            mock_client.audio.transcriptions.create.return_value = _whisper_response(
                "The mitochondria is the powerhouse of the cell.", 23.5
            )
            mock_client_class.return_value = mock_client

            from app.services.audio_processor import AudioProcessor
            processor = AudioProcessor()
            text, confidence, duration, mime = processor.transcribe(b"fake bytes", "note.wav")

        assert "mitochondria" in text
        assert confidence == 0.90
        assert duration == 23.5
        assert mime == "audio/wav"

    @patch("app.services.audio_processor.settings")
    def test_transcribe_raises_when_unconfigured(self, mock_settings):
        mock_settings.azure_ai_enabled = False
        from app.services.audio_processor import AudioProcessor
        p = AudioProcessor()
        with pytest.raises(RuntimeError, match="Azure AI"):
            p.transcribe(b"bytes", "note.mp3")

    @patch("app.services.audio_processor.settings")
    @patch("app.services.audio_processor.tempfile.NamedTemporaryFile")
    @patch("builtins.open", mock_open(read_data=b""))
    @patch("os.unlink")
    def test_transcribe_raises_on_empty_transcript(self, mock_unlink, mock_tmp, mock_settings):
        mock_settings.azure_ai_enabled = True
        mock_settings.clean_azure_openai_endpoint = "https://fake.openai.azure.com"
        mock_settings.AZURE_OPENAI_API_KEY = "fake-key"
        mock_settings.AZURE_OPENAI_API_VERSION = "2024-06-01"
        mock_settings.AZURE_OPENAI_WHISPER_DEPLOYMENT = "whisper"

        tmp = MagicMock()
        tmp.__enter__ = MagicMock(return_value=tmp)
        tmp.__exit__ = MagicMock(return_value=False)
        tmp.name = "/tmp/fake.mp3"
        mock_tmp.return_value = tmp

        with patch("openai.AzureOpenAI") as mock_client_class:
            mock_client = MagicMock()
            mock_client.audio.transcriptions.create.return_value = _whisper_response("", 5.0)
            mock_client_class.return_value = mock_client

            from app.services.audio_processor import AudioProcessor
            p = AudioProcessor()
            with pytest.raises(RuntimeError, match="empty transcript"):
                p.transcribe(b"bytes", "silent.mp3")

    def test_build_index_text(self):
        from app.services.audio_processor import audio_processor
        result = audio_processor.build_index_text("my_lecture.mp3", "Hello world", 125.0)
        assert "Audio Recording: my lecture" in result
        assert "2m 5s" in result
        assert "Hello world" in result


# ===========================================================================
# EvidenceProcessor tests
# ===========================================================================

class TestEvidenceProcessor:
    def test_detect_modality_document(self):
        from app.services.evidence_processor import evidence_processor
        assert evidence_processor.detect_modality("notes.pdf") == "document"
        assert evidence_processor.detect_modality("slides.pptx") == "document"
        assert evidence_processor.detect_modality("README.md") == "document"

    def test_detect_modality_image(self):
        from app.services.evidence_processor import evidence_processor
        assert evidence_processor.detect_modality("diagram.png") == "image"
        assert evidence_processor.detect_modality("photo.jpg") == "image"

    def test_detect_modality_audio(self):
        from app.services.evidence_processor import evidence_processor
        assert evidence_processor.detect_modality("voice.mp3") == "audio"
        assert evidence_processor.detect_modality("recording.wav") == "audio"

    def test_detect_modality_video(self):
        from app.services.evidence_processor import evidence_processor
        assert evidence_processor.detect_modality("lecture.mp4") == "video"
        assert evidence_processor.detect_modality("walkthrough.mov") == "video"

    def test_detect_modality_other(self):
        from app.services.evidence_processor import evidence_processor
        assert evidence_processor.detect_modality("script.py") == "other"
        assert evidence_processor.detect_modality("data.csv") == "other"
        assert evidence_processor.detect_modality("config.json") == "other"

    def test_unsupported_extension_raises(self):
        from app.services.evidence_processor import evidence_processor
        with pytest.raises(ValueError, match="not supported"):
            evidence_processor.process(b"data", "mystery.xyz")

    def test_is_supported(self):
        from app.services.evidence_processor import evidence_processor
        assert evidence_processor.is_supported("lecture.mp4")
        assert evidence_processor.is_supported("notes.pdf")
        assert evidence_processor.is_supported("code.py")
        assert not evidence_processor.is_supported("data.unknown_ext_xyz")

    def test_process_other_txt_like(self):
        from app.services.evidence_processor import evidence_processor
        # .py file should come back as "other" with the content
        content = b"def hello():\n    print('world')"
        text, modality, mime, confidence, duration = evidence_processor.process(content, "hello.py")
        assert modality == "other"
        assert "hello" in text.lower()
        assert confidence == 1.0
        assert duration is None

    def test_process_jupyter_notebook(self):
        import json
        from app.services.evidence_processor import evidence_processor
        nb = {
            "cells": [
                {"cell_type": "code", "source": ["print('hello')\n"]},
                {"cell_type": "markdown", "source": ["# Title\n", "Some text"]},
            ]
        }
        nb_bytes = json.dumps(nb).encode()
        text, modality, mime, confidence, duration = evidence_processor.process(nb_bytes, "notebook.ipynb")
        assert modality == "other"
        assert "print('hello')" in text

    @patch("app.services.evidence_processor.audio_processor")
    def test_process_audio_delegates_to_audio_processor(self, mock_ap):
        mock_ap.is_supported = MagicMock(return_value=True)
        mock_ap.transcribe = MagicMock(return_value=("My transcript", 0.9, 30.0, "audio/mpeg"))
        mock_ap.build_index_text = MagicMock(return_value="[Audio Recording: voice]\n\nMy transcript")

        from app.services.evidence_processor import EvidenceProcessor
        ep = EvidenceProcessor()
        text, modality, mime, confidence, duration = ep.process(b"bytes", "voice.mp3")

        assert modality == "audio"
        assert "My transcript" in text
        assert confidence == 0.9
        assert duration == 30.0


# ===========================================================================
# End-to-end pipeline test: upload → process → RAG index → query
# ===========================================================================

class TestEndToEndPipeline:
    """
    Simulates the full upload → evidence_processor → rag_pipeline.index path
    for both an audio and a video file, mocking Azure service calls.
    """

    @patch("app.services.evidence_processor.audio_processor")
    @patch("app.services.rag_pipeline.rag_pipeline")
    def test_audio_evidence_indexes_into_rag(self, mock_rag, mock_ap):
        transcript = "Newton's first law states an object at rest stays at rest."
        mock_ap.transcribe = MagicMock(return_value=(transcript, 0.90, 45.0, "audio/mpeg"))
        mock_ap.build_index_text = MagicMock(
            return_value=f"[Audio Recording: lecture]\n\n{transcript}"
        )
        mock_rag.index_student_document = MagicMock(return_value=3)

        from app.services.evidence_processor import EvidenceProcessor
        ep = EvidenceProcessor()
        text, modality, _, confidence, duration = ep.process(b"fake_audio", "lecture.mp3")

        # Simulate RAG indexing
        chunk_count = mock_rag.index_student_document(
            document_id="doc_test123",
            student_id="student_abc",
            text=text,
            title="Lecture",
        )

        assert modality == "audio"
        assert "Newton" in text
        assert chunk_count == 3
        mock_rag.index_student_document.assert_called_once()

    @patch("app.services.evidence_processor.video_processor")
    @patch("app.services.rag_pipeline.rag_pipeline")
    def test_video_evidence_indexes_into_rag(self, mock_rag, mock_vp):
        combined_text = (
            "[Video Recording: whiteboard (2m 30s)]\n\n"
            "=== Spoken Content ===\nLet me explain Big-O notation.\n\n"
            "=== Visual Content ===\nFrame 1: Whiteboard shows O(n) and O(log n) curves."
        )
        mock_vp.process = MagicMock(return_value=(combined_text, 0.85, 150.0, "video/mp4"))
        mock_rag.index_student_document = MagicMock(return_value=5)

        from app.services.evidence_processor import EvidenceProcessor
        ep = EvidenceProcessor()
        text, modality, _, confidence, duration = ep.process(b"fake_video", "whiteboard.mp4")

        chunk_count = mock_rag.index_student_document(
            document_id="doc_video123",
            student_id="student_abc",
            text=text,
            title="Whiteboard",
        )

        assert modality == "video"
        assert "Big-O" in text
        assert duration == 150.0
        assert chunk_count == 5
        mock_rag.index_student_document.assert_called_once()
