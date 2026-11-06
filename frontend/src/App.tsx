import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useState } from "react";
import type { FormEvent } from "react";

type User = {
  id: number;
  email: string;
  full_name: string;
  organization_id: number;
};

type DocumentItem = {
  id: number;
  filename: string;
  media_type: string;
  size_bytes: number;
  chunk_count: number;
  created_at: string;
};

type Citation = {
  index: number;
  document_id: number;
  filename: string;
  chunk_id: number;
  text: string;
};

type Answer = {
  answer: string;
  citations: Citation[];
  retrieval_mode: string;
};

type ApiError = Error & { status?: number };

async function request<T>(
  path: string,
  token?: string,
  options: RequestInit = {},
): Promise<T> {
  const headers = new Headers(options.headers);
  if (token) headers.set("Authorization", `Bearer ${token}`);
  if (options.body && !(options.body instanceof FormData)) {
    headers.set("Content-Type", "application/json");
  }
  const response = await fetch(path, { ...options, headers });
  if (!response.ok) {
    let message = `Request failed (${response.status})`;
    try {
      const body = (await response.json()) as { detail?: string };
      if (body.detail) message = body.detail;
    } catch {
      // Retain the HTTP status when the server does not return JSON.
    }
    const error = new Error(message) as ApiError;
    error.status = response.status;
    throw error;
  }
  if (response.status === 204) return undefined as T;
  return (await response.json()) as T;
}

function formatBytes(bytes: number): string {
  if (bytes < 1024) return `${bytes} B`;
  if (bytes < 1024 * 1024) return `${(bytes / 1024).toFixed(1)} KB`;
  return `${(bytes / (1024 * 1024)).toFixed(1)} MB`;
}

function AuthPanel({
  onAuthenticated,
}: {
  onAuthenticated: (token: string, user: User) => void;
}) {
  const [registering, setRegistering] = useState(false);
  const [error, setError] = useState("");

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setError("");
    const form = new FormData(event.currentTarget);
    const email = String(form.get("email") ?? "");
    const password = String(form.get("password") ?? "");
    const payload: Record<string, string> = { email, password };
    if (registering) {
      payload.full_name = String(form.get("full_name") ?? "");
      const organizationName = String(form.get("organization_name") ?? "").trim();
      if (organizationName) payload.organization_name = organizationName;
    }
    try {
      if (registering) {
        await request<User>("/api/v1/auth/register", undefined, {
          method: "POST",
          body: JSON.stringify(payload),
        });
      }
      const login = await request<{ access_token: string }>(
        "/api/v1/auth/login",
        undefined,
        { method: "POST", body: JSON.stringify({ email, password }) },
      );
      const user = await request<User>("/api/v1/auth/me", login.access_token);
      onAuthenticated(login.access_token, user);
    } catch (reason) {
      setError(reason instanceof Error ? reason.message : "Could not sign in");
    }
  }

  return (
    <main className="auth-page">
      <a className="brand" href="/">
        <span className="brand-mark">C</span>
        <span>Context<span className="brand-accent">IQ</span></span>
      </a>
      <section className="auth-card">
        <p className="eyebrow">KNOWLEDGE, CONNECTED</p>
        <h1>{registering ? "Create your workspace" : "Welcome back"}</h1>
        <p className="muted">
          {registering
            ? "Start with a private organization for your team."
            : "Sign in to search your organization's knowledge."}
        </p>
        <form className="stack-form" onSubmit={submit}>
          {registering && (
            <>
              <label>
                Full name
                <input autoComplete="name" name="full_name" required />
              </label>
              <label>
                Organization <span className="optional">optional</span>
                <input autoComplete="organization" name="organization_name" />
              </label>
            </>
          )}
          <label>
            Email
            <input
              autoComplete="email"
              name="email"
              required
              type="email"
            />
          </label>
          <label>
            Password
            <input
              autoComplete={registering ? "new-password" : "current-password"}
              minLength={registering ? 12 : undefined}
              name="password"
              required
              type="password"
            />
            {registering && (
              <span className="field-hint">Use at least 12 characters.</span>
            )}
          </label>
          {error && <p className="form-error" role="alert">{error}</p>}
          <button className="button button-primary full-width" type="submit">
            {registering ? "Create account" : "Sign in"}
          </button>
        </form>
        <p className="auth-switch">
          {registering ? "Already have an account?" : "New to ContextIQ?"}{" "}
          <button
            className="text-button"
            onClick={() => {
              setError("");
              setRegistering(!registering);
            }}
            type="button"
          >
            {registering ? "Sign in" : "Create an account"}
          </button>
        </p>
        <p className="privacy-note">
          Your sign-in token stays in memory and is cleared when you sign out or
          close this page.
        </p>
      </section>
    </main>
  );
}

export default function App() {
  const queryClient = useQueryClient();
  const [session, setSession] = useState<{ token: string; user: User } | null>(
    null,
  );
  const [question, setQuestion] = useState("");
  const [answer, setAnswer] = useState<Answer | null>(null);
  const [uploadError, setUploadError] = useState("");

  const health = useQuery({
    queryKey: ["api-liveness"],
    queryFn: () => request<{ status: string }>("/api/v1/health/ready"),
    retry: false,
    staleTime: 30_000,
  });
  const documents = useQuery({
    queryKey: ["documents", session?.user.organization_id],
    queryFn: () => request<DocumentItem[]>("/api/v1/documents", session?.token),
    enabled: Boolean(session),
  });
  const upload = useMutation({
    mutationFn: (file: File) => {
      const body = new FormData();
      body.append("file", file);
      return request<DocumentItem>("/api/v1/documents/upload", session?.token, {
        method: "POST",
        body,
      });
    },
    onSuccess: async () => {
      setUploadError("");
      await queryClient.invalidateQueries({ queryKey: ["documents"] });
    },
    onError: (error) =>
      setUploadError(error instanceof Error ? error.message : "Upload failed"),
  });
  const remove = useMutation({
    mutationFn: (documentId: number) =>
      request<void>(`/api/v1/documents/${documentId}`, session?.token, {
        method: "DELETE",
      }),
    onSuccess: async () => {
      await queryClient.invalidateQueries({ queryKey: ["documents"] });
    },
  });
  const ask = useMutation({
    mutationFn: (value: string) =>
      request<Answer>("/api/v1/query", session?.token, {
        method: "POST",
        body: JSON.stringify({ question: value }),
      }),
    onSuccess: setAnswer,
  });

  if (!session) {
    return (
      <>
        <AuthPanel onAuthenticated={(token, user) => setSession({ token, user })} />
        <div className="auth-status" aria-live="polite">
          <span className={`status-dot ${health.isError ? "status-offline" : ""}`} />
          {health.isPending
            ? "Connecting to ContextIQ"
            : health.isError
              ? "API unavailable"
              : "API ready"}
        </div>
      </>
    );
  }

  function signOut() {
    setSession(null);
    setAnswer(null);
    setQuestion("");
    queryClient.clear();
  }

  function submitQuestion(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const value = question.trim();
    if (value) ask.mutate(value);
  }

  return (
    <div className="app-shell">
      <aside className="sidebar">
        <a className="brand" href="/">
          <span className="brand-mark">C</span>
          <span>Context<span className="brand-accent">IQ</span></span>
        </a>
        <div className="workspace-label">
          <span className="workspace-icon">⌂</span>
          <span className="workspace-name">{session.user.full_name}&apos;s workspace</span>
          <span className="workspace-chevron">⌄</span>
        </div>
        <p className="nav-section-label">WORKSPACE</p>
        <a className="nav-link nav-link-active" href="#ask">
          <span className="nav-icon">✳</span> Ask your knowledge
        </a>
        <a className="nav-link" href="#documents">
          <span className="nav-icon">▤</span> Documents
          <span className="nav-count">{documents.data?.length ?? 0}</span>
        </a>
        <div className="sidebar-bottom">
          <div className="connection-card">
            <span className={`status-dot ${health.isError ? "status-offline" : ""}`} />
            <span>
              <strong>{health.isError ? "API unavailable" : "System status"}</strong>
              <small>{health.isError ? "Check your connection" : "All systems operational"}</small>
            </span>
          </div>
          <div className="profile-row">
            <span className="avatar">{session.user.full_name.charAt(0).toUpperCase()}</span>
            <span className="profile-text">
              <strong>{session.user.full_name}</strong>
              <small>{session.user.email}</small>
            </span>
            <button className="icon-button" aria-label="Sign out" onClick={signOut}>
              ↗
            </button>
          </div>
        </div>
      </aside>

      <main className="main-panel">
        <header className="topbar">
          <div className="breadcrumbs">
            <span>Workspace</span><span className="breadcrumb-separator">/</span>
            <strong>Knowledge assistant</strong>
          </div>
          <div className="topbar-status">
            <span className={`status-dot ${health.isError ? "status-offline" : ""}`} />
            {health.isError ? "Disconnected" : "Connected"}
          </div>
        </header>

        <div className="content-grid">
          <section className="assistant-column" id="ask">
            <div className="welcome-block">
              <div className="assistant-symbol">✳</div>
              <p className="eyebrow">YOUR COMPANY KNOWLEDGE</p>
              <h1>What would you like<br />to know?</h1>
              <p className="welcome-copy">
                Ask a question across your uploaded documents. Every answer is
                grounded in your sources and includes citations to verify.
              </p>
            </div>
            <form className="question-form" onSubmit={submitQuestion}>
              <label className="sr-only" htmlFor="question">
                Ask a question about your documents
              </label>
              <textarea
                id="question"
                maxLength={2000}
                onChange={(event) => setQuestion(event.target.value)}
                placeholder="Ask anything about your company's knowledge..."
                rows={3}
                value={question}
              />
              <div className="question-form-footer">
                <span>Answers are based only on your documents</span>
                <button
                  className="button button-primary"
                  disabled={!question.trim() || ask.isPending}
                  type="submit"
                >
                  {ask.isPending ? "Searching..." : "Ask question"} <span>↗</span>
                </button>
              </div>
            </form>
            {ask.isError && (
              <p className="form-error" role="alert">{ask.error.message}</p>
            )}
            {answer && (
              <article className="answer-card" aria-live="polite">
                <div className="answer-heading">
                  <span className="answer-icon">✳</span>
                  <div>
                    <strong>ContextIQ answer</strong>
                    <small>
                      {answer.retrieval_mode === "hybrid"
                        ? "Hybrid semantic + keyword search"
                        : "Keyword search · Local mode"}
                    </small>
                  </div>
                </div>
                <p className="answer-text">{answer.answer}</p>
                {answer.citations.length > 0 ? (
                  <div className="citation-list">
                    <p className="citation-label">
                      SOURCES <span>{answer.citations.length}</span>
                    </p>
                    {answer.citations.map((citation) => (
                      <details className="citation" key={citation.chunk_id}>
                        <summary>
                          <span className="citation-number">[{citation.index}]</span>
                          <span className="citation-filename">{citation.filename}</span>
                          <span className="citation-chevron">⌄</span>
                        </summary>
                        <p>{citation.text}</p>
                      </details>
                    ))}
                  </div>
                ) : (
                  <p className="muted">No matching passages were found in your documents.</p>
                )}
              </article>
            )}
          </section>

          <aside className="documents-panel" id="documents">
            <div className="panel-heading">
              <div>
                <p className="eyebrow">KNOWLEDGE BASE</p>
                <h2>Your documents</h2>
              </div>
              <span className="document-total">{documents.data?.length ?? 0}</span>
            </div>
            <p className="panel-description">
              Add documents to make them searchable across your private workspace.
            </p>
            <label className={`dropzone ${upload.isPending ? "dropzone-busy" : ""}`}>
              <input
                accept=".pdf,.docx,.txt,.md"
                disabled={upload.isPending}
                onChange={(event) => {
                  const file = event.target.files?.[0];
                  if (file) upload.mutate(file);
                  event.target.value = "";
                }}
                type="file"
              />
              <span className="upload-icon">↑</span>
              <strong>{upload.isPending ? "Indexing document..." : "Upload a document"}</strong>
              <span>PDF, DOCX, TXT, or Markdown · up to 25 MB</span>
            </label>
            {uploadError && <p className="form-error" role="alert">{uploadError}</p>}
            {documents.isError && (
              <p className="form-error" role="alert">{documents.error.message}</p>
            )}
            <div className="document-list" aria-label="Uploaded documents">
              {documents.isPending ? (
                <p className="empty-documents">Loading your documents...</p>
              ) : documents.data?.length ? (
                documents.data.map((document) => (
                  <article className="document-item" key={document.id}>
                    <span className="file-icon">▤</span>
                    <span className="document-info">
                      <strong title={document.filename}>{document.filename}</strong>
                      <small>{formatBytes(document.size_bytes)} · {document.chunk_count} passages</small>
                    </span>
                    <button
                      aria-label={`Delete ${document.filename}`}
                      className="icon-button delete-button"
                      disabled={remove.isPending}
                      onClick={() => {
                        if (window.confirm(`Delete "${document.filename}"?`)) {
                          remove.mutate(document.id);
                        }
                      }}
                    >
                      ×
                    </button>
                  </article>
                ))
              ) : (
                <div className="empty-documents">
                  <span className="empty-icon">▤</span>
                  <strong>No documents yet</strong>
                  <span>Upload your first document to get started.</span>
                </div>
              )}
            </div>
            {remove.isError && (
              <p className="form-error" role="alert">{remove.error.message}</p>
            )}
            <div className="privacy-callout">
              <span>♢</span>
              <p><strong>Private by design</strong>Your documents are only visible to your organization.</p>
            </div>
          </aside>
        </div>
        <footer className="app-footer">
          <span>ContextIQ · Grounded answers for your team</span>
          <span>{documents.data?.length ?? 0} documents indexed</span>
        </footer>
      </main>
    </div>
  );
}
