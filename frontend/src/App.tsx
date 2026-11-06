import { useQuery } from "@tanstack/react-query";

type LivenessResponse = {
  status: string;
};

async function fetchLiveness(): Promise<LivenessResponse> {
  const response = await fetch("/api/v1/health/live");
  if (!response.ok) {
    throw new Error(`API returned HTTP ${response.status}`);
  }
  return response.json() as Promise<LivenessResponse>;
}

export default function App() {
  const health = useQuery({
    queryKey: ["api-liveness"],
    queryFn: fetchLiveness,
    staleTime: 30_000,
  });

  const connectionLabel = health.isPending
    ? "Checking API connection"
    : health.isError
      ? "API unavailable"
      : "Backend connected";

  return (
    <main className="min-h-screen bg-slate-950 px-6 py-10 text-slate-100">
      <div className="mx-auto flex min-h-[80vh] max-w-5xl flex-col">
        <header className="flex items-center justify-between border-b border-slate-800 pb-6">
          <a className="text-xl font-semibold tracking-tight" href="/">
            Context<span className="text-cyan-400">IQ</span>
          </a>
          <span
            aria-live="polite"
            className={`rounded-full border px-3 py-1 text-sm ${
              health.isError
                ? "border-rose-400/40 text-rose-300"
                : health.isSuccess
                  ? "border-emerald-400/40 text-emerald-300"
                  : "border-slate-600 text-slate-300"
            }`}
          >
            {connectionLabel}
          </span>
        </header>

        <section className="flex flex-1 flex-col justify-center py-20">
          <p className="mb-4 text-sm font-medium uppercase tracking-[0.2em] text-cyan-300">
            Enterprise knowledge intelligence
          </p>
          <h1 className="max-w-3xl text-4xl font-semibold leading-tight tracking-tight sm:text-6xl">
            Answers grounded in the knowledge your team can trust.
          </h1>
          <p className="mt-6 max-w-2xl text-lg leading-8 text-slate-300">
            ContextIQ is being built to make authorized company knowledge
            searchable, explainable, and easy to verify. This workspace is the
            foundation; document and chat features will arrive in later stages.
          </p>
          {health.isError && (
            <p className="mt-5 max-w-xl text-sm text-rose-300" role="alert">
              The API could not be reached. Start the FastAPI server and retry.
              {health.error instanceof Error ? ` ${health.error.message}` : ""}
            </p>
          )}
          <p className="mt-10 text-sm text-slate-500">
            Stage 1 · Project scaffolding and configuration
          </p>
        </section>
      </div>
    </main>
  );
}
