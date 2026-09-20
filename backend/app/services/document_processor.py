"""
Document Processing Service for ConceptLens AI.
Extracts text content from PDF, DOCX, PPTX, TXT, MD, and image files.
Text is then chunked and indexed into the RAG pipeline per student.
"""
import os
import io
import base64
from typing import Optional, Tuple
from app.core.config import settings


class DocumentProcessor:
    """
    Extracts plain text from various document formats.
    Supports: PDF, DOCX, PPTX, TXT, MD, PNG/JPG (via Azure Vision or local OCR stub).
    """

    def extract_text(self, file_path: str, file_bytes: bytes, filename: str) -> Tuple[str, str]:
        """
        Extract text from a file.
        Returns (extracted_text, detected_file_type).
        Raises ValueError if file type is unsupported.
        """
        fname_lower = filename.lower()

        if fname_lower.endswith(".pdf"):
            return self._extract_pdf(file_bytes), "pdf"
        elif fname_lower.endswith(".docx"):
            return self._extract_docx(file_bytes), "docx"
        elif fname_lower.endswith(".pptx") or fname_lower.endswith(".ppt"):
            return self._extract_pptx(file_bytes), "pptx"
        elif fname_lower.endswith(".txt") or fname_lower.endswith(".md"):
            ext = "md" if fname_lower.endswith(".md") else "txt"
            return file_bytes.decode("utf-8", errors="replace"), ext
        elif any(fname_lower.endswith(ext) for ext in [".png", ".jpg", ".jpeg", ".webp", ".bmp"]):
            return self._extract_image(file_bytes, filename), "image"
        else:
            raise ValueError(
                f"Unsupported file type: '{filename}'. "
                "Supported types: PDF, DOCX, PPTX, TXT, MD, PNG, JPG."
            )

    def _extract_pdf(self, file_bytes: bytes) -> str:
        """Extract text from PDF using PyMuPDF (fitz)."""
        try:
            import fitz  # PyMuPDF
            doc = fitz.open(stream=file_bytes, filetype="pdf")
            pages_text = []
            for page_num in range(len(doc)):
                page = doc[page_num]
                text = page.get_text("text")
                if text.strip():
                    pages_text.append(f"[Page {page_num + 1}]\n{text.strip()}")
            doc.close()
            full_text = "\n\n".join(pages_text)
            if not full_text.strip():
                raise ValueError("PDF appears to be image-only or has no selectable text.")
            return full_text
        except ImportError:
            raise RuntimeError("PyMuPDF not installed. Run: pip install PyMuPDF")
        except Exception as e:
            raise RuntimeError(f"PDF extraction failed: {e}")

    def _extract_docx(self, file_bytes: bytes) -> str:
        """Extract text from DOCX using python-docx."""
        try:
            from docx import Document as DocxDocument
            doc = DocxDocument(io.BytesIO(file_bytes))
            paragraphs = [p.text.strip() for p in doc.paragraphs if p.text.strip()]
            # Also extract text from tables
            for table in doc.tables:
                for row in table.rows:
                    for cell in row.cells:
                        if cell.text.strip():
                            paragraphs.append(cell.text.strip())
            full_text = "\n\n".join(paragraphs)
            if not full_text.strip():
                raise ValueError("DOCX file appears to be empty.")
            return full_text
        except ImportError:
            raise RuntimeError("python-docx not installed. Run: pip install python-docx")
        except Exception as e:
            raise RuntimeError(f"DOCX extraction failed: {e}")

    def _extract_pptx(self, file_bytes: bytes) -> str:
        """Extract text from PPTX using python-pptx."""
        try:
            from pptx import Presentation
            prs = Presentation(io.BytesIO(file_bytes))
            slides_text = []
            for slide_num, slide in enumerate(prs.slides, 1):
                slide_parts = []
                for shape in slide.shapes:
                    if hasattr(shape, "text") and shape.text.strip():
                        slide_parts.append(shape.text.strip())
                if slide_parts:
                    slides_text.append(f"[Slide {slide_num}]\n" + "\n".join(slide_parts))
            full_text = "\n\n".join(slides_text)
            if not full_text.strip():
                raise ValueError("PPTX file has no readable text content.")
            return full_text
        except ImportError:
            raise RuntimeError("python-pptx not installed. Run: pip install python-pptx")
        except Exception as e:
            raise RuntimeError(f"PPTX extraction failed: {e}")

    def _extract_image(self, file_bytes: bytes, filename: str) -> str:
        """
        Extract text from an image using Azure Vision (GPT-5-mini with vision).
        Raises an error if Azure Vision is unavailable; an image must never be
        indexed as a fabricated transcription.
        """
        if settings.azure_ai_enabled:
            try:
                from openai import AzureOpenAI
                client = AzureOpenAI(
                    azure_endpoint=settings.clean_azure_openai_endpoint,
                    api_key=settings.AZURE_OPENAI_API_KEY,
                    api_version=settings.AZURE_OPENAI_API_VERSION
                )
                fname_lower = filename.lower()
                mime_type = "image/jpeg" if fname_lower.endswith((".jpg", ".jpeg")) else "image/png"
                b64_image = base64.b64encode(file_bytes).decode("utf-8")

                response = client.chat.completions.create(
                    model=settings.AZURE_OPENAI_DEPLOYMENT_NAME,
                    messages=[
                        {
                            "role": "user",
                            "content": [
                                {
                                    "type": "text",
                                    "text": (
                                        "This is a student's study material image (notes, diagram, or screenshot). "
                                        "Transcribe ALL text you can see verbatim, preserving structure. "
                                        "For diagrams, describe the components and relationships. "
                                        "For equations, write them in plain text. "
                                        "Output only the transcribed content, nothing else."
                                    )
                                },
                                {
                                    "type": "image_url",
                                    "image_url": {
                                        "url": f"data:{mime_type};base64,{b64_image}",
                                        "detail": "high"
                                    }
                                }
                            ]
                        }
                    ],
                    max_completion_tokens=2000,
                )
                transcribed = response.choices[0].message.content.strip()
                if transcribed:
                    return transcribed
            except Exception as e:
                raise RuntimeError("Image text extraction is temporarily unavailable. Please try again shortly.") from e
        raise RuntimeError("Image uploads require Azure AI Vision to be configured.")


document_processor = DocumentProcessor()
