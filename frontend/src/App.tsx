import React, { useState } from 'react';
import { BrowserRouter, Routes, Route, Navigate } from 'react-router-dom';
import { StudentProvider, useStudent } from './contexts/StudentContext';
import { Sidebar } from './components/Sidebar';
import { CommandPalette } from './components/CommandPalette';
import { ToastProvider } from './components/Toast';
import { AuthPage } from './pages/AuthPage';
import { HomePage } from './pages/HomePage';
import { AskAIPage } from './pages/AskAIPage';
import { QuizPage } from './pages/QuizPage';
import { UploadPage } from './pages/UploadPage';
import { ProgressPage } from './pages/ProgressPage';
import { StudyPlanPage } from './pages/StudyPlanPage';
import { ProfilePage } from './pages/ProfilePage';

import { FloatingNav } from './components/FloatingNav';

// Loading spinner shown while auth state is being restored
const LoadingScreen: React.FC = () => (
  <div className="min-h-screen bg-app flex items-center justify-center">
    <div className="text-center">
      <div className="w-8 h-8 border-2 border-coral-500/30 border-t-coral-400 rounded-full animate-spin mx-auto mb-4" />
      <p className="text-secondary text-sm font-mono tracking-wider">INITIALIZING OS ENVIRONMENT…</p>
    </div>
  </div>
);

// Protected route: redirects to /auth if not logged in
const ProtectedRoute: React.FC<{ children: React.ReactNode }> = ({ children }) => {
  const { isAuthenticated, isLoading } = useStudent();
  if (isLoading) return <LoadingScreen />;
  if (!isAuthenticated) return <Navigate to="/auth" replace />;
  return <>{children}</>;
};

// Spatial layout wrapper: floating dock + command palette + Living Atmosphere background
const AppLayout: React.FC<{ children: React.ReactNode }> = ({ children }) => {
  const [isPaletteOpen, setIsPaletteOpen] = useState(false);
  const [pointerOffset, setPointerOffset] = useState({ x: 0, y: 0 });

  const handleMouseMove = (e: React.MouseEvent) => {
    const x = (e.clientX / window.innerWidth - 0.5) * 20;
    const y = (e.clientY / window.innerHeight - 0.5) * 20;
    setPointerOffset({ x, y });
  };

  return (
    <div
      onMouseMove={handleMouseMove}
      className="relative min-h-screen bg-[#050507] text-ivory overflow-x-hidden selection:bg-coral-500/30 selection:text-coral-200"
    >
      {/* ── LIVING ATMOSPHERE MULTI-LAYER BACKGROUND ──────────── */}

      {/* Layer 1: Deep Space Radial Gradient */}
      <div className="fixed inset-0 pointer-events-none bg-[radial-gradient(circle_at_50%_30%,#090a12_0%,#050507_90%)] z-0" />

      {/* Layer 2: Organic Light Clouds */}
      <div
        style={{ transform: `translate(${pointerOffset.x * 0.4}px, ${pointerOffset.y * 0.4}px)` }}
        className="fixed -top-40 -left-40 w-[600px] h-[600px] bg-gradient-to-br from-coral-500/15 via-amber-500/5 to-transparent rounded-full blur-[140px] pointer-events-none animate-organic-cloud-1 z-0"
      />
      <div
        style={{ transform: `translate(${pointerOffset.x * -0.3}px, ${pointerOffset.y * -0.3}px)` }}
        className="fixed -bottom-40 -right-40 w-[700px] h-[700px] bg-gradient-to-tl from-cyan-500/10 via-violet-500/5 to-transparent rounded-full blur-[160px] pointer-events-none animate-organic-cloud-2 z-0"
      />

      {/* Layer 3: Translucent Organic Mass partially visible at screen boundaries */}
      <div
        style={{ transform: `translate(${pointerOffset.x * 0.6}px, ${pointerOffset.y * 0.6}px)` }}
        className="fixed top-1/3 -right-48 w-96 h-[500px] rounded-[180px] bg-gradient-to-l from-white/[0.03] to-transparent border-l border-white/[0.05] backdrop-blur-3xl pointer-events-none z-0 transform -rotate-12"
      />
      <div
        style={{ transform: `translate(${pointerOffset.x * -0.5}px, ${pointerOffset.y * -0.5}px)` }}
        className="fixed bottom-10 -left-48 w-96 h-96 rounded-full bg-gradient-to-r from-coral-500/[0.02] to-transparent border-r border-white/[0.04] backdrop-blur-2xl pointer-events-none z-0"
      />

      {/* Layer 4: Moving Light Sweep */}
      <div className="fixed inset-0 pointer-events-none overflow-hidden z-0 opacity-20">
        <div className="w-1/2 h-full bg-gradient-to-r from-transparent via-coral-500/10 to-transparent animate-light-sweep" />
      </div>

      {/* Layer 5: Atmospheric Noise Grain Overlay */}
      <div className="fixed inset-0 pointer-events-none opacity-[0.025] bg-[radial-gradient(#fff_1px,transparent_1px)] [background-size:16px_16px] z-0" />

      {/* ── MAIN CONTENT & NAVIGATION ────────────────────────── */}
      <FloatingNav onOpenCommandPalette={() => setIsPaletteOpen(true)} />
      <CommandPalette isOpen={isPaletteOpen} onClose={() => setIsPaletteOpen(false)} />

      <main className="relative z-10 w-full min-h-screen md:pl-20">
        {children}
      </main>
    </div>
  );
};

const AppRoutes: React.FC = () => {
  const { isAuthenticated, isLoading } = useStudent();
  if (isLoading) return <LoadingScreen />;

  return (
    <Routes>
      {/* Auth routes */}
      <Route
        path="/auth"
        element={isAuthenticated ? <Navigate to="/dashboard" replace /> : <AuthPage />}
      />

      {/* Protected app routes */}
      <Route path="/dashboard" element={
        <ProtectedRoute>
          <AppLayout><HomePage /></AppLayout>
        </ProtectedRoute>
      } />
      <Route path="/ask" element={
        <ProtectedRoute>
          <AppLayout><AskAIPage /></AppLayout>
        </ProtectedRoute>
      } />
      <Route path="/quiz" element={
        <ProtectedRoute>
          <AppLayout><QuizPage /></AppLayout>
        </ProtectedRoute>
      } />
      <Route path="/upload" element={
        <ProtectedRoute>
          <AppLayout><UploadPage /></AppLayout>
        </ProtectedRoute>
      } />
      <Route path="/progress" element={
        <ProtectedRoute>
          <AppLayout><ProgressPage /></AppLayout>
        </ProtectedRoute>
      } />
      <Route path="/studyplan" element={
        <ProtectedRoute>
          <AppLayout><StudyPlanPage /></AppLayout>
        </ProtectedRoute>
      } />
      <Route path="/plan" element={
        <ProtectedRoute>
          <AppLayout><StudyPlanPage /></AppLayout>
        </ProtectedRoute>
      } />
      <Route path="/profile" element={
        <ProtectedRoute>
          <AppLayout><ProfilePage /></AppLayout>
        </ProtectedRoute>
      } />

      {/* Default redirect */}
      <Route path="/" element={<Navigate to={isAuthenticated ? '/dashboard' : '/auth'} replace />} />
      <Route path="*" element={<Navigate to="/" replace />} />
    </Routes>
  );
};

const App: React.FC = () => (
  <BrowserRouter>
    <StudentProvider>
      <ToastProvider>
        <AppRoutes />
      </ToastProvider>
    </StudentProvider>
  </BrowserRouter>
);

export default App;
