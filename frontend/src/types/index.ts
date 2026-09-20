export interface Student {
  id: string;
  name: string;
  email: string;
  created_at?: string;
}

export interface Concept {
  id: string;
  name: string;
  subject: string;
  description: string;
  default_question?: string;
  mastery_threshold?: number;
}

export interface ConceptMastery {
  concept_id: string;
  concept_name: string;
  subject: string;
  default_question: string;
  mastery_score: number;
  status: 'mastered' | 'shaky' | 'needs_review' | 'untested';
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

export interface GroundingChunk {
  doc_id: string;
  title: string;
  content: string;
  score: number;
  concept_id?: string;
  source: string;
}

export interface DetectedElement {
  type: string;
  label?: string;
  from?: string;
  to?: string;
  confidence: number;
}

export interface MultimodalExtraction {
  transcribed_text: string;
  confidence: number;
  detected_elements: DetectedElement[];
  equations: string[];
  layout_structure: {
    has_handwriting: boolean;
    has_diagram: boolean;
    total_elements_detected: number;
  };
  source?: string;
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
  grounding_chunks: GroundingChunk[];
  created_at: string;
  execution_source?: string;
}

export interface InterventionData {
  intervention_id: string;
  attempt_id: string;
  concept_id: string;
  misconception_id: string | null;
  misconception_label: string | null;
  explanation: string;
  worked_example: string;
  grounding_references: string[];
  follow_up_question: string;
  reassessment_answer: string | null;
  is_resolved: boolean;
  resolved_at: string | null;
  created_at: string;
  execution_source?: string;
}

export interface ReassessmentResult {
  intervention_id: string;
  attempt_id: string;
  is_resolved: boolean;
  feedback: string;
  score: number;
  resolved_at: string | null;
  execution_source?: string;
}

export interface CourseDocument {
  filename: string;
  size_kb: number;
  title: string;
}
