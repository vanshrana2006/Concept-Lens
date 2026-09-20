import React, { useState, useRef, useEffect } from 'react';
import { motion, AnimatePresence } from 'framer-motion';
import {
  User, Camera, Mail, Calendar, Shield, CheckCircle2,
  AlertCircle, Loader2, Edit3, Save, X,
  Layers, LogOut, Key, Cpu, Sparkles
} from 'lucide-react';
import { useStudent } from '../contexts/StudentContext';
import { useNavigate } from 'react-router-dom';
import { documentsApi } from '../services/api';
import { HolographicSurface } from '../components/spatial/HolographicSurface';
import { MagneticButton } from '../components/spatial/MagneticButton';

function getInitials(name: string): string {
  return name.split(' ').map(n => n[0]).join('').toUpperCase().slice(0, 2);
}

const AVATAR_KEY = 'conceptlens_avatar';
function loadAvatarUrl(): string | null  { return localStorage.getItem(AVATAR_KEY); }
function saveAvatarUrl(url: string): void { localStorage.setItem(AVATAR_KEY, url); }
function clearAvatarUrl(): void           { localStorage.removeItem(AVATAR_KEY); }

export const ProfilePage: React.FC = () => {
  const { student, logout } = useStudent();
  const navigate = useNavigate();

  const [avatarUrl, setAvatarUrl]           = useState<string | null>(loadAvatarUrl);
  const [isUploadingAvatar, setIsUploading] = useState(false);
  const [avatarMsg, setAvatarMsg]           = useState<{ type: 'success' | 'error'; text: string } | null>(null);
  const fileInputRef = useRef<HTMLInputElement>(null);

  const [isEditingName, setIsEditingName] = useState(false);
  const [draftName, setDraftName]         = useState(student?.name ?? '');
  const [docCount, setDocCount]           = useState<number | null>(null);

  useEffect(() => {
    documentsApi.list().then(r => setDocCount(r.total_documents)).catch(() => {});
  }, []);

  const handleAvatarClick = () => fileInputRef.current?.click();

  const handleAvatarFileChange = (e: React.ChangeEvent<HTMLInputElement>) => {
    const file = e.target.files?.[0];
    if (!file) return;
    if (!file.type.startsWith('image/')) {
      setAvatarMsg({ type: 'error', text: 'Please select an image file.' });
      return;
    }
    if (file.size > 5 * 1024 * 1024) {
      setAvatarMsg({ type: 'error', text: 'Image must be smaller than 5 MB.' });
      return;
    }
    setIsUploading(true);
    setAvatarMsg(null);
    const reader = new FileReader();
    reader.onload = () => {
      const dataUrl = reader.result as string;
      setAvatarUrl(dataUrl);
      saveAvatarUrl(dataUrl);
      setIsUploading(false);
      setAvatarMsg({ type: 'success', text: 'Profile photo updated.' });
      setTimeout(() => setAvatarMsg(null), 3000);
    };
    reader.onerror = () => {
      setIsUploading(false);
      setAvatarMsg({ type: 'error', text: 'Failed to read image.' });
    };
    reader.readAsDataURL(file);
    e.target.value = '';
  };

  const handleRemoveAvatar = () => {
    clearAvatarUrl();
    setAvatarUrl(null);
    setAvatarMsg({ type: 'success', text: 'Profile photo removed.' });
    setTimeout(() => setAvatarMsg(null), 2500);
  };

  const handleLogout = () => {
    logout();
    navigate('/auth');
  };

  if (!student) return null;

  const joinDate = new Date().toLocaleDateString('en-US', { month: 'long', year: 'numeric' });

  return (
    <div className="max-w-[1200px] mx-auto px-6 py-10 pb-24 md:pb-12">

      {/* Header */}
      <div className="mb-10 border-b border-white/10 pb-6 flex items-center justify-between flex-wrap gap-4">
        <div>
          <span className="text-[10px] font-mono uppercase tracking-[0.25em] text-coral-400">SYSTEM CORE // IDENTITY</span>
          <h1 className="text-3xl md:text-5xl font-extrabold text-ivory tracking-tight uppercase font-mono mt-1">
            IDENTITY CONSOLE
          </h1>
        </div>
        <div className="flex items-center gap-2 text-xs font-mono text-acid bg-acid/10 px-3 py-1.5 rounded-full border border-acid/20">
          <Shield className="w-4 h-4" />
          SYSTEM AUTHENTICATED
        </div>
      </div>

      {/* Identity Console Main Grid */}
      <div className="grid grid-cols-1 lg:grid-cols-12 gap-8">

        {/* Identity & Avatar (7 cols) */}
        <div className="lg:col-span-7 space-y-6">
          <HolographicSurface className="p-8">
            <div className="flex flex-col sm:flex-row items-start sm:items-center gap-6">
              {/* Avatar Orb */}
              <div className="relative group flex-shrink-0">
                <div
                  onClick={handleAvatarClick}
                  className="w-24 h-24 rounded-full overflow-hidden cursor-pointer ring-2 ring-coral-500/50 p-1 bg-[#090a10] shadow-[0_0_25px_rgba(255,94,54,0.3)] transition-transform group-hover:scale-105"
                >
                  {avatarUrl ? (
                    <img src={avatarUrl} alt="Profile" className="w-full h-full object-cover rounded-full" />
                  ) : (
                    <div className="w-full h-full rounded-full bg-gradient-to-br from-coral-500 to-amber-600 flex items-center justify-center">
                      <span className="text-2xl font-bold text-ivory">{getInitials(draftName || student.name)}</span>
                    </div>
                  )}
                </div>
                <button
                  onClick={handleAvatarClick}
                  className="absolute bottom-0 right-0 w-8 h-8 rounded-full bg-[#050507] border border-white/20 flex items-center justify-center hover:bg-white/10 transition-colors shadow-lg"
                >
                  {isUploadingAvatar ? (
                    <Loader2 className="w-4 h-4 text-coral-400 animate-spin" />
                  ) : (
                    <Camera className="w-4 h-4 text-coral-400" />
                  )}
                </button>
                <input ref={fileInputRef} type="file" accept="image/*" className="hidden" onChange={handleAvatarFileChange} />
              </div>

              {/* Identity Info */}
              <div className="flex-1 min-w-0">
                <div className="flex items-center gap-3 mb-2">
                  {isEditingName ? (
                    <div className="flex items-center gap-2">
                      <input
                        value={draftName}
                        onChange={e => setDraftName(e.target.value)}
                        className="bg-[#050507] border border-coral-500/40 rounded-lg px-3 py-1 text-ivory text-lg font-mono font-bold focus:outline-none"
                        autoFocus
                      />
                      <button onClick={() => setIsEditingName(false)} className="p-2 text-coral-400 hover:text-coral-300">
                        <Save className="w-4 h-4" />
                      </button>
                      <button onClick={() => { setDraftName(student.name); setIsEditingName(false); }} className="p-2 text-silver hover:text-ivory">
                        <X className="w-4 h-4" />
                      </button>
                    </div>
                  ) : (
                    <>
                      <h2 className="text-2xl font-bold text-ivory font-mono tracking-tight">{draftName || student.name}</h2>
                      <button onClick={() => setIsEditingName(true)} className="text-silver hover:text-coral-400 transition-colors">
                        <Edit3 className="w-4 h-4" />
                      </button>
                    </>
                  )}
                </div>

                <div className="flex items-center gap-2 text-silver text-sm font-mono mb-3">
                  <Mail className="w-4 h-4 text-coral-400" />
                  {student.email}
                </div>

                <div className="flex items-center gap-4 text-xs font-mono text-silver/70">
                  <span className="flex items-center gap-1.5">
                    <Calendar className="w-3.5 h-3.5 text-silver" />
                    REGISTERED: {joinDate}
                  </span>
                  <span className="flex items-center gap-1 text-acid font-medium">
                    <Shield className="w-3.5 h-3.5" />
                    VERIFIED
                  </span>
                </div>
              </div>
            </div>

            <AnimatePresence>
              {avatarMsg && (
                <motion.div
                  initial={{ opacity: 0, y: 5 }}
                  animate={{ opacity: 1, y: 0 }}
                  exit={{ opacity: 0 }}
                  className={`mt-6 p-3 rounded-lg text-xs font-mono border ${
                    avatarMsg.type === 'success' ? 'bg-acid/10 border-acid/30 text-acid' : 'bg-red-500/10 border-red-500/30 text-red-300'
                  }`}
                >
                  {avatarMsg.text}
                </motion.div>
              )}
            </AnimatePresence>

            {avatarUrl && (
              <button onClick={handleRemoveAvatar} className="mt-4 text-xs font-mono text-silver/50 hover:text-red-400 transition-colors">
                REMOVE AVATAR PHOTO
              </button>
            )}
          </HolographicSurface>
        </div>

        {/* System Core Telemetry (5 cols) */}
        <div className="lg:col-span-5 space-y-6">
          <div className="p-6 rounded-2xl bg-[#090a10] border border-white/10 space-y-4">
            <span className="text-xs font-mono uppercase tracking-widest text-silver flex items-center gap-2">
              <Cpu className="w-4 h-4 text-cyan-400" />
              SYSTEM CORE CONFIGURATION
            </span>

            <div className="space-y-3 pt-2">
              <div className="p-3.5 rounded-xl bg-[#050507] border border-white/5 flex items-center justify-between">
                <div>
                  <div className="text-xs text-silver">Student Identifier</div>
                  <div className="text-sm font-mono font-bold text-ivory mt-0.5">{student.id}</div>
                </div>
                <span className="text-[10px] font-mono px-2 py-0.5 rounded bg-coral-500/20 text-coral-300">ACTIVE</span>
              </div>

              <div className="p-3.5 rounded-xl bg-[#050507] border border-white/5 flex items-center justify-between">
                <div>
                  <div className="text-xs text-silver">Knowledge Base Documents</div>
                  <div className="text-sm font-mono font-bold text-ivory mt-0.5">{docCount ?? 0} Ingested</div>
                </div>
                <span className="text-[10px] font-mono px-2 py-0.5 rounded bg-acid/20 text-acid">READY</span>
              </div>

              <div className="p-3.5 rounded-xl bg-[#050507] border border-white/5 flex items-center justify-between">
                <div>
                  <div className="text-xs text-silver">AI Intelligence Engine</div>
                  <div className="text-sm font-mono font-bold text-ivory mt-0.5">Azure OpenAI RAG Pipeline</div>
                </div>
                <span className="text-[10px] font-mono px-2 py-0.5 rounded bg-cyan/20 text-cyan">ONLINE</span>
              </div>
            </div>

            <div className="pt-4 border-t border-white/10">
              <MagneticButton
                onClick={handleLogout}
                variant="glass"
                className="w-full py-3 text-xs font-mono text-red-400 hover:text-red-300 flex items-center justify-center gap-2"
              >
                <LogOut className="w-4 h-4" />
                TERMINATE SESSION (LOG OUT)
              </MagneticButton>
            </div>
          </div>
        </div>

      </div>
    </div>
  );
};
