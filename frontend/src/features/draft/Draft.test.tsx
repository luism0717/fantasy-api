import { screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { http, HttpResponse } from "msw";
import { afterEach, describe, expect, it, vi } from "vitest";
import type { components } from "@/api/schema";
import { renderAt } from "@/test/renderAt";
import { server } from "@/test/server";

type Game = components["schemas"]["GameState"];

const game: Game = {
  game_id: 7,
  status: "drafting",
  rerolls_used: 1,
  max_rerolls: 2,
  human_team_id: 1,
  teams: [
    { id: 1, name: "You", is_human: true, draft_slot: 1, wins: 0, losses: 0, ties: 0 },
    { id: 2, name: "AI Team 2", is_human: false, draft_slot: 2, wins: 0, losses: 0, ties: 0 },
  ],
  current_pick: { round: 2, pick_no: 3, team_id: 2, season: 1999 },
};

const renderDraft = () => renderAt("/games/7/draft");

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
    expect(screen.getByText("Rerolls used: 1 of 2")).toBeInTheDocument();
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
  const rows = (n: number) =>
    Array.from({ length: n }, (_, i) => ({
      gsis_id: `p${i}`,
      name: `Player ${i}`,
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
        return HttpResponse.json(rows(url.searchParams.get("offset") === "0" ? 10 : 3));
      }),
      http.get("*/api/v1/games/7/picks", () => HttpResponse.json([])),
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

    await user.click(screen.getByRole("button", { name: "QB" }));
    await waitFor(() => expect(queries.at(-1)).toContain("position=QB"));
    expect(queries.at(-1)).toContain("offset=0");
    expect(screen.getByRole("button", { name: "QB" })).toHaveAttribute("aria-pressed", "true");
    expect(screen.getAllByText("1999").length).toBeGreaterThan(0);

    await user.type(screen.getByLabelText("Search players"), "ab");
    await waitFor(() => expect(queries.at(-1)).toContain("q=ab"));
    expect(queries.at(-1)).toContain("offset=0");
    await user.click(screen.getByRole("button", { name: "Name" }));
    await waitFor(() =>
      expect(queries.at(-1)).toMatch(/sort=name.*order=asc|order=asc.*sort=name/),
    );
    expect(screen.getByRole("columnheader", { name: "Name" })).toHaveAttribute(
      "aria-sort",
      "ascending",
    );
    await user.click(screen.getByRole("button", { name: "Name" }));
    await waitFor(() => expect(queries.at(-1)).toContain("order=desc"));
    await user.clear(screen.getByLabelText("Search players"));
    await user.type(screen.getByLabelText("Search players"), " ");
    await user.click(screen.getByRole("button", { name: "Points" }));
    await waitFor(() => expect(queries.at(-1)).toContain("sort=fantasy_points"));
    expect(queries.at(-1)).toContain("order=desc");
    expect(queries.at(-1)).not.toContain("q=");
    await user.click(screen.getByRole("button", { name: "Points" }));
    await waitFor(() => expect(queries.at(-1)).toContain("order=asc"));
    await user.click(screen.getByRole("button", { name: "FLEX" }));
    await waitFor(() => expect(queries.at(-1)).toContain("position=FLEX"));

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

describe("reroll and simulate", () => {
  const humanTurn = { ...game, current_pick: { ...game.current_pick!, team_id: 1 } };
  const roster = http.get("*/api/v1/games/7/teams/1", () =>
    HttpResponse.json({ team_id: 1, name: "You", players: [] }),
  );
  const pool = http.get("*/api/v1/games/7/pool", () => HttpResponse.json([]));
  const picks = http.get("*/api/v1/games/7/picks", () => HttpResponse.json([]));

  it("rerolls and refetches the game, disabling at max_rerolls", async () => {
    let state = humanTurn;
    server.use(
      http.get("*/api/v1/games/7", () => HttpResponse.json(state)),
      roster,
      pool,
      http.post("*/api/v1/games/7/reroll", () => {
        state = { ...state, rerolls_used: 2 };
        return HttpResponse.json({ season: 2001, rerolls_used: 2 });
      }),
    );
    renderDraft();
    const user = userEvent.setup();
    await user.click(await screen.findByRole("button", { name: "Reroll season" }));
    expect(await screen.findByText("Rerolls used: 2 of 2")).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Reroll season" })).toBeDisabled();
  });

  it("disables reroll when it is not the human's turn", async () => {
    server.use(
      http.get("*/api/v1/games/7", () => HttpResponse.json(game)),
      roster,
      pool,
    );
    renderDraft();
    expect(await screen.findByRole("button", { name: "Reroll season" })).toBeDisabled();
  });

  it("shows the server error when reroll fails", async () => {
    server.use(
      http.get("*/api/v1/games/7", () => HttpResponse.json(humanTurn)),
      roster,
      pool,
      picks,
      http.post("*/api/v1/games/7/reroll", () =>
        HttpResponse.json({ detail: "No rerolls left" }, { status: 409 }),
      ),
    );
    renderDraft();
    const user = userEvent.setup();
    await user.click(await screen.findByRole("button", { name: "Reroll season" }));
    expect(await screen.findByRole("alert")).toHaveTextContent("No rerolls left");
  });

  const done = { ...game, status: "regular_season" as const, current_pick: null };

  it("hides simulate while drafting", async () => {
    server.use(
      http.get("*/api/v1/games/7", () => HttpResponse.json(game)),
      roster,
      pool,
    );
    renderDraft();
    await screen.findByText(/on the clock/);
    expect(screen.queryByRole("button", { name: "Simulate season" })).not.toBeInTheDocument();
  });

  it("simulates and navigates to results", async () => {
    let simulated = false;
    server.use(
      http.get("*/api/v1/games/7", () =>
        HttpResponse.json(simulated ? { ...done, status: "complete" } : done),
      ),
      roster,
      http.get("*/api/v1/games/7/results", () =>
        HttpResponse.json({
          champion_team_id: 1,
          trophy_team_id: 2,
          standings: [],
          matchups: [],
          weeks: [],
        }),
      ),
      http.post("*/api/v1/games/7/simulate", () => {
        simulated = true;
        return HttpResponse.json({
          status: "complete",
          champion_team_id: 1,
          trophy_team_id: 2,
          picks: [],
        });
      }),
    );
    renderDraft();
    const user = userEvent.setup();
    await user.click(await screen.findByRole("button", { name: "Simulate season" }));
    expect(await screen.findByText("Champion: You")).toBeInTheDocument();
  });

  it("shows the server error when simulate fails", async () => {
    server.use(
      http.get("*/api/v1/games/7", () => HttpResponse.json(done)),
      roster,
      picks,
      http.post("*/api/v1/games/7/simulate", () =>
        HttpResponse.json({ detail: "Game is not in regular season" }, { status: 409 }),
      ),
    );
    renderDraft();
    const user = userEvent.setup();
    await user.click(await screen.findByRole("button", { name: "Simulate season" }));
    expect(await screen.findByRole("alert")).toHaveTextContent("Game is not in regular season");
  });
});

describe("pick log", () => {
  const pick = (pick_no: number, name: string, team_id: number) => ({
    pick_no,
    round: 1,
    team_id,
    season: 1999,
    gsis_id: `p${pick_no}`,
    slot: "QB",
    name,
    position: "QB",
  });
  const humanTurn = { ...game, current_pick: { ...game.current_pick!, team_id: 1 } };

  it("renders in pick order and refetches after a pick", async () => {
    let log = [pick(1, "Kurt Warner", 2)];
    server.use(
      http.get("*/api/v1/games/7", () => HttpResponse.json(humanTurn)),
      http.get("*/api/v1/games/7/teams/1", () =>
        HttpResponse.json({ team_id: 1, name: "You", players: [] }),
      ),
      http.get("*/api/v1/games/7/pool", () =>
        HttpResponse.json([
          { gsis_id: "p2", name: "Tom Brady", position: "QB", season: 1999, fantasy_points: 300 },
        ]),
      ),
      http.get("*/api/v1/games/7/picks", () => HttpResponse.json(log)),
      http.post("*/api/v1/games/7/picks", () => {
        log = [...log, pick(2, "Tom Brady", 1)];
        return HttpResponse.json({
          game_id: 7,
          status: "drafting",
          human_team_id: 1,
          draft_slot: 1,
          picks: [],
        });
      }),
    );
    renderDraft();
    const user = userEvent.setup();
    await user.click(await screen.findByRole("tab", { name: "Pick log" }));
    const section = await screen.findByRole("region", { name: "Pick log" });
    expect(await within(section).findByText(/Kurt Warner/)).toHaveTextContent("AI Team 2");

    await user.click(await screen.findByRole("button", { name: "Draft Tom Brady" }));
    await waitFor(() => expect(within(section).getAllByRole("listitem")).toHaveLength(2));
    const items = within(section).getAllByRole("listitem");
    expect(items[0]).toHaveTextContent("Kurt Warner");
    expect(items[1]).toHaveTextContent("You: Tom Brady");
  });

  it("shows an empty state before any pick", async () => {
    server.use(
      http.get("*/api/v1/games/7", () => HttpResponse.json(game)),
      http.get("*/api/v1/games/7/teams/1", () =>
        HttpResponse.json({ team_id: 1, name: "You", players: [] }),
      ),
      http.get("*/api/v1/games/7/pool", () => HttpResponse.json([])),
      http.get("*/api/v1/games/7/picks", () => HttpResponse.json([])),
    );
    renderDraft();
    await userEvent.click(await screen.findByRole("tab", { name: "Pick log" }));
    expect(await screen.findByText("No picks yet.")).toBeInTheDocument();
  });
});

describe("draft room tabs", () => {
  it("switches panels with the arrow keys", async () => {
    server.use(
      http.get("*/api/v1/games/7", () => HttpResponse.json(game)),
      http.get("*/api/v1/games/7/teams/1", () =>
        HttpResponse.json({ team_id: 1, name: "You", players: [] }),
      ),
      http.get("*/api/v1/games/7/pool", () => HttpResponse.json([])),
      http.get("*/api/v1/games/7/picks", () => HttpResponse.json([])),
    );
    renderDraft();
    const user = userEvent.setup();
    const roster = await screen.findByRole("tab", { name: "Roster" });
    expect(roster).toHaveAttribute("aria-selected", "true");
    roster.focus();
    await user.keyboard("{ArrowRight}");
    expect(screen.getByRole("tab", { name: "Pick log" })).toHaveFocus();
    expect(await screen.findByRole("region", { name: "Pick log" })).toBeInTheDocument();
    expect(screen.queryByRole("region", { name: "My roster" })).not.toBeInTheDocument();
    expect(screen.getByRole("tabpanel")).toHaveAccessibleName("Pick log");

    await user.keyboard("{ArrowRight}");
    expect(roster).toHaveFocus();
    await user.keyboard("{ArrowLeft}");
    expect(screen.getByRole("tab", { name: "Pick log" })).toHaveFocus();
    await user.keyboard("{Home}");
    expect(roster).toHaveFocus();
    await user.keyboard("{End}");
    expect(screen.getByRole("tab", { name: "Pick log" })).toHaveFocus();
  });
});

describe("draft teams list", () => {
  it("links every team to its roster page", async () => {
    server.use(
      http.get("*/api/v1/games/7", () => HttpResponse.json(game)),
      http.get("*/api/v1/games/7/teams/1", () =>
        HttpResponse.json({ team_id: 1, name: "You", players: [] }),
      ),
    );
    renderDraft();
    const teams = await screen.findByRole("region", { name: "Teams" });
    expect(
      within(teams)
        .getAllByRole("link")
        .map((a) => a.getAttribute("href")),
    ).toEqual(game.teams.map((t) => `/games/7/teams/${t.id}`));
  });
});

describe("AI pick replay", () => {
  const detail = (pick_no: number, team_id: number, name: string) => ({
    pick_no,
    round: 1,
    team_id,
    season: 1999,
    gsis_id: `p${pick_no}`,
    slot: "QB",
    name,
    position: "QB",
  });
  const ai = (pick_no: number) => ({ ...detail(pick_no, 2, "x"), name: undefined });
  const humanTurn = { ...game, current_pick: { ...game.current_pick!, team_id: 1 } };
  const all = [detail(1, 1, "Ann"), detail(2, 2, "Bob"), detail(3, 2, "Cy")];
  const stubMotion = (reduce: boolean) =>
    vi.stubGlobal("matchMedia", () => ({ matches: reduce }) as MediaQueryList);

  afterEach(() => vi.unstubAllGlobals());

  const setup = (picked: boolean) => {
    let done = picked;
    server.use(
      http.get("*/api/v1/games/7", () => HttpResponse.json(humanTurn)),
      http.get("*/api/v1/games/7/teams/1", () =>
        HttpResponse.json({ team_id: 1, name: "You", players: [] }),
      ),
      http.get("*/api/v1/games/7/pool", () =>
        HttpResponse.json([
          { gsis_id: "p1", name: "Ann", position: "QB", season: 1999, fantasy_points: 300 },
        ]),
      ),
      http.get("*/api/v1/games/7/picks", () => HttpResponse.json(done ? all : [])),
      http.post("*/api/v1/games/7/picks", () => {
        done = true;
        return HttpResponse.json({
          game_id: 7,
          status: "drafting",
          human_team_id: 1,
          draft_slot: 1,
          picks: [ai(1), ai(2), ai(3)],
        });
      }),
    );
    renderDraft();
  };

  it("reveals AI picks one at a time and locks input until done", async () => {
    stubMotion(false);
    setup(false);
    const user = userEvent.setup();
    await user.click(await screen.findByRole("button", { name: "Draft Ann" }));
    await user.click(await screen.findByRole("tab", { name: "Pick log" }));
    const log = screen.getByRole("region", { name: "Pick log" });
    expect(await within(log).findByText(/Ann/)).toBeInTheDocument();
    expect(within(log).queryByText(/Bob/)).not.toBeInTheDocument();
    expect(screen.getByText(/pick 2/)).toHaveTextContent("AI Team 2 on the clock");
    expect(screen.getByRole("button", { name: "Draft Ann" })).toBeDisabled();
    expect(await within(log).findByText(/Bob/)).toBeInTheDocument();
    expect(within(log).queryByText(/Cy/)).not.toBeInTheDocument();
    await waitFor(() => expect(screen.getByRole("button", { name: "Draft Ann" })).toBeEnabled(), {
      timeout: 3000,
    });
    expect(within(log).getByText(/Cy/)).toBeInTheDocument();
    expect(screen.queryByRole("button", { name: "Skip" })).not.toBeInTheDocument();
  });

  it("still replays when the AI picks finish the draft", async () => {
    stubMotion(false);
    let done = false;
    server.use(
      http.get("*/api/v1/games/7", () =>
        HttpResponse.json(
          done ? { ...humanTurn, status: "regular_season", current_pick: null } : humanTurn,
        ),
      ),
      http.get("*/api/v1/games/7/teams/1", () =>
        HttpResponse.json({ team_id: 1, name: "You", players: [] }),
      ),
      http.get("*/api/v1/games/7/pool", () =>
        HttpResponse.json([
          { gsis_id: "p1", name: "Ann", position: "QB", season: 1999, fantasy_points: 300 },
        ]),
      ),
      http.get("*/api/v1/games/7/picks", () => HttpResponse.json(done ? all : [])),
      http.post("*/api/v1/games/7/picks", () => {
        done = true;
        return HttpResponse.json({
          game_id: 7,
          status: "regular_season",
          human_team_id: 1,
          draft_slot: 1,
          picks: [ai(1), ai(2), ai(3)].map((p, i) => ({ ...p, team_id: i === 0 ? 1 : 2 })),
        });
      }),
    );
    renderDraft();
    const user = userEvent.setup();
    await user.click(await screen.findByRole("button", { name: "Draft Ann" }));
    await user.click(await screen.findByRole("tab", { name: "Pick log" }));
    const log = screen.getByRole("region", { name: "Pick log" });
    expect(await within(log).findByText(/Ann/)).toBeInTheDocument();
    expect(await screen.findByRole("button", { name: "Skip" })).toBeInTheDocument();
    expect(within(log).queryByText(/Cy/)).not.toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Simulate season" })).toBeDisabled();
  });

  it("Skip shows every pick and re-enables input", async () => {
    stubMotion(false);
    setup(false);
    const user = userEvent.setup();
    await user.click(await screen.findByRole("button", { name: "Draft Ann" }));
    await user.click(await screen.findByRole("button", { name: "Skip" }));
    await user.click(await screen.findByRole("tab", { name: "Pick log" }));
    const log = screen.getByRole("region", { name: "Pick log" });
    expect(await within(log).findByText(/Cy/)).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Draft Ann" })).toBeEnabled();
  });

  it("does not delay when the user prefers reduced motion", async () => {
    stubMotion(true);
    setup(false);
    const user = userEvent.setup();
    await user.click(await screen.findByRole("button", { name: "Draft Ann" }));
    await user.click(await screen.findByRole("tab", { name: "Pick log" }));
    const log = screen.getByRole("region", { name: "Pick log" });
    expect(await within(log).findByText(/Cy/)).toBeInTheDocument();
    expect(screen.queryByRole("button", { name: "Skip" })).not.toBeInTheDocument();
  });

  it("shows the final board on load without replaying", async () => {
    setup(true);
    await userEvent.click(await screen.findByRole("tab", { name: "Pick log" }));
    const log = await screen.findByRole("region", { name: "Pick log" });
    expect(await within(log).findByText(/Cy/)).toBeInTheDocument();
    expect(screen.queryByRole("button", { name: "Skip" })).not.toBeInTheDocument();
  });
});
