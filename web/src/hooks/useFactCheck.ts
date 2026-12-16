import { useCallback, useEffect, useReducer, useRef } from "react";
import { ApiError, isAbort, runDemoCheck } from "../lib/api";
import { checkVideoUrl, type Platform } from "../lib/url";
import { clampPercent } from "../lib/format";
import type { FactCheckResult } from "../types";

export type ScanState =
  | { phase: "idle"; error?: string }
  | { phase: "running"; url: string; platform: Platform; progress: number; message: string; startedAt: number }
  | { phase: "done"; url: string; platform: Platform; result: FactCheckResult; seconds: number };

type Action =
  | { type: "invalid"; error: string }
  | { type: "start"; url: string; platform: Platform; at: number }
  | { type: "progress"; progress: number; message: string }
  | { type: "done"; result: FactCheckResult; at: number }
  | { type: "fail"; error: string }
  | { type: "reset" };

function reducer(state: ScanState, action: Action): ScanState {
  switch (action.type) {
    case "invalid":
    case "fail":
      return { phase: "idle", error: action.error };
    case "start":
      return {
        phase: "running",
        url: action.url,
        platform: action.platform,
        progress: 0,
        message: "Sending the link to Veritas",
        startedAt: action.at,
      };
    case "progress":
      if (state.phase !== "running") return state;
      // The backend occasionally reports a lower number on a fallback path
      // (e.g. download failed, using subtitles). Never move the bar backwards.
      return {
        ...state,
        progress: Math.max(state.progress, action.progress),
        message: action.message || state.message,
      };
    case "done":
      if (state.phase !== "running") return state;
      return {
        phase: "done",
        url: state.url,
        platform: state.platform,
        result: action.result,
        seconds: Math.round((action.at - state.startedAt) / 1000),
      };
    case "reset":
      return { phase: "idle" };
  }
}

export function useFactCheck() {
  const [state, dispatch] = useReducer(reducer, { phase: "idle" });
  const controller = useRef<AbortController | null>(null);

  useEffect(() => () => controller.current?.abort(), []);

  const start = useCallback(async (input: string) => {
    if (controller.current) return; // Double clicks must not create another paid job.
    const check = checkVideoUrl(input);
    if (!check.ok) {
      dispatch({ type: "invalid", error: check.error });
      return;
    }

    const ctrl = new AbortController();
    controller.current = ctrl;
    dispatch({ type: "start", url: check.url, platform: check.platform, at: Date.now() });

    try {
      const final = await runDemoCheck(check.url, {
        signal: ctrl.signal,
        onUpdate: (s) => !ctrl.signal.aborted && dispatch({ type: "progress", progress: clampPercent(s.progress), message: s.progress_message }),
      });
      if (ctrl.signal.aborted) return;
      if (final.status === "completed" && final.result) {
        dispatch({ type: "done", result: final.result, at: Date.now() });
      } else {
        dispatch({ type: "fail", error: final.error || "The analysis failed. Please try again in a minute." });
      }
    } catch (err) {
      if (ctrl.signal.aborted || isAbort(err)) return;
      dispatch({
        type: "fail",
        error: err instanceof ApiError ? err.message : "Something unexpected went wrong. Please try again.",
      });
    } finally {
      if (controller.current === ctrl) controller.current = null;
    }
  }, []);

  const cancel = useCallback(() => {
    controller.current?.abort();
    controller.current = null;
    dispatch({ type: "reset" });
  }, []);

  return { state, start, cancel, reset: cancel };
}
