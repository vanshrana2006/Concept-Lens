import os
import io
import base64
import json
import re
from typing import Dict, Any, List, Optional
from PIL import Image
from app.core.config import settings


class ContentUnderstandingService:
    """
    Multimodal Content Ingestion Service.
    Leverages Microsoft Azure AI Multimodal Vision (GPT-5-mini Vision / Content Understanding)
    to perform structured extraction of handwritten notes, architectural diagrams,
    and equations using the configured Azure multimodal model.
    """
    
    def __init__(self):
        pass

    def process_multimodal_answer(
        self,
        file_path: Optional[str] = None,
        file_bytes: Optional[bytes] = None,
        filename: Optional[str] = None,
        input_type: str = "image"
    ) -> Dict[str, Any]:
        """
        Extracts transcribed text, diagram entities, equations, and confidence metrics from an uploaded image.
        """
        raw_bytes = file_bytes
        if not raw_bytes and file_path and os.path.exists(file_path):
            try:
                with open(file_path, "rb") as f:
                    raw_bytes = f.read()
            except Exception as e:
                print(f"[ContentUnderstandingService] File read error: {e}")

        # 1. Real Azure Multimodal Vision Extraction via Azure OpenAI / Foundry
        if settings.azure_ai_enabled and raw_bytes:
            try:
                from openai import AzureOpenAI
                clean_ep = settings.clean_azure_openai_endpoint
                client = AzureOpenAI(
                    azure_endpoint=clean_ep,
                    api_key=settings.AZURE_OPENAI_API_KEY,
                    api_version=settings.AZURE_OPENAI_API_VERSION
                )
                
                b64_image = base64.b64encode(raw_bytes).decode("utf-8")
                mime_type = "image/png"
                if filename and (filename.lower().endswith(".jpg") or filename.lower().endswith(".jpeg")):
                    mime_type = "image/jpeg"

                system_prompt = (
                    "You are the ConceptLens AI Multimodal Extraction Specialist built on Microsoft Azure AI.\n"
                    "Extract all student handwritten text, equations, and diagram elements from this image with high precision.\n"
                    "Output MUST be valid JSON adhering strictly to this schema:\n"
                    "{\n"
                    '  "transcribed_text": "verbatim transcription of the student\'s complete written answer",\n'
                    '  "confidence": 0.95,\n'
                    '  "detected_elements": [\n'
                    '    {"type": "diagram_box", "label": "Class Animal { speak() }", "confidence": 0.98},\n'
                    '    {"type": "arrow_flow", "label": "Stack pointer -> Heap object", "from": "Stack", "to": "Heap", "confidence": 0.94}\n'
                    '  ],\n'
                    '  "equations": ["d.speak() -> vtable[0]"],\n'
                    '  "has_handwriting": true,\n'
                    '  "has_diagram": true\n'
                    "}"
                )

                response = client.chat.completions.create(
                    model=settings.AZURE_OPENAI_DEPLOYMENT_NAME,
                    messages=[
                        {"role": "system", "content": system_prompt},
                        {
                            "role": "user",
                            "content": [
                                {
                                    "type": "text",
                                    "text": f"Extract the handwritten response and any diagram structures from this student submission ({input_type})."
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
                    response_format={"type": "json_object"},
                    max_completion_tokens=1000,
                )
                raw_json = response.choices[0].message.content
                parsed = json.loads(raw_json)
                
                return {
                    "transcribed_text": parsed.get("transcribed_text", ""),
                    "confidence": round(float(parsed.get("confidence", 0.95)), 2),
                    "detected_elements": parsed.get("detected_elements", []),
                    "equations": parsed.get("equations", []),
                    "layout_structure": {
                        "has_handwriting": bool(parsed.get("has_handwriting", True)),
                        "has_diagram": bool(parsed.get("has_diagram", False)),
                        "total_elements_detected": len(parsed.get("detected_elements", []))
                    },
                    "source": "azure_multimodal_vision"
                }
            except Exception as e:
                raise RuntimeError("Image analysis is temporarily unavailable. Please try again shortly.") from e
        raise RuntimeError("Image analysis requires Azure AI to be configured.")


content_understanding_service = ContentUnderstandingService()
