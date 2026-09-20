import React, { useState } from 'react';
import { motion, AnimatePresence } from 'framer-motion';
import { Calendar, Clock, Loader2, BookOpen, Trophy, Brain, ChevronDown, ChevronUp, Map, ArrowRight, Zap, Sparkles } from 'lucide-react';
import { studyPlanApi, type StudyPlanDay, type StudyPlanResponse } from '../services/api';
import { MagneticButton } from '../components/spatial/MagneticButton';

const ACTIVITY_ICONS: Record<string, React.ReactNode> = {
  review:   <BookOpen className="w-4 h-4 text-cyan-400" />,
  practice: <Brain    className="w-4 h-4 text-coral-400" />,
  quiz:     <Trophy   className="w-4 h-4 text-acid" />,
};

export const StudyPlanPage: React.FC = () => {
  const [plan, setPlan] = useState<StudyPlanResponse | null>(null);
  const [isLoading, setIsLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [examDate, setExamDate] = useState('');
  const [hoursPerDay, setHoursPerDay] = useState(2);
  const [expandedDay, setExpandedDay] = useState<number | null>(0);

  const generatePlan = async () => {
    setIsLoading(true);
    setError(null);
    try {
      const result = await studyPlanApi.generate(examDate || undefined, hoursPerDay);
      setPlan(result);
      setExpandedDay(0);
    } catch (err: unknown) {
      setError(err instanceof Error ? err.message : 'Failed to generate plan. Make sure you have uploaded study material.');
    } finally {
      setIsLoading(false);
    }
  };

  const toggleTask = async (dayIndex: number, taskIndex: number, completed: boolean) => {
    const activity = plan?.plan.days[dayIndex]?.activities[taskIndex];
    if (!plan || !activity?.id) return;
    try {
      await studyPlanApi.setTaskComplete(activity.id, completed);
      setPlan(current => current ? ({
        ...current,
        plan: {
          ...current.plan,
          days: current.plan.days.map((day, index) =>
            index !== dayIndex ? day : ({
              ...day,
              activities: day.activities.map((item, itemIndex) =>
                itemIndex !== taskIndex ? item : ({ ...item, completed })
              )
            })
          )
        }
      }) : current);
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Could not update task state.');
    }
  };

  return (
    <div className="max-w-[1400px] mx-auto px-6 py-10 pb-24 md:pb-12 font-mono">
      {/* Header */}
      <div className="mb-10 border-b border-white/10 pb-6 flex items-center justify-between flex-wrap gap-4">
        <div>
          <span className="text-[10px] font-mono uppercase tracking-[0.25em] text-coral-400">TEMPORAL NAVIGATION // ROADMAP</span>
          <h1 className="text-4xl md:text-6xl font-extrabold text-ivory tracking-tight uppercase leading-none mt-1">
            TEMPORAL LEARNING TIMELINE
          </h1>
        </div>
      </div>

      {/* Horizontal Spatial Instrument Configuration */}
      <div className="p-8 rounded-2xl bg-[#090a10] border border-white/10 mb-10 shadow-2xl space-y-6">
        <div className="flex items-center justify-between">
          <span className="text-xs font-mono uppercase tracking-widest text-coral-400 flex items-center gap-2">
            <Zap className="w-4 h-4 text-coral-400" />
            BUILD YOUR TEMPORAL ROADMAP
          </span>
          <span className="text-[10px] text-silver/50 font-mono">ADAPTIVE AI SCHEDULE</span>
        </div>

        <div className="grid grid-cols-1 md:grid-cols-12 gap-6 items-end">
          <div className="md:col-span-4">
            <label className="block text-xs text-silver uppercase mb-2">TARGET EXAM / DEADLINE DATE</label>
            <input
              type="date"
              value={examDate}
              onChange={(e) => setExamDate(e.target.value)}
              className="w-full bg-[#050507] border border-white/10 rounded-xl px-4 py-3 text-sm text-ivory focus:outline-none focus:border-coral-500/50"
            />
          </div>

          <div className="md:col-span-5">
            <label className="block text-xs text-silver uppercase mb-2">
              DAILY ALLOCATED TIME: <span className="text-coral-400 font-bold">{hoursPerDay} HOURS</span>
            </label>
            <input
              type="range" min={0.5} max={8} step={0.5} value={hoursPerDay}
              onChange={(e) => setHoursPerDay(Number(e.target.value))}
              className="w-full mt-2"
            />
          </div>

          <div className="md:col-span-3">
            <MagneticButton
              onClick={generatePlan}
              disabled={isLoading}
              variant="primary"
              className="w-full py-3 text-xs font-bold uppercase tracking-wider"
            >
              {isLoading ? (
                <><Loader2 className="w-4 h-4 animate-spin" /> GENERATING…</>
              ) : (
                <><ArrowRight className="w-4 h-4" /> BUILD ROADMAP</>
              )}
            </MagneticButton>
          </div>
        </div>

        {error && (
          <div className="p-3 rounded-lg bg-red-500/10 border border-red-500/30 text-red-300 text-xs">{error}</div>
        )}
      </div>

      {/* Cinematic Timeline Plan Output */}
      <AnimatePresence>
        {plan && (
          <motion.div
            initial={{ opacity: 0, y: 15 }}
            animate={{ opacity: 1, y: 0 }}
            className="space-y-8"
          >
            {/* AI Summary Banner */}
            <div className="p-6 rounded-2xl bg-[#07080f] border border-white/10">
              <span className="text-xs font-mono uppercase tracking-widest text-cyan-400 block mb-2">AI STRATEGIC SUMMARY</span>
              <p className="text-sm font-sans text-silver leading-relaxed">{plan.plan.summary}</p>
              <div className="flex flex-wrap gap-6 mt-4 text-xs font-mono text-silver/60 pt-4 border-t border-white/5">
                <span>{plan.based_on.total_attempts} EVALUATIONS</span>
                <span>{plan.based_on.uploaded_documents} INGESTED DOCUMENTS</span>
                <span>{plan.based_on.weak_concepts_count} WEAK TOPICS TARGETED</span>
              </div>
            </div>

            {/* 7-Day Cinematic Timeline */}
            <div className="relative pl-6 md:pl-10 space-y-6 border-l-2 border-white/10">
              {plan.plan.days.map((day, idx) => {
                const isToday = idx === 0;
                const isExpanded = expandedDay === idx;

                return (
                  <div key={idx} className="relative group">
                    {/* Node Dot on Timeline */}
                    <div className={`absolute -left-[31px] md:-left-[47px] top-6 w-5 h-5 rounded-full border-2 flex items-center justify-center ${
                      isToday
                        ? 'bg-coral-500 border-coral-400 shadow-[0_0_15px_rgba(255,94,54,0.6)]'
                        : 'bg-[#050507] border-white/20'
                    }`}>
                      <div className={`w-1.5 h-1.5 rounded-full ${isToday ? 'bg-ivory animate-ping' : 'bg-silver/40'}`} />
                    </div>

                    {/* Day Card */}
                    <div className={`rounded-2xl border transition-all ${
                      isToday
                        ? 'bg-[#0d0e17] border-coral-500/40 shadow-[0_8px_32px_rgba(255,94,54,0.1)]'
                        : 'bg-[#090a10] border-white/10'
                    }`}>
                      <button
                        onClick={() => setExpandedDay(isExpanded ? null : idx)}
                        className="w-full flex items-center justify-between p-6 text-left"
                      >
                        <div>
                          <div className="flex items-center gap-3">
                            <span className={`text-xs font-bold px-2.5 py-1 rounded ${isToday ? 'bg-coral-500 text-ivory' : 'bg-white/10 text-silver'}`}>
                              DAY {idx + 1}
                            </span>
                            <span className="text-base font-bold text-ivory tracking-tight">{day.day}</span>
                          </div>
                          <p className="text-xs text-silver/70 mt-1 font-sans">{day.focus}</p>
                        </div>

                        <div className="flex items-center gap-4">
                          <span className="text-xs text-silver/50 hidden sm:inline">{day.activities.length} SESSIONS</span>
                          {isExpanded ? <ChevronUp className="w-4 h-4 text-silver" /> : <ChevronDown className="w-4 h-4 text-silver" />}
                        </div>
                      </button>

                      <AnimatePresence>
                        {isExpanded && (
                          <motion.div
                            initial={{ height: 0, opacity: 0 }}
                            animate={{ height: 'auto', opacity: 1 }}
                            exit={{ height: 0, opacity: 0 }}
                            className="px-6 pb-6 space-y-3 border-t border-white/5 pt-4"
                          >
                            {day.activities.map((activity, i) => (
                              <label
                                key={i}
                                className="flex items-center gap-4 p-4 rounded-xl bg-[#050507] border border-white/5 hover:border-coral-500/30 cursor-pointer transition-all group"
                              >
                                {ACTIVITY_ICONS[activity.type] || <BookOpen className="w-4 h-4 text-silver" />}
                                <input
                                  type="checkbox"
                                  checked={Boolean(activity.completed)}
                                  disabled={!activity.id}
                                  onChange={(e) => toggleTask(idx, i, e.target.checked)}
                                  className="accent-coral-500 flex-shrink-0 w-4 h-4"
                                />
                                <span className={`text-sm font-sans flex-1 ${activity.completed ? 'line-through text-silver/40' : 'text-ivory'}`}>
                                  {activity.task}
                                </span>
                                <span className="text-xs font-mono text-silver/50">{activity.time}</span>
                              </label>
                            ))}
                          </motion.div>
                        )}
                      </AnimatePresence>
                    </div>
                  </div>
                );
              })}
            </div>
          </motion.div>
        )}
      </AnimatePresence>
    </div>
  );
};
