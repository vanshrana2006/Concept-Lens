import React from 'react';
import { motion } from 'framer-motion';

export type AICoreState = 'idle' | 'listening' | 'thinking' | 'retrieving' | 'generating' | 'speaking' | 'error';

interface AICoreProps {
  state?: AICoreState;
  size?: 'sm' | 'md' | 'lg';
  className?: string;
}

export const AICore: React.FC<AICoreProps> = ({ state = 'idle', size = 'md', className = '' }) => {
  const sizePx = size === 'sm' ? 24 : size === 'lg' ? 48 : 36;
  const orbPx  = size === 'sm' ? 10 : size === 'lg' ? 20 : 14;

  const getColor = () => {
    switch (state) {
      case 'listening':  return 'from-cyan-400 to-indigo-500 shadow-[0_0_15px_rgba(6,182,212,0.5)]';
      case 'thinking':   return 'from-violet-500 to-indigo-500 shadow-[0_0_15px_rgba(139,92,246,0.5)]';
      case 'retrieving': return 'from-emerald-400 to-cyan-500 shadow-[0_0_15px_rgba(16,185,129,0.5)]';
      case 'generating': return 'from-indigo-400 to-purple-500 shadow-[0_0_15px_rgba(99,102,241,0.5)]';
      case 'speaking':   return 'from-cyan-400 to-emerald-400 shadow-[0_0_15px_rgba(52,211,153,0.5)]';
      case 'error':      return 'from-red-500 to-rose-600 shadow-[0_0_15px_rgba(239,68,68,0.5)]';
      default:           return 'from-indigo-500 to-violet-600 shadow-[0_0_10px_rgba(99,102,241,0.3)]';
    }
  };

  const getStatusText = () => {
    switch (state) {
      case 'listening':  return 'Listening…';
      case 'thinking':   return 'Thinking…';
      case 'retrieving': return 'Retrieving notes…';
      case 'generating': return 'Synthesizing…';
      case 'speaking':   return 'Speaking…';
      case 'error':      return 'Attention required';
      default:           return 'Ready';
    }
  };

  return (
    <div className={`inline-flex items-center gap-2 ${className}`}>
      <div
        style={{ width: sizePx, height: sizePx }}
        className="relative flex items-center justify-center flex-shrink-0"
      >
        {/* Orbital Ring */}
        <motion.div
          animate={{ rotate: state === 'thinking' || state === 'retrieving' ? 360 : 0 }}
          transition={{
            repeat: state === 'thinking' || state === 'retrieving' ? Infinity : 0,
            duration: 2.5,
            ease: 'linear',
          }}
          className="absolute inset-0 rounded-full border border-indigo-500/30 border-t-indigo-400"
        />

        {/* Inner Core */}
        <motion.div
          animate={
            state === 'idle'
              ? { scale: [1, 1.15, 1], opacity: [0.8, 1, 0.8] }
              : state === 'generating' || state === 'retrieving'
                ? { scale: [0.9, 1.25, 0.9], opacity: [0.7, 1, 0.7] }
                : { scale: 1, opacity: 1 }
          }
          transition={{ repeat: Infinity, duration: state === 'idle' ? 3 : 1.2, ease: 'easeInOut' }}
          style={{ width: orbPx, height: orbPx }}
          className={`rounded-full bg-gradient-to-tr ${getColor()} transition-all duration-300`}
        />
      </div>

      <span className="text-[11px] font-mono text-tertiary uppercase tracking-wider">
        {getStatusText()}
      </span>
    </div>
  );
};
