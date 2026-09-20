import React from 'react';
import { NavLink, useNavigate } from 'react-router-dom';
import {
  Brain, Home, MessageCircle, Trophy, FolderOpen,
  BookOpen, Map, UserCircle2,
} from 'lucide-react';
import { useStudent } from '../contexts/StudentContext';

const AVATAR_KEY = 'conceptlens_avatar';

function getInitials(name: string): string {
  return name.split(' ').map(n => n[0]).join('').toUpperCase().slice(0, 2);
}

const NAV_ITEMS = [
  { to: '/dashboard', icon: Home,          label: 'Dashboard'  },
  { to: '/ask',       icon: MessageCircle, label: 'Ask AI'     },
  { to: '/quiz',      icon: Trophy,        label: 'Practice'   },
  { to: '/upload',    icon: FolderOpen,    label: 'My Notes'   },
  { to: '/progress',  icon: BookOpen,      label: 'Progress'   },
  { to: '/studyplan', icon: Map,           label: 'Study Plan' },
];

export const Sidebar: React.FC<{ onOpenPalette?: () => void }> = ({ onOpenPalette }) => {
  const { student } = useStudent();
  const navigate = useNavigate();
  const avatarUrl = localStorage.getItem(AVATAR_KEY);

  return (
    <>
      {/* ── Desktop left sidebar ──────────────────────────────────────── */}
      <aside className="hidden md:flex flex-col w-[240px] h-screen bg-surface border-r border-hairline fixed left-0 top-0 z-40">

        {/* Brand */}
        <div className="px-5 pt-6 pb-4">
          <NavLink
            to="/dashboard"
            className="flex items-center gap-2.5 group"
            aria-label="ConceptLens AI — Dashboard"
          >
            <div className="w-7 h-7 rounded-lg bg-indigo-500/90 shadow-[0_0_12px_rgba(99,102,241,0.3)] flex items-center justify-center flex-shrink-0 group-hover:bg-indigo-400 transition-colors">
              <Brain className="w-3.5 h-3.5 text-white" />
            </div>
            <div className="flex flex-col">
              <span className="font-semibold text-primary text-[14px] tracking-tight leading-none">ConceptLens</span>
              <span className="text-[9px] text-tertiary font-mono leading-none mt-1">v2.0 · AI Foundry</span>
            </div>
          </NavLink>
        </div>

        {/* Quick search shortcut button */}
        <div className="px-3 mb-3">
          <button
            onClick={() => onOpenPalette ? onOpenPalette() : navigate('/ask')}
            className="w-full flex items-center justify-between px-3 py-1.5 rounded-[8px] bg-elevated/70 border border-hairline hover:border-subtle hover:bg-elevated text-tertiary hover:text-secondary text-[12px] transition-all group"
          >
            <span className="flex items-center gap-2">
              <MessageCircle className="w-3.5 h-3.5 text-tertiary group-hover:text-indigo-400 transition-colors" />
              <span>Ask AI...</span>
            </span>
            <kbd className="px-1.5 py-0.5 text-[9px] font-mono text-tertiary bg-raised rounded border border-hairline">⌘K</kbd>
          </button>
        </div>

        <div className="h-px bg-hairline mx-4 mb-3" />

        {/* Navigation */}
        <nav className="flex-1 px-3 space-y-0.5 overflow-y-auto" role="navigation" aria-label="Main">
          {NAV_ITEMS.map(({ to, icon: Icon, label }) => (
            <NavLink
              key={to}
              to={to}
              className={({ isActive }) =>
                `group flex items-center gap-3 rounded-[8px] text-[13px] font-medium transition-all duration-150 relative ${
                  isActive
                    ? 'bg-indigo-500/[0.12] text-primary pl-[14px] pr-3 py-2.5 before:absolute before:left-0 before:top-2 before:bottom-2 before:w-[2px] before:bg-indigo-500 before:rounded-full'
                    : 'text-secondary hover:text-primary hover:bg-elevated px-3.5 py-2.5'
                }`
              }
            >
              <Icon className="w-4 h-4 flex-shrink-0" />
              {label}
            </NavLink>
          ))}
        </nav>

        {/* Spacer + divider */}
        <div className="h-px bg-hairline mx-4 mt-3 mb-3" />

        {/* Profile */}
        <div className="px-3 pb-5">
          <button
            onClick={() => navigate('/profile')}
            className="w-full flex items-center gap-3 px-3 py-2.5 rounded-[8px] hover:bg-elevated transition-colors group text-left"
            aria-label="Open profile settings"
          >
            <div className="w-7 h-7 rounded-[8px] overflow-hidden ring-1 ring-subtle flex-shrink-0">
              {avatarUrl ? (
                <img src={avatarUrl} alt="Profile" className="w-full h-full object-cover" />
              ) : (
                <div className="w-full h-full bg-indigo-500 flex items-center justify-center">
                  <span className="text-[10px] font-bold text-white leading-none">
                    {student ? getInitials(student.name) : '?'}
                  </span>
                </div>
              )}
            </div>
            <div className="flex-1 min-w-0">
              <div className="text-[12px] font-medium text-primary truncate leading-tight group-hover:text-white transition-colors">
                {student?.name ?? 'Account'}
              </div>
              <div className="text-[10px] text-tertiary truncate leading-tight mt-0.5">
                {student?.email ?? ''}
              </div>
            </div>
          </button>
        </div>
      </aside>

      {/* ── Mobile bottom navigation ──────────────────────────────────── */}
      <nav
        className="md:hidden fixed bottom-0 left-0 right-0 z-40 bg-surface/95 backdrop-blur-glass border-t border-hairline"
        role="navigation"
        aria-label="Mobile navigation"
      >
        <div className="flex items-center justify-around px-1 pt-1 pb-2">
          {NAV_ITEMS.map(({ to, icon: Icon, label }) => (
            <NavLink
              key={to}
              to={to}
              className={({ isActive }) =>
                `flex flex-col items-center gap-0.5 px-2 py-1.5 rounded-lg min-w-0 transition-colors ${
                  isActive ? 'text-indigo-400' : 'text-tertiary hover:text-secondary'
                }`
              }
            >
              <Icon className="w-5 h-5 flex-shrink-0" />
              <span className="text-[9px] font-medium truncate">{label}</span>
            </NavLink>
          ))}

          {/* Profile tab */}
          <NavLink
            to="/profile"
            className={({ isActive }) =>
              `flex flex-col items-center gap-0.5 px-2 py-1.5 rounded-lg min-w-0 transition-colors ${
                isActive ? 'text-indigo-400' : 'text-tertiary hover:text-secondary'
              }`
            }
          >
            {avatarUrl ? (
              <div className="w-5 h-5 rounded-full overflow-hidden">
                <img src={avatarUrl} alt="Me" className="w-full h-full object-cover" />
              </div>
            ) : (
              <UserCircle2 className="w-5 h-5 flex-shrink-0" />
            )}
            <span className="text-[9px] font-medium">Profile</span>
          </NavLink>
        </div>
      </nav>
    </>
  );
};
