import { useId, useRef, useState, type FormEvent } from "react";

const EXAMPLES = [
  { label: "Chongqing’s “underground city”", url: "https://www.tiktok.com/@dylan.page/video/7456898678138146080" },
  { label: "Flat-earth Antarctica", url: "https://www.tiktok.com/@flatearthantarctica/video/7625252294820465942" },
];

function initialUrl(): string {
  // Allows links like /?video=https://www.tiktok.com/... to prefill the form.
  // (Not "?url=": Vite's dev server reserves that query for asset imports.)
  try {
    return new URLSearchParams(window.location.search).get("video") ?? "";
  } catch {
    return "";
  }
}

interface Props {
  busy: boolean;
  error?: string;
  onSubmit: (url: string) => void;
}

export function ScanForm({ busy, error, onSubmit }: Props) {
  const [value, setValue] = useState(initialUrl);
  const inputRef = useRef<HTMLInputElement>(null);
  const inputId = useId();
  const errorId = useId();

  function handleSubmit(e: FormEvent) {
    e.preventDefault();
    if (!busy) onSubmit(value);
  }

  return (
    <div>
      <form onSubmit={handleSubmit} noValidate>
        <label htmlFor={inputId} className="label mb-2 block">
          Video link
        </label>
        <div className="flex flex-col gap-1 rounded border border-rule bg-sheet p-1 transition-colors focus-within:border-accent has-[input[aria-invalid=true]]:border-v-false sm:flex-row">
          <input
            ref={inputRef}
            id={inputId}
            type="url"
            inputMode="url"
            autoComplete="off"
            spellCheck={false}
            value={value}
            onChange={(e) => setValue(e.target.value)}
            placeholder="https://www.tiktok.com/@user/video/…"
            disabled={busy}
            aria-invalid={Boolean(error)}
            aria-describedby={error ? errorId : undefined}
            className="h-11 w-full min-w-0 bg-transparent px-3 font-mono text-[13px] text-ink outline-none placeholder:text-ink-3/70 focus-visible:ring-0 disabled:opacity-60"
          />
          <button type="submit" disabled={busy} className="btn-primary h-11 shrink-0 px-6">
            {busy ? "Checking…" : "Check video"}
          </button>
        </div>
      </form>

      {error && (
        <p id={errorId} role="alert" className="mt-3 border-l-2 border-v-false pl-3 text-sm text-v-false">
          {error}
        </p>
      )}

      <p className="mt-4 font-mono text-[11px] uppercase tracking-[0.12em] text-ink-3">
        3 free checks a day · videos up to 5 min · TikTok works best
      </p>

      {!busy && (
        <p className="mt-3 text-sm text-ink-2">
          <span className="text-ink-3">No link? Try </span>
          {EXAMPLES.map((ex, i) => (
            <span key={ex.url}>
              {i > 0 && <span className="text-ink-3"> or </span>}
              <button
                type="button"
                className="link rounded-sm text-ink"
                onClick={() => {
                  setValue(ex.url);
                  inputRef.current?.focus();
                }}
              >
                {ex.label}
              </button>
            </span>
          ))}
          <span className="text-ink-3">.</span>
        </p>
      )}
    </div>
  );
}
