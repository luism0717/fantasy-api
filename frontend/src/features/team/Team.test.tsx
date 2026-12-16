import { QueryClientProvider } from "@tanstack/react-query";
import { render, screen, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { http, HttpResponse } from "msw";
import { createMemoryRouter, RouterProvider } from "react-router";
import { describe, expect, it } from "vitest";
import { queryClient } from "@/api/client";
import { setToken } from "@/features/auth/token";
import { SLOTS } from "@/lib/slots";
import { routes } from "@/router";
import { server } from "@/test/server";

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

const weeks = (points: number) =>
  Object.fromEntries(Array.from({ length: 17 }, (_, i) => [i + 1, points + i]));

const roster = (slots: readonly string[]) =>
  http.get("*/api/v1/games/7/teams/2", () =>
    HttpResponse.json({
      team_id: 2,
      name: "AI Team 2",
      players: slots.map((slot, i) => ({
        gsis_id: `p${i}`,
        name: `Player ${slot}`,
        slot,
        season: 2000 + i,
        weeks: weeks(i),
      })),
    }),
  );

describe("team", () => {
  it("shows a full roster with weekly points per slot", async () => {
    server.use(roster(SLOTS.map((s) => s.name)));
    renderAt("/games/7/teams/2");
    expect(await screen.findByRole("heading", { name: "AI Team 2" })).toBeInTheDocument();
    const rows = within(screen.getByRole("table", { name: "Roster" })).getAllByRole("row");
    expect(rows).toHaveLength(SLOTS.length + 1);
    const qb = within(rows[1]).getAllByRole("cell");
    expect(qb.slice(0, 3).map((c) => c.textContent)).toEqual(["QB", "Player QB (2000)", "0.0"]);
    expect(qb).toHaveLength(2 + 17);
    expect(qb.at(-1)).toHaveTextContent("16.0");
    expect(within(rows[2]).getByText("Player RB1 (2001)")).toBeInTheDocument();
  });

  it("marks unfilled slots as empty", async () => {
    server.use(roster(["QB"]));
    renderAt("/games/7/teams/2");
    const rows = within(await screen.findByRole("table", { name: "Roster" })).getAllByRole("row");
    expect(within(rows[1]).getByText("Player QB (2000)")).toBeInTheDocument();
    expect(within(rows[2]).getAllByRole("cell")[1]).toHaveTextContent("Empty");
    expect(screen.getAllByText("Empty")).toHaveLength(SLOTS.length - 1);
  });

  it("shows not found when the team is not in the game", async () => {
    server.use(
      http.get("*/api/v1/games/7/teams/99", () =>
        HttpResponse.json({ detail: "Team not found" }, { status: 404 }),
      ),
    );
    renderAt("/games/7/teams/99");
    expect(await screen.findByText("Not found")).toBeInTheDocument();
  });

  it("shows other errors with a retry", async () => {
    server.use(
      http.get("*/api/v1/games/7/teams/2", () =>
        HttpResponse.json({ detail: "boom" }, { status: 500 }),
      ),
    );
    renderAt("/games/7/teams/2");
    expect(await screen.findByRole("alert")).toHaveTextContent("boom");
  });

  it("links to the team from the standings", async () => {
    server.use(
      roster(["QB"]),
      http.get("*/api/v1/games/7", () =>
        HttpResponse.json({
          game_id: 7,
          status: "complete",
          rerolls_used: 0,
          max_rerolls: 2,
          human_team_id: 1,
          teams: [
            {
              id: 2,
              name: "AI Team 2",
              is_human: false,
              draft_slot: 2,
              wins: 1,
              losses: 0,
              ties: 0,
            },
          ],
          current_pick: null,
        }),
      ),
      http.get("*/api/v1/games/7/results", () =>
        HttpResponse.json({
          champion_team_id: 2,
          trophy_team_id: 2,
          standings: [
            {
              id: 2,
              name: "AI Team 2",
              is_human: false,
              wins: 1,
              losses: 0,
              ties: 0,
              points_for: 10,
            },
          ],
          matchups: [],
          weeks: [],
        }),
      ),
    );
    const router = renderAt("/games/7/results");
    await userEvent.click(await screen.findByRole("link", { name: "AI Team 2" }));
    expect(router.state.location.pathname).toBe("/games/7/teams/2");
    expect(await screen.findByRole("table", { name: "Roster" })).toBeInTheDocument();
  });
});
