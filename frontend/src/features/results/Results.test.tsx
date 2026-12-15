import { QueryClientProvider } from "@tanstack/react-query";
import { render, screen, waitFor, within } from "@testing-library/react";
import { http, HttpResponse } from "msw";
import { createMemoryRouter, RouterProvider } from "react-router";
import { describe, expect, it } from "vitest";
import { queryClient } from "@/api/client";
import type { components } from "@/api/schema";
import { setToken } from "@/features/auth/token";
import { routes } from "@/router";
import { server } from "@/test/server";

type Game = components["schemas"]["GameState"];

const game: Game = {
  game_id: 7,
  status: "complete",
  rerolls_used: 0,
  max_rerolls: 2,
  human_team_id: 1,
  teams: [
    { id: 1, name: "You", is_human: true, draft_slot: 1, wins: 1, losses: 1, ties: 0 },
    { id: 2, name: "AI Team 2", is_human: false, draft_slot: 2, wins: 2, losses: 0, ties: 0 },
  ],
  current_pick: null,
};

const standing = (id: number, name: string, wins: number, losses: number, points_for: number) => ({
  id,
  name,
  is_human: id === 1,
  wins,
  losses,
  ties: 0,
  points_for,
});

function renderAt(path: string) {
  setToken("tok");
  const router = createMemoryRouter(routes, { initialEntries: [path] });
  render(
    <QueryClientProvider client={queryClient}>
      <RouterProvider router={router} />
    </QueryClientProvider>,
  );
  return router;
}

describe("results", () => {
  it("shows champion, trophy and standings in seed order", async () => {
    server.use(
      http.get("*/api/v1/games/7", () => HttpResponse.json(game)),
      http.get("*/api/v1/games/7/results", () =>
        HttpResponse.json({
          champion_team_id: 2,
          trophy_team_id: 1,
          standings: [standing(2, "AI Team 2", 2, 0, 250.5), standing(1, "You", 1, 1, 200)],
          matchups: [],
          weeks: [],
        }),
      ),
    );
    renderAt("/games/7/results");
    expect(await screen.findByText("Champion: AI Team 2")).toBeInTheDocument();
    expect(screen.getByText("Trophy: You")).toBeInTheDocument();
    const rows = within(screen.getByRole("table", { name: "Standings" })).getAllByRole("row");
    expect(rows.slice(1).map((r) => r.textContent)).toEqual([
      "1AI Team 22-0-0250.5",
      "2You1-1-0200.0",
    ]);
  });

  it("redirects a game that is not complete to the draft", async () => {
    server.use(
      http.get("*/api/v1/games/7", () => HttpResponse.json({ ...game, status: "drafting" })),
    );
    const router = renderAt("/games/7/results");
    await waitFor(() => expect(router.state.location.pathname).toBe("/games/7/draft"));
  });

  it("redirects the draft of a complete game to results", async () => {
    server.use(
      http.get("*/api/v1/games/7", () => HttpResponse.json(game)),
      http.get("*/api/v1/games/7/results", () =>
        HttpResponse.json({ detail: "x" }, { status: 409 }),
      ),
    );
    const router = renderAt("/games/7/draft");
    await screen.findByRole("alert");
    expect(router.state.location.pathname).toBe("/games/7/results");
  });

  it("shows the server detail on a 409", async () => {
    server.use(
      http.get("*/api/v1/games/7", () => HttpResponse.json(game)),
      http.get("*/api/v1/games/7/results", () =>
        HttpResponse.json({ detail: "Game is not complete" }, { status: 409 }),
      ),
    );
    renderAt("/games/7/results");
    expect(await screen.findByRole("alert")).toHaveTextContent("Game is not complete");
  });
});
