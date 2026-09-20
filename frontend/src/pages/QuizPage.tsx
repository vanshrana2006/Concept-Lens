import React, { useEffect, useRef, useState } from 'react';
import { motion, AnimatePresence } from 'framer-motion';
import confetti from 'canvas-confetti';
import {
  Trophy, ChevronRight, CheckCircle2, XCircle, RotateCcw,
  Loader2, Brain, Lightbulb, HelpCircle, ArrowRight,
  BookOpen, AlertCircle, Star, Sparkles, Layers, RefreshCw,
  Mic, MicOff
} from 'lucide-react';
import {
  quizApi,
  ingestApi,
  audioApi,
  type QuizSession,
  type QuizAnswerResult,
  type QuizInterventionResult
} from '../services/api';
import ReactMarkdown from 'react-markdown';

type QuizState = 'setup' | 'generating' | 'in_progress' | 'complete';
type QuizMode = 'quiz' | 'flashcards';
type InterventionState =
  | 'idle'
  | 'loading_analysis'
  | 'loading_intervention'
  | 'showing'
  | 'reassessing'
  | 'resolved';

interface InterventionPanelData {
  explanation: string;
  worked_example: string;
  follow_up_question: string;
  misconception_label: string | null;
  intervention_id: string;
}

export const QuizPage: React.FC = () => {
  const [state, setState] = useState<QuizState>('setup');
  const [mode, setMode] = useState<QuizMode>('quiz');
  const [isFlipped, setIsFlipped] = useState(false);
  const [topic, setTopic] = useState('');
  const [difficulty, setDifficulty] = useState<'easy' | 'medium' | 'hard'>('medium');
  const [numQuestions, setNumQuestions] = useState(5);
  const [quiz, setQuiz] = useState<QuizSession | null>(null);
  const [currentIdx, setCurrentIdx] = useState(0);
  const [answer, setAnswer] = useState('');
  const [result, setResult] = useState<QuizAnswerResult | null>(null);
  const [isEvaluating, setIsEvaluating] = useState(false);
  const [results, setResults] = useState<QuizAnswerResult[]>([]);
  const [error, setError] = useState<string | null>(null);

  // Voice answer state
  const [isRecording, setIsRecording] = useState(false);
  const [isTranscribing, setIsTranscribing] = useState(false);
  const [recordingSeconds, setRecordingSeconds] = useState(0);

  const mediaRecorderRef = useRef<MediaRecorder | null>(null);
  const audioChunksRef = useRef<Blob[]>([]);
  const recordingTimerRef = useRef<ReturnType<typeof setInterval> | null>(null);

  // Intervention state
  const [interventionState, setInterventionState] =
    useState<InterventionState>('idle');
  const [intervention, setIntervention] =
    useState<InterventionPanelData | null>(null);
  const [reassessAnswer, setReassessAnswer] = useState('');
  const [reassessResult, setReassessResult] = useState<{
    is_resolved: boolean;
    feedback: string;
    score: number;
  } | null>(null);

  /*
   * Stop any active recording when the component unmounts.
   */
  useEffect(() => {
    return () => {
      if (recordingTimerRef.current) {
        clearInterval(recordingTimerRef.current);
        recordingTimerRef.current = null;
      }

      const recorder = mediaRecorderRef.current;
      if (recorder && recorder.state !== 'inactive') {
        recorder.stop();
      }

      mediaRecorderRef.current = null;
    };
  }, []);

  /*
   * Stop recording safely.
   */
  const stopActiveRecording = () => {
    if (recordingTimerRef.current) {
      clearInterval(recordingTimerRef.current);
      recordingTimerRef.current = null;
    }

    const recorder = mediaRecorderRef.current;

    if (recorder && recorder.state !== 'inactive') {
      recorder.stop();
    }
  };

  /*
   * Start microphone recording.
   *
   * Browser records WebM audio. The resulting Blob is sent to
   * the backend, which passes it to the existing AudioProcessor
   * and Azure OpenAI Whisper.
   */
  const startRecording = async () => {
    if (isRecording || isTranscribing || result) return;

    setError(null);

    if (!navigator.mediaDevices?.getUserMedia) {
      setError(
        'Microphone recording is not supported by this browser.'
      );
      return;
    }

    try {
      const stream = await navigator.mediaDevices.getUserMedia({
        audio: true,
      });

      const mimeCandidates = [
        'audio/webm;codecs=opus',
        'audio/webm',
        'audio/ogg;codecs=opus',
      ];

      const supportedMimeType = mimeCandidates.find((mimeType) =>
        MediaRecorder.isTypeSupported(mimeType)
      );

      const recorder = supportedMimeType
        ? new MediaRecorder(stream, { mimeType: supportedMimeType })
        : new MediaRecorder(stream);

      audioChunksRef.current = [];

      recorder.ondataavailable = (event: BlobEvent) => {
        if (event.data && event.data.size > 0) {
          audioChunksRef.current.push(event.data);
        }
      };

      recorder.onerror = () => {
        stream.getTracks().forEach((track) => track.stop());

        if (recordingTimerRef.current) {
          clearInterval(recordingTimerRef.current);
          recordingTimerRef.current = null;
        }

        setIsRecording(false);
        setRecordingSeconds(0);
        setError('Microphone recording failed. Please try again.');
      };

      recorder.onstop = async () => {
        stream.getTracks().forEach((track) => track.stop());

        if (recordingTimerRef.current) {
          clearInterval(recordingTimerRef.current);
          recordingTimerRef.current = null;
        }

        setIsRecording(false);

        const chunks = audioChunksRef.current;

        if (!chunks.length) {
          setRecordingSeconds(0);
          setError('No audio was captured. Please try recording again.');
          return;
        }

        const audioBlob = new Blob(chunks, {
          type: recorder.mimeType || 'audio/webm',
        });

        audioChunksRef.current = [];
        setIsTranscribing(true);
        setError(null);

        try {
          const transcription = await audioApi.transcribe(
            audioBlob,
            'quiz-answer.webm'
          );

          const transcript = transcription.transcript?.trim();

          if (!transcript) {
            throw new Error(
              'No speech was detected in the recording.'
            );
          }

          /*
           * Put the real Whisper transcript into the existing
           * answer field. The student can edit it before submitting.
           */
          setAnswer(transcript);
        } catch (err: unknown) {
          setError(
            err instanceof Error
              ? err.message
              : 'Could not transcribe the recording. Please try again.'
          );
        } finally {
          setIsTranscribing(false);
          setRecordingSeconds(0);
        }
      };

      mediaRecorderRef.current = recorder;
      recorder.start();

      setRecordingSeconds(0);
      setIsRecording(true);

      recordingTimerRef.current = setInterval(() => {
        setRecordingSeconds((previous) => previous + 1);
      }, 1000);
    } catch (err: unknown) {
      if (err instanceof DOMException && err.name === 'NotAllowedError') {
        setError(
          'Microphone permission was denied. Allow microphone access and try again.'
        );
      } else if (
        err instanceof DOMException &&
        err.name === 'NotFoundError'
      ) {
        setError(
          'No microphone was found. Connect a microphone and try again.'
        );
      } else {
        setError(
          err instanceof Error
            ? err.message
            : 'Could not access the microphone.'
        );
      }

      setIsRecording(false);
      setRecordingSeconds(0);
    }
  };

  /*
   * Stop recording and let the recorder's onstop handler
   * send the audio to Azure Whisper.
   */
  const stopRecording = () => {
    stopActiveRecording();
  };

  const formatRecordingTime = (seconds: number) => {
    const minutes = Math.floor(seconds / 60);
    const remainingSeconds = seconds % 60;

    return `${minutes}:${remainingSeconds.toString().padStart(2, '0')}`;
  };

  const generateQuiz = async () => {
    if (!topic.trim()) {
      setError('Please enter a topic.');
      return;
    }

    setError(null);
    setState('generating');

    try {
      const session = await quizApi.generate(
        topic.trim(),
        numQuestions,
        difficulty
      );

      setQuiz(session);
      setCurrentIdx(0);
      setResults([]);
      setResult(null);
      setAnswer('');
      setInterventionState('idle');
      setIntervention(null);
      setReassessAnswer('');
      setReassessResult(null);
      setState('in_progress');
    } catch (err: unknown) {
      setError(
        err instanceof Error
          ? err.message
          : 'Failed to generate quiz. Make sure you have uploaded study material on this topic.'
      );
      setState('setup');
    }
  };

  const submitAnswer = async () => {
    if (!quiz || !answer.trim() || isEvaluating) return;

    if (isRecording) {
      stopRecording();
      return;
    }

    setIsEvaluating(true);
    setInterventionState('idle');
    setIntervention(null);
    setReassessAnswer('');
    setReassessResult(null);

    try {
      const evalResult = await quizApi.evaluate(
        quiz.quiz_id,
        currentIdx,
        answer.trim()
      );

      setResult(evalResult);
      setResults((prev) => [...prev, evalResult]);

      if (evalResult.quiz_completed) {
        setState('complete');

        try {
          confetti({
            particleCount: 70,
            spread: 60,
            origin: { y: 0.6 },
          });
        } catch (_) {}
      }
    } catch (err: unknown) {
      setError(
        err instanceof Error
          ? err.message
          : 'Evaluation failed. Please try again.'
      );
    } finally {
      setIsEvaluating(false);
    }
  };

  const requestIntervention = async () => {
    if (!quiz || !result || result.is_correct) return;

    const question = quiz.questions[currentIdx];

    setInterventionState('loading_intervention');
    setError(null);

    try {
      const interventionResult: QuizInterventionResult =
        await ingestApi.generateQuizIntervention(
          quiz.topic,
          question.question,
          result.student_answer,
          result.ideal_answer,
          result.misconception ?? null,
          null
        );

      setIntervention({
        explanation: interventionResult.explanation,
        worked_example: interventionResult.worked_example,
        follow_up_question: interventionResult.follow_up_question,
        misconception_label: interventionResult.misconception_label,
        intervention_id: interventionResult.intervention_id,
      });

      setInterventionState('showing');
    } catch (err: unknown) {
      setError(
        err instanceof Error
          ? err.message
          : 'Could not get an explanation. Please try again.'
      );
      setInterventionState('idle');
    }
  };

  const submitReassessment = async () => {
    if (!quiz || !intervention || !reassessAnswer.trim()) return;

    setInterventionState('reassessing');

    try {
      const evalResult = await ingestApi.evaluateQuizReassessment(
        intervention.follow_up_question,
        reassessAnswer.trim(),
        intervention.misconception_label,
        quiz.topic
      );

      setReassessResult(evalResult);
      setInterventionState('resolved');
    } catch (err: unknown) {
      setError(
        err instanceof Error
          ? err.message
          : 'Could not evaluate your answer. Please try again.'
      );
      setInterventionState('showing');
    }
  };

  const nextQuestion = () => {
    stopActiveRecording();

    setCurrentIdx((prev) => prev + 1);
    setAnswer('');
    setResult(null);
    setInterventionState('idle');
    setIntervention(null);
    setReassessAnswer('');
    setReassessResult(null);
    setError(null);
    setRecordingSeconds(0);
    setIsTranscribing(false);
  };

  const restart = () => {
    stopActiveRecording();

    setState('setup');
    setQuiz(null);
    setCurrentIdx(0);
    setResults([]);
    setResult(null);
    setAnswer('');
    setError(null);
    setTopic('');
    setInterventionState('idle');
    setIntervention(null);
    setReassessAnswer('');
    setReassessResult(null);
    setRecordingSeconds(0);
    setIsTranscribing(false);
  };

  const progress = quiz
    ? currentIdx / quiz.total_questions
    : 0;

  const avgScore =
    results.length > 0
      ? results.reduce((s, r) => s + r.score, 0) / results.length
      : 0;

  // Treat a question as MCQ only when it has one or more actual options.
  // An empty options array must render the text + microphone answer UI.
  const currentQuestion = quiz?.questions[currentIdx];
  const isMultipleChoice =
    Array.isArray(currentQuestion?.options) &&
    currentQuestion.options.length > 0;

  return (
    <div className="max-w-xl mx-auto px-6 py-10 pb-24 md:pb-10">
      <AnimatePresence mode="wait">
        {/* Setup Screen */}
        {state === 'setup' && (
          <motion.div
            key="setup"
            initial={{ opacity: 0, y: 12 }}
            animate={{ opacity: 1, y: 0 }}
            exit={{ opacity: 0 }}
            className="space-y-6"
          >
            <div>
              <div className="flex items-center gap-2 mb-1">
                <Trophy className="w-4 h-4 text-violet-400" />
                <h1 className="text-xl font-semibold text-primary">
                  Practice Quiz
                </h1>
              </div>
              <p className="text-tertiary text-sm">
                AI generates questions from your uploaded study material
              </p>
            </div>

            <div className="p-6 rounded-2xl bg-[#090a10] border border-white/10 space-y-6 shadow-2xl">
              <div>
                <label className="block text-xs font-mono uppercase tracking-widest text-silver mb-2">
                  PRACTICE TOPIC
                </label>

                <input
                  type="text"
                  value={topic}
                  onChange={(e) => setTopic(e.target.value)}
                  onKeyDown={(e) =>
                    e.key === 'Enter' && generateQuiz()
                  }
                  placeholder="e.g. Polymorphism, TCP/IP, Database Normalization…"
                  className="w-full bg-[#050507] border border-white/10 rounded-xl px-4 py-3 text-sm text-ivory placeholder:text-silver/40 focus:outline-none focus:border-coral-500/50 font-mono transition-colors"
                  autoFocus
                />
              </div>

              <div className="grid grid-cols-2 gap-5">
                <div>
                  <label className="block text-xs font-mono uppercase tracking-widest text-silver mb-2">
                    DIFFICULTY
                  </label>

                  <div className="flex gap-1.5">
                    {(['easy', 'medium', 'hard'] as const).map((d) => (
                      <button
                        key={d}
                        onClick={() => setDifficulty(d)}
                        className={`flex-1 py-2 rounded-lg text-xs font-mono font-medium capitalize transition-all border ${
                          difficulty === d
                            ? 'bg-coral-500/20 border-coral-500/50 text-coral-300'
                            : 'bg-[#050507] border-white/10 text-silver hover:text-ivory'
                        }`}
                      >
                        {d}
                      </button>
                    ))}
                  </div>
                </div>

                <div>
                  <label className="block text-xs font-mono uppercase tracking-widest text-silver mb-2">
                    QUESTIONS: {numQuestions}
                  </label>

                  <input
                    type="range"
                    min={3}
                    max={10}
                    value={numQuestions}
                    onChange={(e) =>
                      setNumQuestions(Number(e.target.value))
                    }
                    className="w-full mt-2.5"
                  />
                </div>
              </div>

              {error && (
                <div className="p-3 rounded-lg bg-red-500/10 border border-red-500/20 text-red-300 text-xs font-mono">
                  {error}
                </div>
              )}

              <button
                onClick={generateQuiz}
                className="w-full py-3 rounded-xl bg-coral-500 hover:bg-coral-400 text-ivory font-mono font-bold text-xs uppercase tracking-widest transition-colors flex items-center justify-center gap-2 active:scale-[0.98] shadow-[0_0_20px_rgba(255,94,54,0.3)]"
              >
                GENERATE PRACTICE SESSION
              </button>
            </div>
          </motion.div>
        )}

        {/* Generating */}
        {state === 'generating' && (
          <motion.div
            key="gen"
            initial={{ opacity: 0 }}
            animate={{ opacity: 1 }}
            className="text-center py-24"
          >
            <Loader2 className="w-7 h-7 text-violet-400 mx-auto mb-4 animate-spin" />
            <h3 className="font-medium text-primary text-base">
              Creating your quiz…
            </h3>
            <p className="text-tertiary text-sm mt-1">
              Generating questions from your study material
            </p>
          </motion.div>
        )}

        {/* Quiz In Progress */}
        {state === 'in_progress' && quiz && (
          <motion.div
            key="quiz"
            initial={{ opacity: 0, y: 12 }}
            animate={{ opacity: 1, y: 0 }}
            className="space-y-5"
          >
            {/* Mode Switcher */}
            <div className="flex items-center justify-between gap-2 p-1 bg-surface border border-hairline rounded-[10px]">
              <button
                onClick={() => setMode('quiz')}
                className={`flex-1 flex items-center justify-center gap-1.5 py-1.5 rounded-[7px] text-xs font-medium transition-all ${
                  mode === 'quiz'
                    ? 'bg-raised text-primary shadow-sm border border-hairline'
                    : 'text-tertiary hover:text-secondary'
                }`}
              >
                <Trophy className="w-3.5 h-3.5" />
                Quiz Mode
              </button>

              <button
                onClick={() => {
                  stopActiveRecording();
                  setMode('flashcards');
                  setIsFlipped(false);
                }}
                className={`flex-1 flex items-center justify-center gap-1.5 py-1.5 rounded-[7px] text-xs font-medium transition-all ${
                  mode === 'flashcards'
                    ? 'bg-violet-500/20 text-violet-300 border border-violet-500/30'
                    : 'text-tertiary hover:text-secondary'
                }`}
              >
                <Layers className="w-3.5 h-3.5 text-violet-400" />
                3D Flashcards
              </button>
            </div>

            {/* Progress */}
            <div>
              <div className="flex justify-between text-xs text-tertiary mb-2">
                <span>
                  {mode === 'flashcards' ? 'Flashcard' : 'Question'}{' '}
                  {Math.min(currentIdx + 1, quiz.total_questions)} of{' '}
                  {quiz.total_questions}
                </span>

                <span className="text-violet-400 font-medium">
                  {quiz.topic}
                </span>
              </div>

              <div className="w-full bg-raised rounded-full h-0.5">
                <div
                  className="bg-violet-500 h-0.5 rounded-full transition-all duration-500"
                  style={{ width: `${progress * 100}%` }}
                />
              </div>
            </div>

            {/* Course material notice */}
            {quiz.used_student_material === false && (
              <motion.div
                initial={{ opacity: 0, y: -8 }}
                animate={{ opacity: 1, y: 0 }}
                className="p-3 rounded-lg bg-zinc-900 border border-amber-500/20 flex items-center gap-2 text-xs text-amber-300/80"
              >
                <BookOpen className="w-3.5 h-3.5 flex-shrink-0" />
                <span>
                  Using course reference material — upload your own notes
                  for personalized questions.
                </span>
              </motion.div>
            )}

            {/* 3D FLASHCARD ENGINE */}
            {mode === 'flashcards' ? (
              <div className="space-y-4">
                <div
                  className="perspective-1000 w-full min-h-[260px] cursor-pointer"
                  onClick={() => setIsFlipped(!isFlipped)}
                >
                  <div
                    className={`relative w-full min-h-[260px] transition-transform duration-500 transform-style-3d ${
                      isFlipped ? 'rotate-y-180' : ''
                    }`}
                  >
                    {/* Front side */}
                    <div className="absolute inset-0 w-full h-full rounded-panel bg-surface border border-hairline p-6 flex flex-col justify-between backface-hidden shadow-elevated">
                      <div className="flex items-center justify-between text-xs text-tertiary">
                        <span className="font-mono text-[10px] uppercase tracking-widest text-violet-400">
                          Card {currentIdx + 1} of {quiz.total_questions}
                        </span>

                        <span className="flex items-center gap-1 text-[11px] text-tertiary">
                          <RefreshCw className="w-3 h-3" />
                          Click card to flip 3D
                        </span>
                      </div>

                      <div className="my-auto py-4">
                        <h3 className="text-lg font-medium text-primary leading-relaxed text-center">
                          {quiz.questions[currentIdx]?.question}
                        </h3>
                      </div>

                      <div className="text-center text-xs text-tertiary">
                        <span className="px-2.5 py-1 rounded-full bg-elevated border border-hairline">
                          Topic: {quiz.topic}
                        </span>
                      </div>
                    </div>

                    {/* Back side */}
                    <div className="absolute inset-0 w-full h-full rounded-panel bg-elevated border border-violet-500/30 p-6 flex flex-col justify-between backface-hidden rotate-y-180 shadow-elevated">
                      <div className="flex items-center justify-between text-xs text-tertiary">
                        <span className="font-mono text-[10px] uppercase tracking-widest text-emerald-400">
                          Key Answer & Insight
                        </span>

                        <span className="text-[11px] text-violet-300">
                          Click to flip back
                        </span>
                      </div>

                      <div className="my-auto py-3 space-y-2">
                        <div className="text-xs text-tertiary uppercase tracking-wider font-semibold">
                          Solution Concept:
                        </div>

                        <p className="text-sm text-primary font-medium leading-relaxed bg-surface/80 p-3 rounded-[8px] border border-hairline">
                          {quiz.questions[currentIdx]?.options?.[0] ||
                            'Understand the core definition and practical application.'}
                        </p>
                      </div>

                      <div className="flex items-center justify-between text-xs pt-2 border-t border-hairline">
                        <span className="text-tertiary text-[11px]">
                          Difficulty: {quiz.difficulty}
                        </span>

                        <span className="text-violet-400 text-[11px] font-medium">
                          ConceptLens AI Deck
                        </span>
                      </div>
                    </div>
                  </div>
                </div>

                {/* Deck Navigation Controls */}
                <div className="flex items-center justify-between gap-3">
                  <button
                    onClick={() => {
                      setIsFlipped(false);
                      setCurrentIdx((prev) => Math.max(0, prev - 1));
                    }}
                    disabled={currentIdx === 0}
                    className="flex-1 py-2.5 rounded-btn bg-surface border border-hairline text-secondary hover:text-primary text-xs font-medium disabled:opacity-40 transition-all"
                  >
                    Previous Card
                  </button>

                  <button
                    onClick={() => {
                      setIsFlipped(false);

                      if (currentIdx + 1 >= quiz.total_questions) {
                        setState('complete');

                        try {
                          confetti({
                            particleCount: 80,
                            spread: 70,
                            origin: { y: 0.6 },
                          });
                        } catch (_) {}
                      } else {
                        setCurrentIdx((prev) => prev + 1);
                      }
                    }}
                    className="flex-1 py-2.5 rounded-btn bg-violet-500 hover:bg-violet-400 text-white text-xs font-medium transition-all flex items-center justify-center gap-1.5 active:scale-[0.98]"
                  >
                    <span>
                      {currentIdx + 1 >= quiz.total_questions
                        ? 'Finish Deck'
                        : 'Next Card'}
                    </span>
                    <ChevronRight className="w-3.5 h-3.5" />
                  </button>
                </div>
              </div>
            ) : (
              currentIdx < quiz.total_questions ? (
                <div className="p-5 rounded-panel bg-surface border border-hairline space-y-5">
                  {/* Question */}
                  <div>
                    <div className="text-[10px] text-violet-400 font-semibold uppercase tracking-widest mb-3">
                      Question {currentIdx + 1}
                    </div>

                    <p className="text-primary font-medium leading-relaxed text-[16px]">
                      {quiz.questions[currentIdx]?.question}
                    </p>
                  </div>

                  {/* MCQ Options */}
                  {isMultipleChoice ? (
                    <div className="space-y-2">
                      {currentQuestion!.options!.map(
                        (opt, i) => {
                          const letter = String.fromCharCode(65 + i);
                          const isSelected = answer === opt;

                          return (
                            <button
                              key={i}
                              onClick={() =>
                                !result && setAnswer(opt)
                              }
                              disabled={!!result}
                              className={`w-full flex items-start gap-3 px-4 py-3 rounded-[8px] border text-sm text-left transition-all group active:scale-[0.99] ${
                                isSelected
                                  ? 'border-violet-500/50 bg-violet-500/10 text-primary shadow-sm'
                                  : 'border-hairline bg-elevated text-secondary hover:border-subtle hover:text-primary hover:bg-raised disabled:opacity-60'
                              }`}
                            >
                              <span
                                className={`w-6 h-6 rounded-md flex items-center justify-center text-xs font-semibold flex-shrink-0 transition-colors ${
                                  isSelected
                                    ? 'bg-violet-500 text-white'
                                    : 'bg-raised text-tertiary group-hover:text-secondary group-hover:bg-overlay'
                                }`}
                              >
                                {letter}
                              </span>

                              <span className="flex-1 leading-snug mt-0.5">
                                {opt}
                              </span>
                            </button>
                          );
                        }
                      )}
                    </div>
                  ) : (
                    <div className="space-y-3">
                      {/* Voice recording controls */}
                      <div className="flex items-center gap-2">
                        <button
                          type="button"
                          onClick={
                            isRecording
                              ? stopRecording
                              : startRecording
                          }
                          disabled={
                            !!result ||
                            isTranscribing ||
                            isEvaluating
                          }
                          className={`flex-1 py-2.5 rounded-[8px] border text-sm font-medium transition-all flex items-center justify-center gap-2 active:scale-[0.98] disabled:opacity-50 ${
                            isRecording
                              ? 'bg-red-500/15 border-red-500/40 text-red-300 hover:bg-red-500/20'
                              : 'bg-elevated border-violet-500/30 text-violet-300 hover:bg-violet-500/10'
                          }`}
                        >
                          {isRecording ? (
                            <>
                              <MicOff className="w-4 h-4" />
                              Stop Recording
                              <span className="font-mono tabular-nums text-red-300">
                                {formatRecordingTime(recordingSeconds)}
                              </span>
                            </>
                          ) : isTranscribing ? (
                            <>
                              <Loader2 className="w-4 h-4 animate-spin" />
                              Transcribing with Whisper…
                            </>
                          ) : (
                            <>
                              <Mic className="w-4 h-4" />
                              Record Answer
                            </>
                          )}
                        </button>
                      </div>

                      {!isRecording &&
                        !isTranscribing &&
                        !answer.trim() && (
                          <p className="text-[11px] text-tertiary text-center">
                            Speak your answer and it will be transcribed
                            automatically.
                          </p>
                        )}

                      {isRecording && (
                        <div className="flex items-center justify-center gap-2 text-[11px] text-red-300">
                          <span className="w-2 h-2 rounded-full bg-red-400 animate-pulse" />
                          Recording microphone input…
                        </div>
                      )}

                      {/* Answer text area */}
                      <textarea
                        value={answer}
                        onChange={(e) => setAnswer(e.target.value)}
                        disabled={!!result || isRecording || isTranscribing}
                        placeholder={
                          isTranscribing
                            ? 'Transcribing your voice answer…'
                            : 'Type your answer here, or use the microphone…'
                        }
                        rows={4}
                        className="w-full bg-elevated border border-hairline rounded-[8px] px-4 py-3 text-sm text-primary placeholder:text-tertiary focus:outline-none focus:border-violet-500/40 resize-none transition-colors"
                      />

                      {answer.trim() && !isTranscribing && !result && (
                        <div className="text-[10px] text-tertiary">
                          You can edit the transcript before submitting.
                        </div>
                      )}
                    </div>
                  )}

                  {/* Answer Feedback */}
                  <AnimatePresence>
                    {result && (
                      <motion.div
                        initial={{ opacity: 0, y: -8 }}
                        animate={{ opacity: 1, y: 0 }}
                        className={`p-4 rounded-xl border ${
                          result.is_correct
                            ? 'bg-emerald-500/8 border-emerald-500/25'
                            : 'bg-red-500/8 border-red-500/25'
                        }`}
                      >
                        <div className="flex items-center gap-2 mb-2">
                          {result.is_correct ? (
                            <CheckCircle2 className="w-4 h-4 text-emerald-400" />
                          ) : (
                            <XCircle className="w-4 h-4 text-red-400" />
                          )}

                          <span
                            className={`font-medium text-sm ${
                              result.is_correct
                                ? 'text-emerald-300'
                                : 'text-red-300'
                            }`}
                          >
                            {result.is_correct
                              ? 'Correct'
                              : 'Incorrect'}{' '}
                            · {Math.round(result.score * 100)}%
                          </span>
                        </div>

                        <p className="text-sm text-zinc-300">
                          {result.feedback}
                        </p>

                        {!result.is_correct &&
                          result.ideal_answer && (
                            <div className="text-xs text-zinc-400 bg-zinc-900 rounded-lg px-3 py-2 mt-3 border border-zinc-800">
                              <span className="font-medium text-zinc-300">
                                Ideal answer:{' '}
                              </span>
                              {result.ideal_answer}
                            </div>
                          )}
                      </motion.div>
                    )}
                  </AnimatePresence>

                  {/* Intervention Panel */}
                  <AnimatePresence>
                    {interventionState !== 'idle' &&
                      result &&
                      !result.is_correct && (
                        <motion.div
                          initial={{ opacity: 0, height: 0 }}
                          animate={{ opacity: 1, height: 'auto' }}
                          exit={{ opacity: 0, height: 0 }}
                          className="overflow-hidden"
                        >
                          <InterventionPanel
                            state={interventionState}
                            intervention={intervention}
                            reassessAnswer={reassessAnswer}
                            onReassessAnswerChange={
                              setReassessAnswer
                            }
                            onSubmitReassessment={
                              submitReassessment
                            }
                            reassessResult={reassessResult}
                            error={error}
                          />
                        </motion.div>
                      )}
                  </AnimatePresence>

                  {/* Action Buttons */}
                  <div className="flex flex-col gap-2">
                    {!result ? (
                      <button
                        onClick={submitAnswer}
                        disabled={
                          isEvaluating ||
                          isTranscribing ||
                          !answer.trim()
                        }
                        className="w-full py-2.5 rounded-btn bg-violet-500 hover:bg-violet-400 text-white font-medium text-sm disabled:opacity-50 transition-colors flex items-center justify-center gap-2 active:scale-[0.98]"
                      >
                        {isEvaluating ? (
                          <>
                            <Loader2 className="w-4 h-4 animate-spin" />
                            Evaluating…
                          </>
                        ) : (
                          <>
                            <CheckCircle2 className="w-4 h-4" />
                            Submit Answer
                          </>
                        )}
                      </button>
                    ) : (
                      <div className="flex flex-col gap-2">
                        {!result.is_correct &&
                          interventionState === 'idle' && (
                            <button
                              onClick={requestIntervention}
                              className="w-full py-2.5 rounded-btn bg-elevated border border-amber-500/20 text-amber-300 font-medium text-sm hover:bg-amber-500/[0.08] transition-all flex items-center justify-center gap-2"
                            >
                              <Brain className="w-4 h-4" />
                              Why was I wrong? Get explanation
                            </button>
                          )}

                        {!result.quiz_completed &&
                          interventionState !==
                            'loading_intervention' &&
                          interventionState !==
                            'loading_analysis' && (
                            <button
                              onClick={nextQuestion}
                              className="w-full py-2.5 rounded-btn bg-elevated border border-subtle text-secondary hover:text-primary font-medium text-sm hover:bg-raised transition-colors flex items-center justify-center gap-2"
                            >
                              Next Question
                              <ChevronRight className="w-4 h-4" />
                            </button>
                          )}
                      </div>
                    )}
                  </div>

                  {error && interventionState === 'idle' && (
                    <div className="p-3 rounded-lg bg-red-500/8 border border-red-500/20 text-red-300 text-xs">
                      {error}
                    </div>
                  )}
                </div>
              ) : null
            )}
          </motion.div>
        )}

        {/* Complete Screen */}
        {state === 'complete' && (
          <motion.div
            key="done"
            initial={{ opacity: 0, scale: 0.98 }}
            animate={{ opacity: 1, scale: 1 }}
            className="text-center py-10 space-y-6"
          >
            <div>
              <div
                className={`text-5xl font-bold tabular-nums ${
                  avgScore >= 0.7
                    ? 'text-emerald-400'
                    : avgScore >= 0.4
                      ? 'text-amber-400'
                      : 'text-red-400'
                }`}
              >
                {Math.round(avgScore * 100)}%
              </div>

              <div className="text-zinc-500 text-sm mt-1">
                Average Score
              </div>
            </div>

            <div className="p-5 rounded-panel bg-surface border border-hairline max-w-xs mx-auto">
              <h2 className="text-primary font-semibold text-base mb-1">
                Quiz Complete
              </h2>

              <p className="text-tertiary text-sm mb-3">
                {results.length} questions · {quiz?.topic}
              </p>

              <div className="w-full bg-raised rounded-full h-1.5">
                <div
                  className={`h-1.5 rounded-full transition-all duration-700 ${
                    avgScore >= 0.7
                      ? 'bg-emerald-400'
                      : avgScore >= 0.4
                        ? 'bg-amber-400'
                        : 'bg-red-400'
                  }`}
                  style={{
                    width: `${Math.round(avgScore * 100)}%`,
                  }}
                />
              </div>

              <p className="text-xs text-tertiary mt-2.5">
                {avgScore >= 0.7
                  ? 'Excellent work — keep it up.'
                  : avgScore >= 0.4
                    ? 'Good effort — review the topics you missed.'
                    : 'Review your notes and try again.'}
              </p>
            </div>

            {/* Per-question summary */}
            {results.length > 0 && (
              <div className="text-left space-y-2 max-w-sm mx-auto">
                <h3 className="font-medium text-zinc-400 text-xs uppercase tracking-wider text-center mb-3">
                  Question Review
                </h3>

                {results.map((r, i) => (
                  <div
                    key={i}
                    className={`flex items-start gap-2.5 p-3 rounded-xl text-xs border ${
                      r.is_correct
                        ? 'bg-emerald-500/5 border-emerald-500/15'
                        : 'bg-red-500/5 border-red-500/15'
                    }`}
                  >
                    {r.is_correct ? (
                      <CheckCircle2 className="w-3.5 h-3.5 text-emerald-400 flex-shrink-0 mt-0.5" />
                    ) : (
                      <XCircle className="w-3.5 h-3.5 text-red-400 flex-shrink-0 mt-0.5" />
                    )}

                    <div>
                      <div className="text-zinc-300 font-medium">
                        Q{i + 1}: {r.question}
                      </div>

                      <div
                        className={`mt-0.5 ${
                          r.is_correct
                            ? 'text-emerald-400'
                            : 'text-red-400'
                        }`}
                      >
                        {Math.round(r.score * 100)}% · {r.feedback}
                      </div>
                    </div>
                  </div>
                ))}
              </div>
            )}

            <button
              onClick={restart}
              className="inline-flex items-center gap-2 px-5 py-2.5 rounded-btn bg-violet-500 hover:bg-violet-400 text-white font-medium text-sm transition-colors active:scale-[0.98]"
            >
              <RotateCcw className="w-4 h-4" />
              Start Another Quiz
            </button>
          </motion.div>
        )}
      </AnimatePresence>

      <div className="h-16 md:h-4" />
    </div>
  );
};

// ---- Intervention Panel Component ----

interface InterventionPanelProps {
  state: InterventionState;
  intervention: InterventionPanelData | null;
  reassessAnswer: string;
  onReassessAnswerChange: (v: string) => void;
  onSubmitReassessment: () => void;
  reassessResult: {
    is_resolved: boolean;
    feedback: string;
    score: number;
  } | null;
  error: string | null;
}

const InterventionPanel: React.FC<InterventionPanelProps> = ({
  state,
  intervention,
  reassessAnswer,
  onReassessAnswerChange,
  onSubmitReassessment,
  reassessResult,
  error,
}) => {
  if (
    state === 'loading_intervention' ||
    state === 'loading_analysis'
  ) {
    return (
      <div className="p-5 rounded-panel bg-surface border border-hairline text-center">
        <Loader2 className="w-5 h-5 text-amber-400 mx-auto mb-2 animate-spin" />
        <p className="text-secondary text-sm font-medium">
          Preparing your explanation…
        </p>
        <p className="text-tertiary text-xs mt-1">
          Analyzing your answer
        </p>
      </div>
    );
  }

  if (
    (state === 'showing' ||
      state === 'reassessing' ||
      state === 'resolved') &&
    intervention
  ) {
    return (
      <div className="space-y-3">
        {/* Explanation */}
        <div className="p-4 rounded-panel bg-surface border border-amber-500/20 space-y-4">
          <div className="flex items-center gap-2">
            <Lightbulb className="w-4 h-4 text-amber-400" />

            <span className="font-medium text-amber-300 text-sm">
              AI Explanation
            </span>

            {intervention.misconception_label && (
              <span className="text-xs text-amber-400/70 bg-amber-500/10 border border-amber-500/20 rounded-full px-2 py-0.5">
                {intervention.misconception_label}
              </span>
            )}
          </div>

          <div className="text-sm text-secondary leading-relaxed prose-dark prose-sm max-w-none">
            <ReactMarkdown>
              {intervention.explanation}
            </ReactMarkdown>
          </div>

          {intervention.worked_example && (
            <div className="p-3 rounded-[8px] bg-elevated border border-hairline">
              <div className="text-[10px] text-cyan-400 font-semibold uppercase tracking-widest mb-2">
                Worked Example
              </div>

              <div className="text-sm text-secondary leading-relaxed prose-dark prose-sm max-w-none">
                <ReactMarkdown>
                  {intervention.worked_example}
                </ReactMarkdown>
              </div>
            </div>
          )}
        </div>

        {/* Reassessment */}
        {state !== 'resolved' && (
          <div className="p-4 rounded-panel bg-surface border border-violet-500/20 space-y-3">
            <div className="flex items-center gap-2">
              <HelpCircle className="w-4 h-4 text-violet-400" />

              <span className="font-medium text-violet-300 text-sm">
                Check Your Understanding
              </span>
            </div>

            <p className="text-sm text-primary font-medium">
              {intervention.follow_up_question}
            </p>

            <textarea
              value={reassessAnswer}
              onChange={(e) =>
                onReassessAnswerChange(e.target.value)
              }
              disabled={state === 'reassessing'}
              placeholder="Type your answer to show you understand…"
              rows={3}
              className="w-full bg-elevated border border-hairline rounded-[8px] px-4 py-3 text-sm text-primary placeholder:text-tertiary focus:outline-none focus:border-violet-500/40 resize-none transition-colors"
            />

            <button
              onClick={onSubmitReassessment}
              disabled={
                state === 'reassessing' ||
                !reassessAnswer.trim()
              }
              className="w-full py-2.5 rounded-btn bg-violet-500 hover:bg-violet-400 text-white font-medium text-sm disabled:opacity-50 transition-colors flex items-center justify-center gap-2 active:scale-[0.98]"
            >
              {state === 'reassessing' ? (
                <>
                  <Loader2 className="w-4 h-4 animate-spin" />
                  Checking your answer…
                </>
              ) : (
                <>
                  <ArrowRight className="w-4 h-4" />
                  Submit Answer
                </>
              )}
            </button>
          </div>
        )}

        {/* Resolution Result */}
        {state === 'resolved' && reassessResult && (
          <motion.div
            initial={{ opacity: 0, scale: 0.98 }}
            animate={{ opacity: 1, scale: 1 }}
            className={`p-4 rounded-xl border ${
              reassessResult.is_resolved
                ? 'bg-emerald-500/8 border-emerald-500/25'
                : 'bg-amber-500/8 border-amber-500/25'
            }`}
          >
            <div className="flex items-center gap-2 mb-2">
              {reassessResult.is_resolved ? (
                <Star className="w-4 h-4 text-emerald-400" />
              ) : (
                <AlertCircle className="w-4 h-4 text-amber-400" />
              )}

              <span
                className={`font-medium text-sm ${
                  reassessResult.is_resolved
                    ? 'text-emerald-300'
                    : 'text-amber-300'
                }`}
              >
                {reassessResult.is_resolved
                  ? 'Misconception Resolved'
                  : 'Keep Practicing'}
              </span>

              <span className="ml-auto text-xs text-zinc-500 tabular-nums">
                {Math.round(reassessResult.score * 100)}%
              </span>
            </div>

            <p className="text-sm text-zinc-300">
              {reassessResult.feedback}
            </p>
          </motion.div>
        )}

        {error && state !== 'idle' && (
          <div className="p-3 rounded-lg bg-red-500/8 border border-red-500/20 text-red-300 text-xs">
            {error}
          </div>
        )}
      </div>
    );
  }

  return null;
};