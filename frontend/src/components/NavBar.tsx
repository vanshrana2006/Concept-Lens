import React from 'react';
import { NavLink, useNavigate } from 'react-router-dom';
import { Brain, Home, MessageCircle, Trophy, FolderOpen, BookOpen, Map, UserCircle2 } from 'lucide-react';
import { useStudent } from '../contexts/StudentContext';

const AVATAR_KEY = 'conceptlens_avatar';

function getInitials(name: string): string {
  return name.split(' ').map(n => n[0]).join('').toUpperCase().slice(0, 2);
}

const NAV_ITEMS = [
  { to: '/dashboard', icon: Home, label: 'Home' },
  { to: '/ask', icon: MessageCircle, label: 'Ask AI' },
  { to: '/quiz', icon: Trophy, label: 'Practice' },
  { to: '/upload', icon: FolderOpen, label: 'My Notes' },
  { to: '/progress', icon: BookOpen, label: 'Progress' },
  { to: '/studyplan', icon: Map, label: 'Study Plan' },
];

export const NavBar: React.FC = () => {
  const { student } = useStudent();
  const navigate = useNavigate();
  const avatarUrl = localStorage.getItem(AVATAR_KEY);

  return (
    <>
      {/* ── Desktop top nav ─────────────────────────────────────────────── */}
      <header className="hidden md:flex w-full border-b border-zinc-800 bg-[#09090b]/95 backdrop-blur-glass sticky top-0 z-50">
        <div className="max-w-7xl mx-auto px-6 h-14 flex items-center justify-between w-full gap-8">
          {/* Brand */}
          <NavLink to="/dashboard" className="flex items-center gap-2.5 flex-shrink-0">
            <div className="w-7 h-7 rounded-lg bg-cyan-500 flex items-center justify-center">
              <Brain className="w-4 h-4 text-white" />
            </div>
            <span className="font-semibold text-white text-[15px] tracking-tight">ConceptLens</span>
          </NavLink>

          {/* Nav links */}
          <nav className="flex items-center gap-0.5 flex-1">
            {NAV_ITEMS.map(({ to, icon: Icon, label }) => (
              <NavLink
                key={to}
                to={to}
                className={({ isActive }) =>
                  `relative flex items-center gap-1.5 px-3 h-14 text-[13px] font-medium transition-colors ${
                    isActive
                      ? 'text-white after:absolute after:bottom-0 after:left-3 after:right-3 after:h-[2px] after:bg-cyan-500 after:rounded-full'
                      : 'text-zinc-400 hover:text-zinc-200'
                  }`
                }
              >
                <Icon className="w-3.5 h-3.5" />
                {label}
              </NavLink>
            ))}
          </nav>

          {/* Avatar → Profile */}
          <button
            onClick={() => navigate('/profile')}
            className="flex items-center gap-2.5 group flex-shrink-0"
            title="My Profile"
            aria-label="Open profile"
          >
            <div className="text-right hidden lg:block">
              <div className="text-[13px] font-medium text-zinc-300 group-hover:text-white transition-colors leading-tight">
                {student?.name}
              </div>
              <div className="text-xs text-zinc-500 leading-tight">{student?.email}</div>
            </div>
            <div className="w-8 h-8 rounded-lg overflow-hidden ring-1 ring-zinc-700 group-hover:ring-cyan-500/50 transition-all flex-shrink-0">
              {avatarUrl ? (
                <img src={avatarUrl} alt="Profile" className="w-full h-full object-cover" />
              ) : (
                <div className="w-full h-full bg-cyan-500 flex items-center justify-center">
                  <span className="text-xs font-bold text-white">
                    {student ? getInitials(student.name) : '?'}
                  </span>
                </div>
              )}
            </div>
          </button>
        </div>
      </header>

      {/* ── Mobile bottom nav ───────────────────────────────────────────── */}
      <nav className="md:hidden fixed bottom-0 left-0 right-0 z-50 bg-[#09090b]/97 backdrop-blur border-t border-zinc-800 safe-area-inset-bottom">
        <div className="flex items-center justify-around px-1 pt-1 pb-safe">
          {NAV_ITEMS.map(({ to, icon: Icon, label }) => (
            <NavLink
              key={to}
              to={to}
              className={({ isActive }) =>
                `flex flex-col items-center gap-0.5 px-2 py-2 rounded-xl min-w-0 transition-colors ${
                  isActive ? 'text-cyan-400' : 'text-zinc-500 hover:text-zinc-300'
                }`
              }
            >
              <Icon className="w-5 h-5 flex-shrink-0" />
              <span className="text-[10px] font-medium truncate">{label}</span>
            </NavLink>
          ))}

          {/* Profile tab */}
          <NavLink
            to="/profile"
            className={({ isActive }) =>
              `flex flex-col items-center gap-0.5 px-2 py-2 rounded-xl min-w-0 transition-colors ${
                isActive ? 'text-cyan-400' : 'text-zinc-500 hover:text-zinc-300'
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
            <span className="text-[10px] font-medium">Profile</span>
          </NavLink>
        </div>
      </nav>
    </>
  );
};
