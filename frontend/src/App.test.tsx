import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import App from "./App";

function jsonResponse(body: unknown, status = 200): Response {
  return {
    ok: status >= 200 && status < 300,
    status,
    json: async () => body,
  } as Response;
}

function renderApp() {
  const queryClient = new QueryClient({
    defaultOptions: { queries: { retry: false } },
  });
  return render(
    <QueryClientProvider client={queryClient}>
      <App />
    </QueryClientProvider>,
  );
}

describe("ContextIQ workspace", () => {
  it("authenticates, uploads a document, and shows a cited answer", async () => {
    const user = userEvent.setup({ delay: null });
    const apiUser = {
      id: 1,
      email: "ada@example.com",
      full_name: "Ada Lovelace",
      organization_id: 7,
    };
    const uploadedDocument = {
      id: 4,
      filename: "handbook.txt",
      media_type: "text/plain",
      size_bytes: 68,
      chunk_count: 1,
      created_at: "2026-01-01T00:00:00Z",
    };
    const fetchMock = vi.fn(
      async (input: RequestInfo | URL, init?: RequestInit): Promise<Response> => {
        const path = new URL(String(input), "http://localhost").pathname;
        if (path === "/api/v1/health/ready") return jsonResponse({ status: "ok" });
        if (path === "/api/v1/auth/login") {
          return jsonResponse({ access_token: "test-token" });
        }
        if (path === "/api/v1/auth/me") return jsonResponse(apiUser);
        if (path === "/api/v1/documents/upload") {
          expect(init?.body).toBeInstanceOf(FormData);
          return jsonResponse(uploadedDocument, 201);
        }
        if (path === "/api/v1/documents") {
          return jsonResponse(
            fetchMock.mock.calls.some(([url]) =>
              String(url).endsWith("/upload"),
            )
              ? [uploadedDocument]
              : [],
          );
        }
        if (path === "/api/v1/query") {
          return jsonResponse({
            answer: "Employees receive twenty days of annual leave. [1]",
            citations: [
              {
                index: 1,
                document_id: 4,
                filename: "handbook.txt",
                chunk_id: 2,
                text: "Employees receive twenty days of annual leave.",
              },
            ],
            retrieval_mode: "keyword",
          });
        }
        throw new Error(`Unexpected API request: ${path}`);
      },
    );
    vi.stubGlobal("fetch", fetchMock);
    renderApp();

    await screen.findByText("API ready");
    await user.type(screen.getByLabelText("Email"), "ada@example.com");
    await user.type(screen.getByLabelText("Password"), "long-test-password");
    await user.click(screen.getByRole("button", { name: "Sign in" }));

    expect(await screen.findByText("Ada Lovelace's workspace")).toBeInTheDocument();
    expect(await screen.findByText("No documents yet")).toBeInTheDocument();

    const file = new File(
      ["Employees receive twenty days of annual leave."],
      "handbook.txt",
      { type: "text/plain" },
    );
    await user.upload(screen.getByLabelText(/upload a document/i), file);
    expect(await screen.findByText("handbook.txt")).toBeInTheDocument();

    await user.type(
      screen.getByRole("textbox", {
        name: "Ask a question about your documents",
      }),
      "How much annual leave do employees receive?",
    );
    await user.click(screen.getByRole("button", { name: /ask question/i }));

    expect(
      await screen.findByText("Employees receive twenty days of annual leave. [1]"),
    ).toBeInTheDocument();
    expect(screen.getAllByText("handbook.txt").length).toBeGreaterThan(0);
  });

  it("shows a clear error when authentication fails", async () => {
    const user = userEvent.setup({ delay: null });
    vi.stubGlobal(
      "fetch",
      vi.fn(async (input: RequestInfo | URL): Promise<Response> => {
        const path = new URL(String(input), "http://localhost").pathname;
        if (path === "/api/v1/health/ready") return jsonResponse({ status: "ok" });
        return jsonResponse({ detail: "invalid credentials" }, 401);
      }),
    );
    renderApp();

    await user.type(screen.getByLabelText("Email"), "ada@example.com");
    await user.type(screen.getByLabelText("Password"), "wrong-password");
    await user.click(screen.getByRole("button", { name: "Sign in" }));

    expect(await screen.findByRole("alert")).toHaveTextContent(
      "invalid credentials",
    );
  });
});
