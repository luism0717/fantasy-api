import { QueryClientProvider } from "@tanstack/react-query";
import { render, screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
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

describe("draft pool", () => {
  const rows = (n: number, from = 0) =>
    Array.from({ length: n }, (_, i) => ({
      gsis_id: `p${from + i}`,
      name: `Player ${from + i}`,
      position: "QB",
      season: 1999,
      fantasy_points: 300 - i,
    }));
  const humanTurn = { ...game, current_pick: { ...game.current_pick!, team_id: 1 } };

  it("filters by position, pages with Next/Prev, and drafts", async () => {
    const queries: string[] = [];
    let picked: unknown;
    server.use(
      http.get("*/api/v1/games/7", () => HttpResponse.json(humanTurn)),
      http.get("*/api/v1/games/7/teams/1", () =>
        HttpResponse.json({ team_id: 1, name: "You", players: [] }),
      ),
      http.get("*/api/v1/games/7/pool", ({ request }) => {
        const url = new URL(request.url);
        queries.push(url.search);
        return HttpResponse.json(rows(url.searchParams.get("offset") === "0" ? 10 : 3, 0));
      }),
      http.post("*/api/v1/games/7/picks", async ({ request }) => {
        picked = await request.json();
        return HttpResponse.json({ detail: "Player already drafted" }, { status: 400 });
      }),
    );
    renderDraft();
    const user = userEvent.setup();
    const next = await screen.findByRole("button", { name: "Next" });
    expect(await screen.findByText("Player 9")).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Prev" })).toBeDisabled();

    await user.click(next);
    await waitFor(() => expect(screen.queryByText("Player 9")).not.toBeInTheDocument());
    expect(screen.getByRole("button", { name: "Next" })).toBeDisabled();
    await user.click(screen.getByRole("button", { name: "Prev" }));
    expect(await screen.findByText("Player 9")).toBeInTheDocument();

    await user.selectOptions(screen.getByLabelText("Position"), "QB");
    await waitFor(() => expect(queries.at(-1)).toContain("position=QB"));
    expect(queries.at(-1)).toContain("offset=0");

    await user.click(await screen.findByRole("button", { name: "Draft Player 0" }));
    expect(picked).toEqual({ gsis_id: "p0" });
    expect(await screen.findByRole("alert")).toHaveTextContent("Player already drafted");
  });

  it("disables Draft when it is not the human's turn", async () => {
    server.use(
      http.get("*/api/v1/games/7", () => HttpResponse.json(game)),
      http.get("*/api/v1/games/7/teams/1", () =>
        HttpResponse.json({ team_id: 1, name: "You", players: [] }),
      ),
      http.get("*/api/v1/games/7/pool", () => HttpResponse.json(rows(2))),
    );
    renderDraft();
    expect(await screen.findByRole("button", { name: "Draft Player 0" })).toBeDisabled();
  });

  it("shows an empty state when the filter has no players", async () => {
    server.use(
      http.get("*/api/v1/games/7", () => HttpResponse.json(humanTurn)),
      http.get("*/api/v1/games/7/teams/1", () =>
        HttpResponse.json({ team_id: 1, name: "You", players: [] }),
      ),
      http.get("*/api/v1/games/7/pool", () => HttpResponse.json([])),
    );
    renderDraft();
    expect(await screen.findByText("No players.")).toBeInTheDocument();
  });
});
