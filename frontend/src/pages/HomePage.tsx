import React, { useEffect, useState } from 'react';
import { Link, useNavigate } from 'react-router-dom';
import { motion } from 'framer-motion';
import {
  ArrowRight, MessageCircle, Trophy, FolderOpen,
  BookOpen, AlertCircle, CheckCircle2,
  Upload, Sparkles, ChevronRight, Zap
} from 'lucide-react';
import {
  masteryApi, quizApi, documentsApi,
  type MasteryOverview, type ConceptMastery, type QuizHistoryItem
} from '../services/api';
import { useStudent } from '../contexts/StudentContext';

import { HolographicSurface } from '../components/spatial/HolographicSurface';
import { MagneticButton } from '../components/spatial/MagneticButton';
import { KnowledgeCanvas } from '../components/spatial/KnowledgeCanvas';
import { AICore } from '../components/spatial/AICore';

function greetingOf(hour: number): string {
  if (hour < 5)  return 'GOOD NIGHT';
  if (hour < 12) return 'GOOD MORNING';
  if (hour < 17) return 'GOOD AFTERNOON';
  return 'GOOD EVENING';
}

export const HomePage: React.FC = () => {
  const { student } = useStudent();
  const navigate = useNavigate();
  const [mastery, setMastery]         = useState<MasteryOverview | null>(null);
  const [recentQuizzes, setQuizzes]   = useState<QuizHistoryItem[]>([]);
  const [docCount, setDocCount]       = useState<number | null>(null);
  const [isLoading, setIsLoading]     = useState(true);

  const hour = new Date().getHours();

  useEffect(() => {
    Promise.allSettled([
      masteryApi.getMyMastery().then(setMastery),
      quizApi.getHistory().then(r => setQuizzes(r.quizzes.slice(0, 3))),
      documentsApi.list().then(r => setDocCount(r.total_documents)),
    ]).finally(() => setIsLoading(false));
  }, []);

  const weakConcepts  = mastery?.concepts.filter(c => c.status === 'needs_attention') ?? [];
  const masteryPct    = mastery ? Math.round(mastery.overall_mastery * 100) : 0;
  const isNewUser     = !isLoading && (docCount === 0 || docCount === null);
  const firstName     = student?.name?.toUpperCase() ?? 'STUDENT';

  // Featured focus concept
  const featuredConcept = weakConcepts[0] ?? mastery?.concepts.find(c => c.status === 'needs_practice') ?? mastery?.concepts[0];

  return (
    <div className="relative min-h-screen px-6 py-10 max-w-[1400px] mx-auto pb-24 md:pb-12">

      {/* ── Viewport Header & Ambient Core ───────────────────── */}
      <div className="flex flex-col md:flex-row md:items-end justify-between gap-6 mb-10 border-b border-white/10 pb-8">
        <div>
          <div className="flex items-center gap-3 mb-2">
            <span className="text-[10px] font-mono uppercase tracking-[0.25em] text-coral-400">CONCEPTLENS // LIVING KNOWLEDGE</span>
            <span className="text-[10px] font-mono text-silver/60">SYSTEM STATE: ACTIVE</span>
          </div>
          <h1 className="text-4xl md:text-6xl font-light text-ivory tracking-tight uppercase leading-none font-mono">
            {greetingOf(hour)}, <span className="font-bold text-coral-400">{firstName}</span>
          </h1>
        </div>

        <div className="flex items-center gap-4">
          <AICore state={isLoading ? 'retrieving' : 'idle'} size="lg" />
          <div className="hidden sm:block text-right">
            <div className="text-[10px] font-mono text-silver/60 uppercase tracking-widest">Overall Mastery</div>
            <div className="text-3xl font-extrabold text-ivory tabular-nums font-mono leading-none mt-1">
              {masteryPct}<span className="text-coral-400 text-lg">%</span>
            </div>
          </div>
        </div>
      </div>

      {/* ── New User Spatial Banner ─────────────────────────── */}
      {isNewUser && (
        <motion.div
          initial={{ opacity: 0, y: 15 }}
          animate={{ opacity: 1, y: 0 }}
          className="mb-12 p-8 rounded-2xl bg-[#090a10] border border-coral-500/30 flex flex-col md:flex-row items-start md:items-center justify-between gap-6 shadow-[0_0_30px_rgba(255,94,54,0.1)]"
        >
          <div className="flex items-start gap-5">
            <div className="w-12 h-12 rounded-xl bg-coral-500/20 border border-coral-500/40 flex items-center justify-center flex-shrink-0">
              <Upload className="w-6 h-6 text-coral-400" />
            </div>
            <div>
              <h2 className="text-xl font-bold text-ivory tracking-tight">INGEST STUDY MATERIALS</h2>
              <p className="text-silver text-sm mt-1 max-w-xl">
                Upload notes, PDFs, or audio recordings. The AI indexes everything into your 3D spatial knowledge field.
              </p>
            </div>
          </div>
          <MagneticButton
            onClick={() => navigate('/upload')}
            variant="primary"
            className="px-6 py-3 text-xs font-semibold whitespace-nowrap"
          >
            <Upload className="w-4 h-4" />
            UPLOAD MATERIALS
          </MagneticButton>
        </motion.div>
      )}

      {/* ── Featured Focus Concept (Hero Spatial Block) ────── */}
      {!isNewUser && !isLoading && featuredConcept && (
        <motion.div
          initial={{ opacity: 0, y: 15 }}
          animate={{ opacity: 1, y: 0 }}
          className="mb-12 p-8 rounded-2xl bg-gradient-to-r from-[#0d0e17] via-[#08090e] to-[#0d0e17] border border-white/10 relative overflow-hidden shadow-2xl"
        >
          <div className="absolute right-0 top-0 w-96 h-96 bg-coral-500/5 rounded-full blur-3xl pointer-events-none" />

          <div className="flex flex-col lg:flex-row lg:items-center justify-between gap-8 relative z-10">
            <div>
              <div className="flex items-center gap-2 mb-3">
                <Zap className="w-4 h-4 text-coral-400" />
                <span className="text-[10px] font-mono uppercase tracking-[0.2em] text-coral-400">
                  {featuredConcept.status === 'needs_attention' ? 'CRITICAL CONCEPT AT RISK' : 'PRIORITY PRACTICE TARGET'}
                </span>
              </div>
              <h2 className="text-3xl md:text-5xl font-extrabold text-ivory tracking-tight leading-none mb-3 uppercase">
                {featuredConcept.concept_name}
              </h2>
              <p className="text-sm text-silver font-mono">
                {featuredConcept.subject} · MASTERY LEVEL: <span className="text-coral-400 font-bold">{Math.round(featuredConcept.mastery_score * 100)}%</span>
              </p>
              {featuredConcept.active_misconception && (
                <div className="mt-4 p-3 rounded-lg bg-red-500/10 border border-red-500/20 text-red-300 text-xs flex items-center gap-2 max-w-2xl">
                  <AlertCircle className="w-4 h-4 text-red-400 flex-shrink-0" />
                  <span>Misconception Detected: {featuredConcept.active_misconception}</span>
                </div>
              )}
            </div>

            <div className="flex items-center gap-3 flex-wrap flex-shrink-0">
              <MagneticButton
                onClick={() => navigate(`/quiz?topic=${encodeURIComponent(featuredConcept.concept_name)}`)}
                variant="primary"
                className="px-6 py-3 text-xs font-bold"
              >
                <Trophy className="w-4 h-4" />
                ENTER PRACTICE
              </MagneticButton>
              <MagneticButton
                onClick={() => navigate(`/ask?topic=${encodeURIComponent(featuredConcept.concept_name)}`)}
                variant="glass"
                className="px-5 py-3 text-xs font-medium"
              >
                <MessageCircle className="w-4 h-4" />
                ASK AI ABOUT THIS
              </MagneticButton>
            </div>
          </div>
        </motion.div>
      )}

      {/* ── Main Viewport Spatial Scene Layout ──────────────── */}
      <div className="grid grid-cols-1 lg:grid-cols-12 gap-8">

        {/* 3D Knowledge Field Viewport (8 Cols) */}
        <div className="lg:col-span-8">
          <div className="mb-3 flex items-center justify-between">
            <span className="text-xs font-mono uppercase tracking-widest text-silver">SPATIAL KNOWLEDGE FIELD</span>
            <span className="text-[10px] font-mono text-silver/60">INTERACTIVE 3D ENVIRONMENT</span>
          </div>

          {!isLoading && mastery && (
            <KnowledgeCanvas concepts={mastery.concepts} />
          )}

          {/* Spatial Topic Stream */}
          {!isLoading && mastery && mastery.concepts.length > 0 && (
            <div className="mt-8">
              <h3 className="text-xs font-mono uppercase tracking-widest text-silver mb-4 flex items-center gap-2">
                <BookOpen className="w-3.5 h-3.5 text-cyan-400" />
                ACTIVE TOPIC MATRIX
              </h3>

              <div className="grid grid-cols-1 md:grid-cols-2 gap-3">
                {mastery.concepts.slice(0, 6).map((concept) => (
                  <Link
                    key={concept.concept_id}
                    to="/ask"
                    state={{ concept }}
                    className="p-4 rounded-xl bg-[#090a10] border border-white/5 hover:border-coral-500/40 transition-all group flex items-center justify-between"
                  >
                    <div>
                      <div className="text-sm font-semibold text-ivory group-hover:text-coral-300 transition-colors">
                        {concept.concept_name}
                      </div>
                      <div className="text-[11px] text-silver/60 mt-0.5">{concept.subject}</div>
                    </div>
                    <div className="text-right">
                      <div className="text-xs font-mono font-bold text-coral-400">
                        {Math.round(concept.mastery_score * 100)}%
                      </div>
                      <div className="text-[9px] text-silver/50 uppercase font-mono">{concept.status.replace('_', ' ')}</div>
                    </div>
                  </Link>
                ))}
              </div>
            </div>
          )}
        </div>

        {/* Side Environmental Context (4 Cols) */}
        <div className="lg:col-span-4 space-y-8">

          {/* System Telemetry */}
          <div>
            <span className="text-xs font-mono uppercase tracking-widest text-silver block mb-3">SYSTEM TELEMETRY</span>
            <HolographicSurface className="p-6 space-y-4">
              <div className="flex items-center justify-between">
                <span className="text-xs text-silver">Documents Ingested</span>
                <span className="text-sm font-bold text-ivory font-mono">{docCount ?? 0}</span>
              </div>
              <div className="w-full h-[1px] bg-white/10" />
              <div className="flex items-center justify-between">
                <span className="text-xs text-silver">Mastered Concepts</span>
                <span className="text-sm font-bold text-acid font-mono">
                  {mastery?.concepts.filter(c => c.status === 'strong').length ?? 0}
                </span>
              </div>
              <div className="w-full h-[1px] bg-white/10" />
              <div className="flex items-center justify-between">
                <span className="text-xs text-silver">Misconceptions Flagged</span>
                <span className="text-sm font-bold text-red-400 font-mono">
                  {mastery?.active_misconceptions_count ?? 0}
                </span>
              </div>
            </HolographicSurface>
          </div>

          {/* Recent Quiz Sessions */}
          {!isLoading && recentQuizzes.length > 0 && (
            <div>
              <div className="flex items-center justify-between mb-3">
                <span className="text-xs font-mono uppercase tracking-widest text-silver">RECENT EVALUATIONS</span>
                <Link to="/quiz" className="text-[10px] text-coral-400 hover:text-coral-300 font-mono">NEW EVALUATION →</Link>
              </div>

              <div className="space-y-2.5">
                {recentQuizzes.map(quiz => {
                  const score = quiz.final_score ?? quiz.average_score;
                  const pct   = Math.round(score * 100);
                  const color = pct >= 70 ? 'text-acid' : pct >= 40 ? 'text-coral-400' : 'text-red-400';

                  return (
                    <div key={quiz.quiz_id} className="p-3.5 rounded-xl bg-[#090a10] border border-white/5 flex items-center justify-between">
                      <div>
                        <div className="text-xs font-medium text-ivory">{quiz.topic}</div>
                        <div className="text-[10px] text-silver/60 mt-0.5 font-mono">{quiz.answered}/{quiz.total_questions} Questions</div>
                      </div>
                      <div className={`text-sm font-mono font-bold ${color}`}>{pct}%</div>
                    </div>
                  );
                })}
              </div>
            </div>
          )}
        </div>
      </div>
    </div>
  );
};
