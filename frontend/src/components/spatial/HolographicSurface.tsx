import React, { useRef, useState } from 'react';

interface HolographicSurfaceProps {
  children: React.ReactNode;
  className?: string;
  maxTilt?: number;
  glowColor?: string;
  onClick?: () => void;
}

export const HolographicSurface: React.FC<HolographicSurfaceProps> = ({
  children,
  className = '',
  maxTilt = 8,
  glowColor = 'rgba(255, 94, 54, 0.35)',
  onClick,
}) => {
  const surfaceRef = useRef<HTMLDivElement>(null);
  const [transformStyle, setTransformStyle] = useState('');
  const [glowStyle, setGlowStyle] = useState({ opacity: 0, x: '50%', y: '50%' });

  const handleMouseMove = (e: React.MouseEvent<HTMLDivElement>) => {
    const el = surfaceRef.current;
    if (!el) return;
    const rect = el.getBoundingClientRect();
    const x = e.clientX - rect.left;
    const y = e.clientY - rect.top;
    const centerX = rect.width / 2;
    const centerY = rect.height / 2;

    const rotateX = ((y - centerY) / centerY) * -maxTilt;
    const rotateY = ((x - centerX) / centerX) * maxTilt;

    setTransformStyle(`perspective(1000px) rotateX(${rotateX.toFixed(2)}deg) rotateY(${rotateY.toFixed(2)}deg) scale3d(1.015, 1.015, 1.015)`);
    setGlowStyle({ opacity: 1, x: `${x}px`, y: `${y}px` });
  };

  const handleMouseLeave = () => {
    setTransformStyle('perspective(1000px) rotateX(0deg) rotateY(0deg) scale3d(1, 1, 1)');
    setGlowStyle({ opacity: 0, x: '50%', y: '50%' });
  };

  return (
    <div
      ref={surfaceRef}
      onMouseMove={handleMouseMove}
      onMouseLeave={handleMouseLeave}
      onClick={onClick}
      style={{
        transform: transformStyle,
        transition: transformStyle ? 'transform 0.12s cubic-bezier(0.1, 0.9, 0.2, 1)' : 'transform 0.5s cubic-bezier(0.16, 1, 0.3, 1)',
        transformStyle: 'preserve-3d',
      }}
      className={`relative overflow-hidden rounded-2xl material-liquid-glass transition-colors ${className}`}
    >
      {/* Dynamic Cursor Spotlight Radial Glow & Refraction */}
      <div
        className="pointer-events-none absolute inset-0 transition-opacity duration-300 z-10"
        style={{
          opacity: glowStyle.opacity,
          background: `radial-gradient(450px circle at ${glowStyle.x} ${glowStyle.y}, ${glowColor}, transparent 70%)`,
        }}
      />
      {/* Edge Specular Line */}
      <div className="pointer-events-none absolute inset-0 rounded-2xl border border-white/10 z-10" />
      {/* Surface content */}
      <div className="relative z-20 h-full">{children}</div>
    </div>
  );
};
