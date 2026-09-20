"""
Unified Evidence Processor for ConceptLens AI.
Routes uploaded files to the correct modality processor and returns a
consistent result tuple:
    (extracted_text, modality, mime_type, confidence, duration_seconds)

Modalities:
  "document" — PDF, DOCX, PPTX, TXT, MD
  "image"    — PNG, JPG, JPEG, WEBP, BMP
  "audio"    — MP3, WAV, M4A, OGG, WEBM (audio-only)
  "video"    — MP4, MOV, WEBM, MKV, AVI
  "other"    — CSV, JSON, PY, JS, TS, YAML, XML, code files

Design invariant: if the required Azure service is unavailable or the
extraction produces no content, a RuntimeError is raised. No placeholder
or fabricated text is ever returned.
"""
import mimetypes
import os
from typing import Optional, Tuple

from app.services.document_processor import document_processor
from app.services.audio_processor import audio_processor, AUDIO_EXTENSIONS
from app.services.video_processor import video_processor, VIDEO_EXTENSIONS


# Extensions handled as plain-text "other" evidence (code files, data, etc.)
OTHER_TEXT_EXTENSIONS = {
    ".csv", ".json", ".yaml", ".yml", ".xml",
    ".py", ".js", ".ts", ".jsx", ".tsx",
    ".java", ".cpp", ".c", ".cs", ".go", ".rb", ".rs", ".kt", ".swift",
    ".sh", ".bash", ".sql", ".html", ".css",
    ".ipynb",".clnote",  # Jupyter notebooks (JSON under the hood)
}

IMAGE_EXTENSIONS = {".png", ".jpg", ".jpeg", ".webp", ".bmp", ".gif", ".tiff"}
DOCUMENT_EXTENSIONS = {".pdf", ".docx", ".pptx", ".ppt", ".txt", ".md"}

# All supported extensions across every modality
ALL_SUPPORTED_EXTENSIONS = (
    DOCUMENT_EXTENSIONS
    | IMAGE_EXTENSIONS
    | AUDIO_EXTENSIONS
    | VIDEO_EXTENSIONS
    | OTHER_TEXT_EXTENSIONS
)


class EvidenceProcessor:
    """
    Routes uploaded evidence to the appropriate processor based on file extension.
    """

    def detect_modality(self, filename: str) -> str:
        """Return the modality string for the given filename."""
        ext = os.path.splitext(filename.lower())[1]
        if ext in DOCUMENT_EXTENSIONS:
            return "document"
        if ext in IMAGE_EXTENSIONS:
            return "image"
        if ext in AUDIO_EXTENSIONS:
            return "audio"
        if ext in VIDEO_EXTENSIONS:
            return "video"
        if ext in OTHER_TEXT_EXTENSIONS:
            return "other"
        return "other"

    def is_supported(self, filename: str) -> bool:
        ext = os.path.splitext(filename.lower())[1]
        return ext in ALL_SUPPORTED_EXTENSIONS

    def process(
        self,
        file_bytes: bytes,
        filename: str,
        file_path: str = "",
    ) -> Tuple[str, str, str, float, Optional[float]]:
        """
        Process a file and return:
            (extracted_text, modality, mime_type, confidence, duration_seconds)

        Raises:
            ValueError: For unsupported file types.
            RuntimeError: If the relevant Azure service is unavailable or fails.
        """
        if not self.is_supported(filename):
            ext = os.path.splitext(filename.lower())[1]
            raise ValueError(
                f"File type '{ext}' is not supported. "
                "Supported: PDF, DOCX, PPTX, TXT, MD, "
                "PNG, JPG, WEBP (images), "
                "MP3, WAV, M4A, OGG, WEBM (audio), "
                "MP4, MOV, MKV, AVI (video), "
                "and common code/data file types."
            )

        modality = self.detect_modality(filename)
        mime_type = mimetypes.guess_type(filename)[0] or "application/octet-stream"

        if modality == "document":
            text, _ = document_processor.extract_text(file_path, file_bytes, filename)
            return text, "document", mime_type, 1.0, None

        elif modality == "image":
            text, _ = document_processor.extract_text(file_path, file_bytes, filename)
            return text, "image", mime_type, 0.9, None

        elif modality == "audio":
            transcript, confidence, duration, audio_mime = audio_processor.transcribe(
                file_bytes, filename
            )
            index_text = audio_processor.build_index_text(filename, transcript, duration)
            return index_text, "audio", audio_mime, confidence, duration

        elif modality == "video":
            combined, confidence, duration, video_mime = video_processor.process(
                file_bytes, filename
            )
            return combined, "video", video_mime, confidence, duration

        else:  # "other" — plain text / code files
            return self._process_other(file_bytes, filename, mime_type)

    def _process_other(
        self, file_bytes: bytes, filename: str, mime_type: str
    ) -> Tuple[str, str, str, float, Optional[float]]:
        """
        Process code/data/other text files as UTF-8 plain text.
        For .ipynb (Jupyter notebooks), extract cell sources.
        """
        ext = os.path.splitext(filename.lower())[1]

        if ext == ".ipynb":
            text = self._extract_notebook(file_bytes, filename)
        else:
            try:
                raw = file_bytes.decode("utf-8", errors="replace")
            except Exception as e:
                raise RuntimeError(f"Could not decode file as text: {e}") from e
            base = os.path.splitext(filename)[0].replace("_", " ").replace("-", " ")
            text = f"[{ext.upper()[1:]} File: {base}]\n\n{raw}"

        if not text.strip():
            raise ValueError(f"File '{filename}' appears to be empty.")

        return text, "other", mime_type, 1.0, None

    def _extract_notebook(self, file_bytes: bytes, filename: str) -> str:
        """Extract code and markdown cells from a Jupyter notebook."""
        import json as _json
        try:
            nb = _json.loads(file_bytes.decode("utf-8", errors="replace"))
            cells = nb.get("cells", [])
            parts = [f"[Jupyter Notebook: {os.path.splitext(filename)[0]}]\n"]
            for idx, cell in enumerate(cells, 1):
                cell_type = cell.get("cell_type", "code")
                source = "".join(cell.get("source", []))
                if source.strip():
                    parts.append(f"--- Cell {idx} ({cell_type}) ---\n{source}")
            return "\n\n".join(parts)
        except Exception as e:
            raise RuntimeError(f"Failed to parse Jupyter notebook: {e}") from e


evidence_processor = EvidenceProcessor()
