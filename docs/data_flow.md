# ConceptLens AI — Multimodal Data Flow

## Evidence Upload & Indexing Flow

```
Student Browser
      │
      │  POST /api/v1/documents/upload (multipart file + optional subject)
      ▼
routes_documents.py
      │
      ├─► EvidenceProcessor.detect_modality(filename)
      │         │
      │         ├─ "document" → DocumentProcessor.extract_text()   (local, synchronous)
      │         ├─ "image"    → DocumentProcessor._extract_image() (Azure GPT-5-mini Vision, sync)
      │         ├─ "audio"    → AudioProcessor.transcribe()        (Azure Whisper, BACKGROUND)
      │         ├─ "video"    → VideoProcessor.process()           (ffmpeg + Whisper + Vision, BACKGROUND)
      │         └─ "other"    → UTF-8 text decode                  (local, synchronous)
      │
      ├─► Document record created in DB (status: "pending")
      │
      ├─► [Heavy modalities: audio/video] → FastAPI BackgroundTasks
      │         │
      │         ├─ status → "processing"
      │         ├─ Azure AI call (Whisper / GPT-5-mini Vision)
      │         ├─ RAGPipeline.index_student_document(text, student_id)
      │         └─ status → "ready" | "failed" + error_message
      │
      └─► [Light modalities: document/image/other] → synchronous return
                │
                ├─ RAGPipeline.index_student_document(text, student_id)
                └─ status → "ready" → HTTP 200 response

Frontend polls GET /api/v1/documents/{id}/status every 3 seconds
until status is "ready" or "failed".
```

## Ask AI / Quiz Query Flow

```
Student Question
      │
      ▼
RAGPipeline.search(query, student_id)
      │
      ├─ Azure AI Search (vector + keyword hybrid) — searches ALL modalities
      │    (document chunks, image descriptions, audio transcripts, video notes)
      │
      └─ Local BM25 fallback (offline / unconfigured)
            │
            ▼
      Top-K grounding chunks
            │
            ▼
      GPT-5-mini prompt (system + grounding chunks + student question)
            │
            ▼
      Grounded answer / quiz evaluation / misconception diagnosis
```

## Background Task Status Lifecycle

```
pending → processing → ready
                    └─► failed (Azure error / empty content)
```

**Rule:** Failed records are never retried automatically.
The student sees the `error_message` and can delete the record and re-upload.

## No-Fabrication Policy

At every stage, if a required Azure service is unconfigured or returns an error:
- The evidence record is marked **`failed`** with a clear human-readable `error_message`.
- No placeholder, synthetic, or empty transcript is ever indexed into RAG.
- The student sees the exact error and knows AI configuration is needed.

## Audio Processing Detail

```
MP3 / WAV / M4A / OGG / WEBM
      │
      ▼
AudioProcessor.transcribe(file_bytes, filename)
      │
      ├─ Write to temp file
      ├─ AzureOpenAI.audio.transcriptions.create(model="whisper")
      ├─ Extract text + duration
      └─ Wrap with "[Audio Recording: <name> (<duration>)]" header
            │
            ▼
      RAGPipeline.index_student_document(transcript_with_header, ...)
```

## Video Processing Detail

```
MP4 / MOV / WEBM / MKV / AVI
      │
      ▼
VideoProcessor.process(file_bytes, filename)
      │
      ├─ ffmpeg: extract audio → WAV (16 kHz mono)
      │       └─ AudioProcessor.transcribe() → audio transcript
      │
      ├─ ffprobe: get video duration
      │
      ├─ ffmpeg: extract N keyframes (default 4, evenly spaced)
      │       └─ GPT-5-mini Vision: describe each frame
      │
      └─ Combine: "[Video Recording]" + spoken transcript + visual descriptions
            │
            ▼
      RAGPipeline.index_student_document(combined_text, ...)
```
