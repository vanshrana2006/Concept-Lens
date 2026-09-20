"""
Audio Processor for ConceptLens AI.
Transcribes audio learning evidence (voice notes, oral answers, recordings)
using Azure OpenAI Whisper. Raises a clear error if Azure is not configured;
never fabricates a transcript.

Supported formats: .mp3, .wav, .m4a, .ogg, .webm (audio-only)
"""
import io
import os
import tempfile
from typing import Optional, Tuple
from app.core.config import settings


# Mime type mapping for audio formats
AUDIO_MIME_TYPES: dict = {
    ".mp3": "audio/mpeg",
    ".wav": "audio/wav",
    ".m4a": "audio/mp4",
    ".ogg": "audio/ogg",
    ".webm": "audio/webm",
    ".flac": "audio/flac",
    ".mpeg": "audio/mpeg",
}

AUDIO_EXTENSIONS = set(AUDIO_MIME_TYPES.keys())


class AudioProcessor:
    """
    Transcribes audio files using Azure OpenAI Whisper.
    Returns (transcript_text, confidence, duration_seconds, mime_type).
    Raises RuntimeError if Azure is not configured or transcription fails.
    """

    def can_process(self, filename: str) -> bool:
        ext = os.path.splitext(filename.lower())[1]
        return ext in AUDIO_EXTENSIONS

    def get_mime_type(self, filename: str) -> str:
        ext = os.path.splitext(filename.lower())[1]
        return AUDIO_MIME_TYPES.get(ext, "audio/mpeg")

    def transcribe(
        self,
        file_bytes: bytes,
        filename: str,
    ) -> Tuple[str, float, Optional[float], str]:
        """
        Transcribe audio to text via Azure OpenAI Whisper.

        Returns:
            (transcript_text, confidence, duration_seconds, mime_type)

        Raises:
            RuntimeError: If Azure is not configured or transcription fails.
                          Never returns a fabricated transcript.
        """
        if not settings.azure_ai_enabled:
            raise RuntimeError(
                "Audio transcription requires Azure AI to be configured. "
                "Set AZURE_OPENAI_ENDPOINT, AZURE_OPENAI_API_KEY, and "
                "AZURE_OPENAI_WHISPER_DEPLOYMENT in your environment."
            )

        ext = os.path.splitext(filename.lower())[1]
        mime_type = self.get_mime_type(filename)

        try:
            from openai import AzureOpenAI
            client = AzureOpenAI(
                azure_endpoint=settings.AZURE_OPENAI_WHISPER_ENDPOINT.rstrip("/"),
                api_key=settings.AZURE_OPENAI_WHISPER_API_KEY,
                api_version=settings.AZURE_OPENAI_API_VERSION,
            )

            # Write bytes to a named temp file so the SDK can read it
            with tempfile.NamedTemporaryFile(suffix=ext, delete=False) as tmp:
                tmp.write(file_bytes)
                tmp_path = tmp.name

            try:
                with open(tmp_path, "rb") as audio_file:
                    response = client.audio.transcriptions.create(
                        model=settings.AZURE_OPENAI_WHISPER_DEPLOYMENT,
                        file=audio_file,
                        response_format="verbose_json",
                        timestamp_granularities=["segment"],
                    )

                transcript = response.text.strip() if response.text else ""
                duration_seconds: Optional[float] = None
                try:
                    duration_seconds = float(response.duration) if hasattr(response, "duration") and response.duration else None
                except Exception:
                    pass

                if not transcript:
                    raise RuntimeError(
                        "Whisper returned an empty transcript. "
                        "The audio may be silent or contain only non-speech content."
                    )

                # Whisper doesn't return per-file confidence; we return 0.9 as a
                # conservative known-good estimate when the model succeeds.
                confidence = 0.90
                return transcript, confidence, duration_seconds, mime_type

            finally:
                try:
                    os.unlink(tmp_path)
                except Exception:
                    pass

        except RuntimeError:
            raise
        except Exception as e:
            raise RuntimeError(
                f"Audio transcription failed: {e}. "
                "Check your Azure OpenAI Whisper deployment configuration."
            ) from e

    def build_index_text(self, filename: str, transcript: str, duration_seconds: Optional[float]) -> str:
        """Wraps raw transcript with metadata header for better RAG chunking."""
        duration_str = ""
        if duration_seconds is not None:
            mins = int(duration_seconds // 60)
            secs = int(duration_seconds % 60)
            duration_str = f" ({mins}m {secs}s)"

        base = os.path.splitext(filename)[0].replace("_", " ").replace("-", " ")
        header = f"[Audio Recording: {base}{duration_str}]\n\n"
        return header + transcript


audio_processor = AudioProcessor()
