import React, { useEffect, useState } from 'react';
import { motion } from 'framer-motion';
import {
  BookOpen,
  AlertCircle,
  Sparkles,
  MoreVertical,
  EyeOff,
  Trash2,
  RotateCcw,
} from 'lucide-react';
import {
  masteryApi,
  type ConceptMastery,
  type MasteryOverview,
} from '../services/api';
import { KnowledgeCanvas } from '../components/spatial/KnowledgeCanvas';

const STATUS_CONFIG = {
  strong: {
    label: 'STRONG',
    color: 'text-acid bg-acid/10 border-acid/30',
  },
  needs_practice: {
    label: 'NEEDS PRACTICE',
    color: 'text-coral-400 bg-coral-500/10 border-coral-500/30',
  },
  needs_attention: {
    label: 'NEEDS ATTENTION',
    color: 'text-red-400 bg-red-500/10 border-red-500/30',
  },
  not_started: {
    label: 'NOT STARTED',
    color: 'text-silver bg-white/5 border-white/10',
  },
};

export const ProgressPage: React.FC = () => {
  const [mastery, setMastery] = useState<MasteryOverview | null>(null);
  const [isLoading, setIsLoading] = useState(true);

  const [hiddenTopics, setHiddenTopics] = useState<string[]>(() => {
    try {
      return JSON.parse(
        localStorage.getItem('conceptlens_hidden_topics') || '[]'
      );
    } catch {
      return [];
    }
  });

  const [openMenu, setOpenMenu] = useState<string | null>(null);

  useEffect(() => {
    masteryApi
      .getMyMastery()
      .then(setMastery)
      .catch(console.error)
      .finally(() => setIsLoading(false));
  }, []);

  const masteryPct = mastery
    ? Math.round(mastery.overall_mastery * 100)
    : 0;

  const totalAttempts =
    mastery?.concepts.reduce((s, c) => s + c.total_attempts, 0) ?? 0;

  const strongCount =
    mastery?.concepts.filter(c => c.status === 'strong').length ?? 0;

  const practiceCount =
    mastery?.concepts.filter(c => c.status === 'needs_practice').length ?? 0;

  const attentionCount =
    mastery?.active_misconceptions_count ?? 0;

  const hideTopic = (conceptId: string) => {
    setHiddenTopics(prev => {
      const next = [...new Set([...prev, conceptId])];

      localStorage.setItem(
        'conceptlens_hidden_topics',
        JSON.stringify(next)
      );

      return next;
    });

    setOpenMenu(null);
  };

  const deleteTopic = async (concept: ConceptMastery) => {
    const confirmed = window.confirm(
      `Delete "${concept.concept_name}" from your topic list?\n\n` +
        `Your uploaded material, RAG data, Azure AI Search data, ` +
        `and quiz history will NOT be deleted.`
    );

    if (!confirmed) {
      return;
    }

    try {
      await masteryApi.deleteTopic(concept.concept_name);

      setMastery(prev =>
        prev
          ? {
              ...prev,
              concepts: prev.concepts.filter(
                item => item.concept_id !== concept.concept_id
              ),
            }
          : prev
      );

      setOpenMenu(null);
    } catch (error) {
      console.error('Failed to delete topic:', error);

      window.alert(
        'Could not delete this topic. Please try again.'
      );
    }
  };

  const restoreAllTopics = () => {
    localStorage.removeItem('conceptlens_hidden_topics');
    setHiddenTopics([]);
    setOpenMenu(null);
  };

  if (isLoading) {
    return (
      <div className="max-w-[1200px] mx-auto px-6 py-10 space-y-3">
        {[1, 2, 3].map(i => (
          <div
            key={i}
            className="h-16 bg-[#090a10] rounded-xl animate-pulse border border-white/5"
          />
        ))}
      </div>
    );
  }

  return (
    <div className="max-w-[1400px] mx-auto px-6 py-10 pb-24 md:pb-12">
      {/* Header */}
      <div className="mb-10 border-b border-white/10 pb-6 flex items-center justify-between flex-wrap gap-4">
        <div>
          <span className="text-[10px] font-mono uppercase tracking-[0.25em] text-coral-400">
            PROGRESS MATRIX // CONSTELLATION
          </span>

          <h1 className="text-4xl md:text-6xl font-extrabold text-ivory tracking-tight uppercase font-mono leading-none mt-1">
            MASTERY CONSTELLATION
          </h1>
        </div>

        <div className="text-right font-mono">
          <span className="text-[10px] text-silver/60 uppercase tracking-widest block">
            OVERALL SYSTEM MASTERY
          </span>

          <span className="text-4xl font-extrabold text-ivory">
            {masteryPct}
            <span className="text-coral-400">%</span>
          </span>
        </div>
      </div>

      {/* Hero Stats */}
      <div className="grid grid-cols-2 md:grid-cols-4 gap-4 mb-10">
        <div className="p-6 rounded-2xl bg-[#090a10] border border-white/10">
          <span className="text-[10px] font-mono uppercase tracking-widest text-silver block mb-1">
            TOTAL EVALUATIONS
          </span>

          <span className="text-3xl font-mono font-bold text-ivory">
            {totalAttempts}
          </span>
        </div>

        <div className="p-6 rounded-2xl bg-[#090a10] border border-white/10">
          <span className="text-[10px] font-mono uppercase tracking-widest text-acid block mb-1">
            STRONG TOPICS
          </span>

          <span className="text-3xl font-mono font-bold text-acid">
            {strongCount}
          </span>
        </div>

        <div className="p-6 rounded-2xl bg-[#090a10] border border-white/10">
          <span className="text-[10px] font-mono uppercase tracking-widest text-coral-400 block mb-1">
            NEEDS PRACTICE
          </span>

          <span className="text-3xl font-mono font-bold text-coral-400">
            {practiceCount}
          </span>
        </div>

        <div className="p-6 rounded-2xl bg-[#090a10] border border-white/10">
          <span className="text-[10px] font-mono uppercase tracking-widest text-red-400 block mb-1">
            MISCONCEPTIONS
          </span>

          <span className="text-3xl font-mono font-bold text-red-400">
            {attentionCount}
          </span>
        </div>
      </div>

      {/* 3D Knowledge Landscape */}
      {mastery && mastery.concepts.length > 0 && (
        <KnowledgeCanvas concepts={mastery.concepts} />
      )}

      {/* Editorial Topic Matrix */}
      {!mastery || mastery.concepts.length === 0 ? (
        <div className="text-center py-20 font-mono">
          <BookOpen className="w-8 h-8 mx-auto mb-3 text-silver/20" />

          <p className="text-silver text-sm">
            No topics detected in knowledge base.
          </p>
        </div>
      ) : (
        <div className="mt-12">
          <div className="flex items-center justify-between mb-4 gap-4 flex-wrap">
            <span className="text-xs font-mono uppercase tracking-widest text-silver flex items-center gap-2">
              <Sparkles className="w-4 h-4 text-cyan-400" />
              AUTHORITATIVE TOPIC MATRIX
            </span>

            {hiddenTopics.length > 0 && (
              <button
                type="button"
                onClick={restoreAllTopics}
                className="flex items-center gap-2 text-[10px] font-mono uppercase tracking-widest text-silver/60 hover:text-ivory transition-colors"
              >
                <RotateCcw className="w-3.5 h-3.5" />
                SHOW HIDDEN TOPICS
              </button>
            )}
          </div>

          <div className="rounded-2xl bg-[#090a10] border border-white/10 overflow-hidden divide-y divide-white/5">
            {mastery.concepts
              .filter(
                concept =>
                  !hiddenTopics.includes(concept.concept_id)
              )
              .sort((a, b) => {
                const order = {
                  needs_attention: 0,
                  needs_practice: 1,
                  not_started: 2,
                  strong: 3,
                };

                return (
                  (order[a.status] ?? 4) -
                  (order[b.status] ?? 4)
                );
              })
              .map(concept => {
                const cfg =
                  STATUS_CONFIG[concept.status] ??
                  STATUS_CONFIG.not_started;

                const pct = Math.round(
                  concept.mastery_score * 100
                );

                return (
                  <div
                    key={concept.concept_id}
                    className="p-5 flex items-center justify-between gap-4 hover:bg-[#0d0e17] transition-colors font-mono"
                  >
                    <div className="flex-1 min-w-0">
                      <div className="text-base font-bold text-ivory tracking-tight">
                        {concept.concept_name}
                      </div>

                      <div className="text-xs text-silver/60 mt-0.5">
                        {concept.subject}
                      </div>

                      {concept.active_misconception && (
                        <div className="text-xs text-red-400 mt-1 flex items-center gap-1.5">
                          <AlertCircle className="w-3.5 h-3.5" />
                          <span>
                            {concept.active_misconception}
                          </span>
                        </div>
                      )}
                    </div>

                    <div className="flex items-center gap-4 flex-shrink-0 relative">
                      {/* Topic Actions */}
                      <div className="relative">
                        <button
                          type="button"
                          onClick={() =>
                            setOpenMenu(
                              openMenu === concept.concept_id
                                ? null
                                : concept.concept_id
                            )
                          }
                          className="p-2 rounded-lg text-silver/50 hover:text-ivory hover:bg-white/10 transition-colors"
                          aria-label={`Actions for ${concept.concept_name}`}
                        >
                          <MoreVertical className="w-4 h-4" />
                        </button>

                        {openMenu === concept.concept_id && (
                          <div className="absolute right-0 top-full mt-2 z-50 w-52 rounded-xl border border-white/10 bg-[#11131b] shadow-2xl overflow-hidden">
                            {/* Hide */}
                            <button
                              type="button"
                              onClick={() =>
                                hideTopic(concept.concept_id)
                              }
                              className="w-full px-4 py-3 flex items-center gap-3 text-left text-sm text-silver hover:text-ivory hover:bg-white/5 transition-colors"
                            >
                              <EyeOff className="w-4 h-4" />
                              Hide from list
                            </button>

                            {/* Delete */}
                            <button
                              type="button"
                              onClick={() =>
                                deleteTopic(concept)
                              }
                              className="w-full px-4 py-3 flex items-center gap-3 text-left text-sm text-red-400 hover:text-red-300 hover:bg-red-500/10 transition-colors"
                            >
                              <Trash2 className="w-4 h-4" />
                              Delete from list
                            </button>
                          </div>
                        )}
                      </div>

                      <span
                        className={`text-[10px] font-bold px-3 py-1 rounded-full border ${cfg.color}`}
                      >
                        {cfg.label}
                      </span>

                      <div className="text-right">
                        <div className="text-lg font-bold text-ivory">
                          {pct}%
                        </div>

                        <div className="text-[10px] text-silver/50">
                          {concept.total_attempts} Attempts
                        </div>
                      </div>
                    </div>
                  </div>
                );
              })}
          </div>
        </div>
      )}
    </div>
  );
};