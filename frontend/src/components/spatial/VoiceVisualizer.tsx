import React, { useEffect, useRef } from 'react';

interface VoiceVisualizerProps {
  isActive?: boolean;
  className?: string;
}

export const VoiceVisualizer: React.FC<VoiceVisualizerProps> = ({ isActive = false, className = '' }) => {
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
        { color: 'rgba(99, 102, 241, 0.75)', freq: 0.04, amp: isActive ? 18 : 4, speed: 0.08 },
        { color: 'rgba(6, 182, 212, 0.60)',  freq: 0.03, amp: isActive ? 14 : 3, speed: -0.06 },
        { color: 'rgba(139, 92, 246, 0.50)', freq: 0.05, amp: isActive ? 16 : 4, speed: 0.04 },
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
      className={`w-full h-12 rounded-lg bg-surface/50 border border-hairline ${className}`}
    />
  );
};
