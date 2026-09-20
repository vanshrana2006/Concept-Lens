import React, { useEffect, useState, useRef } from 'react';
import { useNavigate } from 'react-router-dom';
import { motion, AnimatePresence } from 'framer-motion';
import { Canvas, useFrame } from '@react-three/fiber';
import { Float } from '@react-three/drei';
import * as THREE from 'three';
import {
  Search, MessageCircle, Trophy, FolderOpen, BookOpen,
  Map, User, Home, ArrowRight, Zap, Command
} from 'lucide-react';

interface CommandPaletteProps {
  isOpen: boolean;
  onClose: () => void;
}

const COMMAND_ITEMS = [
  { id: 'dashboard', label: 'Living Knowledge Field', icon: Home, to: '/dashboard', sub: 'Main 3D spatial landscape & focus targets', category: 'NAVIGATION' },
  { id: 'ask',       label: 'Research Chamber (Ask AI)', icon: MessageCircle, to: '/ask', sub: 'Grounded RAG synthesis & evidence inspector', category: 'NAVIGATION' },
  { id: 'quiz',      label: 'Focus Chamber (Practice)', icon: Trophy, to: '/quiz', sub: 'MCQ questions & 3D flashcard deck', category: 'NAVIGATION' },
  { id: 'notes',     label: 'Knowledge Vault (Uploads)', icon: FolderOpen, to: '/upload', sub: 'Document, audio & video indexing', category: 'NAVIGATION' },
  { id: 'progress',  label: 'Mastery Landscape', icon: BookOpen, to: '/progress', sub: 'Spatial topic graph & 2D matrix', category: 'NAVIGATION' },
  { id: 'studyplan', label: 'Temporal Path (Plan)', icon: Map, to: '/plan', sub: 'Personalized learning schedule', category: 'NAVIGATION' },
  { id: 'profile',   label: 'System Core (Profile)', icon: User, to: '/profile', sub: 'Student identity & Azure pipeline status', category: 'NAVIGATION' },
];

/* Organic Liquid-Crystal Nucleus 3D Object */
const OrganicLiquidNucleus: React.FC<{ state: 'idle' | 'typing' | 'searching' }> = ({ state }) => {
  const meshRef = useRef<THREE.Mesh>(null);
  const innerRef = useRef<THREE.Mesh>(null);
  const ringRef = useRef<THREE.Mesh>(null);

  useFrame((clockState, delta) => {
    const time = clockState.clock.getElapsedTime();
    const speed = state === 'typing' ? 1.8 : state === 'searching' ? 2.5 : 0.8;

    if (meshRef.current) {
      meshRef.current.rotation.y += delta * speed * 0.5;
      meshRef.current.rotation.z += delta * speed * 0.3;
      // Organic deformation pulse
      const scalePulse = 1 + Math.sin(time * 3) * 0.05;
      meshRef.current.scale.set(scalePulse, scalePulse * 1.08, scalePulse * 0.95);
    }
    if (innerRef.current) {
      innerRef.current.rotation.x -= delta * speed * 0.7;
    }
    if (ringRef.current) {
      ringRef.current.rotation.z += delta * speed * 0.6;
    }
  });

  const color = state === 'typing' ? '#ff5e36' : state === 'searching' ? '#00f0ff' : '#ccff00';

  return (
    <Float speed={2.2} rotationIntensity={0.9} floatIntensity={0.8}>
      <group>
        {/* Outer Organic Translucent Glass Shell */}
        <mesh ref={meshRef}>
          <dodecahedronGeometry args={[1.35, 1]} />
          <meshPhysicalMaterial
            color={color}
            emissive={color}
            emissiveIntensity={state === 'idle' ? 0.35 : 0.85}
            roughness={0.1}
            metalness={0.2}
            transmission={0.65}
            thickness={0.8}
            wireframe={state === 'typing'}
          />
        </mesh>

        {/* Inner Glowing Core Nucleus */}
        <mesh ref={innerRef}>
          <icosahedronGeometry args={[0.7, 1]} />
          <meshStandardMaterial
            color="#ffffff"
            emissive={color}
            emissiveIntensity={1.2}
            roughness={0.2}
          />
        </mesh>

        {/* Orbital Ring */}
        <mesh ref={ringRef}>
          <torusGeometry args={[2.0, 0.02, 16, 64]} />
          <meshBasicMaterial color={color} transparent opacity={0.4} />
        </mesh>
      </group>
    </Float>
  );
};

export const CommandPalette: React.FC<CommandPaletteProps> = ({ isOpen, onClose }) => {
  const [query, setQuery] = useState('');
  const [selectedIndex, setSelectedIndex] = useState(0);
  const navigate = useNavigate();
  const inputRef = useRef<HTMLInputElement>(null);

  const filteredItems = COMMAND_ITEMS.filter(item =>
    item.label.toLowerCase().includes(query.toLowerCase()) ||
    item.sub.toLowerCase().includes(query.toLowerCase()) ||
    item.category.toLowerCase().includes(query.toLowerCase())
  );

  useEffect(() => {
    setSelectedIndex(0);
  }, [query]);

  useEffect(() => {
    const handleKeyDown = (e: KeyboardEvent) => {
      if ((e.metaKey || e.ctrlKey) && e.key.toLowerCase() === 'k') {
        e.preventDefault();
        if (isOpen) onClose();
        else setQuery('');
      }
      if (!isOpen) return;

      if (e.key === 'Escape') {
        onClose();
      } else if (e.key === 'ArrowDown') {
        e.preventDefault();
        setSelectedIndex(prev => (prev + 1) % (filteredItems.length || 1));
      } else if (e.key === 'ArrowUp') {
        e.preventDefault();
        setSelectedIndex(prev => (prev - 1 + filteredItems.length) % (filteredItems.length || 1));
      } else if (e.key === 'Enter' && filteredItems[selectedIndex]) {
        e.preventDefault();
        navigate(filteredItems[selectedIndex].to);
        onClose();
      }
    };

    window.addEventListener('keydown', handleKeyDown);
    return () => window.removeEventListener('keydown', handleKeyDown);
  }, [isOpen, onClose, filteredItems, selectedIndex, navigate]);

  if (!isOpen) return null;

  const coreState = query.length > 0 ? (filteredItems.length > 0 ? 'searching' : 'typing') : 'idle';

  return (
    <AnimatePresence>
      <div
        className="fixed inset-0 z-50 flex items-center justify-center p-6 bg-[#030305]/90 backdrop-blur-2xl"
        onClick={onClose}
      >
        <motion.div
          initial={{ opacity: 0, scale: 0.9, y: 20 }}
          animate={{ opacity: 1, scale: 1, y: 0 }}
          exit={{ opacity: 0, scale: 0.9, y: 20 }}
          transition={{ duration: 0.25, ease: [0.16, 1, 0.3, 1] }}
          onClick={(e) => e.stopPropagation()}
          className="relative w-full max-w-2xl material-light-membrane rounded-3xl shadow-[0_32px_96px_rgba(0,0,0,0.95)] overflow-hidden flex flex-col font-mono"
        >
          {/* 3D Liquid Nucleus Canvas Header */}
          <div className="h-48 w-full relative bg-gradient-to-b from-[#0e0f18]/80 to-transparent flex items-center justify-center border-b border-white/10">
            <Canvas camera={{ position: [0, 0, 4.8], fov: 45 }}>
              <ambientLight intensity={0.5} />
              <pointLight position={[5, 5, 5]} intensity={1.8} color="#ff5e36" />
              <pointLight position={[-5, -5, -5]} intensity={1.5} color="#00f0ff" />
              <OrganicLiquidNucleus state={coreState} />
            </Canvas>

            <div className="absolute top-4 left-6 text-[10px] tracking-[0.25em] text-coral-400 uppercase flex items-center gap-2 font-bold">
              <Command className="w-3.5 h-3.5" />
              COMMAND DIMENSION // NUCLEUS CORE
            </div>

            <div className="absolute top-4 right-6">
              <kbd className="text-[10px] bg-white/10 px-2 py-1 rounded text-silver border border-white/10">ESC</kbd>
            </div>
          </div>

          {/* Portal Input Surface */}
          <div className="px-8 py-5 border-b border-white/10 bg-[#050507]/80">
            <div className="text-[10px] uppercase tracking-[0.2em] text-silver/60 mb-1">PROMPT COMMAND</div>
            <div className="flex items-center gap-3">
              <Search className="w-5 h-5 text-coral-400 flex-shrink-0" />
              <input
                ref={inputRef}
                type="text"
                value={query}
                onChange={(e) => setQuery(e.target.value)}
                placeholder="WHAT DO YOU NEED?"
                className="w-full bg-transparent text-ivory text-lg font-extrabold placeholder:text-silver/30 focus:outline-none tracking-wider"
                autoFocus
              />
            </div>
          </div>

          {/* Spatial 3D Depth Results */}
          <div className="max-h-80 overflow-y-auto p-4 space-y-2 bg-[#050507]/60">
            {filteredItems.length === 0 ? (
              <div className="py-12 text-center text-xs text-silver/50">
                NO SPATIAL MATCHES FOUND FOR "{query.toUpperCase()}"
              </div>
            ) : (
              filteredItems.map((item, index) => {
                const Icon = item.icon;
                const isFocused = index === selectedIndex;

                return (
                  <motion.button
                    key={item.id}
                    onClick={() => {
                      navigate(item.to);
                      onClose();
                    }}
                    onMouseEnter={() => setSelectedIndex(index)}
                    animate={{
                      scale: isFocused ? 1.02 : 0.98,
                      z: isFocused ? 20 : 0,
                      x: isFocused ? 8 : 0,
                      opacity: isFocused ? 1 : 0.7,
                    }}
                    transition={{ duration: 0.15 }}
                    className={`w-full flex items-center gap-4 px-5 py-4 rounded-2xl text-left transition-all ${
                      isFocused
                        ? 'material-liquid-glass text-ivory border-coral-500/50 shadow-2xl'
                        : 'bg-[#090a10]/80 border border-white/5 text-silver'
                    }`}
                  >
                    <div className={`w-10 h-10 rounded-xl border flex items-center justify-center flex-shrink-0 ${
                      isFocused ? 'bg-coral-500 text-ivory border-coral-400 shadow-[0_0_15px_rgba(255,94,54,0.4)]' : 'bg-white/5 border-white/10 text-silver'
                    }`}>
                      <Icon className="w-4 h-4" />
                    </div>

                    <div className="flex-1 min-w-0">
                      <div className="text-sm font-bold tracking-tight text-ivory flex items-center gap-2">
                        {item.label}
                        <span className="text-[9px] px-2 py-0.5 rounded bg-white/10 text-silver/70">
                          {item.category}
                        </span>
                      </div>
                      <div className="text-xs text-silver/60 truncate mt-0.5">{item.sub}</div>
                    </div>

                    <ArrowRight className={`w-4 h-4 flex-shrink-0 transition-opacity ${isFocused ? 'text-coral-400 opacity-100' : 'opacity-0'}`} />
                  </motion.button>
                );
              })
            )}
          </div>

          {/* Footer controls */}
          <div className="px-6 py-3 bg-[#07080f] border-t border-white/10 flex items-center justify-between text-[11px] text-silver/60">
            <span className="flex items-center gap-2">
              <Zap className="w-3.5 h-3.5 text-coral-400" />
              NAVIGATE WITH ↑ ↓ KEYS · ENTER TO SELECT
            </span>
            <span className="text-coral-400 font-bold">⌘K SPATIAL CORE</span>
          </div>
        </motion.div>
      </div>
    </AnimatePresence>
  );
};
