import { QueryClientProvider } from "@tanstack/react-query";
import { render, screen, within } from "@testing-library/react";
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
  status: "drafting",
  rerolls_used: 1,
  human_team_id: 1,
  teams: [
    { id: 1, name: "You", is_human: true, draft_slot: 1, wins: 0, losses: 0, ties: 0 },
    { id: 2, name: "AI Team 2", is_human: false, draft_slot: 2, wins: 0, losses: 0, ties: 0 },
  ],
  current_pick: { round: 2, pick_no: 3, team_id: 2, season: 1999 },
};

function renderDraft() {
  setToken("tok");
  const router = createMemoryRouter(routes, { initialEntries: ["/games/7/draft"] });
  render(
    <QueryClientProvider client={queryClient}>
      <RouterProvider router={router} />
    </QueryClientProvider>,
  );
}

describe("draft", () => {
  it("shows the pick header and all nine roster slots", async () => {
    server.use(
      http.get("*/api/v1/games/7", () => HttpResponse.json(game)),
      http.get("*/api/v1/games/7/teams/1", () =>
        HttpResponse.json({
          team_id: 1,
          name: "You",
          players: [{ gsis_id: "p1", name: "Joe QB", slot: "QB", season: 1998, weeks: {} }],
        }),
      ),
    );
    renderDraft();
    expect(await screen.findByText(/Round 2, pick 3/)).toHaveTextContent(
      "AI Team 2 on the clock. Season 1999.",
    );
    expect(screen.getByText("Rerolls used: 1")).toBeInTheDocument();
    const items = within(await screen.findByRole("region", { name: "My roster" })).getAllByRole(
      "listitem",
    );
    expect(items.map((li) => li.textContent)).toEqual([
      "QBJoe QB (1998)",
      "RB 1Empty",
      "RB 2Empty",
      "WR 1Empty",
      "WR 2Empty",
      "TEEmpty",
      "Flex 1Empty",
      "Flex 2Empty",
      "KEmpty",
    ]);
  });

  it("shows the server error when the game fails to load", async () => {
    server.use(
      http.get("*/api/v1/games/7", () =>
        HttpResponse.json({ detail: "Game not found" }, { status: 404 }),
      ),
    );
    renderDraft();
    expect(await screen.findByRole("alert")).toHaveTextContent("Game not found");
  });

  it("shows the roster error when the roster fails to load", async () => {
    server.use(
      http.get("*/api/v1/games/7", () => HttpResponse.json(game)),
      http.get("*/api/v1/games/7/teams/1", () =>
        HttpResponse.json({ detail: "Team not found" }, { status: 404 }),
      ),
    );
    renderDraft();
    expect(await screen.findByRole("alert")).toHaveTextContent("Team not found");
  });
});
