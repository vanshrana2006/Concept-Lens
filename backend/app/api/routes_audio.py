"""
Quiz voice-answer transcription API for ConceptLens AI.

Accepts browser microphone recordings and transcribes them
using the existing AudioProcessor / Azure OpenAI Whisper pipeline.
"""

from fastapi import APIRouter, Depends, File, HTTPException, UploadFile

from app.core.auth import get_current_student_id
from app.services.audio_processor import audio_processor


router = APIRouter(
    prefix="/audio",
    tags=["Audio"],
)


@router.post("/transcribe")
async def transcribe_audio_answer(
    file: UploadFile = File(...),
    student_id: str = Depends(get_current_student_id),
):
    """
    Transcribe a quiz voice answer using the existing Azure Whisper
    AudioProcessor.

    The audio is NOT stored permanently.
    """

    # Authentication dependency intentionally ensures that
    # only an authenticated student can use this endpoint.
    _ = student_id

    if not file.filename:
        raise HTTPException(
            status_code=400,
            detail="Audio filename is required.",
        )

    filename = file.filename

    if not audio_processor.can_process(filename):
        raise HTTPException(
            status_code=400,
            detail=(
                "Unsupported audio format. "
                "Supported formats: mp3, wav, m4a, ogg, webm, flac."
            ),
        )

    try:
        audio_bytes = await file.read()

        if not audio_bytes:
            raise HTTPException(
                status_code=400,
                detail="The recorded audio is empty.",
            )

        # Keep recordings safely below the normal Whisper upload limit.
        max_size = 25 * 1024 * 1024

        if len(audio_bytes) > max_size:
            raise HTTPException(
                status_code=413,
                detail="Audio recording is too large. Keep it under 25 MB.",
            )

        transcript, confidence, duration, mime_type = (
            audio_processor.transcribe(
                audio_bytes,
                filename,
            )
        )

        if not transcript.strip():
            raise HTTPException(
                status_code=422,
                detail="No speech was detected in the recording.",
            )

        return {
            "status": "success",
            "transcript": transcript.strip(),
            "confidence": confidence,
            "duration_seconds": duration,
            "mime_type": mime_type,
        }

    except HTTPException:
        raise

    except RuntimeError as exc:
        print(
            f"[QUIZ AUDIO TRANSCRIPTION ERROR] "
            f"{type(exc).__name__}: {exc}"
        )

        raise HTTPException(
            status_code=503,
            detail=str(exc),
        ) from exc

    except Exception as exc:
        print(
            f"[QUIZ AUDIO ERROR] "
            f"{type(exc).__name__}: {exc}"
        )

        raise HTTPException(
            status_code=500,
            detail="Audio transcription failed. Please try again.",
        ) from exc