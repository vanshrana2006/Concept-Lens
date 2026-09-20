import React, { useState } from 'react';
import { NavLink, useLocation } from 'react-router-dom';
import { motion, AnimatePresence } from 'framer-motion';
import { 
  Compass, 
  MessageSquare, 
  BrainCircuit, 
  FolderKanban, 
  Activity, 
  CalendarRange, 
  User, 
  Command, 
  Sparkles,
  LogOut
} from 'lucide-react';
import { useStudent } from '../contexts/StudentContext';

interface FloatingNavProps {
  onOpenCommandPalette: () => void;
}

const NAV_ITEMS = [
  { path: '/dashboard', label: 'Living Field', icon: Compass, badge: 'Home' },
  { path: '/ask', label: 'Research Chamber', icon: MessageSquare, badge: 'Ask AI' },
  { path: '/quiz', label: 'Focus Chamber', icon: BrainCircuit, badge: 'Practice' },
  { path: '/upload', label: 'Knowledge Vault', icon: FolderKanban, badge: 'Library' },
  { path: '/progress', label: 'Constellation', icon: Activity, badge: 'Progress' },
  { path: '/plan', label: 'Temporal Plan', icon: CalendarRange, badge: 'Study Plan' },
  { path: '/profile', label: 'System Core', icon: User, badge: 'Profile' },
];

export const FloatingNav: React.FC<FloatingNavProps> = ({ onOpenCommandPalette }) => {
  const [isExpanded, setIsExpanded] = useState(false);
  const location = useLocation();
  const { student, logout } = useStudent();

  return (
    <div className="fixed left-6 top-1/2 -translate-y-1/2 z-50 pointer-events-auto">
      <motion.div
        onMouseEnter={() => setIsExpanded(true)}
        onMouseLeave={() => setIsExpanded(false)}
        initial={{ opacity: 0, x: -20 }}
        animate={{ opacity: 1, x: 0 }}
        className="relative flex flex-col items-center py-4 px-2.5 rounded-full bg-[#07080d]/80 backdrop-blur-xl border border-white/10 shadow-[0_8px_32px_rgba(0,0,0,0.8),0_0_15px_rgba(255,94,54,0.08)] transition-all duration-300"
      >
        {/* Brand Orb */}
        <div className="relative mb-5 group cursor-pointer">
          <div className="w-10 h-10 rounded-full bg-gradient-to-br from-coral-500 via-coral-600 to-amber-600 p-[1px] flex items-center justify-center shadow-[0_0_15px_rgba(255,94,54,0.4)]">
            <div className="w-full h-full rounded-full bg-[#050507] flex items-center justify-center">
              <Sparkles className="w-4 h-4 text-coral-400 animate-pulse" />
            </div>
          </div>
          <div className="absolute left-14 top-1/2 -translate-y-1/2 px-3 py-1 rounded-md bg-[#0e0f17] border border-white/10 text-[11px] font-medium text-ivory whitespace-nowrap opacity-0 group-hover:opacity-100 transition-opacity pointer-events-none shadow-xl">
            ConceptLens <span className="text-coral-400 text-[9px] uppercase tracking-wider ml-1">OS</span>
          </div>
        </div>

        {/* Navigation Rail */}
        <div className="flex flex-col gap-3">
          {NAV_ITEMS.map((item) => {
            const Icon = item.icon;
            const isActive = location.pathname === item.path || (item.path === '/dashboard' && location.pathname === '/');

            return (
              <NavLink
                key={item.path}
                to={item.path}
                className={({ isActive: active }) => {
                  const currentActive = active || (item.path === '/dashboard' && location.pathname === '/');
                  return `relative flex items-center gap-3 p-2.5 rounded-full transition-all duration-200 group ${
                    currentActive
                      ? 'bg-coral-500/15 text-coral-400 shadow-[0_0_12px_rgba(255,94,54,0.3)] border border-coral-500/30'
                      : 'text-silver/70 hover:text-ivory hover:bg-white/5 border border-transparent'
                  }`;
                }}
              >
                <Icon className={`w-5 h-5 flex-shrink-0 ${isActive ? 'text-coral-400' : ''}`} />

                <AnimatePresence>
                  {isExpanded && (
                    <motion.span
                      initial={{ opacity: 0, width: 0 }}
                      animate={{ opacity: 1, width: 'auto' }}
                      exit={{ opacity: 0, width: 0 }}
                      className="text-xs font-medium whitespace-nowrap pr-2 overflow-hidden text-ivory"
                    >
                      {item.label}
                    </motion.span>
                  )}
                </AnimatePresence>

                {/* Hover Tooltip (when collapsed) */}
                {!isExpanded && (
                  <div className="absolute left-14 top-1/2 -translate-y-1/2 px-2.5 py-1 rounded-md bg-[#0e0f17] border border-white/10 text-[11px] text-ivory whitespace-nowrap opacity-0 group-hover:opacity-100 transition-opacity pointer-events-none shadow-xl z-50 flex items-center gap-1.5">
                    <span>{item.badge}</span>
                    <span className="text-[9px] text-silver/60">({item.label})</span>
                  </div>
                )}
              </NavLink>
            );
          })}
        </div>

        <div className="w-6 h-[1px] bg-white/10 my-4" />

        {/* Command Palette Trigger */}
        <button
          onClick={onOpenCommandPalette}
          className="p-2.5 rounded-full text-silver/70 hover:text-ivory hover:bg-white/5 transition-all group relative border border-transparent hover:border-white/10"
          title="Command Palette (Ctrl+K)"
        >
          <Command className="w-4 h-4" />
          {!isExpanded && (
            <div className="absolute left-14 top-1/2 -translate-y-1/2 px-2.5 py-1 rounded-md bg-[#0e0f17] border border-white/10 text-[11px] text-ivory whitespace-nowrap opacity-0 group-hover:opacity-100 transition-opacity pointer-events-none shadow-xl z-50 flex items-center gap-1.5">
              <span>Command Search</span>
              <kbd className="text-[9px] px-1 bg-white/10 rounded text-coral-300">⌘K</kbd>
            </div>
          )}
        </button>

        {/* User Status / Logout */}
        {student && (
          <button
            onClick={logout}
            className="p-2.5 rounded-full text-silver/50 hover:text-red-400 hover:bg-red-500/10 transition-all group relative mt-1"
            title="Log Out"
          >
            <LogOut className="w-4 h-4" />
            {!isExpanded && (
              <div className="absolute left-14 top-1/2 -translate-y-1/2 px-2.5 py-1 rounded-md bg-[#0e0f17] border border-red-500/20 text-[11px] text-red-300 whitespace-nowrap opacity-0 group-hover:opacity-100 transition-opacity pointer-events-none shadow-xl z-50">
                Log Out ({student.name})
              </div>
            )}
          </button>
        )}
      </motion.div>
    </div>
  );
};
