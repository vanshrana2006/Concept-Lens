/**
 * ConceptLens AI — Frontend API Service
 * All API calls go through this module.
 * JWT token is automatically included via the getAuthHeaders() helper.
 */

const RAW_API_ORIGIN = (import.meta.env.VITE_API_BASE_URL || '').trim().replace(/\/+$/, '');
const API_BASE = RAW_API_ORIGIN ? `${RAW_API_ORIGIN}/api/v1` : '/api/v1';

// ---- Auth Token Management ----

export function getToken(): string | null {
  return localStorage.getItem('conceptlens_token');
}

export function setToken(token: string): void {
  localStorage.setItem('conceptlens_token', token);
}

export function clearToken(): void {
  localStorage.removeItem('conceptlens_token');
  localStorage.removeItem('conceptlens_student');
}

function getAuthHeaders(): Record<string, string> {
  const token = getToken();

  return token
    ? {
        'Content-Type': 'application/json',
        Authorization: `Bearer ${token}`,
      }
    : {
        'Content-Type': 'application/json',
      };
}

function getAuthHeadersFormData(): Record<string, string> {
  const token = getToken();

  return token
    ? {
        Authorization: `Bearer ${token}`,
      }
    : {};
}

async function handleResponse<T>(res: Response): Promise<T> {
  if (!res.ok) {
    let detail = `Request failed (${res.status})`;

    try {
      const err = await res.json();
      detail = err.detail || detail;
    } catch {
      /* ignore */
    }

    throw new Error(detail);
  }

  return res.json();
}

// ---- Auth API ----

export const authApi = {
  async register(name: string, email: string, password: string) {
    const res = await fetch(`${API_BASE}/auth/register`, {
      method: 'POST',
      headers: {
        'Content-Type': 'application/json',
      },
      body: JSON.stringify({
        name,
        email,
        password,
      }),
    });

    return handleResponse<{
      access_token: string;
      student: StudentProfile;
    }>(res);
  },

  async login(email: string, password: string) {
    const res = await fetch(`${API_BASE}/auth/login`, {
      method: 'POST',
      headers: {
        'Content-Type': 'application/json',
      },
      body: JSON.stringify({
        email,
        password,
      }),
    });

    return handleResponse<{
      access_token: string;
      student: StudentProfile;
    }>(res);
  },

  async getMe(): Promise<StudentProfile> {
    const res = await fetch(`${API_BASE}/auth/me`, {
      headers: getAuthHeaders(),
    });

    return handleResponse<StudentProfile>(res);
  },
};

// ---- Documents API ----

export const documentsApi = {
  async upload(file: File, subject?: string) {
    const formData = new FormData();

    formData.append('file', file);

    if (subject) {
      formData.append('subject', subject);
    }

    const res = await fetch(`${API_BASE}/documents/upload`, {
      method: 'POST',
      headers: getAuthHeadersFormData(),
      body: formData,
    });

    return handleResponse<DocumentUploadResult>(res);
  },

  async list() {
    const res = await fetch(`${API_BASE}/documents/`, {
      headers: getAuthHeaders(),
    });

    return handleResponse<{
      total_documents: number;
      documents: UploadedDocument[];
    }>(res);
  },

  async getStatus(documentId: string) {
    const res = await fetch(
      `${API_BASE}/documents/${documentId}/status`,
      {
        headers: getAuthHeaders(),
      }
    );

    return handleResponse<DocumentStatusResult>(res);
  },

  async preview(documentId: string): Promise<Blob> {
    const token = getToken();

    const res = await fetch(
      `${API_BASE}/documents/${documentId}/preview`,
      {
        headers: token
          ? {
              Authorization: `Bearer ${token}`,
            }
          : {},
      }
    );

    if (!res.ok) {
      let detail = `Preview failed (${res.status})`;

      try {
        const err = await res.json();
        detail = err.detail || detail;
      } catch {
        /* ignore */
      }

      throw new Error(detail);
    }

    return res.blob();
  },

  async delete(documentId: string) {
    const res = await fetch(
      `${API_BASE}/documents/${documentId}`,
      {
        method: 'DELETE',
        headers: getAuthHeaders(),
      }
    );

    return handleResponse<{ status: string }>(res);
  },
};

// ---- Chat API ----

export const chatApi = {
  async ask(
    message: string,
    conversationHistory?: ChatMessage[]
  ) {
    const res = await fetch(`${API_BASE}/chat/ask`, {
      method: 'POST',
      headers: getAuthHeaders(),
      body: JSON.stringify({
        message,
        conversation_history: conversationHistory,
      }),
    });

    return handleResponse<ChatResponse>(res);
  },
};

// ---- Quiz API ----

export const quizApi = {
  async generate(
    topic: string,
    numQuestions: number = 5,
    difficulty: string = 'medium',
    subject?: string
  ) {
    const res = await fetch(`${API_BASE}/quiz/generate`, {
      method: 'POST',
      headers: getAuthHeaders(),
      body: JSON.stringify({
        topic,
        num_questions: numQuestions,
        difficulty,
        subject,
      }),
    });

    return handleResponse<QuizSession>(res);
  },

  async evaluate(
    quizId: string,
    questionIndex: number,
    studentAnswer: string
  ) {
    const res = await fetch(`${API_BASE}/quiz/evaluate`, {
      method: 'POST',
      headers: getAuthHeaders(),
      body: JSON.stringify({
        quiz_id: quizId,
        question_index: questionIndex,
        student_answer: studentAnswer,
      }),
    });

    return handleResponse<QuizAnswerResult>(res);
  },

  async getSummary(quizId: string) {
    const res = await fetch(
      `${API_BASE}/quiz/${quizId}/summary`,
      {
        headers: getAuthHeaders(),
      }
    );

    return handleResponse<QuizSummary>(res);
  },

  async getHistory() {
    const res = await fetch(`${API_BASE}/quiz/history`, {
      headers: getAuthHeaders(),
    });

    return handleResponse<{
      total: number;
      quizzes: QuizHistoryItem[];
    }>(res);
  },
};

// ---- Audio / Voice API ----

export const audioApi = {
  /**
   * Transcribe a browser microphone recording using
   * the existing Azure OpenAI Whisper backend.
   *
   * The browser records audio as WebM.
   * The backend AudioProcessor handles the actual
   * Azure Whisper transcription.
   */
  async transcribe(
    file: Blob,
    filename: string = 'quiz-answer.webm'
  ) {
    const formData = new FormData();

    /*
     * Convert the Blob into a real File so the backend
     * receives a filename with a supported audio extension.
     */
    const audioFile = new File(
      [file],
      filename,
      {
        type: file.type || 'audio/webm',
      }
    );

    formData.append('file', audioFile);

    const res = await fetch(
      `${API_BASE}/audio/transcribe`,
      {
        method: 'POST',

        /*
         * IMPORTANT:
         * Do not manually set Content-Type here.
         * The browser automatically adds the correct
         * multipart/form-data boundary.
         */
        headers: getAuthHeadersFormData(),

        body: formData,
      }
    );

    return handleResponse<AudioTranscriptionResult>(res);
  },
};

// ---- Mastery API ----

export const masteryApi = {
  async getMyMastery() {
    const res = await fetch(`${API_BASE}/corpus/mastery`, {
      headers: getAuthHeaders(),
    });

    return handleResponse<MasteryOverview>(res);
  },

  async getConcepts() {
    const res = await fetch(`${API_BASE}/corpus/concepts`, {
      headers: getAuthHeaders(),
    });

    const data = await handleResponse<{
      concepts: Concept[];
    }>(res);

    return data.concepts;
  },

  async deleteTopic(topicName: string) {
    const res = await fetch(
      `${API_BASE}/corpus/topics/${encodeURIComponent(topicName)}`,
      {
        method: 'DELETE',
        headers: getAuthHeaders(),
      }
    );

    return handleResponse<{ status: string; topic_name: string }>(res);
  },
};

// ---- Ingest / Analysis API ----

export const ingestApi = {
  async submitText(
    conceptId: string,
    textAnswer: string,
    customQuestion?: string
  ) {
    const res = await fetch(`${API_BASE}/ingest/text`, {
      method: 'POST',
      headers: getAuthHeaders(),
      body: JSON.stringify({
        concept_id: conceptId,
        text_answer: textAnswer,
        custom_question: customQuestion,
      }),
    });

    return handleResponse<{
      status: string;
      data: DiagnosisResult;
    }>(res);
  },

  /** Analyze a wrong quiz answer for misconceptions (no concept_id needed) */
  async analyzeQuizAnswer(
    question: string,
    studentAnswer: string,
    idealAnswer: string,
    topic: string
  ) {
    const res = await fetch(
      `${API_BASE}/ingest/analyze-quiz-answer`,
      {
        method: 'POST',
        headers: getAuthHeaders(),
        body: JSON.stringify({
          question,
          student_answer: studentAnswer,
          ideal_answer: idealAnswer,
          topic,
        }),
      }
    );

    return handleResponse<QuizAnswerAnalysis>(res);
  },

  async submitImage(
    conceptId: string,
    file: File,
    customQuestion?: string
  ) {
    const formData = new FormData();

    formData.append('concept_id', conceptId);
    formData.append('input_type', 'image');
    formData.append('file', file);

    if (customQuestion) {
      formData.append(
        'custom_question',
        customQuestion
      );
    }

    const res = await fetch(
      `${API_BASE}/ingest/multimodal`,
      {
        method: 'POST',
        headers: getAuthHeadersFormData(),
        body: formData,
      }
    );

    return handleResponse<{
      status: string;
      data: DiagnosisResult;
    }>(res);
  },

  async generateIntervention(attemptId: string) {
    const res = await fetch(
      `${API_BASE}/intervention/generate/${attemptId}`,
      {
        method: 'POST',
        headers: getAuthHeaders(),
      }
    );

    return handleResponse<{
      status: string;
      data: InterventionData;
    }>(res);
  },

  /** Generate an intervention directly for a wrong quiz answer (inline quiz flow) */
  async generateQuizIntervention(
    topic: string,
    question: string,
    studentAnswer: string,
    idealAnswer: string,
    misconceptionLabel?: string | null,
    misconceptionExplanation?: string | null
  ) {
    const res = await fetch(
      `${API_BASE}/intervention/generate-for-quiz-answer`,
      {
        method: 'POST',
        headers: getAuthHeaders(),
        body: JSON.stringify({
          topic,
          question,
          student_answer: studentAnswer,
          ideal_answer: idealAnswer,
          misconception_label: misconceptionLabel,
          misconception_explanation: misconceptionExplanation,
        }),
      }
    );

    return handleResponse<QuizInterventionResult>(res);
  },

  /** Evaluate the reassessment answer from an inline quiz intervention */
  async evaluateQuizReassessment(
    question: string,
    studentAnswer: string,
    misconceptionLabel: string | null | undefined,
    topic: string
  ) {
    const res = await fetch(
      `${API_BASE}/intervention/evaluate-quiz-reassessment`,
      {
        method: 'POST',
        headers: getAuthHeaders(),
        body: JSON.stringify({
          question,
          student_answer: studentAnswer,
          misconception_label: misconceptionLabel,
          topic,
        }),
      }
    );

    return handleResponse<ReassessmentResult>(res);
  },

  async submitReassessment(
    interventionId: string,
    answer: string
  ) {
    const res = await fetch(
      `${API_BASE}/reassess/evaluate`,
      {
        method: 'POST',
        headers: getAuthHeaders(),
        body: JSON.stringify({
          intervention_id: interventionId,
          answer,
        }),
      }
    );

    return handleResponse<{
      status: string;
      data: ReassessmentResult;
    }>(res);
  },
};

// ---- Study Plan API ----

export const studyPlanApi = {
  async generate(
    examDate?: string,
    hoursPerDay?: number,
    subjects?: string[]
  ) {
    const res = await fetch(
      `${API_BASE}/studyplan/generate`,
      {
        method: 'POST',
        headers: getAuthHeaders(),
        body: JSON.stringify({
          exam_date: examDate,
          available_hours_per_day: hoursPerDay,
          subjects,
        }),
      }
    );

    return handleResponse<StudyPlanResponse>(res);
  },

  async setTaskComplete(
    taskId: string,
    completed: boolean
  ) {
    const res = await fetch(
      `${API_BASE}/studyplan/tasks/${taskId}/complete?completed=${completed}`,
      {
        method: 'POST',
        headers: getAuthHeaders(),
      }
    );

    return handleResponse<{
      task_id: string;
      completed: boolean;
    }>(res);
  },
};

// ---- Type Definitions ----

export interface StudentProfile {
  id: string;
  name: string;
  email: string;
  created_at?: string;
}

export interface UploadedDocument {
  document_id: string;
  filename: string;
  file_type: string;
  modality:
    | 'document'
    | 'image'
    | 'audio'
    | 'video'
    | 'other';
  mime_type?: string;
  duration_seconds?: number | null;
  transcript_confidence?: number | null;
  file_size_kb: number;
  status:
    | 'pending'
    | 'processing'
    | 'ready'
    | 'failed';
  chunk_count: number;
  subject?: string;
  error_message?: string;
  uploaded_at: string;
  processed_at?: string;
}

export interface DocumentUploadResult {
  status: string;
  document_id: string;
  filename: string;
  file_type: string;
  modality: string;
  file_size_kb: number;
  chunks_indexed?: number;
  subject?: string;
  message: string;
}

export interface DocumentStatusResult {
  document_id: string;
  filename: string;
  modality: string;
  status:
    | 'pending'
    | 'processing'
    | 'ready'
    | 'failed';
  chunk_count: number;
  duration_seconds?: number | null;
  transcript_confidence?: number | null;
  error_message?: string | null;
  processed_at?: string | null;
}

export interface ChatMessage {
  role: 'user' | 'assistant';
  content: string;
}

export interface ChatSource {
  title: string;
  excerpt: string;
  source_type: 'your_notes' | 'course_material';
}

export interface ChatResponse {
  answer: string;
  sources: ChatSource[];
  has_sources: boolean;
  execution_source: string;
  grounding_used: boolean;
  used_student_material?: boolean;
}

export interface QuizQuestion {
  index: number;
  question: string;
  type: 'short_answer' | 'mcq';
  options?: string[] | null;
}

export interface QuizSession {
  quiz_id: string;
  topic: string;
  subject?: string;
  difficulty: string;
  total_questions: number;
  questions: QuizQuestion[];
  used_student_material?: boolean;
}

export interface QuizAnswerResult {
  question_index: number;
  question: string;
  student_answer: string;
  is_correct: boolean;
  score: number;
  feedback: string;
  ideal_answer: string;
  misconception?: string | null;
  quiz_completed: boolean;
  final_score?: number;
}

export interface QuizSummary {
  quiz_id: string;
  topic: string;
  subject?: string;
  difficulty: string;
  total_questions: number;
  answered: number;
  average_score: number;
  completed: boolean;
  final_score?: number;
  questions: {
    index: number;
    question: string;
    student_answer: string | null;
    score: number | null;
    is_correct: boolean | null;
    feedback: string | null;
    ideal_answer: string;
  }[];
}

export interface QuizHistoryItem {
  quiz_id: string;
  topic: string;
  subject?: string;
  difficulty: string;
  total_questions: number;
  answered: number;
  average_score: number;
  completed: boolean;
  final_score?: number;
  created_at: string;
  completed_at?: string;
}

export interface ConceptMastery {
  concept_id: string;
  concept_name: string;
  subject: string;
  mastery_score: number;
  status:
    | 'strong'
    | 'needs_practice'
    | 'needs_attention'
    | 'not_started';
  total_attempts: number;
  last_attempt_at: string | null;
  active_misconception: string | null;
}

export interface MasteryOverview {
  student_id: string;
  overall_mastery: number;
  active_misconceptions_count: number;
  orb_state: 'calm' | 'learning' | 'turbulent';
  azure_foundry_active?: boolean;
  azure_search_active?: boolean;
  concepts: ConceptMastery[];
}

export interface Concept {
  id: string;
  name: string;
  subject: string;
  description: string;
  default_question?: string;
}

export interface DiagnosisResult {
  attempt_id: string;
  student_id: string;
  concept_id: string;
  concept_name: string;
  question: string;
  normalized_text: string;
  input_type: string;
  is_correct: boolean;
  misconception_id: string | null;
  misconception_label: string | null;
  confidence: number;
  reasoning_trace: string;
  evidence_quotes: string[];
  grounding_chunks: unknown[];
  created_at: string;
}

export interface QuizAnswerAnalysis {
  status: string;
  analysis_id: string;
  topic: string;
  question: string;
  student_answer: string;
  is_correct: boolean;
  confidence: number;
  misconception_label: string | null;
  misconception_explanation: string | null;
  reasoning_trace: string;
  grounding_chunks: unknown[];
}

export interface QuizInterventionResult {
  status: string;
  intervention_id: string;
  topic: string;
  original_question: string;
  misconception_label: string | null;
  explanation: string;
  worked_example: string;
  follow_up_question: string;
  grounding_references: string[];
}

export interface InterventionData {
  intervention_id: string;
  attempt_id: string;
  concept_id: string;
  misconception_label: string | null;
  explanation: string;
  worked_example: string;
  grounding_references: string[];
  follow_up_question: string;
  is_resolved: boolean;
}

export interface ReassessmentResult {
  intervention_id?: string;
  is_resolved: boolean;
  feedback: string;
  score: number;
}

export interface AudioTranscriptionResult {
  status: string;
  transcript: string;
  confidence: number;
  duration_seconds: number | null;
  mime_type: string;
}

export interface StudyPlanActivity {
  id?: string;
  time: string;
  task: string;
  type: 'review' | 'practice' | 'quiz';
  completed?: boolean;
}

export interface StudyPlanDay {
  day: string;
  focus: string;
  activities: StudyPlanActivity[];
  tip?: string;
}

export interface StudyPlanResponse {
  plan_id?: string;
  plan: {
    summary: string;
    days: StudyPlanDay[];
  };
  based_on: {
    total_attempts: number;
    weak_concepts_count: number;
    strong_concepts_count: number;
    uploaded_documents: number;
  };
}