import { useEffect } from "react";
import { SiteHeader } from "./components/SiteHeader";
import { Hero } from "./components/Hero";
import { ScanForm } from "./components/ScanForm";
import { ScanProgress } from "./components/ScanProgress";
import { SampleReport } from "./components/SampleReport";
import { Report } from "./components/report/Report";
import { Method } from "./components/Method";
import { SiteFooter } from "./components/SiteFooter";
import { useFactCheck } from "./hooks/useFactCheck";
import { wakeServer } from "./lib/api";

export default function App() {
  const { state, start, cancel, reset } = useFactCheck();

  useEffect(() => {
    wakeServer();
  }, []);

  function goHome() {
    reset();
    window.scrollTo({ top: 0 });
  }

  return (
    <div className="flex min-h-screen flex-col">
      <a
        href="#main"
        className="sr-only focus:not-sr-only focus:absolute focus:left-4 focus:top-3 focus:z-10 focus:rounded focus:bg-ink focus:px-3 focus:py-2 focus:text-paper"
      >
        Skip to content
      </a>
      <SiteHeader onHome={goHome} />

      <main id="main" className="flex-1">
        {state.phase === "done" ? (
          <div className="mx-auto max-w-page px-5 pb-24 pt-10 sm:px-8 sm:pt-14">
            <Report
              result={state.result}
              url={state.url}
              platform={state.platform}
              seconds={state.seconds}
              onReset={goHome}
            />
          </div>
        ) : (
          <Hero
            form={
              <ScanForm
                busy={state.phase === "running"}
                error={state.phase === "idle" ? state.error : undefined}
                onSubmit={start}
              />
            }
            aside={
              state.phase === "running" ? (
                <ScanProgress
                  url={state.url}
                  progress={state.progress}
                  message={state.message}
                  startedAt={state.startedAt}
                  onCancel={cancel}
                />
              ) : (
                <SampleReport />
              )
            }
          />
        )}
        <Method />
      </main>

      <SiteFooter />
    </div>
  );
}
