import json
import re
from typing import Dict, Any, List, Optional
from app.core.config import settings


class AIServiceUnavailable(RuntimeError):
    """Raised when a requested AI operation cannot be performed for real."""

class FoundryClient:
    """
    Microsoft Azure AI Foundry / Azure OpenAI Client.
    Executes real cognitive diagnosis, grounded remediation synthesis, follow-up probe generation,
    and dynamic reassessment grading via configured Azure OpenAI deployments.
    """
    def __init__(self):
        self._client = None
        self._init_client()

    def _init_client(self):
        if settings.azure_ai_enabled:
            try:
                from openai import AzureOpenAI
                clean_ep = settings.clean_azure_openai_endpoint
                self._client = AzureOpenAI(
                    azure_endpoint=clean_ep,
                    api_key=settings.AZURE_OPENAI_API_KEY,
                    api_version=settings.AZURE_OPENAI_API_VERSION
                )
                print(f"[FoundryClient] Initialized Azure OpenAI client for endpoint: {clean_ep}")
            except Exception as e:
                print(f"[FoundryClient] Azure client initialization failed ({e}).")
                self._client = None
        else:
            self._client = None

    def analyze_attempt(
        self,
        question: str,
        student_answer: str,
        grounding_chunks: List[Dict[str, Any]],
        known_misconceptions: List[Dict[str, Any]]
    ) -> Dict[str, Any]:
        """
        Evaluates a student attempt against grounding material and misconception taxonomy.
        """
        if self._client:
            try:
                system_prompt = (
                    "You are the ConceptLens AI Cognitive Diagnosis Agent built on Microsoft Azure AI Foundry.\n"
                    "Your role is to diagnose a student's conceptual reasoning based strictly on provided course material.\n"
                    "Analyze whether the student's answer is correct, identify any misconception, and extract verbatim evidence quotes from the course notes.\n"
                    "Output MUST be valid JSON conforming strictly to this schema:\n"
                    "{\n"
                    '  "is_correct": boolean,\n'
                    '  "confidence": number between 0.0 and 1.0,\n'
                    '  "misconception_id": string or null,\n'
                    '  "misconception_label": string or null,\n'
                    '  "reasoning_trace": "step-by-step cognitive analysis explaining the student\'s thought process and why it is valid or invalid",\n'
                    '  "evidence_quotes": ["verbatim quote from grounding chunk", "verbatim quote from student answer"]\n'
                    "}"
                )

                user_prompt = (
                    f"### Curriculum Question:\n{question}\n\n"
                    f"### Student Submission:\n{student_answer}\n\n"
                    f"### Grounding Course Material Chunks:\n"
                    f"{json.dumps(grounding_chunks, indent=2)}\n\n"
                    f"### Known Concept Misconceptions Taxonomy:\n"
                    f"{json.dumps(known_misconceptions, indent=2)}\n\n"
                    "Diagnose the student's conceptual reasoning and output valid JSON."
                )

                response = self._client.chat.completions.create(
                    model=settings.AZURE_OPENAI_DEPLOYMENT_NAME,
                    messages=[
                        {"role": "system", "content": system_prompt},
                        {"role": "user", "content": user_prompt}
                    ],
                    response_format={"type": "json_object"}
                )
                raw_json = response.choices[0].message.content
                parsed = json.loads(raw_json)
                return {
                    "is_correct": bool(parsed.get("is_correct", False)),
                    "confidence": round(float(parsed.get("confidence", 0.95)), 2),
                    "misconception_id": parsed.get("misconception_id"),
                    "misconception_label": parsed.get("misconception_label"),
                    "reasoning_trace": str(parsed.get("reasoning_trace", "")),
                    "evidence_quotes": list(parsed.get("evidence_quotes", [])),
                    "execution_source": "azure_openai"
                }
            except Exception as e:
                raise AIServiceUnavailable("The AI service could not evaluate this answer. Please try again shortly.") from e
        raise AIServiceUnavailable("AI evaluation is not configured. Ask your administrator to configure Azure AI before continuing.")

    def generate_intervention(
        self,
        concept_name: str,
        misconception_label: Optional[str],
        grounding_chunks: List[Dict[str, Any]],
        remediation_strategy: Optional[str] = None
    ) -> Dict[str, str]:
        """Generates a 3-5 sentence targeted explanation and a worked micro-example strictly grounded in course notes."""
        if self._client:
            try:
                prompt = (
                    f"You are the ConceptLens AI Remediation Coach.\n"
                    f"Concept: {concept_name}\n"
                    f"Active Misconception: {misconception_label}\n"
                    f"Remediation Strategy: {remediation_strategy}\n"
                    f"Course Material Chunks: {json.dumps(grounding_chunks)}\n\n"
                    "Generate a concise 3-5 sentence explanation that directly rectifies the misconception without hallucinating facts outside the course material, "
                    "followed by a concrete, runnable worked micro-example with clear comments explaining the execution mechanics.\n"
                    "Output JSON schema:\n"
                    "{\n"
                    '  "explanation": "...",\n'
                    '  "worked_example": "..."\n'
                    "}"
                )
                response = self._client.chat.completions.create(
                    model=settings.AZURE_OPENAI_DEPLOYMENT_NAME,
                    messages=[{"role": "user", "content": prompt}],
                    response_format={"type": "json_object"}
                )
                parsed = json.loads(response.choices[0].message.content)
                return {
                    "explanation": parsed.get("explanation", ""),
                    "worked_example": parsed.get("worked_example", ""),
                    "execution_source": "azure_openai"
                }
            except Exception as e:
                raise AIServiceUnavailable("The AI service could not create an explanation. Please try again shortly.") from e
        raise AIServiceUnavailable("AI explanations are not configured. Ask your administrator to configure Azure AI before continuing.")

    def generate_reassessment(
        self,
        concept_name: str,
        misconception_label: Optional[str],
        grounding_chunks: Optional[List[Dict[str, Any]]] = None
    ) -> Dict[str, Any]:
        """Generates a structurally similar follow-up question targeting the identified misconception."""
        if self._client:
            try:
                prompt = (
                    f"You are the ConceptLens AI Assessment Generator.\n"
                    f"Concept: {concept_name}\n"
                    f"Previous Misconception: {misconception_label}\n\n"
                    "Generate a single new, structurally similar probe question designed to test whether the student has resolved this misconception.\n"
                    "Output JSON schema:\n"
                    "{\n"
                    '  "question": "...",\n'
                    '  "sample_ideal_answer": "..."\n'
                    "}"
                )
                response = self._client.chat.completions.create(
                    model=settings.AZURE_OPENAI_DEPLOYMENT_NAME,
                    messages=[{"role": "user", "content": prompt}],
                    response_format={"type": "json_object"}
                )
                parsed = json.loads(response.choices[0].message.content)
                return {
                    "question": parsed.get("question", ""),
                    "sample_ideal_answer": parsed.get("sample_ideal_answer", ""),
                    "execution_source": "azure_openai"
                }
            except Exception as e:
                raise AIServiceUnavailable("The AI service could not create a follow-up question. Please try again shortly.") from e
        raise AIServiceUnavailable("AI reassessment is not configured. Ask your administrator to configure Azure AI before continuing.")

    def grade_reassessment(
        self,
        question: str,
        student_answer: str,
        misconception_label: Optional[str]
    ) -> Dict[str, Any]:
        """Evaluates student's re-test answer dynamically using Azure AI to confirm whether the misconception was resolved."""
        if self._client:
            try:
                prompt = (
                    f"You are the ConceptLens AI Reassessment Evaluator.\n"
                    f"Probe Question: {question}\n"
                    f"Previous Misconception Flagged: {misconception_label}\n"
                    f"Student Reassessment Answer: {student_answer}\n\n"
                    "Evaluate if the student has correctly answered the question and definitively eliminated the previously identified misconception.\n"
                    "Output JSON schema:\n"
                    "{\n"
                    '  "is_resolved": boolean,\n'
                    '  "feedback": "Encouraging, specific 1-2 sentence feedback explaining why their answer proves mastery or what is still missing",\n'
                    '  "score": number between 0.0 and 1.0\n'
                    "}"
                )
                response = self._client.chat.completions.create(
                    model=settings.AZURE_OPENAI_DEPLOYMENT_NAME,
                    messages=[{"role": "user", "content": prompt}],
                    response_format={"type": "json_object"}
                )
                parsed = json.loads(response.choices[0].message.content)
                return {
                    "is_resolved": bool(parsed.get("is_resolved", False)),
                    "feedback": str(parsed.get("feedback", "")),
                    "score": round(float(parsed.get("score", 1.0 if parsed.get("is_resolved") else 0.5)), 2),
                    "execution_source": "azure_openai"
                }
            except Exception as e:
                raise AIServiceUnavailable("The AI service could not check this answer. Please try again shortly.") from e
        raise AIServiceUnavailable("AI reassessment is not configured. Ask your administrator to configure Azure AI before continuing.")

foundry_client = FoundryClient()
