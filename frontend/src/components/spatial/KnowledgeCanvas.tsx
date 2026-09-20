import React, { useState, useRef } from 'react';
import { Canvas, useFrame, useThree } from '@react-three/fiber';
import { OrbitControls, Html, Float } from '@react-three/drei';
import * as THREE from 'three';
import { motion, AnimatePresence } from 'framer-motion';
import { Sparkles, Trophy, MessageCircle, AlertCircle, ArrowRight, Layers, ExternalLink } from 'lucide-react';
import type { ConceptMastery } from '../../services/api';
import { HolographicSurface } from './HolographicSurface';
import { MagneticButton } from './MagneticButton';

interface SpatialNodeProps {
  concept: ConceptMastery;
  position: [number, number, number];
  isSelected: boolean;
  onSelect: (concept: ConceptMastery) => void;
}

const NodeRings: React.FC<{ color: string }> = ({ color }) => {
  const ringRef = useRef<THREE.Mesh>(null);
  useFrame((_, delta) => {
    if (ringRef.current) {
      ringRef.current.rotation.z += delta * 0.3;
      ringRef.current.rotation.x += delta * 0.15;
    }
  });

  return (
    <mesh ref={ringRef}>
      <torusGeometry args={[0.85, 0.015, 16, 64]} />
      <meshBasicMaterial color={color} transparent opacity={0.6} />
    </mesh>
  );
};

const BackgroundParticles: React.FC = () => {
  const pointsRef = useRef<THREE.Points>(null);
  const count = 120;
  const positions = React.useMemo(() => {
    const pos = new Float32Array(count * 3);
    for (let i = 0; i < count * 3; i += 3) {
      pos[i] = (Math.random() - 0.5) * 18;
      pos[i + 1] = (Math.random() - 0.5) * 18;
      pos[i + 2] = (Math.random() - 0.5) * 18;
    }
    return pos;
  }, []);

  useFrame((_, delta) => {
    if (pointsRef.current) {
      pointsRef.current.rotation.y += delta * 0.03;
    }
  });

  return (
    <points ref={pointsRef}>
      <bufferGeometry>
        <bufferAttribute
          attach="attributes-position"
          args={[positions, 3]}
        />
      </bufferGeometry>
      <pointsMaterial size={0.04} color="#00f0ff" transparent opacity={0.25} sizeAttenuation />
    </points>
  );
};

const CameraRig: React.FC<{ targetPos?: [number, number, number] }> = ({ targetPos }) => {
  const { camera } = useThree();
  useFrame((_, delta) => {
    if (targetPos) {
      const targetVec = new THREE.Vector3(targetPos[0], targetPos[1], targetPos[2] + 3.8);
      camera.position.lerp(targetVec, delta * 3);
    } else {
      const defaultVec = new THREE.Vector3(0, 0, 7.5);
      camera.position.lerp(defaultVec, delta * 2);
    }
  });
  return null;
};

const SpatialNode: React.FC<SpatialNodeProps> = ({ concept, position, isSelected, onSelect }) => {
  const meshRef = useRef<THREE.Mesh>(null);
  const [hovered, setHovered] = useState(false);

  const getSemanticColor = () => {
    switch (concept.status) {
      case 'strong':          return '#ccff00'; // Acid
      case 'needs_practice':  return '#ff5e36'; // Coral
      case 'needs_attention': return '#ef4444'; // Red
      default:                return '#00f0ff'; // Cyan
    }
  };

  useFrame((state, delta) => {
    if (meshRef.current) {
      meshRef.current.rotation.y += delta * 0.4;
      // Organic slow breathing pulse
      const time = state.clock.getElapsedTime();
      const breath = 1 + Math.sin(time * 2 + position[0]) * 0.04;
      meshRef.current.scale.set(scale * breath, scale * breath, scale * breath);
    }
  });

  const nodeColor = getSemanticColor();
  const scale = isSelected ? 1.4 : hovered ? 1.25 : 1.0;

  return (
    <Float speed={1.8} rotationIntensity={0.7} floatIntensity={0.7}>
      <group position={position}>
        <mesh
          ref={meshRef}
          onClick={(e) => { e.stopPropagation(); onSelect(concept); }}
          onPointerOver={(e) => { e.stopPropagation(); setHovered(true); document.body.style.cursor = 'pointer'; }}
          onPointerOut={() => { setHovered(false); document.body.style.cursor = 'auto'; }}
        >
          <sphereGeometry args={[0.58, 32, 32]} />
          <meshPhysicalMaterial
            color={nodeColor}
            emissive={nodeColor}
            emissiveIntensity={hovered || isSelected ? 0.9 : 0.4}
            roughness={0.1}
            metalness={0.3}
            transmission={0.5}
            thickness={0.6}
            wireframe={concept.status === 'needs_attention'}
          />
        </mesh>

        {(concept.status === 'strong' || isSelected) && <NodeRings color={nodeColor} />}

        {/* 3D Tooltip */}
        {(hovered || isSelected) && (
          <Html distanceFactor={11} position={[0, 1.0, 0]} center>
            <div className="bg-[#0b0c14]/95 backdrop-blur-xl border border-white/10 rounded-xl px-3.5 py-2 shadow-2xl pointer-events-none whitespace-nowrap">
              <div className="text-xs font-semibold text-ivory tracking-tight">{concept.concept_name}</div>
              <div className="text-[10px] text-silver/70 flex items-center gap-1.5 mt-0.5">
                <span>{concept.subject}</span>
                <span>·</span>
                <span style={{ color: nodeColor }} className="font-mono font-medium capitalize">
                  {Math.round(concept.mastery_score * 100)}% ({concept.status.replace('_', ' ')})
                </span>
              </div>
            </div>
          </Html>
        )}
      </group>
    </Float>
  );
};

interface KnowledgeCanvasProps {
  concepts: ConceptMastery[];
  onSelectConcept?: (concept: ConceptMastery) => void;
}

export const KnowledgeCanvas: React.FC<KnowledgeCanvasProps> = ({ concepts, onSelectConcept }) => {
  const [selectedConcept, setSelectedConcept] = useState<ConceptMastery | null>(null);
  const [viewMode, setViewMode] = useState<'3d' | '2d'>('3d');

  const handleNodeSelect = (c: ConceptMastery) => {
    setSelectedConcept(c);
    if (onSelectConcept) onSelectConcept(c);
  };

  if (!concepts || concepts.length === 0) {
    return (
      <HolographicSurface className="p-8 text-center my-6">
        <Sparkles className="w-8 h-8 text-coral-400 mx-auto mb-3" />
        <h3 className="text-base font-semibold text-ivory">No 3D Knowledge Field Data</h3>
        <p className="text-xs text-silver mt-1 max-w-sm mx-auto">
          Upload documents or take a diagnostic quiz to generate spatial concept nodes.
        </p>
      </HolographicSurface>
    );
  }

  // Calculate 3D orbit positioning
  const positions: [number, number, number][] = concepts.map((_, i) => {
    const angle = (i / concepts.length) * Math.PI * 2;
    const radius = 3.4 + (i % 2) * 0.9;
    const x = Math.cos(angle) * radius;
    const z = Math.sin(angle) * radius;
    const y = ((i % 3) - 1) * 1.1;
    return [x, y, z];
  });

  const selectedIndex = selectedConcept
    ? concepts.findIndex(c => c.concept_id === selectedConcept.concept_id)
    : -1;
  const selectedPos = selectedIndex >= 0 ? positions[selectedIndex] : undefined;

  return (
    <div className="relative rounded-2xl bg-[#090a10] border border-white/10 overflow-hidden my-6 shadow-[0_16px_48px_rgba(0,0,0,0.8)]">
      {/* Header controls */}
      <div className="flex items-center justify-between px-6 py-4 border-b border-white/5 bg-[#0d0e17]/80">
        <div className="flex items-center gap-3">
          <Sparkles className="w-4 h-4 text-cyan-400" />
          <span className="text-xs font-semibold text-ivory uppercase tracking-widest">Knowledge Spatial Canvas</span>
          <span className="text-[10px] text-coral-400 bg-coral-500/10 border border-coral-500/20 px-2 py-0.5 rounded-full font-mono">
            {concepts.length} Nodes
          </span>
        </div>

        <div className="flex items-center gap-1 p-0.5 bg-[#050507] rounded-lg border border-white/10">
          <button
            onClick={() => setViewMode('3d')}
            className={`px-3 py-1 rounded-md text-xs font-medium transition-all ${
              viewMode === '3d' ? 'bg-coral-500/20 text-coral-300 border border-coral-500/40' : 'text-silver hover:text-ivory'
            }`}
          >
            3D Field
          </button>
          <button
            onClick={() => setViewMode('2d')}
            className={`px-3 py-1 rounded-md text-xs font-medium transition-all ${
              viewMode === '2d' ? 'bg-white/10 text-ivory border border-white/10' : 'text-silver hover:text-ivory'
            }`}
          >
            2D Matrix
          </button>
        </div>
      </div>

      {/* Viewport */}
      {viewMode === '3d' ? (
        <div className="w-full h-[400px] relative bg-[#050507]">
          <Canvas camera={{ position: [0, 0, 7.5], fov: 50 }}>
            <ambientLight intensity={0.5} />
            <pointLight position={[10, 10, 10]} intensity={1.5} color="#ffffff" />
            <pointLight position={[-10, -10, -10]} color="#00f0ff" intensity={1.2} />
            <pointLight position={[0, 0, 5]} color="#ff5e36" intensity={0.8} />

            <BackgroundParticles />
            <CameraRig targetPos={selectedPos} />

            {concepts.map((concept, idx) => (
              <SpatialNode
                key={concept.concept_id}
                concept={concept}
                position={positions[idx]}
                isSelected={selectedConcept?.concept_id === concept.concept_id}
                onSelect={handleNodeSelect}
              />
            ))}

            <OrbitControls enableZoom={true} autoRotate={!selectedConcept} autoRotateSpeed={0.5} maxDistance={14} minDistance={3} />
          </Canvas>

          <div className="absolute bottom-4 left-6 text-[10px] text-silver/60 font-mono pointer-events-none">
            Click node to fly camera & open spatial concept actions
          </div>
        </div>
      ) : (
        <div className="p-6 grid grid-cols-1 sm:grid-cols-2 md:grid-cols-3 gap-3 bg-[#050507]">
          {concepts.map((concept) => (
            <button
              key={concept.concept_id}
              onClick={() => handleNodeSelect(concept)}
              className={`p-4 rounded-xl border text-left transition-all ${
                selectedConcept?.concept_id === concept.concept_id
                  ? 'border-coral-500/50 bg-coral-500/10'
                  : 'border-white/5 bg-[#0a0b10] hover:border-white/20'
              }`}
            >
              <div className="text-sm font-medium text-ivory">{concept.concept_name}</div>
              <div className="text-xs text-silver mt-1">{concept.subject} · {Math.round(concept.mastery_score * 100)}%</div>
            </button>
          ))}
        </div>
      )}

      {/* Selected Concept Spatial Action Drawer */}
      <AnimatePresence>
        {selectedConcept && (
          <motion.div
            initial={{ opacity: 0, height: 0 }}
            animate={{ opacity: 1, height: 'auto' }}
            exit={{ opacity: 0, height: 0 }}
            className="p-6 border-t border-white/10 bg-[#07080f]/95 backdrop-blur-xl flex flex-col md:flex-row items-start md:items-center justify-between gap-5"
          >
            <div>
              <div className="flex items-center gap-2 mb-1">
                <span className="text-[10px] font-mono uppercase tracking-widest text-coral-400">Selected Concept</span>
                <span className="text-base font-semibold text-ivory">{selectedConcept.concept_name}</span>
              </div>
              <p className="text-xs text-silver">
                {selectedConcept.subject} · Mastery Level: <span className="text-acid font-medium">{Math.round(selectedConcept.mastery_score * 100)}%</span>
              </p>
              {selectedConcept.active_misconception && (
                <p className="text-xs text-red-400 mt-1.5 flex items-center gap-1.5">
                  <AlertCircle className="w-3.5 h-3.5 flex-shrink-0" />
                  <span>Misconception: {selectedConcept.active_misconception}</span>
                </p>
              )}
            </div>

            <div className="flex items-center gap-3 flex-wrap">
              <MagneticButton
                onClick={() => (window.location.href = `/quiz?topic=${encodeURIComponent(selectedConcept.concept_name)}`)}
                variant="primary"
                className="px-5 py-2.5 text-xs font-semibold"
              >
                <Trophy className="w-3.5 h-3.5" />
                ENTER PRACTICE
              </MagneticButton>
              <MagneticButton
                onClick={() => (window.location.href = `/ask?topic=${encodeURIComponent(selectedConcept.concept_name)}`)}
                variant="glass"
                className="px-4 py-2.5 text-xs font-medium"
              >
                <MessageCircle className="w-3.5 h-3.5" />
                ASK AI
              </MagneticButton>
              <button
                onClick={() => setSelectedConcept(null)}
                className="px-3 py-2 text-xs text-silver hover:text-ivory font-mono"
              >
                Close
              </button>
            </div>
          </motion.div>
        )}
      </AnimatePresence>
    </div>
  );
};
