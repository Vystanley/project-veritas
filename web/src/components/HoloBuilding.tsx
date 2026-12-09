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

const STEP = 0.032; // spacing between points along a line
const HUES = 6; // colour steps from the left bloc to the right one
const ALPHAS = 8; // opacity steps for depth
const BUCKETS = HUES * ALPHAS;
const FRAME_MS = 1000 / 30;
const MAX_DPR = 1.5;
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
 * other). It is kept cheap: at most 30 frames a second, pixel ratio capped at
 * 1.5, points batched by colour, and paused when off screen or in a
 * background tab.
 */
export function HoloBuilding({ scanning = false, className = "" }: Props) {
  const canvasRef = useRef<HTMLCanvasElement>(null);
  const scanningRef = useRef(scanning);
  scanningRef.current = scanning;

  useEffect(() => {
    const canvas = canvasRef.current;
    const ctx = canvas?.getContext("2d");
    if (!canvas || !ctx) return;

    // Flat typed arrays are much cheaper to walk every frame than objects.
    const points = [...building(), ...floor(), ...dust(100)];
    const n = points.length;
    const mx = new Float32Array(n);
    const my = new Float32Array(n);
    const mz = new Float32Array(n);
    const kind = new Uint8Array(n);
    const hue = new Uint8Array(n);
    points.forEach((p, i) => {
      mx[i] = p.x;
      my[i] = p.y;
      mz[i] = p.z;
      kind[i] = p.kind;
      // Split down the middle: one bloc on each side, blending at the seam.
      const t = Math.min(1, Math.max(0, (p.x + 0.12) / 0.24));
      hue[i] = Math.round(t * (HUES - 1));
    });

    // Points are drawn in buckets that share one colour, so each frame sets
    // fillStyle and fills a path at most HUES × ALPHAS times instead of once
    // per point.
    const sx = new Float32Array(n);
    const sy = new Float32Array(n);
    const ss = new Float32Array(n);
    const bucketOf = new Uint8Array(n);
    const order = new Uint32Array(n);
    const starts = new Uint32Array(BUCKETS + 1);
    const cursor = new Uint32Array(BUCKETS);
    let palette: string[] = [];

    const reduceMotion = window.matchMedia("(prefers-reduced-motion: reduce)");
    const darkScheme = window.matchMedia("(prefers-color-scheme: dark)");

    let dark = darkScheme.matches;
    let size = 0;
    let dpr = 1;
    let angle = -0.5;
    let last = 0;
    let frame = 0;
    let visible = true;

    function buildPalette() {
      const left = readRgb("--accent");
      const right = readRgb("--accent-2");
      palette = [];
      for (let h = 0; h < HUES; h++) {
        const t = h / (HUES - 1);
        const r = Math.round(left[0] + (right[0] - left[0]) * t);
        const g = Math.round(left[1] + (right[1] - left[1]) * t);
        const b = Math.round(left[2] + (right[2] - left[2]) * t);
        for (let a = 0; a < ALPHAS; a++) palette.push(`rgba(${r},${g},${b},${((a + 1) / ALPHAS).toFixed(3)})`);
      }
    }
    buildPalette();

    function resize() {
      if (!canvas) return;
      dpr = Math.min(window.devicePixelRatio || 1, MAX_DPR);
      size = canvas.clientWidth;
      canvas.width = Math.round(size * dpr);
      canvas.height = Math.round(size * dpr);
    }

    function draw(now: number) {
      if (!ctx) return;
      const loop = visible;
      // Cap the frame rate: high-refresh screens would otherwise redraw the
      // whole scene 120–165 times a second.
      if (loop && last && now - last < FRAME_MS - 2) {
        frame = requestAnimationFrame(draw);
        return;
      }
      const dt = last ? Math.min((now - last) / 1000, 0.1) : 0;
      last = now;
      const scan = scanningRef.current;
      // Visitors who prefer reduced motion still get the slow turn, at half
      // speed: it is a gentle ambient rotation, not a jump or a zoom.
      angle += dt * (scan ? 0.8 : 0.18) * (reduceMotion.matches ? 0.5 : 1);

      const w = size * dpr;
      const cx = w / 2;
      const cy = w * 0.45;
      const R = w * 0.33;
      // While a check runs, a scan plane rises through the model and loops.
      const plane = scan ? -0.95 + ((now / 2200) % 1) * 1.85 : 9;

      const cosA = Math.cos(angle);
      const sinA = Math.sin(angle);
      const cosT = Math.cos(TILT);
      const sinT = Math.sin(TILT);

      starts.fill(0);
      for (let i = 0; i < n; i++) {
        const x = mx[i] * cosA - mz[i] * sinA;
        const z0 = mx[i] * sinA + mz[i] * cosA;
        const y = my[i] * cosT - z0 * sinT;
        const z = my[i] * sinT + z0 * cosT;

        const depth = (z + 1.6) / 3.2; // 0 back … 1 front
        const persp = 1 + z * 0.1;
        const k = kind[i];
        const hit = k === 0 && Math.abs(my[i] - plane) < 0.035;
        const alpha = hit ? 1 : k === 2 ? 0.35 : k === 1 ? 0.12 + depth * 0.35 : 0.22 + depth * 0.78;
        const level = Math.min(ALPHAS - 1, Math.max(0, Math.round(alpha * ALPHAS) - 1));

        sx[i] = cx + x * R * persp;
        sy[i] = cy - y * R * persp;
        ss[i] = (hit ? 2.4 : k === 2 ? 1.1 : k === 1 ? 0.9 : 0.8 + depth * 1.1) * dpr;
        const bucket = hue[i] * ALPHAS + level;
        bucketOf[i] = bucket;
        starts[bucket + 1]++;
      }
      for (let b = 0; b < BUCKETS; b++) starts[b + 1] += starts[b];
      cursor.set(starts.subarray(0, BUCKETS));
      for (let i = 0; i < n; i++) order[cursor[bucketOf[i]]++] = i;

      ctx.clearRect(0, 0, w, w);
      ctx.globalCompositeOperation = dark ? "lighter" : "source-over";
      for (let b = 0; b < BUCKETS; b++) {
        const from = starts[b];
        const to = starts[b + 1];
        if (from === to) continue;
        ctx.fillStyle = palette[b];
        ctx.beginPath();
        for (let j = from; j < to; j++) {
          const i = order[j];
          const s = ss[i];
          ctx.rect(sx[i] - s / 2, sy[i] - s / 2, s, s);
        }
        ctx.fill();
      }

      if (loop) frame = requestAnimationFrame(draw);
    }

    function start() {
      cancelAnimationFrame(frame);
      last = 0;
      frame = requestAnimationFrame(draw);
    }

    function onTheme() {
      buildPalette();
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

    return () => {
      cancelAnimationFrame(frame);
      ro.disconnect();
      io.disconnect();
      document.removeEventListener("visibilitychange", onVisibility);
      darkScheme.removeEventListener("change", onTheme);
    };
  }, []);

  return <canvas ref={canvasRef} aria-hidden="true" className={`block h-full w-full ${className}`} />;
}
