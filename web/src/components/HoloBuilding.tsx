import { useEffect, useRef } from "react";

interface Props {
  /** Spin faster and sweep a bright scan plane up the building. */
  scanning?: boolean;
  className?: string;
}

/** A point in model space (y up) plus how it should be drawn. */
interface Point {
  x: number;
  y: number;
  z: number;
  /** 0 = building, 1 = floor rings, 2 = loose dust. */
  kind: 0 | 1 | 2;
}

type Vec = [number, number, number];

const STEP = 0.028; // spacing between points along a line
const TILT = 0.34; // radians: look down at the model slightly

function line(out: Point[], a: Vec, b: Vec, step = STEP) {
  const len = Math.hypot(b[0] - a[0], b[1] - a[1], b[2] - a[2]);
  const n = Math.max(1, Math.round(len / step));
  for (let i = 0; i <= n; i++) {
    const t = i / n;
    out.push({ x: a[0] + (b[0] - a[0]) * t, y: a[1] + (b[1] - a[1]) * t, z: a[2] + (b[2] - a[2]) * t, kind: 0 });
  }
}

function circle(out: Point[], r: number, y: number, kind: 0 | 1 = 0, step = STEP) {
  const n = Math.max(12, Math.round((2 * Math.PI * r) / step));
  for (let i = 0; i < n; i++) {
    const a = (i / n) * Math.PI * 2;
    out.push({ x: Math.cos(a) * r, y, z: Math.sin(a) * r, kind });
  }
}

/** Wireframe box: 12 edges plus horizontal "floor" lines on every face. */
function box(out: Point[], x0: number, x1: number, y0: number, y1: number, z0: number, z1: number, floors = 0) {
  const ys = [y0, y1];
  for (let i = 1; i <= floors; i++) ys.push(y0 + ((y1 - y0) * i) / (floors + 1));
  for (const y of ys) {
    line(out, [x0, y, z0], [x1, y, z0]);
    line(out, [x0, y, z1], [x1, y, z1]);
    line(out, [x0, y, z0], [x0, y, z1]);
    line(out, [x1, y, z0], [x1, y, z1]);
  }
  for (const x of [x0, x1]) for (const z of [z0, z1]) line(out, [x, y0, z], [x, y1, z]);
}

/** Row of columns along the front (+z) face of a block. */
function colonnade(out: Point[], x0: number, x1: number, y0: number, y1: number, z: number, count: number) {
  for (let i = 0; i < count; i++) {
    const x = x0 + ((x1 - x0) * i) / (count - 1);
    line(out, [x, y0, z], [x, y1, z], STEP * 1.2);
  }
}

/**
 * A generic domed government building: wide base with wings, a columned
 * portico, a drum, a ribbed dome and a lantern. Roughly −1…1 on every axis.
 */
function building(): Point[] {
  const p: Point[] = [];
  // Wings and central block.
  box(p, -1.3, -0.5, -0.9, -0.5, -0.42, 0.42, 1);
  box(p, 0.5, 1.3, -0.9, -0.5, -0.42, 0.42, 1);
  box(p, -0.5, 0.5, -0.9, -0.38, -0.5, 0.5, 1);
  colonnade(p, -1.22, -0.58, -0.9, -0.5, 0.42, 9);
  colonnade(p, 0.58, 1.22, -0.9, -0.5, 0.42, 9);
  // Portico with pediment.
  colonnade(p, -0.3, 0.3, -0.9, -0.5, 0.62, 6);
  line(p, [-0.34, -0.5, 0.62], [0.34, -0.5, 0.62]);
  line(p, [-0.34, -0.5, 0.62], [0, -0.38, 0.62]);
  line(p, [0.34, -0.5, 0.62], [0, -0.38, 0.62]);
  // Drum: two rings joined by columns.
  circle(p, 0.42, -0.38);
  circle(p, 0.42, -0.1);
  circle(p, 0.36, -0.02);
  for (let i = 0; i < 20; i++) {
    const a = (i / 20) * Math.PI * 2;
    line(p, [Math.cos(a) * 0.42, -0.38, Math.sin(a) * 0.42], [Math.cos(a) * 0.42, -0.1, Math.sin(a) * 0.42], STEP * 1.2);
  }
  // Dome: parallels and ribs on a slightly raised half-ellipsoid.
  const domeR = 0.36;
  const domeH = 0.46;
  for (let k = 1; k <= 5; k++) {
    const phi = (k / 6) * (Math.PI / 2);
    circle(p, domeR * Math.cos(phi), -0.02 + domeH * Math.sin(phi));
  }
  for (let i = 0; i < 16; i++) {
    const a = (i / 16) * Math.PI * 2;
    for (let k = 0; k <= 16; k++) {
      const phi = (k / 16) * (Math.PI / 2);
      const r = domeR * Math.cos(phi);
      p.push({ x: Math.cos(a) * r, y: -0.02 + domeH * Math.sin(phi), z: Math.sin(a) * r, kind: 0 });
    }
  }
  // Lantern and spire.
  circle(p, 0.07, 0.44, 0, STEP * 0.6);
  circle(p, 0.07, 0.6, 0, STEP * 0.6);
  for (let i = 0; i < 6; i++) {
    const a = (i / 6) * Math.PI * 2;
    line(p, [Math.cos(a) * 0.07, 0.44, Math.sin(a) * 0.07], [Math.cos(a) * 0.07, 0.6, Math.sin(a) * 0.07]);
  }
  line(p, [0, 0.6, 0], [0, 0.82, 0]);
  return p;
}

/** Holographic floor under the model: concentric rings. */
function floor(): Point[] {
  const p: Point[] = [];
  for (const r of [0.95, 1.18, 1.4]) circle(p, r, -0.9, 1, 0.05);
  return p;
}

/** Small deterministic PRNG so the scene looks the same on every load. */
function mulberry32(seed: number) {
  return () => {
    seed |= 0;
    seed = (seed + 0x6d2b79f5) | 0;
    let t = Math.imul(seed ^ (seed >>> 15), 1 | seed);
    t = (t + Math.imul(t ^ (t >>> 7), 61 | t)) ^ t;
    return ((t ^ (t >>> 14)) >>> 0) / 4294967296;
  };
}

function dust(n: number): Point[] {
  const rand = mulberry32(11);
  return Array.from({ length: n }, () => {
    const a = rand() * Math.PI * 2;
    const r = 0.6 + rand() * 1.1;
    return { x: Math.cos(a) * r, y: -0.9 + rand() * 1.9, z: Math.sin(a) * r, kind: 2 as const };
  });
}

function readRgb(name: string): Vec {
  const raw = getComputedStyle(document.documentElement).getPropertyValue(name).trim();
  const [r = 0, g = 0, b = 0] = raw.split(/\s+/).map(Number);
  return [r, g, b];
}

/**
 * Slowly turning holographic building drawn as points on a canvas. Decorative
 * only. Colours come from the theme tokens (blue on one side, red on the
 * other), it pauses when off screen or in a background tab, and it draws one
 * still frame for visitors who prefer reduced motion.
 */
export function HoloBuilding({ scanning = false, className = "" }: Props) {
  const canvasRef = useRef<HTMLCanvasElement>(null);
  const scanningRef = useRef(scanning);
  scanningRef.current = scanning;

  useEffect(() => {
    const canvas = canvasRef.current;
    const ctx = canvas?.getContext("2d");
    if (!canvas || !ctx) return;

    const points = [...building(), ...floor(), ...dust(140)];
    const reduceMotion = window.matchMedia("(prefers-reduced-motion: reduce)");
    const darkScheme = window.matchMedia("(prefers-color-scheme: dark)");

    let left = readRgb("--accent");
    let right = readRgb("--accent-2");
    let mid = readRgb("--ink");
    let dark = darkScheme.matches;
    let size = 0;
    let dpr = 1;
    let angle = -0.5;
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
      angle += dt * (scan ? 0.8 : 0.18);

      const w = size * dpr;
      const cx = w / 2;
      const cy = w * 0.45;
      const R = w * 0.33;
      // While a check runs, a scan plane rises through the model and loops.
      const plane = scan ? -0.95 + ((now / 2200) % 1) * 1.85 : 9;

      ctx.clearRect(0, 0, w, w);
      ctx.globalCompositeOperation = dark ? "lighter" : "source-over";

      const cosA = Math.cos(angle);
      const sinA = Math.sin(angle);
      const cosT = Math.cos(TILT);
      const sinT = Math.sin(TILT);

      for (const p of points) {
        const x = p.x * cosA - p.z * sinA;
        const z0 = p.x * sinA + p.z * cosA;
        const y = p.y * cosT - z0 * sinT;
        const z = p.y * sinT + z0 * cosT;

        const depth = (z + 1.6) / 3.2; // 0 back … 1 front
        const persp = 1 + z * 0.1;
        const px = cx + x * R * persp;
        const py = cy - y * R * persp;

        // Split down the middle: one bloc on each side, a pale seam between.
        const side = p.x < 0 ? left : right;
        const seam = Math.max(0, 1 - Math.abs(p.x) / 0.09) * 0.85;
        const r = side[0] + (mid[0] - side[0]) * seam;
        const g = side[1] + (mid[1] - side[1]) * seam;
        const b = side[2] + (mid[2] - side[2]) * seam;

        const hit = p.kind === 0 && Math.abs(p.y - plane) < 0.035;
        let alpha = p.kind === 2 ? 0.35 : p.kind === 1 ? 0.12 + depth * 0.35 : 0.22 + depth * 0.78;
        if (hit) alpha = 1;
        const s = (hit ? 2.4 : p.kind === 2 ? 1.1 : p.kind === 1 ? 0.9 : 0.8 + depth * 1.1) * dpr;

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
      left = readRgb("--accent");
      right = readRgb("--accent-2");
      mid = readRgb("--ink");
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
