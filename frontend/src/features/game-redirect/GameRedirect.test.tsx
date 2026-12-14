import { QueryClientProvider } from "@tanstack/react-query";
import { render, screen, waitFor } from "@testing-library/react";
import { http, HttpResponse } from "msw";
import { createMemoryRouter, RouterProvider } from "react-router";
import { describe, expect, it } from "vitest";
import { queryClient } from "@/api/client";
import { setToken } from "@/features/auth/token";
import { routes } from "@/router";
import { server } from "@/test/server";

function renderRedirect() {
  setToken("tok");
  const router = createMemoryRouter(routes, { initialEntries: ["/games/7"] });
  render(
    <QueryClientProvider client={queryClient}>
      <RouterProvider router={router} />
    </QueryClientProvider>,
  );
  return router;
}

function gameWithStatus(status: string) {
  server.use(
    http.get("*/api/v1/games/7", () =>
      HttpResponse.json({
        game_id: 7,
        status,
        rerolls_used: 0,
        human_team_id: 1,
        teams: [],
        current_pick: null,
      }),
    ),
    http.get("*/api/v1/games/7/teams/1", () =>
      HttpResponse.json({ team_id: 1, name: "You", players: [] }),
    ),
  );
}

describe("game redirect", () => {
  it.each([
    ["drafting", "/games/7/draft"],
    ["regular_season", "/games/7/draft"],
    ["complete", "/games/7/results"],
  ])("sends %s to %s", async (status, path) => {
    gameWithStatus(status);
    const router = renderRedirect();
    await waitFor(() => expect(router.state.location.pathname).toBe(path));
    // Let the destination's own requests finish so they don't leak into the next test.
    await screen.findByText(path.endsWith("/draft") ? "Draft complete." : "Not found");
    if (path.endsWith("/draft")) await screen.findAllByText("Empty");
  });

  it.each([403, 404])("shows not found on a %s", async (status) => {
    server.use(
      http.get("*/api/v1/games/7", () => HttpResponse.json({ detail: "nope" }, { status })),
    );
    renderRedirect();
    expect(await screen.findByText("Not found")).toBeInTheDocument();
  });

  it("shows the error with a retry on a server failure", async () => {
    server.use(
      http.get("*/api/v1/games/7", () => HttpResponse.json({ detail: "boom" }, { status: 500 })),
    );
    renderRedirect();
    expect(await screen.findByRole("alert")).toHaveTextContent("boom");
  });
});
