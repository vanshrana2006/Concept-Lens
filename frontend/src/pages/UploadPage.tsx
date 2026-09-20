import React, { useState, useCallback, useEffect, useRef } from 'react';
import { motion, AnimatePresence } from 'framer-motion';
import {
  Upload, X, CheckCircle2, AlertCircle, Loader2, Trash2,
  FileText, Image as ImageIcon, Mic, Video, Code2,
  Play, Pause, Square, MicOff, FolderOpen, Clock, Layers,
} from 'lucide-react';
import { documentsApi, type UploadedDocument, type DocumentUploadResult } from '../services/api';

// ---------------------------------------------------------------------------
// Audio Waveform Visualizer Component
// ---------------------------------------------------------------------------

const AudioWaveformCanvas: React.FC<{ isActive: boolean }> = ({ isActive }) => {
  const canvasRef = useRef<HTMLCanvasElement | null>(null);

  useEffect(() => {
    const canvas = canvasRef.current;
    if (!canvas) return;
    const ctx = canvas.getContext('2d');
    if (!ctx) return;

    let animId: number;
    let step = 0;

    const render = () => {
      ctx.clearRect(0, 0, canvas.width, canvas.height);
      const width = canvas.width;
      const height = canvas.height;
      const centerY = height / 2;

      ctx.lineWidth = 1.5;

      const waves = [
        { color: 'rgba(99, 102, 241, 0.65)', freq: 0.04, amp: isActive ? 16 : 5, speed: 0.08 },
        { color: 'rgba(6, 182, 212, 0.55)',  freq: 0.03, amp: isActive ? 12 : 4, speed: -0.06 },
        { color: 'rgba(139, 92, 246, 0.45)', freq: 0.05, amp: isActive ? 14 : 5, speed: 0.04 },
      ];

      waves.forEach(w => {
        ctx.beginPath();
        ctx.strokeStyle = w.color;
        for (let x = 0; x < width; x++) {
          const y = centerY + Math.sin(x * w.freq + step * w.speed) * w.amp;
          if (x === 0) ctx.moveTo(x, y);
          else ctx.lineTo(x, y);
        }
        ctx.stroke();
      });

      step += 1;
      animId = requestAnimationFrame(render);
    };

    render();
    return () => cancelAnimationFrame(animId);
  }, [isActive]);

  return (
    <canvas
      ref={canvasRef}
      width={400}
      height={50}
      className="w-full h-12 rounded-md bg-surface/50 border border-hairline my-2"
    />
  );
};

// ---------------------------------------------------------------------------
// Constants
// ---------------------------------------------------------------------------

type Modality = 'document' | 'image' | 'audio' | 'video' | 'other';

const MODALITY_TABS: { id: Modality; label: string; icon: React.ElementType; accept: string; description: string; color: string }[] = [
  {
    id: 'document',
    label: 'Document',
    icon: FileText,
    accept: '.pdf,.docx,.pptx,.ppt,.txt,.md',
    description: 'PDF, DOCX, PPTX, TXT, MD',
    color: 'violet',
  },
  {
    id: 'image',
    label: 'Image',
    icon: ImageIcon,
    accept: '.png,.jpg,.jpeg,.webp,.bmp',
    description: 'PNG, JPG, WEBP, BMP',
    color: 'sky',
  },
  {
    id: 'audio',
    label: 'Audio',
    icon: Mic,
    accept: '.mp3,.wav,.m4a,.ogg,.webm',
    description: 'MP3, WAV, M4A, OGG — or record live',
    color: 'rose',
  },
  {
    id: 'video',
    label: 'Video',
    icon: Video,
    accept: '.mp4,.mov,.webm,.mkv,.avi',
    description: 'MP4, MOV, WEBM, MKV',
    color: 'amber',
  },
  {
    id: 'other',
    label: 'Code / Other',
    icon: Code2,
    accept: '.py,.js,.ts,.jsx,.tsx,.java,.cpp,.c,.cs,.go,.rb,.rs,.csv,.json,.yaml,.yml,.xml,.sql,.html,.css,.sh',
    description: 'Code, CSV, JSON, YAML, XML…',
    color: 'emerald',
  },
];

const MODALITY_SIZE_LIMITS: Record<Modality, string> = {
  document: '50 MB',
  image: '25 MB',
  audio: '100 MB',
  video: '100 MB',
  other: '25 MB',
};

const MODALITY_COLORS: Record<Modality, { border: string; bg: string; text: string; badge: string }> = {
  document: { border: 'border-violet-500/50', bg: 'bg-violet-500/8', text: 'text-violet-300', badge: 'bg-violet-500/15 text-violet-300' },
  image: { border: 'border-sky-500/50', bg: 'bg-sky-500/8', text: 'text-sky-300', badge: 'bg-sky-500/15 text-sky-300' },
  audio: { border: 'border-rose-500/50', bg: 'bg-rose-500/8', text: 'text-rose-300', badge: 'bg-rose-500/15 text-rose-300' },
  video: { border: 'border-amber-500/50', bg: 'bg-amber-500/8', text: 'text-amber-300', badge: 'bg-amber-500/15 text-amber-300' },
  other: { border: 'border-emerald-500/50', bg: 'bg-emerald-500/8', text: 'text-emerald-300', badge: 'bg-emerald-500/15 text-emerald-300' },
};

const MODALITY_ICONS: Record<string, string> = {
  document: '📄',
  image: '🖼️',
  audio: '🎙️',
  video: '🎥',
  other: '💾',
};

function formatDuration(secs?: number | null): string {
  if (!secs) return '';
  const m = Math.floor(secs / 60);
  const s = Math.floor(secs % 60);
  return m > 0 ? `${m}m ${s}s` : `${s}s`;
}

function modalityFromDoc(doc: UploadedDocument): Modality {
  return (doc.modality as Modality) || 'document';
}

// ---------------------------------------------------------------------------
// Component
// ---------------------------------------------------------------------------

export const UploadPage: React.FC = () => {
  const [activeTab, setActiveTab] = useState<Modality>('document');
  const [documents, setDocuments] = useState<UploadedDocument[]>([]);
  const [isLoadingDocs, setIsLoadingDocs] = useState(true);
  const [isDragging, setIsDragging] = useState(false);
  const [pendingFile, setPendingFile] = useState<File | null>(null);
  const [subject, setSubject] = useState('');
  const [otherText, setOtherText] = useState('');
  const [uploadState, setUploadState] = useState<'idle' | 'uploading' | 'success' | 'error'>('idle');
  const [uploadMessage, setUploadMessage] = useState('');
  const [deletingId, setDeletingId] = useState<string | null>(null);

  // Mic recorder state
  const [isRecording, setIsRecording] = useState(false);
  const [recordingTime, setRecordingTime] = useState(0);
  const [audioPreviewUrl, setAudioPreviewUrl] = useState<string | null>(null);
  const mediaRecorderRef = useRef<MediaRecorder | null>(null);
  const recordingChunksRef = useRef<Blob[]>([]);
  const recordingTimerRef = useRef<ReturnType<typeof setInterval> | null>(null);

  // Preview URLs for image / audio / video
  const [imagePreview, setImagePreview] = useState<string | null>(null);

  // Polling for processing docs
  const pollingRef = useRef<ReturnType<typeof setInterval> | null>(null);

  // ---------------------------------------------------------------------------
  // Load documents + polling
  // ---------------------------------------------------------------------------

  const loadDocuments = useCallback(async () => {
    try {
      const data = await documentsApi.list();
      setDocuments(data.documents);
    } catch (e) {
      console.error(e);
    } finally {
      setIsLoadingDocs(false);
    }
  }, []);

  useEffect(() => {
    loadDocuments();
  }, [loadDocuments]);

  // Poll status for any docs that are pending/processing
  useEffect(() => {
    const processingDocs = documents.filter(
      d => d.status === 'pending' || d.status === 'processing'
    );
    if (processingDocs.length === 0) {
      if (pollingRef.current) clearInterval(pollingRef.current);
      return;
    }
    if (pollingRef.current) return; // already polling

    pollingRef.current = setInterval(async () => {
      let anyChange = false;
      const updated = [...documents];
      for (const doc of processingDocs) {
        try {
          const status = await documentsApi.getStatus(doc.document_id);
          if (status.status !== doc.status) {
            const idx = updated.findIndex(d => d.document_id === doc.document_id);
            if (idx !== -1) {
              updated[idx] = {
                ...updated[idx],
                status: status.status,
                chunk_count: status.chunk_count,
                duration_seconds: status.duration_seconds,
                transcript_confidence: status.transcript_confidence,
                error_message: status.error_message ?? undefined,
                processed_at: status.processed_at ?? undefined,
              };
              anyChange = true;
            }
          }
        } catch {
          /* ignore individual poll errors */
        }
      }
      if (anyChange) setDocuments(updated);

      // Stop polling when all are done
      const stillProcessing = updated.some(d => d.status === 'pending' || d.status === 'processing');
      if (!stillProcessing && pollingRef.current) {
        clearInterval(pollingRef.current);
        pollingRef.current = null;
      }
    }, 3000);

    return () => {
      if (pollingRef.current) {
        clearInterval(pollingRef.current);
        pollingRef.current = null;
      }
    };
  }, [documents]);

  // ---------------------------------------------------------------------------
  // File selection
  // ---------------------------------------------------------------------------

  const handleFileSelected = (file: File) => {
    setPendingFile(file);
    setUploadState('idle');
    setUploadMessage('');
    setAudioPreviewUrl(null);

    // Image preview
    if (file.type.startsWith('image/')) {
      const url = URL.createObjectURL(file);
      setImagePreview(url);
    } else {
      setImagePreview(null);
    }
    // Audio/video URL for preview player
    if (file.type.startsWith('audio/') || file.type.startsWith('video/')) {
      setAudioPreviewUrl(URL.createObjectURL(file));
    }
  };

  const handleDrop = useCallback(
    (e: React.DragEvent) => {
      e.preventDefault();
      setIsDragging(false);
      const file = e.dataTransfer.files[0];
      if (file) handleFileSelected(file);
    },
    // eslint-disable-next-line react-hooks/exhaustive-deps
    []
  );

  // ---------------------------------------------------------------------------
  // Upload
  // ---------------------------------------------------------------------------

  const handleUpload = async () => {
  // Code / Other: save typed or pasted text as a real evidence file
  if (activeTab === 'other' && otherText.trim()) {
    setUploadState('uploading');
    setUploadMessage('');

    try {
      const text = otherText.trim();

      // Give the content a generic text filename so the existing
      // backend evidence pipeline can process and index it.
      const filename = `learning_note_${Date.now()}.clnote`;
      const file = new File([text], filename, { type: 'text/plain' });

      const result: DocumentUploadResult = await documentsApi.upload(
        file,
        subject || undefined
      );

      setUploadState('success');
      setUploadMessage(result.message);
      setOtherText('');
      setSubject('');
      await loadDocuments();
    } catch (err: unknown) {
      setUploadState('error');
      setUploadMessage(
        err instanceof Error ? err.message : 'Unable to save your content. Please try again.'
      );
    }

    return;
  }

  // Existing file-upload flow — unchanged
  if (!pendingFile) return;

  setUploadState('uploading');
  setUploadMessage('');

  try {
    const result: DocumentUploadResult = await documentsApi.upload(
      pendingFile,
      subject || undefined
    );

    setUploadState('success');
    setUploadMessage(result.message);
    setPendingFile(null);
    setSubject('');
    setImagePreview(null);
    setAudioPreviewUrl(null);
    await loadDocuments();
  } catch (err: unknown) {
    setUploadState('error');
    setUploadMessage(
      err instanceof Error ? err.message : 'Upload failed. Please try again.'
    );
  }
};

  // ---------------------------------------------------------------------------
  // Microphone recorder (audio tab)
  // ---------------------------------------------------------------------------

  const startRecording = async () => {
    try {
      const stream = await navigator.mediaDevices.getUserMedia({ audio: true });
      const mr = new MediaRecorder(stream, { mimeType: 'audio/webm' });
      mediaRecorderRef.current = mr;
      recordingChunksRef.current = [];

      mr.ondataavailable = (e) => {
        if (e.data.size > 0) recordingChunksRef.current.push(e.data);
      };

      mr.onstop = () => {
        const blob = new Blob(recordingChunksRef.current, { type: 'audio/webm' });
        const file = new File([blob], `voice_note_${Date.now()}.webm`, { type: 'audio/webm' });
        stream.getTracks().forEach(t => t.stop());
        handleFileSelected(file);
        setPendingFile(file);
        setAudioPreviewUrl(URL.createObjectURL(blob));
      };

      mr.start(250);
      setIsRecording(true);
      setRecordingTime(0);
      recordingTimerRef.current = setInterval(() => setRecordingTime(t => t + 1), 1000);
    } catch {
      alert('Microphone access denied. Please allow microphone access and try again.');
    }
  };

  const stopRecording = () => {
    mediaRecorderRef.current?.stop();
    setIsRecording(false);
    if (recordingTimerRef.current) clearInterval(recordingTimerRef.current);
  };

  // ---------------------------------------------------------------------------
  // Delete
  // ---------------------------------------------------------------------------

  const handleDelete = async (docId: string) => {
    setDeletingId(docId);
    try {
      await documentsApi.delete(docId);
      setDocuments(prev => prev.filter(d => d.document_id !== docId));
    } catch (e) {
      console.error(e);
    } finally {
      setDeletingId(null);
    }
  };

  // ---------------------------------------------------------------------------
  // Current tab config
  // ---------------------------------------------------------------------------

  const currentTab = MODALITY_TABS.find(t => t.id === activeTab)!;
  const colors = MODALITY_COLORS[activeTab];
  const TabIcon = currentTab.icon;

  // Filter documents for current tab (plus 'all' view below)
  const tabDocs = documents.filter(d => modalityFromDoc(d) === activeTab);
  const allDocs = documents;

  // ---------------------------------------------------------------------------
  // Render
  // ---------------------------------------------------------------------------

  return (
    <div className="max-w-workspace mx-auto px-6 py-10 pb-24 md:pb-10 space-y-6">
      {/* Header */}
      <div>
        <p className="text-tertiary text-[10px] font-semibold uppercase tracking-widest mb-2 flex items-center gap-2">
          <FolderOpen className="w-3 h-3" />
          My Notes
        </p>
        <h1 className="text-2xl font-semibold text-primary">Learning Evidence</h1>
        <p className="text-secondary text-sm mt-1">
          Upload documents, images, voice notes, or videos. The AI indexes everything into your knowledge base.
        </p>
      </div>

      {/* Modality Tabs */}
      <div className="flex gap-1 p-1 bg-surface rounded-panel border border-hairline overflow-x-auto">
        {MODALITY_TABS.map(tab => {
          const Icon = tab.icon;
          const isActive = activeTab === tab.id;
          const c = MODALITY_COLORS[tab.id];
          return (
            <button
              key={tab.id}
              onClick={() => {
                setActiveTab(tab.id);
                setPendingFile(null);
                setUploadState('idle');
                setImagePreview(null);
                setAudioPreviewUrl(null);
                setIsRecording(false);
              }}
              className={`flex-1 flex flex-col items-center gap-1 px-2 py-2.5 rounded-card text-xs font-medium transition-all whitespace-nowrap ${
                isActive
                  ? `${c.bg} border ${c.border} ${c.text}`
                  : 'text-tertiary hover:text-primary hover:bg-elevated'
              }`}
            >
              <Icon className="w-4 h-4" />
              {tab.label}
            </button>
          );
        })}
      </div>

      {/* Upload Zone */}
      <div className="space-y-3">
        {/* Mic recorder (audio tab only) */}
        {activeTab === 'audio' && (
          <motion.div
            initial={{ opacity: 0, y: -8 }}
            animate={{ opacity: 1, y: 0 }}
            className="p-4 rounded-panel bg-surface border border-hairline space-y-3"
          >
            <p className="text-sm font-semibold text-white flex items-center gap-2">
              <Mic className="w-4 h-4 text-rose-400" />
              Record a voice note
            </p>
            <div className="flex items-center gap-3">
              {!isRecording ? (
                <button
                  onClick={startRecording}
                  className="flex items-center gap-2 px-4 py-2 rounded-panel bg-rose-500/20 border border-rose-500/30 text-rose-300 text-sm font-semibold hover:bg-rose-500/30 transition-all"
                >
                  <Mic className="w-4 h-4" />
                  Start Recording
                </button>
              ) : (
                <>
                  <div className="flex items-center gap-2">
                    <span className="w-2.5 h-2.5 rounded-full bg-rose-400 animate-pulse" />
                    <span className="text-rose-300 text-sm font-mono font-semibold">
                      {Math.floor(recordingTime / 60).toString().padStart(2, '0')}:{(recordingTime % 60).toString().padStart(2, '0')}
                    </span>
                  </div>
                  <button
                    onClick={stopRecording}
                    className="flex items-center gap-2 px-4 py-2 rounded-panel bg-elevated/70 border border-hairline text-white text-sm font-semibold hover:bg-raised transition-all"
                  >
                    <Square className="w-3.5 h-3.5 fill-white" />
                    Stop
                  </button>
                </>
              )}
              {audioPreviewUrl && !pendingFile?.name.startsWith('voice_note') && null}
            </div>
            <p className="text-xs text-tertiary">Or drag and drop an audio file below ↓</p>
          </motion.div>
        )}

        {/* Text / Code Editor for Code / Other */}
        {activeTab === 'other' && (
          <motion.div
            initial={{ opacity: 0, y: -8 }}
            animate={{ opacity: 1, y: 0 }}
            className="p-4 rounded-panel bg-surface border border-hairline space-y-3"
          >
            <div>
              <p className="text-sm font-semibold text-primary">
                Write or paste anything
              </p>
              <p className="text-xs text-tertiary mt-1">
                Notes, questions, explanations, code in any language, JSON, SQL,
                Markdown, configuration files, or plain text.
              </p>
            </div>

            <textarea
              value={otherText}
              onChange={(e) => setOtherText(e.target.value)}
              placeholder={`Write or paste anything here...

Examples:
• Python / Java / C++ / JavaScript / any code
• Study notes or explanations
• SQL queries
• JSON / YAML / XML
• Questions or ideas
• Plain text`}
              className="w-full min-h-64 resize-y bg-app border border-subtle rounded-card px-4 py-3 text-sm text-white placeholder:text-tertiary font-mono focus:outline-none focus:border-emerald-500/50 transition-colors"
              spellCheck={false}
            />

            <div className="flex items-center justify-between text-xs text-tertiary">
              <span>{otherText.length.toLocaleString()} characters</span>
              <span>Any language • Any text</span>
            </div>
          </motion.div>
        )}
                {/* Save Typed / Pasted Content */}
        {activeTab === 'other' && otherText.trim() && (
          <motion.div
            initial={{ opacity: 0, y: -8 }}
            animate={{ opacity: 1, y: 0 }}
            className="p-4 rounded-panel bg-surface border border-hairline space-y-3"
          >
            <input
              type="text"
              placeholder="Subject / tag (optional, e.g. 'DSA - Dynamic Programming')"
              value={subject}
              onChange={(e) => setSubject(e.target.value)}
              className="w-full bg-elevated border border-subtle rounded-card px-3 py-2 text-sm text-white placeholder:text-tertiary focus:outline-none focus:border-emerald-500/50 transition-colors"
            />

            <button
              onClick={handleUpload}
              disabled={uploadState === 'uploading'}
              className="w-full py-2.5 rounded-panel text-white font-semibold text-sm disabled:opacity-60 hover:opacity-90 transition-opacity flex items-center justify-center gap-2 bg-gradient-to-r from-emerald-500 to-teal-600"
            >
              {uploadState === 'uploading' ? (
                <>
                  <Loader2 className="w-4 h-4 animate-spin" />
                  Adding to Knowledge Base…
                </>
              ) : (
                <>
                  <Upload className="w-4 h-4" />
                  Add to My AI Knowledge Base
                </>
              )}
            </button>
          </motion.div>
        )}

        {/* Drag & Drop Zone */}
        {/* Spatial Physical Drop Zone */}
        <div
          onDragOver={(e) => { e.preventDefault(); setIsDragging(true); }}
          onDragLeave={() => setIsDragging(false)}
          onDrop={handleDrop}
          className={`relative border rounded-2xl p-10 text-center transition-all cursor-pointer overflow-hidden ${
            isDragging
              ? 'border-coral-500 bg-coral-500/10 shadow-[0_0_40px_rgba(255,94,54,0.25)] scale-[1.01]'
              : 'border-white/10 bg-[#090a10] hover:border-coral-500/30 hover:bg-[#0d0e17]'
          }`}
          onClick={() => document.getElementById('file-input')?.click()}
        >
          <div className="absolute inset-0 bg-[radial-gradient(circle_at_center,rgba(255,94,54,0.04)_0%,transparent_70%)] pointer-events-none" />
          <input
            id="file-input"
            type="file"
            accept={currentTab.accept}
            className="hidden"
            onChange={(e) => { if (e.target.files?.[0]) handleFileSelected(e.target.files[0]); }}
          />
          <div className="w-16 h-16 rounded-2xl bg-coral-500/10 border border-coral-500/30 flex items-center justify-center mx-auto mb-4 shadow-[0_0_20px_rgba(255,94,54,0.2)]">
            <TabIcon className={`w-8 h-8 ${isDragging ? 'text-coral-400 animate-bounce' : 'text-coral-400'}`} />
          </div>
          <p className="font-mono text-base font-bold text-ivory mb-1 tracking-tight">
            {isDragging ? 'RELEASE TO INGEST INTO KNOWLEDGE VAULT' : 'DRAG & DROP LEARNING MATERIAL OR CLICK TO BROWSE'}
          </p>
          <p className="text-xs font-mono text-silver/60">{currentTab.description} • MAXIMUM FILE SIZE: {MODALITY_SIZE_LIMITS[activeTab]}</p>

          {activeTab === 'audio' && (
            <div className="mt-4 max-w-sm mx-auto" onClick={(e) => e.stopPropagation()}>
              <div className="text-[10px] uppercase font-mono tracking-widest text-silver mb-1">REAL-TIME AUDIO SINE WAVEFORM</div>
              <AudioWaveformCanvas isActive={isRecording || uploadState === 'uploading'} />
            </div>
          )}
        </div>

        {/* Selected File Preview Card */}
        <AnimatePresence>
          {pendingFile && (
            <motion.div
              initial={{ opacity: 0, y: -8 }}
              animate={{ opacity: 1, y: 0 }}
              exit={{ opacity: 0, y: -8 }}
              className={`p-4 rounded-panel bg-surface border ${colors.border} space-y-3`}
            >
              <div className="flex items-center gap-3">
                <span className="text-2xl">{MODALITY_ICONS[activeTab]}</span>
                <div className="flex-1 min-w-0">
                  <div className="font-medium text-white text-sm truncate">{pendingFile.name}</div>
                  <div className="text-xs text-tertiary">{(pendingFile.size / 1024).toFixed(1)} KB</div>
                </div>
                <button
                  onClick={() => { setPendingFile(null); setUploadState('idle'); setImagePreview(null); setAudioPreviewUrl(null); }}
                  className="text-tertiary hover:text-red-400 transition-colors"
                >
                  <X className="w-4 h-4" />
                </button>
              </div>

              {/* Image preview */}
              {imagePreview && (
                <img
                  src={imagePreview}
                  alt="Preview"
                  className="w-full max-h-48 object-contain rounded-panel bg-slate-800/40"
                />
              )}

              {/* Audio preview */}
              {audioPreviewUrl && activeTab === 'audio' && (
                <audio controls src={audioPreviewUrl} className="w-full h-10 rounded-panel" />
              )}

              {/* Video preview */}
              {audioPreviewUrl && activeTab === 'video' && (
                <video controls src={audioPreviewUrl} className="w-full max-h-48 rounded-panel bg-black" />
              )}

              <input
                type="text"
                placeholder="Subject / tag (optional, e.g. 'Computer Networks')"
                value={subject}
                onChange={(e) => setSubject(e.target.value)}
                className="w-full bg-elevated border border-subtle rounded-card px-3 py-2 text-sm text-white placeholder:text-tertiary focus:outline-none focus:border-zinc-500 transition-colors"
              />

              {activeTab === 'audio' || activeTab === 'video' ? (
                <p className="text-xs text-amber-400/80 flex items-center gap-1">
                  <Clock className="w-3 h-3" />
                  {activeTab === 'audio' ? 'Audio' : 'Video'} files are transcribed in the background. You can close this page — the AI will notify you when it's ready.
                </p>
              ) : null}

              <button
                onClick={handleUpload}
                disabled={uploadState === 'uploading'}
                className={`w-full py-2.5 rounded-panel text-white font-semibold text-sm disabled:opacity-60 hover:opacity-90 transition-opacity flex items-center justify-center gap-2 bg-gradient-to-r ${
                  activeTab === 'document' ? 'from-violet-500 to-indigo-600' :
                  activeTab === 'image' ? 'from-sky-500 to-blue-600' :
                  activeTab === 'audio' ? 'from-rose-500 to-pink-600' :
                  activeTab === 'video' ? 'from-amber-500 to-orange-600' :
                  'from-emerald-500 to-teal-600'
                }`}
              >
                {uploadState === 'uploading' ? (
                  <>
                    <Loader2 className="w-4 h-4 animate-spin" />
                    Uploading…
                  </>
                ) : (
                  <>
                    <Upload className="w-4 h-4" />
                    Add to My AI Knowledge Base
                  </>
                )}
              </button>
            </motion.div>
          )}
        </AnimatePresence>

        {/* Upload Result Banner */}
        <AnimatePresence>
          {uploadState === 'success' && (
            <motion.div
              initial={{ opacity: 0, y: -8 }}
              animate={{ opacity: 1, y: 0 }}
              exit={{ opacity: 0 }}
              className="flex items-start gap-2 p-3 rounded-panel bg-emerald-500/10 border border-emerald-500/25"
            >
              <CheckCircle2 className="w-4 h-4 text-emerald-400 flex-shrink-0 mt-0.5" />
              <p className="text-emerald-300 text-sm">{uploadMessage}</p>
            </motion.div>
          )}
          {uploadState === 'error' && (
            <motion.div
              initial={{ opacity: 0, y: -8 }}
              animate={{ opacity: 1, y: 0 }}
              exit={{ opacity: 0 }}
              className="flex items-start gap-2 p-3 rounded-panel bg-red-500/10 border border-red-500/25"
            >
              <AlertCircle className="w-4 h-4 text-red-400 flex-shrink-0 mt-0.5" />
              <p className="text-red-300 text-sm">{uploadMessage}</p>
            </motion.div>
          )}
        </AnimatePresence>
      </div>

      {/* Uploaded Evidence List */}
      <div>
        <div className="flex items-center justify-between mb-3">
          <h2 className="font-medium text-secondary text-xs uppercase tracking-wider flex items-center gap-2">
            <Layers className="w-3.5 h-3.5" />
            {isLoadingDocs ? 'Loading…' : `All Evidence (${allDocs.length})`}
          </h2>
          {allDocs.length > 0 && (
            <div className="flex gap-1">
              {(['document', 'image', 'audio', 'video', 'other'] as Modality[]).map(m => {
                const cnt = allDocs.filter(d => modalityFromDoc(d) === m).length;
                if (!cnt) return null;
                const c = MODALITY_COLORS[m];
                return (
                  <span key={m} className={`text-xs px-2 py-0.5 rounded-full ${c.badge}`}>
                    {MODALITY_ICONS[m]} {cnt}
                  </span>
                );
              })}
            </div>
          )}
        </div>

        {isLoadingDocs ? (
          <div className="space-y-2">
            {[1, 2].map(i => <div key={i} className="h-16 bg-surface rounded-panel animate-pulse border border-hairline" />)}
          </div>
        ) : allDocs.length === 0 ? (
          <div className="text-center py-12">
            <p className="text-tertiary text-sm">No study material uploaded yet.</p>
            <p className="text-zinc-600 text-xs mt-1">Upload your first document, audio, or video above.</p>
          </div>
        ) : (
          <div className="space-y-2">
            {allDocs.map((doc) => (
              <EvidenceRow
                key={doc.document_id}
                doc={doc}
                deletingId={deletingId}
                onDelete={handleDelete}
              />
            ))}
          </div>
        )}
      </div>

      <div className="h-16 md:h-4" />
    </div>
  );
};

// ---------------------------------------------------------------------------
// Evidence Row Component
// ---------------------------------------------------------------------------

const EvidenceRow: React.FC<{
  doc: UploadedDocument;
  deletingId: string | null;
  onDelete: (id: string) => void;
}> = ({ doc, deletingId, onDelete }) => {
  const [expanded, setExpanded] = useState(false);
  const modality = modalityFromDoc(doc);
  const colors = MODALITY_COLORS[modality];

  return (
    <motion.div layout className="rounded-panel bg-surface border border-hairline overflow-hidden">
      <div className="flex items-center gap-3 p-3.5">
        <span className="text-xl flex-shrink-0">{MODALITY_ICONS[modality]}</span>
        <div className="flex-1 min-w-0">
          <div className="font-medium text-white text-sm truncate">{doc.filename}</div>
          <div className="flex items-center gap-2 mt-0.5 flex-wrap">
            <span className={`text-xs px-1.5 py-0.5 rounded-md ${colors.badge}`}>{modality}</span>
            <span className="text-xs text-tertiary">{doc.file_size_kb.toFixed(1)} KB</span>
            {doc.subject && <span className="text-xs text-tertiary">· {doc.subject}</span>}
            {doc.duration_seconds && (
              <span className="text-xs text-tertiary flex items-center gap-0.5">
                <Clock className="w-3 h-3" />
                {formatDuration(doc.duration_seconds)}
              </span>
            )}
            {doc.chunk_count > 0 && (
              <span className="text-xs text-tertiary">· {doc.chunk_count} sections</span>
            )}
            {doc.transcript_confidence && (
              <span className="text-xs text-tertiary">
                · {Math.round(doc.transcript_confidence * 100)}% confidence
              </span>
            )}
          </div>
        </div>
        <div className="flex items-center gap-2 flex-shrink-0">
          <StatusBadge status={doc.status} />
          {/* Expand for playback */}
          {(modality === 'audio' || modality === 'video' || modality === 'image') && doc.status === 'ready' && (
            <button
              onClick={() => setExpanded(e => !e)}
              className="p-1.5 rounded-card text-tertiary hover:text-white hover:bg-slate-800 transition-all"
              title="Preview"
            >
              {expanded ? <Pause className="w-3.5 h-3.5" /> : <Play className="w-3.5 h-3.5" />}
            </button>
          )}
          <button
            onClick={() => onDelete(doc.document_id)}
            disabled={deletingId === doc.document_id}
            className="p-1.5 rounded-card text-tertiary hover:text-red-400 hover:bg-red-500/10 transition-all disabled:opacity-50"
            title="Delete"
          >
            {deletingId === doc.document_id
              ? <Loader2 className="w-4 h-4 animate-spin" />
              : <Trash2 className="w-4 h-4" />}
          </button>
        </div>
      </div>

      {/* Expanded playback preview */}
      <AnimatePresence>
        {expanded && (
          <motion.div
            initial={{ height: 0, opacity: 0 }}
            animate={{ height: 'auto', opacity: 1 }}
            exit={{ height: 0, opacity: 0 }}
            className="border-t border-white/8 px-4 py-3"
          >
            <InlinePlayer doc={doc} modality={modality} />
          </motion.div>
        )}
      </AnimatePresence>

      {/* Error message */}
      {doc.status === 'failed' && doc.error_message && (
        <div className="px-4 pb-3">
          <p className="text-xs text-red-400 bg-red-500/10 rounded-card p-2">{doc.error_message}</p>
        </div>
      )}
    </motion.div>
  );
};

// ---------------------------------------------------------------------------
// Inline Player for playback preview
// ---------------------------------------------------------------------------

const InlinePlayer: React.FC<{ doc: UploadedDocument; modality: Modality }> = ({ doc, modality }) => {
  const [previewUrl, setPreviewUrl] = useState<string | null>(null);
  const [previewError, setPreviewError] = useState<string | null>(null);

  useEffect(() => {
    let objectUrl: string | null = null;

    if (!['image', 'audio', 'video'].includes(modality) || doc.status !== 'ready') {
      return;
    }

    documentsApi.preview(doc.document_id)
      .then((blob) => {
        objectUrl = URL.createObjectURL(blob);
        setPreviewUrl(objectUrl);
        setPreviewError(null);
      })
      .catch((error) => {
        setPreviewError(
          error instanceof Error ? error.message : 'Unable to load preview.'
        );
      });

    return () => {
      if (objectUrl) {
        URL.revokeObjectURL(objectUrl);
      }
    };
  }, [doc.document_id, doc.status, modality]);

  if (previewError) {
    return (
      <div className="text-xs text-red-400 bg-red-500/10 rounded-panel p-3 text-center">
        {previewError}
      </div>
    );
  }

  if (!previewUrl) {
    return (
      <div className="text-xs text-tertiary bg-elevated rounded-panel p-3 text-center">
        Loading {modality} preview…
      </div>
    );
  }

  if (modality === 'image') {
    return (
      <div className="rounded-panel overflow-hidden bg-black/20 flex justify-center">
        <img
          src={previewUrl}
          alt={doc.filename}
          className="max-h-96 max-w-full object-contain"
        />
      </div>
    );
  }

  if (modality === 'video') {
    return (
      <div className="rounded-panel overflow-hidden bg-black">
        <video
          controls
          autoPlay
          playsInline
          src={previewUrl}
          className="w-full max-h-[500px]"
        >
          Your browser does not support video playback.
        </video>
      </div>
    );
  }

  return (
    <div className="rounded-panel bg-elevated p-4">
      <audio
        controls
        autoPlay
        src={previewUrl}
        className="w-full"
      >
        Your browser does not support audio playback.
      </audio>
    </div>
  );
};

// ---------------------------------------------------------------------------
// Status Badge
// ---------------------------------------------------------------------------

const StatusBadge: React.FC<{ status: UploadedDocument['status'] }> = ({ status }) => {
  const configs = {
    ready:      { icon: CheckCircle2, text: 'Ready',         color: 'text-emerald-400 bg-emerald-500/8 border-emerald-500/20' },
    processing: { icon: Loader2,     text: 'Processing…',   color: 'text-amber-400 bg-amber-500/8 border-amber-500/20'   },
    pending:    { icon: Loader2,     text: 'Queued',         color: 'text-secondary bg-elevated border-subtle'            },
    failed:     { icon: AlertCircle, text: 'Failed',         color: 'text-red-400 bg-red-500/8 border-red-500/20'         },
  };
  const { icon: Icon, text, color } = configs[status];
  return (
    <span className={`flex items-center gap-1 text-xs px-2 py-1 rounded-card font-medium border ${color}`}>
      <Icon className={`w-3 h-3 ${status === 'processing' || status === 'pending' ? 'animate-spin' : ''}`} />
      {text}
    </span>
  );
};