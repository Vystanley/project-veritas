import { useEffect, useState } from "react";
import { pingServer } from "../lib/api";

export type ServerStatus = "checking" | "online" | "offline";

/**
 * Pings the backend once on mount. The ping also wakes the free server,
 * which sleeps when idle and needs up to a minute to start.
 */
export function useServerStatus(): ServerStatus {
  const [status, setStatus] = useState<ServerStatus>("checking");

  useEffect(() => {
    const ctrl = new AbortController();
    pingServer(ctrl.signal).then((ok) => {
      if (!ctrl.signal.aborted) setStatus(ok ? "online" : "offline");
    });
    return () => ctrl.abort();
  }, []);

  return status;
}
