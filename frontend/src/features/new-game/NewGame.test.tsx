import { QueryClientProvider } from "@tanstack/react-query";
import { render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { http, HttpResponse } from "msw";
import { createMemoryRouter, RouterProvider } from "react-router";
import { describe, expect, it } from "vitest";
import { queryClient } from "@/api/client";
import type { components } from "@/api/schema";
import { routes } from "@/router";
import { mockSignedIn } from "@/test/renderAt";
import { server } from "@/test/server";

const created: components["schemas"]["DraftResponse"] = {
  game_id: 7,
  status: "drafting",
  human_team_id: 1,
  draft_slot: 1,
  picks: [],
};

function renderNewGame() {
  mockSignedIn();
  const router = createMemoryRouter(routes, { initialEntries: ["/games/new"] });
  render(
    <QueryClientProvider client={queryClient}>
      <RouterProvider router={router} />
    </QueryClientProvider>,
  );
  return router;
}

async function start(teams: string) {
  await userEvent.selectOptions(await screen.findByLabelText(/Number of teams/), teams);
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
        if (!request.headers.get("x-requested-with")) {
          return HttpResponse.json({ detail: "missing CSRF header" }, { status: 403 });
        }
        if (!request.headers.get("content-type")?.startsWith("application/json")) {
          return HttpResponse.json({ detail: "expected json body" }, { status: 422 });
        }
        body = await request.json();
        return HttpResponse.json(created, { status: 201 });
      }),
    );
    server.use(
      http.get("*/api/v1/games/7", () => HttpResponse.json({ detail: "x" }, { status: 404 })),
    );
    const router = renderNewGame();
    await start("6");
    await waitFor(() => expect(router.state.location.pathname).toBe("/games/7"));
    expect(body).toEqual({ num_teams: 6 });
  });

  it("offers 4 to 12 teams, defaulting to 8", async () => {
    renderNewGame();
    const options = (await screen.findAllByRole("option")).map((o) => o.textContent);
    expect(options).toEqual(["4", "5", "6", "7", "8", "9", "10", "11", "12"]);
    expect(await screen.findByLabelText(/Number of teams/)).toHaveValue("8");
  });

  it("shows a validation error from the server", async () => {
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
    await start("4");
    expect(await screen.findByRole("alert")).toHaveTextContent(
      "num_teams: Input should be greater than or equal to 4",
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

  it("shows a generic error when the server fails with an empty body", async () => {
    server.use(http.post("*/api/v1/games", () => new HttpResponse(null, { status: 502 })));
    renderNewGame();
    await start("8");
    expect(await screen.findByRole("alert")).toHaveTextContent("Something went wrong");
  });
});
