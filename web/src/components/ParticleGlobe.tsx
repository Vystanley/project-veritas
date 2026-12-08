import { useEffect, useRef } from "react";

interface Props {
  /** Spin faster and sweep a bright scan band over the sphere. */
  scanning?: boolean;
  className?: string;
}

interface Point {
  x: number;
  y: number;
  z: number;
  /** 0 = sphere surface, 1 = orbit ring, 2 = loose dust. */
  kind: 0 | 1 | 2;
}

const SPHERE_POINTS = 900;
const TILT = 0.38; // radians, so the poles lean towards the viewer

/** Evenly spread points over a unit sphere (Fibonacci lattice). */
function sphere(n: number): Point[] {
  const golden = Math.PI * (3 - Math.sqrt(5));
  return Array.from({ length: n }, (_, i) => {
    const y = 1 - (i / (n - 1)) * 2;
    const r = Math.sqrt(1 - y * y);
    const a = i * golden;
    return { x: Math.cos(a) * r, y, z: Math.sin(a) * r, kind: 0 };
  });
}

/** A flat ring of points around the equator, slightly scattered. */
function ring(n: number, radius: number, spread: number, rand: () => number): Point[] {
  return Array.from({ length: n }, (_, i) => {
    const a = (i / n) * Math.PI * 2;
    const r = radius + (rand() - 0.5) * spread;
    return { x: Math.cos(a) * r, y: (rand() - 0.5) * spread * 0.4, z: Math.sin(a) * r, kind: 1 };
  });
}

function dust(n: number, rand: () => number): Point[] {
  return Array.from({ length: n }, () => {
    const a = rand() * Math.PI * 2;
    const b = Math.acos(2 * rand() - 1);
    const r = 1.12 + rand() * 0.2;
    return { x: r * Math.sin(b) * Math.cos(a), y: r * Math.cos(b), z: r * Math.sin(b) * Math.sin(a), kind: 2 };
  });
}

/** Small deterministic PRNG so the globe looks the same on every load. */
function mulberry32(seed: number) {
  return () => {
    seed |= 0;
    seed = (seed + 0x6d2b79f5) | 0;
    let t = Math.imul(seed ^ (seed >>> 15), 1 | seed);
    t = (t + Math.imul(t ^ (t >>> 7), 61 | t)) ^ t;
    return ((t ^ (t >>> 14)) >>> 0) / 4294967296;
  };
}

function readRgb(name: string): [number, number, number] {
  const raw = getComputedStyle(document.documentElement).getPropertyValue(name).trim();
  const [r = 0, g = 0, b = 0] = raw.split(/\s+/).map(Number);
  return [r, g, b];
}

/**
 * Rotating point-cloud globe drawn on a canvas. Decorative only. Colours come
 * from the theme tokens, it pauses when off screen or in a background tab, and
 * it draws a single still frame for visitors who prefer reduced motion.
 */
export function ParticleGlobe({ scanning = false, className = "" }: Props) {
  const canvasRef = useRef<HTMLCanvasElement>(null);
  const scanningRef = useRef(scanning);
  scanningRef.current = scanning;

  useEffect(() => {
    const canvas = canvasRef.current;
    const ctx = canvas?.getContext("2d");
    if (!canvas || !ctx) return;

    const rand = mulberry32(7);
    const points = [...sphere(SPHERE_POINTS), ...ring(280, 1.26, 0.1, rand), ...dust(120, rand)];
    const reduceMotion = window.matchMedia("(prefers-reduced-motion: reduce)");
    const darkScheme = window.matchMedia("(prefers-color-scheme: dark)");

    let a1 = readRgb("--accent");
    let a2 = readRgb("--accent-2");
    let dark = darkScheme.matches;
    let size = 0;
    let dpr = 1;
    let angle = 0.6;
    let last = performance.now();
    let frame = 0;
    let visible = true;

    function resize() {
      if (!canvas) return;
      dpr = Math.min(window.devicePixelRatio || 1, 2);
      size = canvas.clientWidth;
      canvas.width = Math.round(size * dpr);
      canvas.height = Math.round(size * dpr);
    }

    function draw(now: number) {
      if (!ctx) return;
      const dt = Math.min((now - last) / 1000, 0.05);
      last = now;
      const scan = scanningRef.current;
      angle += dt * (scan ? 0.9 : 0.22);

      const w = size * dpr;
      const c = w / 2;
      const R = w * 0.36;
      // The scan band glides from pole to pole while a check runs.
      const band = scan ? Math.sin(now / 900) * 0.95 : 2;

      ctx.clearRect(0, 0, w, w);
      ctx.globalCompositeOperation = dark ? "lighter" : "source-over";

      const cosA = Math.cos(angle);
      const sinA = Math.sin(angle);
      const ringA = -angle * 0.6;
      const cosR = Math.cos(ringA);
      const sinR = Math.sin(ringA);
      const cosT = Math.cos(TILT);
      const sinT = Math.sin(TILT);

      for (const p of points) {
        // Spin around Y (the ring counter-rotates), then tilt around X.
        const ca = p.kind === 1 ? cosR : cosA;
        const sa = p.kind === 1 ? sinR : sinA;
        const x = p.x * ca - p.z * sa;
        const z0 = p.x * sa + p.z * ca;
        const y = p.y * cosT - z0 * sinT;
        const z = p.y * sinT + z0 * cosT;

        const depth = (z + 1.7) / 3.4; // 0 back … 1 front
        const persp = 1 + z * 0.12;
        const px = c + x * R * persp;
        const py = c + y * R * persp;

        const hit = p.kind === 0 && Math.abs(p.y - band) < 0.05;
        const t = (p.y + 1) / 2;
        const r = a1[0] + (a2[0] - a1[0]) * t;
        const g = a1[1] + (a2[1] - a1[1]) * t;
        const b = a1[2] + (a2[2] - a1[2]) * t;

        let alpha = p.kind === 2 ? 0.3 : 0.18 + depth * 0.82;
        if (p.kind === 1) alpha *= 0.7;
        if (hit) alpha = 1;
        const s = (hit ? 2.2 : p.kind === 2 ? 1 : 0.8 + depth * 1.3) * dpr;

        ctx.fillStyle = `rgba(${r | 0},${g | 0},${b | 0},${alpha})`;
        ctx.fillRect(px - s / 2, py - s / 2, s, s);
      }

      if (!reduceMotion.matches && visible) frame = requestAnimationFrame(draw);
    }

    function start() {
      cancelAnimationFrame(frame);
      last = performance.now();
      frame = requestAnimationFrame(draw);
    }

    function onTheme() {
      a1 = readRgb("--accent");
      a2 = readRgb("--accent-2");
      dark = darkScheme.matches;
      start();
    }

    const ro = new ResizeObserver(() => {
      resize();
      start();
    });
    ro.observe(canvas);

    const io = new IntersectionObserver(([entry]) => {
      visible = Boolean(entry?.isIntersecting) && !document.hidden;
      if (visible) start();
    });
    io.observe(canvas);

    function onVisibility() {
      visible = !document.hidden;
      if (visible) start();
    }
    document.addEventListener("visibilitychange", onVisibility);
    darkScheme.addEventListener("change", onTheme);
    reduceMotion.addEventListener("change", start);

    return () => {
      cancelAnimationFrame(frame);
      ro.disconnect();
      io.disconnect();
      document.removeEventListener("visibilitychange", onVisibility);
      darkScheme.removeEventListener("change", onTheme);
      reduceMotion.removeEventListener("change", start);
    };
  }, []);

  return <canvas ref={canvasRef} aria-hidden="true" className={`block h-full w-full ${className}`} />;
}
