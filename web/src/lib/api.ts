import type { JobStatus, SubmitResponse } from "../types";

const BASE_URL = (import.meta.env.VITE_BACKEND_URL ?? "").replace(/\/+$/, "");

if (!BASE_URL && import.meta.env.DEV) {
  console.warn("VITE_BACKEND_URL is not set. Copy web/.env.example to web/.env.");
}

export class ApiError extends Error {
  constructor(
    message: string,
    readonly status?: number,
  ) {
    super(message);
    this.name = "ApiError";
  }
}

function isAbort(err: unknown): boolean {
  return err instanceof DOMException && err.name === "AbortError";
}

async function request<T>(path: string, init: RequestInit = {}): Promise<T> {
  let res: Response;
  try {
    res = await fetch(`${BASE_URL}${path}`, {
      ...init,
      headers: { Accept: "application/json", ...(init.body ? { "Content-Type": "application/json" } : {}) },
    });
  } catch (err) {
    if (isAbort(err)) throw err;
    throw new ApiError("Couldn't reach the Veritas server. Check your connection and try again.");
  }

  if (res.ok) return (await res.json()) as T;

  const body = (await res.json().catch(() => null)) as { detail?: unknown } | null;
  const detail = typeof body?.detail === "string" ? body.detail : null;
  if (res.status === 429) {
    // The server says which limit was hit (per visitor or the shared daily total).
    throw new ApiError(detail ?? "You've reached the demo limit for today. Please try again tomorrow.", 429);
  }
  throw new ApiError(detail ?? `The server answered with an error (${res.status}). Please try again.`, res.status);
}

/**
 * The demo backend sleeps when idle and takes ~1 minute to boot. Pinging it
 * as soon as the page loads means it is usually awake by the time someone
 * has found a link to paste. Failures are irrelevant here.
 */
export async function pingServer(signal?: AbortSignal, timeoutMs = 90_000): Promise<boolean> {
  if (!BASE_URL) return false;
  // Combine the caller's signal with a timeout without AbortSignal.any,
  // which older Safari versions lack.
  const ctrl = new AbortController();

  const abort = () => ctrl.abort();
  if (signal?.aborted) return false;
  const timer = setTimeout(abort, timeoutMs);
  signal?.addEventListener("abort", abort, { once: true });
  try {
    const res = await fetch(`${BASE_URL}/api/health`, { signal: ctrl.signal });
    return res.ok;
  } catch {
    return false;
  } finally {
    clearTimeout(timer);
    signal?.removeEventListener("abort", abort);
  }
}

export function submitDemoCheck(videoUrl: string, signal?: AbortSignal) {
  return request<SubmitResponse>("/api/fact-check/demo", {
    method: "POST",
    body: JSON.stringify({ video_url: videoUrl }),
    signal,
  });
}

export function getDemoStatus(jobId: string, signal?: AbortSignal) {
  return request<JobStatus>(`/api/fact-check/demo/${encodeURIComponent(jobId)}/status`, { signal });
}

function sleep(ms: number, signal?: AbortSignal): Promise<void> {
  return new Promise((resolve, reject) => {
    const abort = () => {
      clearTimeout(timer);
      reject(new DOMException("Aborted", "AbortError"));
    };
    const timer = setTimeout(() => {
      signal?.removeEventListener("abort", abort);
      resolve();
    }, ms);
    if (signal?.aborted) abort();
    else signal?.addEventListener("abort", abort, { once: true });
  });
}

interface PollOptions {
  signal?: AbortSignal;
  onUpdate?: (status: JobStatus) => void;
  intervalMs?: number;
  timeoutMs?: number;
  /** How long the server may stay unreachable before giving up. */
  outageMs?: number;
}

/** Submit a video and poll until the job finishes, fails, or times out. */
export async function runDemoCheck(videoUrl: string, options: PollOptions = {}): Promise<JobStatus> {
  const { signal, timeoutMs = 6 * 60_000 } = options;
  if (signal?.aborted) throw new DOMException("Aborted", "AbortError");
  const ctrl = new AbortController();
  const abort = () => ctrl.abort();
  signal?.addEventListener("abort", abort, { once: true });
  const timer = setTimeout(abort, timeoutMs);
  try {
    return await pollCheck(videoUrl, { ...options, signal: ctrl.signal });
  } catch (error) {
    if (ctrl.signal.aborted && !signal?.aborted) {
      throw new ApiError("Timed out waiting for Veritas. The scan may still finish on the server.");
    }
    throw error;
  } finally {
    clearTimeout(timer);
    signal?.removeEventListener("abort", abort);
  }
}

async function pollCheck(
  videoUrl: string,
  { signal, onUpdate, intervalMs = 2000, outageMs = 90_000 }: PollOptions = {},
): Promise<JobStatus> {
  const { job_id } = await submitDemoCheck(videoUrl, signal);
  if (typeof job_id !== "string" || !job_id.trim()) throw new ApiError("No scan ID returned by Veritas.");
  // The free server can go quiet for a minute (busy or restarting) and come back.
  let failingSince: number | null = null;

  while (true) {
    await sleep(failingSince === null ? intervalMs : intervalMs * 2, signal);
    try {
      const status = await getDemoStatus(job_id, signal);
      if (signal?.aborted) throw new DOMException("Aborted", "AbortError");
      failingSince = null;
      onUpdate?.(status);
      if (status.status === "completed" || status.status === "failed") return status;
    } catch (err) {
      if (isAbort(err)) throw err;
      // 404/403 mean the job is gone; retrying will not bring it back.
      if (err instanceof ApiError && (err.status === 404 || err.status === 403)) {
        throw new ApiError("This check expired on the server. Please run it again.", err.status);
      }
      if (err instanceof ApiError && err.status && err.status >= 400 && err.status < 500) throw err;
      failingSince ??= Date.now();
      if (Date.now() - failingSince >= outageMs) throw err;
    }
  }
}

export { isAbort };
