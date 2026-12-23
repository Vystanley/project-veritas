/**
 * The report the results screen shows.
 *
 * Kept in memory and not in the route: route params can be set by anyone with
 * a veritas://results?data=... link, which would show a forged report inside
 * the real app.
 */
let lastResult: unknown = null;

export function setLastResult(result: unknown) {
  lastResult = result;
}

export function getLastResult(): unknown {
  return lastResult;
}
