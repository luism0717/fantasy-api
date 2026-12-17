import { screen, within } from "@testing-library/react";
import { http, HttpResponse } from "msw";
import { describe, expect, it } from "vitest";
import { renderAt } from "@/test/renderAt";
import { server } from "@/test/server";

const team = (id: number, slot: number) => ({
  id,
  name: `T${id}`,
  is_human: id === 1,
  draft_slot: slot,
  wins: 0,
  losses: 0,
  ties: 0,
});
const game = {
  game_id: 7,
  status: "drafting",
  rerolls_used: 0,
  max_rerolls: 2,
  human_team_id: 1,
  teams: [team(2, 2), team(1, 1)],
  current_pick: { round: 2, pick_no: 4, team_id: 1, season: 1999 },
};
const pick = (pick_no: number, round: number, team_id: number, name: string) => ({
  pick_no,
  round,
  team_id,
  season: 1999,
  gsis_id: name,
  slot: "QB",
  name,
  position: "QB",
});

describe("draft board", () => {
  it("places picks by team and round with snake arrows", async () => {
    server.use(
      http.get("*/api/v1/games/7", () => HttpResponse.json(game)),
      http.get("*/api/v1/games/7/picks", () =>
        HttpResponse.json([
          pick(1, 1, 1, "Ann"),
          pick(2, 1, 2, "Bob"),
          pick(3, 2, 2, "Cy"),
          pick(4, 2, 1, "Di"),
        ]),
      ),
    );
    renderAt("/games/7/draft");
    const board = await screen.findByRole("region", { name: "Draft board" });
    expect((await within(board).findAllByRole("columnheader")).map((h) => h.textContent)).toEqual([
      "Round",
      "T1",
      "T2",
    ]);
    const rows = within(board).getAllByRole("row");
    expect(rows).toHaveLength(10);
    expect(rows[1]).toHaveTextContent("1 →#1 Ann (QB)#2 Bob (QB)");
    expect(rows[2]).toHaveTextContent("2 ←#4 Di (QB)#3 Cy (QB)");
  });

  it("shows the server error when picks fail to load", async () => {
    server.use(
      http.get("*/api/v1/games/7", () => HttpResponse.json(game)),
      http.get("*/api/v1/games/7/picks", () =>
        HttpResponse.json({ detail: "Picks unavailable" }, { status: 500 }),
      ),
    );
    renderAt("/games/7/draft");
    const board = await screen.findByRole("region", { name: "Draft board" });
    expect(await within(board).findByRole("alert")).toHaveTextContent("Picks unavailable");
  });
});
