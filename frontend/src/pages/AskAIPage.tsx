import React, { useState, useRef, useEffect } from 'react';
import { motion, AnimatePresence } from 'framer-motion';
import { Send, Bot, User, BookOpen, MessageCircle, Upload, ArrowRight, Info, Copy, Check, Sparkles, Database } from 'lucide-react';
import { Link } from 'react-router-dom';
import { chatApi, type ChatMessage, type ChatSource } from '../services/api';
import ReactMarkdown from 'react-markdown';
import { useToast } from '../components/Toast';
import { AICore } from '../components/spatial/AICore';
import { MagneticButton } from '../components/spatial/MagneticButton';
import { HolographicSurface } from '../components/spatial/HolographicSurface';

interface Message {
  id: string;
  role: 'user' | 'assistant';
  content: string;
  sources?: ChatSource[];
  isLoading?: boolean;
  isError?: boolean;
  usedStudentMaterial?: boolean;
}

const SAMPLE_QUESTIONS = [
  'Summarise the key concepts from my notes',
  'What are the core technical terms I must master?',
  'Explain the hardest problem area in my material',
];

export const AskAIPage: React.FC = () => {
  const { showToast }                 = useToast();
  const [messages, setMessages]       = useState<Message[]>([]);
  const [input, setInput]             = useState('');
  const [isLoading, setIsLoading]     = useState(false);
  const [noMaterial, setNoMaterial]   = useState(false);
  const [activeSources, setActiveSources] = useState<ChatSource[]>([]);
  const [copiedId, setCopiedId]       = useState<string | null>(null);
  const bottomRef = useRef<HTMLDivElement>(null);
  const inputRef  = useRef<HTMLTextAreaElement>(null);

  const handleCopy = (id: string, text: string) => {
    navigator.clipboard.writeText(text);
    setCopiedId(id);
    showToast('Copied research output', 'success');
    setTimeout(() => setCopiedId(null), 2000);
  };

  useEffect(() => {
    bottomRef.current?.scrollIntoView({ behavior: 'smooth' });
  }, [messages]);

  useEffect(() => {
    const last = [...messages].reverse().find(m => m.role === 'assistant' && !m.isLoading && m.sources?.length);
    setActiveSources(last?.sources ?? []);
  }, [messages]);

  const sendMessage = async () => {
    const text = input.trim();
    if (!text || isLoading) return;
    setInput('');
    setNoMaterial(false);

    const userMsg: Message    = { id: Date.now().toString(), role: 'user', content: text };
    const loadingMsg: Message = { id: `${Date.now()}-l`, role: 'assistant', content: '', isLoading: true };
    setMessages(prev => [...prev, userMsg, loadingMsg]);
    setIsLoading(true);

    const history: ChatMessage[] = messages
      .filter(m => !m.isLoading)
      .map(m => ({ role: m.role, content: m.content }));

    try {
      const res = await chatApi.ask(text, history);
      setMessages(prev => [...prev.slice(0, -1), {
        id: `${Date.now()}-ai`,
        role: 'assistant',
        content: res.answer,
        sources: res.sources,
        usedStudentMaterial: res.used_student_material,
      }]);
    } catch (err: unknown) {
      const errMsg = err instanceof Error ? err.message : 'Research inquiry failed.';
      const isNoMat = errMsg.toLowerCase().includes('study material') || errMsg.toLowerCase().includes('upload');
      setNoMaterial(isNoMat);
      setMessages(prev => [...prev.slice(0, -1), {
        id: `${Date.now()}-err`,
        role: 'assistant',
        content: isNoMat ? '' : errMsg,
        isError: true,
      }]);
    } finally {
      setIsLoading(false);
    }
  };

  const handleKeyDown = (e: React.KeyboardEvent) => {
    if (e.key === 'Enter' && !e.shiftKey) {
      e.preventDefault();
      sendMessage();
    }
  };

  return (
    <div className="flex flex-col h-screen overflow-hidden bg-[#050507]">
      {/* ── Research Header ─────────────────────────────────── */}
      <div className="flex-shrink-0 px-8 py-5 border-b border-white/10 bg-[#07080f]/90 flex items-center justify-between">
        <div className="flex items-center gap-4">
          <Database className="w-5 h-5 text-cyan-400" />
          <div>
            <span className="text-[10px] font-mono uppercase tracking-[0.25em] text-coral-400">RESEARCH CHAMBER</span>
            <h1 className="text-xl font-bold text-ivory tracking-tight font-mono leading-tight">Grounded Knowledge Synthesis</h1>
          </div>
        </div>
        <AICore state={isLoading ? 'retrieving' : 'idle'} size="sm" />
      </div>

      {/* ── Main Chamber Canvas ────────────────────────────── */}
      <div className="flex-1 flex overflow-hidden min-h-0">

        {/* Research Response Canvas */}
        <div className="flex-1 flex flex-col min-w-0 overflow-hidden">
          <div className="flex-1 overflow-y-auto px-8 py-6 space-y-8">
            {messages.length === 0 && (
              <motion.div
                initial={{ opacity: 0, y: 15 }}
                animate={{ opacity: 1, y: 0 }}
                className="pt-16 text-center max-w-lg mx-auto"
              >
                <span className="text-[10px] font-mono uppercase tracking-[0.3em] text-coral-400 mb-2 block">
                  KNOWLEDGE BASE SYNTHESIS
                </span>
                <h3 className="font-mono font-bold text-ivory text-3xl mb-3 tracking-tight">
                  INQUIRE YOUR MATERIAL
                </h3>
                <p className="text-silver text-sm mb-8 leading-relaxed">
                  Answers are derived strictly from your ingested notes and documents via RAG vector search.
                </p>
                <div className="space-y-3 text-left">
                  {SAMPLE_QUESTIONS.map(q => (
                    <button
                      key={q}
                      onClick={() => { setInput(q); inputRef.current?.focus(); }}
                      className="w-full text-left text-sm font-mono text-ivory bg-[#090a10] hover:bg-[#0f1019] border border-white/10 hover:border-coral-500/40 rounded-xl px-5 py-4 transition-all flex items-center justify-between group"
                    >
                      <span>{q}</span>
                      <ArrowRight className="w-4 h-4 text-silver/40 group-hover:text-coral-400 transition-colors" />
                    </button>
                  ))}
                </div>
              </motion.div>
            )}

            <AnimatePresence>
              {messages.map(msg => {
                if (msg.isError && !msg.content) return null;
                return (
                  <motion.div
                    key={msg.id}
                    initial={{ opacity: 0, y: 10 }}
                    animate={{ opacity: 1, y: 0 }}
                    className="space-y-3"
                  >
                    {/* Role Header */}
                    <div className="flex items-center gap-2 text-xs font-mono">
                      <span className={msg.role === 'user' ? 'text-coral-400 font-bold' : 'text-cyan-400 font-bold'}>
                        {msg.role === 'user' ? 'INQUIRY //' : 'SYNTHESIS //'}
                      </span>
                      <span className="text-silver/50 text-[10px]">
                        {msg.role === 'user' ? 'STUDENT' : 'AZURE RAG ENGINE'}
                      </span>
                    </div>

                    {/* Canvas Area */}
                    <div className={`p-6 rounded-2xl border ${
                      msg.role === 'user'
                        ? 'bg-[#0d0e17] border-white/10 text-ivory font-mono text-base'
                        : msg.isError
                          ? 'bg-red-500/10 border-red-500/20 text-red-300 font-mono text-sm'
                          : 'bg-[#07080f] border-white/10 text-ivory font-sans text-base leading-relaxed shadow-xl'
                    }`}>
                      {msg.isLoading ? (
                        <div className="flex gap-2 items-center py-2">
                          <span className="text-xs font-mono text-cyan-400 animate-pulse">VECTORIZING & SEARCHING MATERIAL…</span>
                        </div>
                      ) : msg.role === 'user' ? (
                        <p className="whitespace-pre-wrap">{msg.content}</p>
                      ) : (
                        <div className="prose-dark prose-base max-w-none">
                          <ReactMarkdown>{msg.content}</ReactMarkdown>
                        </div>
                      )}
                    </div>

                    {/* Actions */}
                    {msg.role === 'assistant' && !msg.isLoading && (
                      <div className="flex items-center justify-between text-xs font-mono text-silver/60 px-2">
                        <span>{msg.usedStudentMaterial ? 'INGESTED NOTES USED' : 'COURSE CURRICULUM USED'}</span>
                        <button
                          onClick={() => handleCopy(msg.id, msg.content)}
                          className="flex items-center gap-1.5 hover:text-ivory transition-colors"
                        >
                          {copiedId === msg.id ? (
                            <><Check className="w-3.5 h-3.5 text-acid" /><span className="text-acid">COPIED</span></>
                          ) : (
                            <><Copy className="w-3.5 h-3.5" /><span>COPY CANVAS</span></>
                          )}
                        </button>
                      </div>
                    )}
                  </motion.div>
                );
              })}
            </AnimatePresence>
            <div ref={bottomRef} />
          </div>

          {/* Research Inquiry Composer */}
          <div className="flex-shrink-0 px-8 py-5 border-t border-white/10 bg-[#07080f]">
            <div className="flex gap-3 items-end bg-[#050507] border border-white/10 rounded-xl p-3 focus-within:border-coral-500/50 transition-colors">
              <textarea
                ref={inputRef}
                value={input}
                onChange={e => setInput(e.target.value)}
                onKeyDown={handleKeyDown}
                placeholder="Submit inquiry regarding your study material… (Enter to submit)"
                rows={1}
                className="flex-1 bg-transparent text-ivory font-mono text-sm placeholder:text-silver/40 focus:outline-none resize-none leading-6 max-h-36 overflow-y-auto px-2 py-1"
                style={{ minHeight: '40px' }}
              />
              <MagneticButton
                onClick={sendMessage}
                disabled={isLoading || !input.trim()}
                variant="primary"
                className="px-5 py-2.5 text-xs font-bold"
              >
                <Send className="w-4 h-4" />
                SUBMIT
              </MagneticButton>
            </div>
          </div>
        </div>

        {/* Source & Evidence Inspector (Right Panel) */}
        <div className="hidden lg:flex flex-col w-80 xl:w-96 border-l border-white/10 bg-[#07080f] flex-shrink-0 overflow-hidden">
          <div className="px-6 py-5 border-b border-white/10 flex items-center justify-between">
            <span className="text-xs font-mono uppercase tracking-widest text-silver flex items-center gap-2">
              <BookOpen className="w-4 h-4 text-cyan-400" />
              EVIDENCE INSPECTOR
            </span>
            <span className="text-xs font-mono text-coral-400 font-bold">{activeSources.length} SOURCES</span>
          </div>

          <div className="flex-1 overflow-y-auto p-4 space-y-3">
            {activeSources.length === 0 ? (
              <div className="pt-20 text-center px-4">
                <BookOpen className="w-8 h-8 text-silver/20 mx-auto mb-3" />
                <p className="text-xs font-mono text-silver/50 leading-relaxed">
                  Retrieved document chunks and exact evidence citations will manifest here during inquiry.
                </p>
              </div>
            ) : (
              activeSources.map((src, i) => (
                <div key={i} className="p-4 rounded-xl bg-[#090a10] border border-white/10">
                  <div className="flex items-center justify-between gap-2 mb-2">
                    <span className="text-xs font-mono font-bold text-ivory truncate">{src.title}</span>
                    <span className="text-[9px] font-mono px-2 py-0.5 rounded bg-cyan-500/20 text-cyan-300">
                      {src.source_type === 'your_notes' ? 'NOTES' : 'COURSE'}
                    </span>
                  </div>
                  <p className="text-xs font-mono text-silver/70 leading-relaxed line-clamp-5">{src.excerpt}</p>
                </div>
              ))
            )}
          </div>
        </div>

      </div>
    </div>
  );
};
