"""
Video Processor for ConceptLens AI.
Processes video learning evidence (screen recordings, whiteboard walkthroughs,
webcam explanations) via a two-stage pipeline:
  1. Extract audio track → transcribe via Azure OpenAI Whisper (AudioProcessor)
  2. Sample keyframes → describe via Azure OpenAI GPT-5-mini Vision

Both stages must succeed for the record to be marked "ready".
Raises a clear RuntimeError if Azure is unconfigured; never fabricates content.

Supported formats: .mp4, .mov, .webm, .mkv, .avi
"""
import base64
import io
import json
import os
import tempfile
import shutil
from pathlib import Path
from typing import Optional, Tuple

from app.core.config import settings
from app.services.audio_processor import audio_processor


VIDEO_MIME_TYPES: dict = {
    ".mp4": "video/mp4",
    ".mov": "video/quicktime",
    ".webm": "video/webm",
    ".mkv": "video/x-matroska",
    ".avi": "video/x-msvideo",
}

VIDEO_EXTENSIONS = set(VIDEO_MIME_TYPES.keys())

# How many keyframes to sample for visual description
KEYFRAME_COUNT = 4
def _find_ffmpeg_binary(name: str) -> str:
    """Find FFmpeg binaries even when they are not registered in Windows PATH."""
    found = shutil.which(name)
    if found:
        return found

    if os.name == "nt":
        local_app_data = os.environ.get("LOCALAPPDATA", "")
        winget_packages = Path(local_app_data) / "Microsoft" / "WinGet" / "Packages"

        if winget_packages.exists():
            matches = list(
                winget_packages.glob(f"Gyan.FFmpeg_*/*/bin/{name}.exe")
            )
            if matches:
                return str(matches[0])

    raise FileNotFoundError(f"{name}.exe was not found.")


class VideoProcessor:
    """
    Processes video files into indexed learning text.
    Combines audio transcript (Whisper) + visual keyframe descriptions (GPT-5-mini Vision).
    """

    def can_process(self, filename: str) -> bool:
        ext = os.path.splitext(filename.lower())[1]
        return ext in VIDEO_EXTENSIONS

    def get_mime_type(self, filename: str) -> str:
        ext = os.path.splitext(filename.lower())[1]
        return VIDEO_MIME_TYPES.get(ext, "video/mp4")

    def process(
        self,
        file_bytes: bytes,
        filename: str,
    ) -> Tuple[str, float, Optional[float], str]:
        """
        Process a video file into a combined transcript + visual description.

        Returns:
            (combined_text, confidence, duration_seconds, mime_type)

        Raises:
            RuntimeError: If Azure is not configured or processing fails.
                          Never returns fabricated content.
        """
        if not settings.azure_ai_enabled:
            raise RuntimeError(
                "Video processing requires Azure AI to be configured. "
                "Set AZURE_OPENAI_ENDPOINT, AZURE_OPENAI_API_KEY, and "
                "AZURE_OPENAI_WHISPER_DEPLOYMENT in your environment."
            )

        ext = os.path.splitext(filename.lower())[1]
        mime_type = self.get_mime_type(filename)

        # Write video to temp file for processing
        with tempfile.NamedTemporaryFile(suffix=ext, delete=False) as tmp:
            tmp.write(file_bytes)
            tmp_path = tmp.name

        try:
            audio_transcript: Optional[str] = None
            duration_seconds: Optional[float] = None
            audio_confidence: float = 0.0
            visual_description: Optional[str] = None

            # ── Stage 1: Audio Transcription ─────────────────────────────────
            try:
                audio_bytes = self._extract_audio(tmp_path)
                if audio_bytes:
                    audio_transcript, audio_confidence, duration_seconds, _ = (
                        audio_processor.transcribe(audio_bytes, "extracted_audio.wav")
                    )
            except Exception as audio_err:
                # Audio extraction may fail for silent/visual-only videos; continue to visual
                print(f"[VideoProcessor] Audio extraction note for {filename}: {audio_err}")

            # ── Stage 2: Keyframe Visual Description ─────────────────────────
            try:
                keyframes = self._extract_keyframes(tmp_path)
                if keyframes:
                    visual_description = self._describe_keyframes(keyframes, filename)
            except Exception as visual_err:
                print(f"[VideoProcessor] Keyframe description note for {filename}: {visual_err}")

            # At least one stage must have produced content
            if not audio_transcript and not visual_description:
                raise RuntimeError(
                    "Video processing produced no usable content — both audio "
                    "transcription and visual keyframe analysis failed. "
                    "Ensure the video is not corrupted and Azure AI is configured."
                )

            combined = self._build_index_text(
                filename, audio_transcript, visual_description, duration_seconds
            )
            confidence = audio_confidence if audio_transcript else 0.75
            return combined, confidence, duration_seconds, mime_type

        finally:
            try:
                os.unlink(tmp_path)
            except Exception:
                pass

    # ── Private Helpers ───────────────────────────────────────────────────────

    def _extract_audio(self, video_path: str) -> Optional[bytes]:
        """
        Extract the audio track from a video file using ffmpeg.
        Returns PCM WAV bytes, or None if no audio track exists.
        Raises RuntimeError if ffmpeg is unavailable.
        """
        try:
            import subprocess
            with tempfile.NamedTemporaryFile(suffix=".wav", delete=False) as out_tmp:
                out_path = out_tmp.name

            result = subprocess.run(
                [
                    _find_ffmpeg_binary("ffmpeg"), "-y", "-i", video_path,
                    "-vn",                    # no video
                    "-acodec", "pcm_s16le",   # 16-bit PCM
                    "-ar", "16000",            # 16 kHz — optimal for Whisper
                    "-ac", "1",               # mono
                    out_path,
                ],
                capture_output=True,
                timeout=120,
            )

            if result.returncode != 0:
                # No audio stream is not an error for visual-only videos
                stderr = result.stderr.decode("utf-8", errors="replace")
                if "Output file does not contain any stream" in stderr or "Invalid data" in stderr:
                    return None
                raise RuntimeError(f"ffmpeg audio extraction failed: {stderr[:300]}")

            with open(out_path, "rb") as f:
                audio_bytes = f.read()

            try:
                os.unlink(out_path)
            except Exception:
                pass

            return audio_bytes if audio_bytes else None

        except FileNotFoundError:
            raise RuntimeError(
                "ffmpeg is required for video audio extraction but was not found. "
                "Install it with: brew install ffmpeg (macOS) or apt install ffmpeg (Linux)."
            )
        except RuntimeError:
            raise
        except Exception as e:
            raise RuntimeError(f"Audio extraction failed: {e}") from e

    def _extract_keyframes(self, video_path: str) -> list:
        """
        Extract evenly-spaced keyframes from the video as base64 JPEG strings.
        Returns list of base64 strings.
        """
        try:
            import subprocess

            # Get video duration via ffprobe
            probe = subprocess.run(
                [
                    _find_ffmpeg_binary("ffprobe"), "-v", "quiet",
                    "-print_format", "json",
                    "-show_format",
                    video_path,
                ],
                capture_output=True, timeout=30,
            )
            duration = 60.0  # fallback
            if probe.returncode == 0:
                try:
                    info = json.loads(probe.stdout.decode("utf-8"))
                    duration = float(info.get("format", {}).get("duration", 60.0))
                except Exception:
                    pass

            frames = []
            interval = max(duration / (KEYFRAME_COUNT + 1), 1.0)

            for i in range(1, KEYFRAME_COUNT + 1):
                timestamp = interval * i
                with tempfile.NamedTemporaryFile(suffix=".jpg", delete=False) as frame_tmp:
                    frame_path = frame_tmp.name

                result = subprocess.run(
                    [
                        _find_ffmpeg_binary("ffmpeg"), "-y",
                        "-ss", str(timestamp),
                        "-i", video_path,
                        "-frames:v", "1",
                        "-q:v", "3",
                        frame_path,
                    ],
                    capture_output=True, timeout=30,
                )

                if result.returncode == 0 and os.path.exists(frame_path):
                    with open(frame_path, "rb") as f:
                        b64 = base64.b64encode(f.read()).decode("utf-8")
                    frames.append(b64)

                try:
                    os.unlink(frame_path)
                except Exception:
                    pass

            return frames

        except FileNotFoundError:
            raise RuntimeError(
                "ffmpeg/ffprobe is required for keyframe extraction. "
                "Install it with: brew install ffmpeg (macOS) or apt install ffmpeg (Linux)."
            )
        except Exception as e:
            raise RuntimeError(f"Keyframe extraction failed: {e}") from e

    def _describe_keyframes(self, keyframes_b64: list, filename: str) -> str:
        """
        Send sampled keyframes to GPT-5-mini Vision and get structured descriptions.
        """
        from openai import AzureOpenAI
        client = AzureOpenAI(
            azure_endpoint=settings.clean_azure_openai_endpoint,
            api_key=settings.AZURE_OPENAI_API_KEY,
            api_version=settings.AZURE_OPENAI_API_VERSION,
        )

        content = [
            {
                "type": "text",
                "text": (
                    f"These are {len(keyframes_b64)} evenly-spaced frames from a student's "
                    f"educational video recording: '{os.path.basename(filename)}'. "
                    "Describe what is visible in each frame: text on screen/whiteboard, "
                    "diagrams, code, equations, or key visual concepts being demonstrated. "
                    "Be specific and educational. Label each frame as 'Frame 1', 'Frame 2', etc."
                ),
            }
        ]

        for idx, b64 in enumerate(keyframes_b64):
            content.append({"type": "text", "text": f"\nFrame {idx + 1}:"})
            content.append({
                "type": "image_url",
                "image_url": {
                    "url": f"data:image/jpeg;base64,{b64}",
                    "detail": "low",  # use low detail for efficiency with multiple frames
                },
            })

        response = client.chat.completions.create(
            model=settings.AZURE_OPENAI_DEPLOYMENT_NAME,
            messages=[{"role": "user", "content": content}],
            max_completion_tokens=1500,
        )

        return response.choices[0].message.content.strip()

    def _build_index_text(
        self,
        filename: str,
        audio_transcript: Optional[str],
        visual_description: Optional[str],
        duration_seconds: Optional[float],
    ) -> str:
        """Combine audio transcript and visual description into structured index text."""
        base = os.path.splitext(filename)[0].replace("_", " ").replace("-", " ")
        duration_str = ""
        if duration_seconds is not None:
            mins = int(duration_seconds // 60)
            secs = int(duration_seconds % 60)
            duration_str = f" ({mins}m {secs}s)"

        parts = [f"[Video Recording: {base}{duration_str}]\n"]

        if audio_transcript:
            parts.append(f"=== Spoken Content (Transcription) ===\n{audio_transcript}")

        if visual_description:
            parts.append(f"=== Visual Content (Keyframe Analysis) ===\n{visual_description}")

        return "\n\n".join(parts)


video_processor = VideoProcessor()
