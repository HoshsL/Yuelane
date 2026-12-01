import { useEffect, useRef } from "react";
import { prefersReducedMotion } from "../../lib/motion";
import type { LearningData } from "./learning";

export function AbilityRadar({ skills, theme }: { skills: LearningData["skills"]; theme: "light" | "dark" }) {
  const canvas = useRef<HTMLCanvasElement>(null);
  const revealed = useRef(false);

  useEffect(() => {
    const node = canvas.current;
    const ctx = node?.getContext("2d");
    if (!node || !ctx || !skills.length) return;
    const palette = getComputedStyle(node);
    const color = (name: string) => palette.getPropertyValue(name).trim();
    const duration = Number.parseFloat(color("--yl-duration-slow"));
    let progress = revealed.current || prefersReducedMotion() ? 1 : 0;
    let frame = 0;
    let width = 0;
    let height = 0;

    function draw() {
      if (!ctx || !width || !height) return;
      const x = width / 2;
      const y = height / 2;
      const radius = Math.min(width * 0.235, height * 0.365);
      const point = (axis: number, scale: number) => {
        const angle = axis * (2 * Math.PI / skills.length) - Math.PI / 2;
        return [x + Math.cos(angle) * radius * scale, y + Math.sin(angle) * radius * scale] as const;
      };
      function polygon(values: number[]) {
        if (!ctx) return;
        ctx.beginPath();
        values.forEach((value, i) => {
          const [px, py] = point(i, value);
          if (i === 0) ctx.moveTo(px, py);
          else ctx.lineTo(px, py);
        });
        ctx.closePath();
      }

      ctx.clearRect(0, 0, width, height);
      ctx.lineWidth = 1;
      ctx.strokeStyle = color("--yl-chart-grid");
      for (const scale of [0.25, 0.5, 0.75, 1]) {
        polygon(skills.map(() => scale)); ctx.stroke();
      }
      for (let i = 0; i < skills.length; i++) {
        ctx.beginPath(); ctx.moveTo(x, y); ctx.lineTo(...point(i, 1)); ctx.stroke();
      }
      if (!progress) return;
      const values = skills.map(({ score }) => score / 100 * progress);
      polygon(values);
      ctx.fillStyle = color("--yl-chart-fill-top");
      ctx.fill();
      ctx.strokeStyle = color("--yl-chart-1");
      ctx.lineWidth = 1.5;
      ctx.stroke();
      ctx.fillStyle = color("--yl-chart-1");
      values.forEach((value, i) => {
        const [px, py] = point(i, value);
        ctx.beginPath(); ctx.arc(px, py, 2.5, 0, 2 * Math.PI); ctx.fill();
      });
    }

    function resize() {
      if (!node || !ctx) return;
      width = node.clientWidth;
      height = node.clientHeight;
      const ratio = window.devicePixelRatio || 1;
      node.width = Math.round(width * ratio);
      node.height = Math.round(height * ratio);
      ctx.setTransform(ratio, 0, 0, ratio, 0, 0);
      draw();
    }

    const observer = new ResizeObserver(resize);
    observer.observe(node);
    if (progress < 1) {
      const started = performance.now();
      function tick(now: number) {
        const fraction = Math.min(1, (now - started) / duration);
        progress = 1 - (1 - fraction) ** 3;
        draw();
        if (fraction < 1) frame = requestAnimationFrame(tick);
        else revealed.current = true;
      }
      frame = requestAnimationFrame(tick);
    }
    return () => { cancelAnimationFrame(frame); observer.disconnect(); };
  }, [skills, theme]);

  return <figure className="ability-radar">
    <canvas ref={canvas} aria-hidden="true" />
    <dl className="radar-axes" aria-label="各项能力得分，满分 100">
      {skills.map(({ label, score }) => <div key={label}><dt>{label}</dt><dd>{score}</dd></div>)}
    </dl>
  </figure>;
}
