import { QueryClientProvider } from "@tanstack/react-query";
import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { http, HttpResponse } from "msw";
import { createMemoryRouter, RouterProvider } from "react-router";
import { describe, expect, it } from "vitest";
import { queryClient } from "@/api/client";
import type { components } from "@/api/schema";
import { setToken } from "@/features/auth/token";
import { routes } from "@/router";
import { server } from "@/test/server";

const created: components["schemas"]["DraftResponse"] = {
  game_id: 7,
  status: "drafting",
  human_team_id: 1,
  draft_slot: 1,
  picks: [],
};

function renderNewGame() {
  setToken("tok");
  const router = createMemoryRouter(routes, { initialEntries: ["/games/new"] });
  render(
    <QueryClientProvider client={queryClient}>
      <RouterProvider router={router} />
    </QueryClientProvider>,
  );
  return router;
}

async function start(teams: string) {
  const input = screen.getByLabelText(/Number of teams/);
  await userEvent.clear(input);
  await userEvent.type(input, teams);
  await userEvent.click(screen.getByRole("button", { name: "Start game" }));
}

describe("new game", () => {
  it("creates a game and navigates to it", async () => {
    let body: unknown;
    server.use(
      http.post("*/api/v1/games", async ({ request }) => {
        const url = new URL(request.url);
        if (url.pathname !== "/api/v1/games") {
          return HttpResponse.json({ detail: "wrong path" }, { status: 404 });
        }
        if (request.headers.get("authorization") !== "Bearer tok") {
          return HttpResponse.json({ detail: "Not authenticated" }, { status: 401 });
        }
        if (!request.headers.get("content-type")?.startsWith("application/json")) {
          return HttpResponse.json({ detail: "expected json body" }, { status: 422 });
        }
        body = await request.json();
        return HttpResponse.json(created, { status: 201 });
      }),
    );
    const router = renderNewGame();
    await start("6");
    await screen.findByText("Not found");
    expect(body).toEqual({ num_teams: 6 });
    expect(router.state.location.pathname).toBe("/games/7");
  });

  it("shows the validation error for a bad count", async () => {
    server.use(
      http.post("*/api/v1/games", () =>
        HttpResponse.json(
          {
            detail: [
              {
                type: "greater_than_equal",
                loc: ["body", "num_teams"],
                msg: "Input should be greater than or equal to 4",
              },
            ],
          },
          { status: 422 },
        ),
      ),
    );
    const router = renderNewGame();
    await start("3");
    expect(await screen.findByRole("alert")).toHaveTextContent(
      "Input should be greater than or equal to 4",
    );
    expect(router.state.location.pathname).toBe("/games/new");
  });

  it("shows a server detail string", async () => {
    server.use(
      http.post("*/api/v1/games", () =>
        HttpResponse.json({ detail: "No data for this season" }, { status: 400 }),
      ),
    );
    renderNewGame();
    await start("8");
    expect(await screen.findByRole("alert")).toHaveTextContent("No data for this season");
  });
});
