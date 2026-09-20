"""
AI Chat (Ask AI) API routes for ConceptLens AI.
Implements full RAG: embed query → search student's docs → ground LLM prompt → respond with sources.
"""
import json
import uuid
from typing import Optional, List
from datetime import datetime
from fastapi import APIRouter, HTTPException, Depends
from pydantic import BaseModel
from sqlmodel import Session
from app.db import get_session
from app.core.auth import get_current_student_id
from app.services.rag_pipeline import rag_pipeline
from app.services.foundry_client import foundry_client
from app.core.config import settings
from app.services.foundry_client import AIServiceUnavailable

router = APIRouter(prefix="/chat", tags=["AI Chat"])


class ChatRequest(BaseModel):
    message: str
    subject: Optional[str] = None
    conversation_history: Optional[List[dict]] = None  # [{role, content}]


@router.post("/ask")
def ask_ai(
    payload: ChatRequest,
    student_id: str = Depends(get_current_student_id),
):
    """
    Ask the AI a question. The AI uses your uploaded study material to answer.
    If no student-uploaded material is found, falls back to global course material.
    Returns a grounded answer with source references.
    """
    message = payload.message.strip()
    if not message:
        raise HTTPException(status_code=400, detail="Please enter a question.")
    if len(message) > 2000:
        raise HTTPException(status_code=400, detail="Question is too long. Please keep it under 2000 characters.")

    # 1. Retrieve grounding chunks from student's docs + course material
    try:
        grounding_chunks = rag_pipeline.retrieve_grounding_chunks(
            query=message, student_id=student_id, top_k=5,
        )
    except RuntimeError as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc

    # Use student chunks if available, otherwise fall back to course material
    student_chunks = [chunk for chunk in grounding_chunks if chunk.get("student_id") == student_id]
    effective_chunks = student_chunks if student_chunks else grounding_chunks

    if not effective_chunks:
        raise HTTPException(
            status_code=422,
            detail=(
                "I don't have any study material to answer from yet. "
                "Upload your notes, slides, or PDFs and I'll be able to answer questions about them."
            )
        )

    try:
        answer, sources, execution_source = _generate_grounded_answer(
            question=message,
            grounding_chunks=effective_chunks,
            conversation_history=payload.conversation_history or [],
            used_student_material=bool(student_chunks),
        )
    except AIServiceUnavailable as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc

    # 2. Format source references (simple, student-friendly)
    formatted_sources = []
    seen_titles = set()
    for chunk in grounding_chunks[:3]:
        title = chunk.get("title", "Your Study Material")
        if title not in seen_titles and chunk.get("score", 0) > 0.01:
            seen_titles.add(title)
            formatted_sources.append({
                "title": title,
                "excerpt": chunk["content"][:200] + "..." if len(chunk["content"]) > 200 else chunk["content"],
                "source_type": "your_notes" if chunk.get("student_id") else "course_material",
            })

    return {
        "answer": answer,
        "sources": formatted_sources,
        "has_sources": len(formatted_sources) > 0,
        "execution_source": execution_source,
        "grounding_used": len(grounding_chunks) > 0,
        "used_student_material": bool(student_chunks),
    }


def _generate_grounded_answer(
    question: str,
    grounding_chunks: List[dict],
    conversation_history: List[dict],
    used_student_material: bool = True,
) -> tuple:
    """Call Azure OpenAI with RAG context. Returns (answer, sources, execution_source)."""
    
    client = foundry_client._client
    
    if client:
        try:
            # Build grounded context from retrieved chunks
            if grounding_chunks:
                context_parts = []
                for i, chunk in enumerate(grounding_chunks[:5], 1):
                    context_parts.append(
                        f"[Source {i}: {chunk.get('title', 'Study Material')}]\n{chunk['content']}"
                    )
                context = "\n\n---\n\n".join(context_parts)
            else:
                context = "No study material has been uploaded yet."

            material_note = (
                "The context below comes from the student's own uploaded notes."
                if used_student_material
                else "The context below comes from course reference material (the student has not uploaded personal notes yet)."
            )

            system_prompt = (
                "You are ConceptLens AI, a friendly and encouraging study assistant for students.\n"
                "Your goal is to help students understand concepts clearly and build their knowledge.\n\n"
                "RULES:\n"
                "1. Answer ONLY using the provided study material context. Do not invent facts.\n"
                "2. If the context does not contain enough information to answer, say so honestly.\n"
                "3. Use simple, beginner-friendly language. Avoid technical jargon.\n"
                "4. Structure your answer with clear headings if the answer is long.\n"
                "5. End with a simple 'Think About It' question to encourage reflection.\n"
                "6. Be encouraging and supportive — the student is learning.\n\n"
                f"NOTE: {material_note}\n\n"
                f"STUDY MATERIAL CONTEXT:\n{context}\n"
            )

            messages = [{"role": "system", "content": system_prompt}]
            
            # Add conversation history (last 6 turns for context)
            for turn in conversation_history[-6:]:
                if turn.get("role") in ("user", "assistant") and turn.get("content"):
                    messages.append({"role": turn["role"], "content": turn["content"]})
            
            messages.append({"role": "user", "content": question})

            response = client.chat.completions.create(
                model=settings.AZURE_OPENAI_DEPLOYMENT_NAME,
                messages=messages,
                max_completion_tokens=4000,
            )
            print(f"[CHAT FINISH REASON] {response.choices[0].finish_reason}")
            print(f"[CHAT RAW CONTENT] {response.choices[0].message.content!r}")
            answer = response.choices[0].message.content.strip()
            return answer, grounding_chunks, "azure_openai"

        except Exception as e:
            print(f"[CHAT ASK ERROR] {type(e).__name__}: {e}")
            raise AIServiceUnavailable("The AI service could not answer your question. Please try again shortly.") from e
    raise AIServiceUnavailable("AI questions are not configured. Ask your administrator to configure Azure AI before continuing.")
