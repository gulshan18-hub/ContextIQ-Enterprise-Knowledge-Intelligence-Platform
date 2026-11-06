import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { render, screen } from "@testing-library/react";
import { BrowserRouter } from "react-router-dom";
import App from "./App";

describe("ContextIQ scaffold", () => {
  it("shows the product introduction and reports a live backend", async () => {
    vi.stubGlobal(
      "fetch",
      vi.fn().mockResolvedValue({
        ok: true,
        json: async () => ({ status: "ok" }),
      }),
    );
    const queryClient = new QueryClient({
      defaultOptions: { queries: { retry: false } },
    });

    render(
      <QueryClientProvider client={queryClient}>
        <BrowserRouter>
          <App />
        </BrowserRouter>
      </QueryClientProvider>,
    );

    expect(
      screen.getByRole("heading", {
        name: /answers grounded in the knowledge your team can trust/i,
      }),
    ).toBeInTheDocument();
    expect(await screen.findByText("Backend connected")).toBeInTheDocument();
  });
});
